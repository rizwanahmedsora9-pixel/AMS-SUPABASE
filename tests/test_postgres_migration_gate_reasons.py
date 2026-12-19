"""Blocked-page reasons classify failures without leaking credentials.

The gate must tell the operator WHICH class failed — connection, login,
permissions, migration files — while never printing a password or a
connection string on the page or in the log line.
"""
import logging
from pathlib import Path
from types import SimpleNamespace

from flask import Flask

from app.services import postgres_migration_gate as gate
from app.services.postgres_migration_review import MigrationReviewError


class _DBAPIError(Exception):
    """Mimics a DBAPI error carrying an SQLSTATE (psycopg2 .pgcode)."""

    def __init__(self, message, pgcode=None):
        super().__init__(message)
        if pgcode:
            self.pgcode = pgcode


class OperationalError(Exception):
    """Mimics a DBAPI connection error with no SQLSTATE (name matters)."""


def _blocked_response(monkeypatch, exc, caplog=None):
    def _raise(_engine):
        raise exc

    monkeypatch.setattr(gate, 'check_for_updates', _raise)
    monkeypatch.setattr(gate, 'db', SimpleNamespace(engine=None))
    root = Path(__file__).resolve().parents[1]
    app = Flask(__name__, template_folder=str(root / 'templates'))
    app.secret_key = 'test-only-secret'
    app.add_url_rule('/business', 'business', lambda: 'business')
    gate.register_migration_gate(app)
    if caplog is not None:
        caplog.set_level(logging.WARNING, logger='app.services.postgres_migration_gate')
    return app.test_client().get('/business')


def test_login_rejection_names_credentials(monkeypatch):
    response = _blocked_response(
        monkeypatch,
        _DBAPIError('password authentication failed for user "ams"', pgcode='28P01'))
    assert response.status_code == 503
    assert b'login was rejected' in response.data
    assert b'DATABASE_URL' in response.data


def test_unreachable_server_without_sqlstate(monkeypatch):
    response = _blocked_response(monkeypatch, OperationalError('could not translate host name "db.example.supabase.co"'))
    assert response.status_code == 503
    assert b'Could not reach the database server' in response.data


def test_connection_refused_os_error(monkeypatch):
    response = _blocked_response(monkeypatch, OSError('[Errno 111] Connection refused'))
    assert response.status_code == 503
    assert b'Could not reach the database server' in response.data


def test_permission_sqlstate(monkeypatch):
    response = _blocked_response(
        monkeypatch, _DBAPIError('permission denied for schema public', pgcode='42501'))
    assert b'lacks a required permission' in response.data


def test_migration_review_message_passes_through(monkeypatch):
    response = _blocked_response(
        monkeypatch, MigrationReviewError('Migration manifest cannot be read.'))
    assert b'Migration manifest cannot be read.' in response.data


def test_unknown_error_keeps_generic_sentence(monkeypatch):
    response = _blocked_response(monkeypatch, RuntimeError('something unexpected'))
    assert response.status_code == 503
    assert b'Check the connection, permissions and migration files' in response.data
    assert b'server console' in response.data


def test_credentials_never_reach_page_or_log(monkeypatch, caplog):
    secret = 'SuperSecret123'
    exc = RuntimeError(
        f'postgresql+psycopg2://ams:{secret}@db.example.supabase.co:5432/postgres '
        f'password={secret} failed')
    response = _blocked_response(monkeypatch, exc, caplog=caplog)
    assert response.status_code == 503
    assert secret.encode() not in response.data
    logged = ' '.join(record.getMessage() for record in caplog.records)
    assert logged, 'the failure must be logged for the operator'
    assert secret not in logged
    assert 'ams:***@' in logged
    assert 'password=***' in logged
