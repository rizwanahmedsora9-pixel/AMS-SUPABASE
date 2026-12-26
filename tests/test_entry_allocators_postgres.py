"""Live-PostgreSQL checks for every entry-making allocator (CHG-0087).

Disposable local PostgreSQL only (pgserver); never touches Supabase or
DATABASE_URL.  The schema is built by ``db.create_all()`` from the models —
the same shape as a live database whose tables were created by the app —
and the ``bill_counter`` unique index is then dropped to reproduce the
pre-CHG-0086 live table (plain index only).  Every entry section must
still be able to make entries: GRN, booking, material return, payments,
supplier payments, dispatch entries, stock adjustments, cement
conversions, accounts expenses (AccountTransaction entry numbers) and
delivery-person auto-creation during dispatch/sale entry.
"""
import atexit
import tempfile
import threading
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text


@pytest.fixture
def pg_app():
    pgserver = pytest.importorskip('pgserver')
    with tempfile.TemporaryDirectory(prefix='ams-entryalloc-') as tmp:
        server = pgserver.get_server(Path(tmp) / 'pg', cleanup_mode='stop')
        raw = server.get_uri()
        if '?host=' in raw:
            socket_dir = raw.split('?host=', 1)[1]
            url = f'postgresql+psycopg2://postgres:@localhost/postgres?host={socket_dir}'
        else:
            url = raw.replace('postgresql+psycopg://', 'postgresql+psycopg2://')
        engine = create_engine(url)
        with engine.begin() as conn:
            conn.exec_driver_sql('CREATE ROLE anon; CREATE ROLE authenticated')
        from app.postgres_factory import create_postgres_app
        from models import db
        app = create_postgres_app(str(engine.url),
                                  {'SECRET_KEY': 'entry-alloc-test', 'TESTING': True})
        with app.app_context():
            db.create_all()
        yield app, engine
        with app.app_context():
            db.session.remove()
        engine.dispose()
        server.cleanup()
        atexit.unregister(server._cleanup)


def _drop_bill_counter_unique(engine):
    """Recreate the pre-CHG-0086 live shape: plain index, no unique."""
    with engine.begin() as conn:
        conn.exec_driver_sql('DROP INDEX IF EXISTS public.ix_bill_counter_namespace')
        conn.exec_driver_sql(
            'CREATE INDEX ix_bill_counter_namespace ON public.bill_counter (namespace)')


def test_all_entry_sections_allocate_without_unique_constraint(pg_app):
    app, engine = pg_app
    _drop_bill_counter_unique(engine)
    from models import db
    from app.services.billing import get_next_bill_no, AUTO_BILL_NAMESPACES
    with app.app_context():
        # Every bill-bearing entry section, two allocations each.
        for ns in sorted(set(AUTO_BILL_NAMESPACES.values()) | {'GP', 'GEN'}):
            assert get_next_bill_no(ns) == f'SB-{ns}-1000', ns
            db.session.commit()
            assert get_next_bill_no(ns) == f'SB-{ns}-1001', ns
            db.session.commit()
        # The legacy Accounts-module allocator delegates to the same path
        # and continues the CP sequence instead of restarting it.
        from blueprints.accounts.extra import get_next_bill_no as legacy_alloc
        assert legacy_alloc('CP') == 'SB-CP-1002'
        db.session.commit()
        assert legacy_alloc('GP') == 'SB-GP-1002'
        db.session.commit()
        db.session.remove()


def test_postgres_factory_installs_entry_seq_numbering(pg_app):
    app, _engine = pg_app
    from models import db, AccountTransaction, DirectSale, GRN
    with app.app_context():
        tx1 = AccountTransaction(amount=10, description='expense one')
        db.session.add(tx1)
        db.session.commit()
        tx2 = AccountTransaction(amount=20, description='expense two')
        db.session.add(tx2)
        db.session.commit()
        assert (tx1.entry_seq, tx2.entry_seq) == (1, 2)
        sale = DirectSale(client_name='Audit', amount=5)
        db.session.add(sale)
        db.session.commit()
        assert sale.entry_seq == 1
        grn = GRN(supplier='Audit Supplier')
        db.session.add(grn)
        db.session.commit()
        assert grn.entry_seq == 1
        db.session.remove()


def test_delivery_person_concurrent_case_variants_create_one_row(pg_app):
    app, engine = pg_app
    from models import db
    from app.services.lookups import get_or_create_delivery_person
    names = ['Race Driver', 'race driver', 'RACE DRIVER', ' race driver ']
    barrier = threading.Barrier(len(names))
    results, errors = [], []

    def worker(name):
        try:
            with app.app_context():
                barrier.wait(timeout=15)
                person = get_or_create_delivery_person(name)
                db.session.commit()
                results.append(person.id if person else None)
        except Exception as exc:  # noqa: BLE001 - asserted below
            errors.append(repr(exc))

    threads = [threading.Thread(target=worker, args=(n,)) for n in names]
    for t in threads:
        t.start()
    for t in threads:
        t.join(30)
    assert errors == []
    assert len(set(results)) == 1
    with engine.connect() as conn:
        rows = conn.exec_driver_sql(
            "SELECT id FROM delivery_person WHERE lower(trim(name)) = 'race driver'"
        ).fetchall()
    assert len(rows) == 1


def test_entry_seq_concurrent_inserts_get_distinct_numbers(pg_app):
    app, _engine = pg_app
    from models import db, AccountTransaction
    barrier = threading.Barrier(4)
    seqs, errors = [], []

    def worker(i):
        try:
            with app.app_context():
                barrier.wait(timeout=15)
                tx = AccountTransaction(amount=10 + i, description=f'conc {i}')
                db.session.add(tx)
                db.session.commit()
                seqs.append(tx.entry_seq)
        except Exception as exc:  # noqa: BLE001 - asserted below
            errors.append(repr(exc))

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(30)
    assert errors == []
    assert sorted(seqs) == [1, 2, 3, 4]
