"""Schema type repair: text columns become the types the models require.

Reproduces the two live failures — ``text < timestamp`` on the payment
promises alarm and ``'str' object has no attribute 'strftime'`` on Direct
Sales — against a disposable PostgreSQL, and proves the safety rules:
per-column transactions, primary keys untouched, missing tables ignored.
"""
import atexit
import tempfile
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text

from tools.repair_schema_types import _is_connection_loss, collect, \
    expected_pg_type, repair


@pytest.fixture
def engine(tmp_path):
    pgserver = pytest.importorskip('pgserver')
    with tempfile.TemporaryDirectory(prefix='ams-repair-') as tmp:
        server = pgserver.get_server(Path(tmp) / 'pg', cleanup_mode='stop')
        uri = (server.get_uri()
               .replace('postgresql+psycopg://', 'postgresql+psycopg2://')
               .replace('postgresql://', 'postgresql+psycopg2://'))
        eng = create_engine(uri)
        yield eng
        eng.dispose()
        server.cleanup()
        atexit.unregister(server._cleanup)


PROMISE_DDL = '''
CREATE TABLE payment_promise (
    id text PRIMARY KEY,
    party_name text NOT NULL,
    party_type text NOT NULL,
    amount text,
    due_at text,
    note text,
    status text,
    created_at text,
    created_by text,
    completed_at text,
    completed_by text
)
'''


def _data_entries(report):
    return {(e['table'], e['column']) for e in report if e['kind'] == 'data'}


def test_expected_types_follow_the_models():
    from models import PaymentPromise, DirectSale
    due = PaymentPromise.__table__.c.due_at
    amount = PaymentPromise.__table__.c.amount
    name = PaymentPromise.__table__.c.party_name
    posted = DirectSale.__table__.c.date_posted
    assert expected_pg_type(due) == 'timestamp without time zone'
    assert expected_pg_type(posted) == 'timestamp without time zone'
    assert expected_pg_type(amount) == 'numeric(16, 2)'
    assert expected_pg_type(name) is None  # text family is never "repaired"


def test_collect_flags_typed_columns_and_ignores_the_rest(engine):
    with engine.begin() as conn:
        conn.execute(text(PROMISE_DDL))
        # A second model table left missing entirely: must not be reported.
    report = collect(engine)
    assert _data_entries(report) == {
        ('payment_promise', 'amount'),
        ('payment_promise', 'due_at'),
        ('payment_promise', 'created_at'),
        ('payment_promise', 'completed_at'),
    }
    # party_name/note/status stay out (model says text); id is a manual case.
    assert [e for e in report if e['kind'] == 'primary_key'] == [
        {'table': 'payment_promise', 'column': 'id', 'current': 'text',
         'expected': 'integer', 'kind': 'primary_key', 'status': 'manual',
         'detail': None}]


def test_apply_converts_data_but_never_the_primary_key(engine):
    with engine.begin() as conn:
        conn.execute(text(PROMISE_DDL))
        conn.execute(text(
            "INSERT INTO payment_promise (id, party_name, party_type, amount, due_at, "
            "note, status, created_at, created_by) VALUES "
            "('1', 'ABC', 'client', '1234.56', '2026-12-20 12:00:00', "
            "'', 'PENDING', '2026-12-20 10:00:00', 'Admin')"))
    report = repair(engine, collect(engine), apply=True)
    by_col = {e['column']: e for e in report}
    assert by_col['due_at']['status'] == 'fixed'
    assert by_col['amount']['status'] == 'fixed'
    assert by_col['id']['status'] == 'manual'
    with engine.connect() as conn:
        types = dict(conn.execute(text(
            "SELECT column_name, data_type FROM information_schema.columns "
            "WHERE table_name = 'payment_promise'")).all())
        assert types['due_at'] == 'timestamp without time zone'
        assert types['amount'] == 'numeric'  # precision lives in its own column
        precision = conn.execute(text(
            "SELECT numeric_precision, numeric_scale FROM information_schema.columns "
            "WHERE table_name = 'payment_promise' AND column_name = 'amount'")).one()
        assert tuple(precision) == (16, 2)
        assert types['id'] == 'text'  # untouched
        due = conn.execute(text(
            "SELECT due_at, amount FROM payment_promise WHERE id = '1'")).one()
        assert str(due[0]).startswith('2026-12-20')
        assert float(due[1]) == 1234.56


