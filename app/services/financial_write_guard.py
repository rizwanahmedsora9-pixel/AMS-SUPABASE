"""PostgreSQL-only entry-point lock, while the PostgreSQL port is staged.

This is not a complete financial locking policy. A caller must enter before
reading mutable financial state and must not commit or roll back then continue
writing without reacquiring the lock. Background jobs and other writers also
need the same discipline before PostgreSQL can be enabled.
"""
from functools import wraps


def postgres_financial_write(*, post_only=False):
    """Acquire the shared transaction lock before a selected view's body."""
    def decorate(view):
        @wraps(view)
        def guarded(*args, **kwargs):
            from flask import request
            from models import db
            from app.services.errors import begin_write_transaction

            if (not post_only or request.method == 'POST') and db.session.get_bind().dialect.name == 'postgresql':
                begin_write_transaction(db.session)
            return view(*args, **kwargs)
        guarded._postgres_financial_write_guard = True
        return guarded
    return decorate


def require_postgres_financial_lock(view):
    """Fail closed when a staged service is called without the current lock.

    This cannot verify that the lock was acquired before the caller's earlier
    reads; service callers must acquire it before loading mutable state.
    """
    @wraps(view)
    def checked(*args, **kwargs):
        from models import db
        scoped = db.session
        if scoped.get_bind().dialect.name == 'postgresql':
            session = scoped() if callable(scoped) else scoped
            transaction = session.get_transaction()
            if (transaction is None or not transaction.is_active or
                    session.info.get('_ams_financial_lock_transaction') is not transaction):
                raise RuntimeError('PostgreSQL financial write requires an advisory lock in the current transaction')
        return view(*args, **kwargs)
    checked._requires_postgres_financial_lock = True
    return checked
