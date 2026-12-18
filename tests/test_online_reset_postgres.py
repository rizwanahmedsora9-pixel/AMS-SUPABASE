"""Integration checks against a disposable local PostgreSQL server only."""
import atexit
from pathlib import Path
import tempfile

import pytest
from sqlalchemy import create_engine, inspect, text

from app.services.online_reset import full_reset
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


def test_unclassified_reference_blocks_reset(engine):
    with engine.begin() as c:
        c.exec_driver_sql('CREATE TABLE public.unclassified (id integer, client_id integer REFERENCES public.client(id) ON DELETE CASCADE)')
    with pytest.raises(Exception, match='Unrecognized tables'):
        with engine.begin() as c:
            full_reset(c)
    with engine.connect() as c:
        assert counts(c) == (1, 1, 1, 1, 1)


def test_concurrent_writer_blocks_without_changes(engine):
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
