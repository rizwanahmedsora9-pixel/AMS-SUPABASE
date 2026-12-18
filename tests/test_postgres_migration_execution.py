"""Disposable local PostgreSQL only; never uses DATABASE_URL."""
import atexit
import hashlib
import json
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text

from app.services import postgres_migration_review as migration


@pytest.fixture
def environment(tmp_path, monkeypatch):
    pgserver = pytest.importorskip('pgserver')
    with tempfile.TemporaryDirectory(prefix='ams-mig-') as tmp:
        server = pgserver.get_server(Path(tmp) / 'pg', cleanup_mode='stop')
        uri = server.get_uri().replace('postgresql+psycopg://', 'postgresql+psycopg2://').replace('postgresql://', 'postgresql+psycopg2://')
        engine = create_engine(uri)
        with engine.begin() as c:
            c.exec_driver_sql('CREATE SCHEMA tracking')
            c.exec_driver_sql('CREATE ROLE anon; CREATE ROLE authenticated')
            c.exec_driver_sql('ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO anon, authenticated')
            c.exec_driver_sql('ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO anon, authenticated')
        monkeypatch.setattr(migration, 'MIGRATIONS_DIR', tmp_path)
        (tmp_path / 'manifest.json').write_text('[]')
        yield engine, tmp_path
        engine.dispose()
        server.cleanup()
        atexit.unregister(server._cleanup)


def write_manifest(path, specifications):
    entries = []
    for identifier, risk, sql in specifications:
        name = identifier + '.sql'
        (path / name).write_text(sql, encoding='utf-8')
        entries.append({'id': identifier, 'description': identifier, 'risk': risk,
                        'filename': name, 'checksum': hashlib.sha256(sql.encode()).hexdigest()})
    (path / 'manifest.json').write_text(json.dumps(entries))
    return entries


def exists(connection, table):
    return connection.execute(text('SELECT to_regclass(:table)'), {'table': table}).scalar_one() is not None


def test_automatic_creation_is_idempotent_and_private(environment):
    engine, path = environment
    write_manifest(path, [('0001_table', 'additive', 'CREATE TABLE public.example (id bigserial PRIMARY KEY, name text NOT NULL);'),
                          ('0002_column', 'additive', 'ALTER TABLE public.example ADD COLUMN note text;')])
    assert migration.check_for_updates(engine)['pending'] == []
    assert migration.check_for_updates(engine)['pending'] == []
    with engine.connect() as c:
        assert exists(c, 'public.example')
        assert c.exec_driver_sql("SELECT relrowsecurity FROM pg_class WHERE oid='public.example'::regclass").scalar_one()
        assert not c.exec_driver_sql("SELECT has_table_privilege('anon', 'public.example', 'SELECT')").scalar_one()
        assert not c.exec_driver_sql("SELECT has_table_privilege('authenticated', 'public.example', 'SELECT')").scalar_one()
        assert not c.exec_driver_sql("SELECT has_sequence_privilege('anon', 'public.example_id_seq', 'USAGE')").scalar_one()
        assert not c.exec_driver_sql("SELECT has_schema_privilege('authenticated', 'ams_migration', 'USAGE')").scalar_one()
        assert c.exec_driver_sql('SELECT count(*) FROM ams_migration.history').scalar_one() == 2


def test_drop_waits_for_exact_approval_then_audits(environment):
    engine, path = environment
    entries = write_manifest(path, [('0001_table', 'additive', 'CREATE TABLE public.example (id integer);'),
                                    ('0002_drop', 'approval_required', 'DROP TABLE public.example;')])
    status = migration.check_for_updates(engine)
    assert [m.id for m in status['pending']] == ['0002_drop']
    with engine.connect() as c: assert exists(c, 'public.example')
    with pytest.raises(migration.MigrationReviewError, match='changed'):
        migration.apply_pending(engine, approval=('0002_drop', 'wrong', 'Admin'))
    with engine.connect() as c: assert exists(c, 'public.example')
    assert migration.apply_pending(engine, approval=('0002_drop', entries[1]['checksum'], 'Admin'))['pending'] == []
    with engine.connect() as c:
        assert not exists(c, 'public.example')
        assert c.exec_driver_sql("SELECT approved_by FROM ams_migration.history WHERE migration_id='0002_drop'").scalar_one() == 'Admin'


def test_failure_rolls_back_schema_and_history(environment):
    engine, path = environment
    write_manifest(path, [('0001_table', 'additive', 'CREATE TABLE public.example (id integer);'),
                          ('0002_duplicate', 'additive', 'CREATE TABLE public.example (id integer);')])
    with pytest.raises(Exception): migration.check_for_updates(engine)
    with engine.connect() as c:
        assert not exists(c, 'public.example')
        assert not exists(c, 'ams_migration.history')


def test_concurrent_startups_apply_once(environment):
    engine, path = environment
    write_manifest(path, [('0001_table', 'additive', 'CREATE TABLE public.example (id integer);')])
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: migration.check_for_updates(engine), range(2)))
    assert all(not result['pending'] for result in results)
    with engine.connect() as c: assert c.exec_driver_sql('SELECT count(*) FROM ams_migration.history').scalar_one() == 1


@pytest.mark.parametrize('sql', [
    'DROP TABLE public.example;',
    'ALTER TABLE public.example DROP COLUMN name;',
    'ALTER TABLE public.example ADD COLUMN x text DEFAULT dangerous();',
    'CREATE TABLE auth.example (id integer);',
    'CREATE TABLE public.example (id integer); COMMIT;',
    'CREATE TABLE public.example (id integer); DELETE FROM public.example;',
    'CREATE TABLE IF NOT EXISTS public.example (id integer);',
])
def test_dangerous_sql_cannot_be_marked_automatic(sql):
    with pytest.raises(migration.MigrationReviewError): migration.validate_sql(sql, 'additive')


