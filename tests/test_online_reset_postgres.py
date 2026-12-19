"""Integration checks against a disposable local PostgreSQL server only."""
import atexit
from pathlib import Path
import tempfile

import pytest
from sqlalchemy import create_engine, event, inspect, text

from app.services.online_reset import full_reset
from app.services import online_reset
from full_db_sync.tracking import TRACKING_TABLES


@pytest.fixture
def engine():
    pgserver = pytest.importorskip('pgserver')
    with tempfile.TemporaryDirectory(prefix='ams-reset-') as tmp:
        server = pgserver.get_server(Path(tmp) / 'pg', cleanup_mode='stop')
        engine = create_engine(server.get_uri().replace("postgresql://", "postgresql+psycopg2://").replace("postgresql+psycopg://", "postgresql+psycopg2://"))
        with engine.begin() as c:
            c.exec_driver_sql('CREATE SCHEMA tracking')
            c.exec_driver_sql('CREATE TABLE public."user" (id integer primary key)')
            c.exec_driver_sql('CREATE TABLE public.settings (id integer primary key)')
            c.exec_driver_sql('CREATE TABLE public.client (id integer primary key)')
            c.exec_driver_sql('CREATE TABLE public.payment (id integer primary key, client_id integer references public.client(id))')
            for name in TRACKING_TABLES:
                c.exec_driver_sql(f'CREATE TABLE tracking."{name}" (id integer primary key)')
            for table in ['public."user"', 'public.settings', 'public.client', 'public.payment', 'tracking.tasker_task']:
                if table == 'public.payment':
                    c.exec_driver_sql('INSERT INTO public.payment VALUES (1, 1)')
                else:
                    c.exec_driver_sql(f'INSERT INTO {table} VALUES (1)')
        yield engine
        engine.dispose()
        server.cleanup()
        atexit.unregister(server._cleanup)


def counts(c):
    return tuple(c.execute(text(f'SELECT count(*) FROM {table}')).scalar_one() for table in
                 ['public."user"', 'public.settings', 'public.client', 'public.payment', 'tracking.tasker_task'])


def test_full_reset_preserves_identity_and_is_atomic(engine):
    with engine.connect() as c:
        before = (set(inspect(c).get_table_names(schema='public')), set(inspect(c).get_table_names(schema='tracking')))
        full_reset(c)
        assert counts(c) == (1, 0, 0, 0, 0)
        assert (set(inspect(c).get_table_names(schema='public')), set(inspect(c).get_table_names(schema='tracking'))) == before
        c.rollback()
    with engine.begin() as c:
        assert counts(c) == (1, 1, 1, 1, 1)
        full_reset(c)
    with engine.connect() as c:
        assert counts(c) == (1, 0, 0, 0, 0)


def test_full_reset_handles_consolidated_layout(engine):
    """One-schema world: tracking tables live in public, no tracking schema."""
    with engine.begin() as c:
        c.exec_driver_sql('DROP SCHEMA tracking CASCADE')
        for name in TRACKING_TABLES:
            c.exec_driver_sql(f'CREATE TABLE public."{name}" (id integer primary key)')
            c.exec_driver_sql(f'INSERT INTO public."{name}" VALUES (7)')
        full_reset(c)
    with engine.connect() as c:
        for name in TRACKING_TABLES:
            assert c.execute(text(f'SELECT count(*) FROM public."{name}"')).scalar_one() == 0
        assert c.execute(text('SELECT count(*) FROM public."user"')).scalar_one() == 1
        assert c.execute(text('SELECT count(*) FROM public.client')).scalar_one() == 0
        # The reset must not recreate or require a tracking schema.
        assert 'tracking' not in set(inspect(c).get_schema_names())


def test_full_reset_clears_consolidated_public_and_legacy_archive(engine):
    """Both layouts present: live public tables and the dormant archive clear."""
    with engine.begin() as c:
        # archive already holds rows from the fixture; make public live too
        for name in TRACKING_TABLES:
            c.exec_driver_sql(f'CREATE TABLE public."{name}" (id integer primary key)')
            c.exec_driver_sql(f'INSERT INTO public."{name}" VALUES (3)')
        full_reset(c)
    with engine.connect() as c:
        for name in TRACKING_TABLES:
            assert c.execute(text(f'SELECT count(*) FROM public."{name}"')).scalar_one() == 0
            assert c.execute(text(f'SELECT count(*) FROM tracking."{name}"')).scalar_one() == 0
        # Structures (tables) survive in both locations.
        assert set(inspect(c).get_table_names(schema='public')) >= set(TRACKING_TABLES)
        assert set(inspect(c).get_table_names(schema='tracking')) == set(TRACKING_TABLES)


def test_full_reset_recognizes_and_preserves_consolidation_marker(engine):
    """The one-schema consolidation marker must not block the wipe, and its
    row must survive it (reset-safe: a restored legacy archive is never
    re-copied into public after a reset)."""
    with engine.begin() as c:
        c.exec_driver_sql(
            'CREATE TABLE public.ams_tracking_consolidation ('
            ' id smallint PRIMARY KEY'
            ", status text NOT NULL"
            ', detail text'
            ', completed_at timestamptz NOT NULL DEFAULT now())')
        c.exec_driver_sql(
            "INSERT INTO public.ams_tracking_consolidation (id, status) "
            "VALUES (1, 'consolidated')")
        # Previously raised: Unrecognized tables need review before reset
        # (public: ams_tracking_consolidation). No data was deleted.
        full_reset(c)
    with engine.connect() as c:
        # All app data wiped as usual; the marker row still guards the wipe.
        assert counts(c) == (1, 0, 0, 0, 0)
        assert c.execute(text(
            "SELECT status FROM public.ams_tracking_consolidation WHERE id = 1"
        )).scalar_one() == 'consolidated'
        assert 'ams_tracking_consolidation' in set(
            inspect(c).get_table_names(schema='public'))