def test_one_bad_value_rolls_back_only_its_column(engine):
    with engine.begin() as conn:
        conn.execute(text(PROMISE_DDL))
        conn.execute(text(
            "INSERT INTO payment_promise (id, party_name, party_type, amount, due_at, "
            "note, status, created_at, created_by) VALUES "
            "('1', 'ABC', 'client', '10.00', 'not-a-date', "
            "'', 'PENDING', '2026-12-20 10:00:00', 'Admin')"))
    report = repair(engine, collect(engine), apply=True)
    by_col = {e['column']: e for e in report}
    assert by_col['due_at']['status'] == 'failed'
    assert 'invalid input syntax' in (by_col['due_at']['detail'] or '')
    assert by_col['created_at']['status'] == 'fixed'  # sibling column unaffected
    with engine.connect() as conn:
        types = dict(conn.execute(text(
            "SELECT column_name, data_type FROM information_schema.columns "
            "WHERE table_name = 'payment_promise'")).all())
        assert types['due_at'] == 'text'          # rolled back
        assert types['created_at'] == 'timestamp without time zone'
        # the row is still there, untouched
        assert conn.execute(text(
            "SELECT due_at FROM payment_promise WHERE id = '1'")).scalar_one() == 'not-a-date'


def test_dry_run_validates_and_changes_nothing(engine):
    with engine.begin() as conn:
        conn.execute(text(PROMISE_DDL))
    report = repair(engine, collect(engine), apply=False)
    assert {e['status'] for e in report} == {'validated', 'manual'}
    with engine.connect() as conn:
        types = dict(conn.execute(text(
            "SELECT column_name, data_type FROM information_schema.columns "
            "WHERE table_name = 'payment_promise'")).all())
        assert types['due_at'] == 'text'


def test_direct_sales_date_filter_runs_on_timestamp_and_text_columns(engine):
    """The page's date-range filter must work before AND after the repair.

    ``func.substr(date_posted, 1, 10)`` raises UndefinedFunction on a real
    PostgreSQL timestamp — the exact breakage the cast prevents.
    """
    from sqlalchemy import Text, cast, func, select
    from models import DirectSale

    bare = func.substr(DirectSale.date_posted, 1, 10)
    casted = func.substr(cast(DirectSale.date_posted, Text), 1, 10)
    for col_type in ('timestamp without time zone', 'text'):
        with engine.begin() as conn:
            conn.execute(text('DROP TABLE IF EXISTS direct_sale'))
            conn.execute(text(f'CREATE TABLE direct_sale (id integer, date_posted {col_type})'))
            conn.execute(text("INSERT INTO direct_sale VALUES (1, '2026-06-15 10:00:00')"))
            stmt = select(casted).where(casted >= '2026-01-01', casted <= '2026-12-31')
            rows = conn.execute(stmt).all()
            assert rows and rows[0][0] == '2026-06-15', col_type
        if col_type.startswith('timestamp'):
            # Prove the un-cast expression is exactly what breaks on PG.
            with engine.connect() as conn:
                with pytest.raises(Exception) as excinfo:
                    conn.execute(select(bare))
                assert 'substr' in str(excinfo.value).lower()


@pytest.fixture
def desk(tmp_path, monkeypatch):
    """Fresh SQLite app (the same harness the page tests use)."""
    from app import create_app
    monkeypatch.setenv('APP_DB_PATH', str(tmp_path / 'repair-desk.db'))
    monkeypatch.setenv('AMS_SCHEMA_VERSION', 'v44')
    monkeypatch.setenv('DB_HEALTH_SNAPSHOT_PATH', str(tmp_path / 'health.json'))
    monkeypatch.setenv('SECRET_KEY', 'repair-schema-types-test')
    monkeypatch.setenv('DEFAULT_ADMIN_USER', 'RepairTypesAdmin')
    monkeypatch.setenv('DEFAULT_ADMIN_PASSWORD', 'repair-types-test-pw')
    app = create_app({'TESTING': True, 'INSTANCE_PATH': tmp_path / 'instance',
                      'ENABLE_BACKGROUND_WORKERS': False, 'DAILY_BACKUP_SCHEDULER': False,
                      'SESSION_COOKIE_SECURE': False})
    assert not app.config.get('AMS_BOOTSTRAP_ERROR')
    web = app.test_client()
    assert web.post('/login', data={'username': 'RepairTypesAdmin',
                                    'password': 'repair-types-test-pw'}).status_code == 302
    yield app, web