def test_approved_updates_still_reject_cascade_or_transaction_control():
    for sql in ['DROP TABLE public.example CASCADE;', 'DROP TABLE public."user";', 'COMMIT;', 'DO $$ BEGIN NULL; END $$;']:
        with pytest.raises(migration.MigrationReviewError): migration.validate_sql(sql, 'approval_required')


def test_request_gate_and_approval_security(environment, monkeypatch):
    from flask import Flask, session
    from flask_login import LoginManager, UserMixin
    from app.blueprints import postgres_migration_review as routes
    from app.services import postgres_migration_gate as gate
    from types import SimpleNamespace

    engine, path = environment
    entries = write_manifest(path, [('0001_table', 'additive', 'CREATE TABLE public.example (id integer);'),
                                    ('0002_drop', 'approval_required', 'DROP TABLE public.example;')])
    root = Path(__file__).resolve().parents[1]
    app = Flask(__name__, template_folder=str(root / 'templates'))
    app.secret_key = 'test-only-secret'
    app.register_blueprint(routes.bp)
    app.add_url_rule('/login', 'login', lambda: 'login')
    app.add_url_rule('/business', 'business', lambda: 'business')
    login = LoginManager(app)
    login.login_view = 'login'
    class Person(UserMixin):
        def __init__(self, ident, role): self.id, self.role, self.username = ident, role, ident
    people = {'1': Person('1', 'admin'), '2': Person('2', 'user')}
    login.user_loader(lambda ident: people.get(ident))
    @app.context_processor
    def csrf(): return {'csrf_token': session.get('_csrf_token', '')}
    monkeypatch.setattr(routes, 'db', SimpleNamespace(engine=engine))
    monkeypatch.setattr(gate, 'db', SimpleNamespace(engine=engine))
    gate.register_migration_gate(app)
    client = app.test_client()
    response = client.get('/business')
    assert response.status_code == 302 and '/login' in response.location
    with engine.connect() as c: assert exists(c, 'public.example')
    with client.session_transaction() as s:
        s['_user_id'], s['_csrf_token'] = '2', 'token'
    assert client.get('/business').status_code == 503
    assert client.get('/settings/online-updates').status_code == 403
    assert client.post('/settings/online-updates/approve', data={'_csrf_token': 'token'}).status_code == 403
    with client.session_transaction() as s: s['_user_id'] = '1'
    assert client.get('/business').status_code == 302
    page = client.get('/settings/online-updates')
    assert page.status_code == 200 and b'DROP TABLE public.example' in page.data
    assert client.post('/settings/online-updates/approve').status_code == 400
    form = {'_csrf_token': 'token', 'backup_confirmed': '1', 'confirm_text': 'APPLY UPDATE',
            'migration_id': '0002_drop', 'checksum': 'wrong'}
    assert client.post('/settings/online-updates/approve', data=form).status_code == 302
    with engine.connect() as c: assert exists(c, 'public.example')
    form['checksum'] = entries[1]['checksum']
    assert client.post('/settings/online-updates/approve', data=form).status_code == 302
    assert client.get('/business').data == b'business'
    with engine.connect() as c: assert not exists(c, 'public.example')


def test_request_gate_blocks_business_on_manifest_error(environment, monkeypatch):
    from flask import Flask
    from app.services import postgres_migration_gate as gate
    from types import SimpleNamespace

    engine, path = environment
    (path / 'manifest.json').write_text('not valid json')
    app = Flask(__name__, template_folder=str(Path(__file__).resolve().parents[1] / 'templates'))
    app.add_url_rule('/business', 'business', lambda: 'business')
    monkeypatch.setattr(gate, 'db', SimpleNamespace(engine=engine))
    gate.register_migration_gate(app)
    assert app.test_client().get('/business').status_code == 503
    with engine.connect() as c: assert not exists(c, 'ams_migration.history')


def test_online_reset_preserves_migration_history(environment):
    from app.services.online_reset import full_reset
    from full_db_sync.tracking import TRACKING_TABLES
    engine, path = environment
    write_manifest(path, [('0001_client', 'additive', 'CREATE TABLE public.client (id integer);')])
    migration.check_for_updates(engine)
    with engine.begin() as c:
        c.exec_driver_sql('CREATE TABLE public."user" (id integer primary key)')
        c.exec_driver_sql('INSERT INTO public."user" VALUES (1)')
        c.exec_driver_sql('INSERT INTO public.client VALUES (1)')
        for name in TRACKING_TABLES:
            c.exec_driver_sql(f'CREATE TABLE tracking."{name}" (id integer primary key)')
        full_reset(c)
    assert migration.check_for_updates(engine)['pending'] == []
    with engine.connect() as c:
        assert c.exec_driver_sql('SELECT count(*) FROM public."user"').scalar_one() == 1
        assert c.exec_driver_sql('SELECT count(*) FROM public.client').scalar_one() == 0
        assert c.exec_driver_sql('SELECT count(*) FROM ams_migration.history').scalar_one() == 1


def test_existing_metadata_schema_without_history_blocks(environment):
    engine, path = environment
    with engine.begin() as c:
        c.exec_driver_sql('CREATE SCHEMA ams_migration')
    with pytest.raises(migration.MigrationReviewError, match='without its history'):
        migration.check_for_updates(engine)
    with engine.connect() as c:
        assert not exists(c, 'ams_migration.history')