def test_unclassified_reference_blocks_reset(engine):
    with engine.begin() as c:
        c.exec_driver_sql('CREATE TABLE public.unclassified (id integer, client_id integer REFERENCES public.client(id) ON DELETE CASCADE)')
    with pytest.raises(Exception, match='Unrecognized tables'):
        with engine.begin() as c:
            full_reset(c)
    with engine.connect() as c:
        assert counts(c) == (1, 1, 1, 1, 1)


def test_concurrent_writer_blocks_without_changes(engine, monkeypatch):
    monkeypatch.setattr(online_reset, 'LOCK_TIMEOUT_MS', 300)
    with engine.connect() as other:
        other.exec_driver_sql('UPDATE public.client SET id = id')
        with pytest.raises(Exception):
            with engine.begin() as c:
                full_reset(c)
        other.rollback()
    with engine.connect() as c:
        assert counts(c) == (1, 1, 1, 1, 1)


def test_custom_truncate_trigger_blocks_reset(engine):
    with engine.begin() as c:
        c.exec_driver_sql("CREATE FUNCTION public.dummy_trigger() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RETURN NULL; END $$")
        c.exec_driver_sql('CREATE TRIGGER unexpected BEFORE TRUNCATE ON public.client FOR EACH STATEMENT EXECUTE FUNCTION public.dummy_trigger()')
    with pytest.raises(Exception, match='trigger needs review'):
        with engine.begin() as c:
            full_reset(c)
    with engine.connect() as c:
        assert counts(c) == (1, 1, 1, 1, 1)


def test_unclassified_table_without_reference_still_blocks_reset(engine):
    with engine.begin() as c:
        c.exec_driver_sql('CREATE TABLE public.unclassified (id integer)')
    with pytest.raises(Exception, match='Unrecognized tables'):
        with engine.begin() as c:
            full_reset(c)
    with engine.connect() as c:
        assert counts(c) == (1, 1, 1, 1, 1)


def test_missing_tracking_table_names_are_reported(engine):
    with engine.begin() as c:
        c.exec_driver_sql('DROP TABLE tracking.tasker_task')
    with pytest.raises(Exception, match='Tracking tables are missing: tasker_task'):
        with engine.begin() as c:
            full_reset(c)
    with engine.connect() as c:
        assert c.execute(text('SELECT count(*) FROM public.client')).scalar_one() == 1


def test_unrecognized_names_are_bounded_and_safe():
    from app.services.online_reset import _safe_names
    names = {'normal_table', 'malicious <script> secret://password'}
    assert 'normal_table' in _safe_names(names)
    assert 'secret' not in _safe_names(names)


def test_reset_waits_for_transient_lock_to_release(engine, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    import time

    monkeypatch.setattr(online_reset, 'LOCK_TIMEOUT_MS', 3000)
    with engine.connect() as other:
        other.exec_driver_sql('UPDATE tracking.tasker_setting SET id = id')
        def do_reset():
            with engine.begin() as connection:
                return full_reset(connection)
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending = pool.submit(do_reset)
            time.sleep(0.4)
            assert not pending.done(), 'reset should wait instead of failing immediately'
            other.rollback()
            assert pending.result(timeout=10) > 0
    with engine.connect() as connection:
        assert counts(connection) == (1, 0, 0, 0, 0)


def test_multiple_complete_user_records_remain_unchanged(engine):
    with engine.begin() as c:
        c.exec_driver_sql('ALTER TABLE public."user" ADD COLUMN username text, ADD COLUMN password_hash text, ADD COLUMN role text')
        c.exec_driver_sql("UPDATE public.\"user\" SET username='admin', password_hash='hash1', role='admin' WHERE id=1")
        c.exec_driver_sql("INSERT INTO public.\"user\" VALUES (2, 'clerk', 'hash2', 'user')")
        before = c.exec_driver_sql('SELECT * FROM public."user" ORDER BY id').fetchall()
        full_reset(c)
        assert c.exec_driver_sql('SELECT * FROM public."user" ORDER BY id').fetchall() == before
    with engine.connect() as c:
        assert c.exec_driver_sql('SELECT * FROM public."user" ORDER BY id').fetchall() == before
        assert c.exec_driver_sql('SELECT COUNT(*) FROM public.client').scalar_one() == 0


def test_unexpected_user_mutation_aborts_and_rolls_back_everything(engine):
    with engine.begin() as c:
        c.exec_driver_sql('INSERT INTO public."user" VALUES (2)')

    def mutate_user(conn, cursor, statement, parameters, context, executemany):
        if statement.startswith('TRUNCATE TABLE'):
            cursor.execute('DELETE FROM public."user" WHERE id = 2')

    with engine.connect() as c:
        event.listen(c, 'after_cursor_execute', mutate_user)
        try:
            with pytest.raises(online_reset.OnlineResetError, match='User accounts changed'):
                full_reset(c)
            c.rollback()
        finally:
            event.remove(c, 'after_cursor_execute', mutate_user)
    with engine.connect() as c:
        assert c.exec_driver_sql('SELECT id FROM public."user" ORDER BY id').scalars().all() == [1, 2]
        assert counts(c) == (2, 1, 1, 1, 1)