def test_repair_raises_the_session_timeouts_for_its_own_transaction(engine):
    """A low session statement_timeout cancelled the operator's ALTERs.

    Every conversion transaction must open with SET LOCAL lock/statement
    timeouts (the effective lock override is proven end-to-end by the stuck-
    lock test below).
    """
    from sqlalchemy import event
    with engine.begin() as conn:
        conn.execute(text(PROMISE_DDL))
    seen = []

    def _capture(conn, cursor, statement, parameters, context, executemany):
        if statement.startswith('SET LOCAL'):
            seen.append(statement)

    event.listen(engine, 'before_cursor_execute', _capture)
    try:
        repair(engine, collect(engine), apply=False)
    finally:
        event.remove(engine, 'before_cursor_execute', _capture)
    assert any('statement_timeout' in s for s in seen), seen
    assert any('lock_timeout' in s for s in seen), seen
    # SET LOCAL applies to the transaction that contains the ALTER itself.
    assert all('600s' in s or '120s' in s for s in seen), seen


def test_stuck_lock_fails_fast_with_a_clear_message(engine, monkeypatch):
    """A table locked by another session must fail with 'lock timeout'."""
    import tools.repair_schema_types as tool
    monkeypatch.setattr(tool, 'LOCK_TIMEOUT', '1s')
    with engine.begin() as conn:
        conn.execute(text(PROMISE_DDL))
    holder = engine.connect()
    holder_trans = holder.begin()
    holder.execute(text('LOCK TABLE payment_promise IN ACCESS SHARE MODE'))
    try:
        report = repair(engine, collect(engine), apply=True)
        by_col = {e['column']: e for e in report}
        assert by_col['due_at']['status'] == 'failed'
        assert 'lock timeout' in (by_col['due_at']['detail'] or '').lower()
        assert by_col['created_at']['status'] == 'failed'  # same table, same lock
    finally:
        holder_trans.rollback()
        holder.close()


def test_connection_loss_classifier():
    class Fake:
        def __init__(self, message, code=None):
            self.message = message
            if code:
                self.pgcode = code

        def __str__(self):
            return self.message

    class Wrap(Exception):
        def __init__(self, original):
            self.original = original
            super().__init__(str(original))

        @property
        def orig(self):
            return self.original

    drop = Wrap(Fake('server closed the connection unexpectedly'))
    assert _is_connection_loss(drop)
    assert _is_connection_loss(Wrap(Fake('no response', code='08006')))
    bad_data = Wrap(Fake('invalid input syntax for type timestamp: "x"'))
    assert not _is_connection_loss(bad_data)


def test_progress_streams_every_entry_as_it_finishes(engine):
    """A long scan must print each column's outcome immediately, not at the end."""
    with engine.begin() as conn:
        conn.execute(text(PROMISE_DDL))
    entries = collect(engine)
    seen = []
    repair(engine, entries, apply=False, progress=seen.append)
    assert seen == entries  # every column (incl. the manual PK), in scan order
    assert [e['status'] for e in seen].count('validated') >= 1


def test_script_runs_standalone_the_way_the_operator_invokes_it(engine, tmp_path):
    """``python tools/repair_schema_types.py`` must import models without pytest.

    Running a script puts its own directory (``tools/``) on sys.path — not the
    repository root — which once crashed with ModuleNotFoundError on the
    operator's machine. Run it from a foreign cwd, exactly like they do.
    """
    import os
    import subprocess
    import sys
    repo_root = Path(__file__).resolve().parents[1]
    env = dict(os.environ)
    env['DATABASE_URL'] = str(engine.url)
    proc = subprocess.run(
        [sys.executable, str(repo_root / 'tools' / 'repair_schema_types.py')],
        capture_output=True, text=True, cwd=str(tmp_path),
        env=env, timeout=300)
    assert 'ModuleNotFoundError' not in proc.stderr, proc.stderr
    assert proc.returncode == 0, (proc.stdout, proc.stderr)
    # Fresh database: no model tables exist, so nothing to repair.
    assert 'No text-typed model columns found' in proc.stdout


def test_direct_sales_date_range_filter_end_to_end(desk):
    """The cast-based date filter still shows only the rows inside the range."""
    from datetime import datetime
    from models import DirectSale, db
    app, web = desk
    with app.app_context():
        db.session.add(DirectSale(client_name='DateFilterProbeCo',
                                  date_posted=datetime(2026, 6, 15, 10, 0, 0)))
        db.session.commit()
    inside = web.get('/direct_sales?date_from=2026-06-01&date_to=2026-06-30')
    assert inside.status_code == 200
    assert b'DateFilterProbeCo' in inside.data
    outside = web.get('/direct_sales?date_from=2026-07-01&date_to=2026-07-31')
    assert outside.status_code == 200
    assert b'DateFilterProbeCo' not in outside.data
