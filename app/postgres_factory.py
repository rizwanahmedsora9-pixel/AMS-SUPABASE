"""Experimental PostgreSQL WSGI bootstrap for a pre-provisioned database.

SQLite file initialization is not performed here. Reviewed PostgreSQL updates run on the first request.  The
PostgreSQL schemas, roles and data must already exist. This path has not been
validated against a live PostgreSQL service.
"""
from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path

from flask import Flask
from flask_login import LoginManager

from models import db
from utils.module_loader import load_modules
from app.services.postgres_config import prepare_postgres_bind_config


def create_postgres_app(database_url, test_config=None):
    root = Path(__file__).resolve().parent.parent
    overrides = dict(test_config or {})
    forbidden = {'SQLALCHEMY_DATABASE_URI', 'SQLALCHEMY_BINDS', 'SQLALCHEMY_ENGINE_OPTIONS'} & overrides.keys()
    if forbidden:
        raise RuntimeError('PostgreSQL database configuration must come from DATABASE_URL')
    secret = overrides.get('SECRET_KEY') or os.environ.get('SECRET_KEY')
    if not secret:
        raise RuntimeError('SECRET_KEY is required for PostgreSQL deployment')
    instance_path = str(Path(overrides.get('INSTANCE_PATH') or '/tmp/ams-instance').resolve())
    app = Flask(__name__, template_folder=str(root / 'templates'), static_folder=str(root / 'static'),
                instance_path=instance_path, instance_relative_config=True)
    options = prepare_postgres_bind_config(database_url, vercel=bool(os.environ.get('VERCEL')))
    # Flask-SQLAlchemy may otherwise choose psycopg v3 for the bare URL, while
    # this application depends on psycopg2-binary.
    if options['SQLALCHEMY_DATABASE_URI'].startswith('postgresql://'):
        url = options['SQLALCHEMY_DATABASE_URI'].replace('postgresql://', 'postgresql+psycopg2://', 1)
        options['SQLALCHEMY_DATABASE_URI'] = url
        options['SQLALCHEMY_BINDS']['tracking']['url'] = url
    app.config.update(options)
    app.config.update(
        SECRET_KEY=secret, SQLALCHEMY_TRACK_MODIFICATIONS=False,
        MAX_CONTENT_LENGTH=int(os.environ.get('MAX_UPLOAD_MB', '64')) * 1024 * 1024,
        PERMANENT_SESSION_LIFETIME=timedelta(days=7), REMEMBER_COOKIE_DURATION=timedelta(days=7),
        SESSION_COOKIE_NAME='ams_session', SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SECURE=bool(os.environ.get('VERCEL')), SESSION_COOKIE_SAMESITE='Lax',
        REMEMBER_COOKIE_HTTPONLY=True, REMEMBER_COOKIE_SECURE=bool(os.environ.get('VERCEL')),
        REMEMBER_COOKIE_SAMESITE='Lax', ENABLE_BACKGROUND_WORKERS=False,
        DAILY_BACKUP_SCHEDULER=False, BACKUP_EMBEDDED_SCHEDULER=False,
        FULL_RAW_IMPORT_ENABLED='0', IMPORT_TMP_DIR='/tmp/ams-import',
        IMPORT_UPLOADS_DIR='/tmp/ams-import/uploads', IMPORT_REPORTS_DIR='/tmp/ams-import/reports',
        UPLOAD_DIR='/tmp/ams-uploads', TESTING=False,
    )
    app.config.update(overrides)
    # Regardless of test configuration, background jobs cannot run in this
    # process. Scheduled jobs require a separately reviewed deployment.
    app.config.update(ENABLE_BACKGROUND_WORKERS=False, DAILY_BACKUP_SCHEDULER=False,
                      BACKUP_EMBEDDED_SCHEDULER=False)
    db.init_app(app)
    login_manager = LoginManager()
    login_manager.login_view = 'login'
    login_manager.session_protection = 'basic'
    login_manager.init_app(app)
    from app.services.permissions import load_user
    login_manager.user_loader(load_user)
    from app.services.bilingual import bill_date, bill_label
    app.jinja_env.filters.setdefault('bill_date', bill_date)
    app.jinja_env.filters.setdefault('bill_label', bill_label)
    from app.services.activity_queries import human_age, pretty_json
    from app.services.system_logs import human_size
    app.jinja_env.filters.setdefault('age', human_age)
    app.jinja_env.filters.setdefault('prettyjson', pretty_json)
    app.jinja_env.filters.setdefault('filesize', human_size)
    from app.services.errors import install_error_handling
    install_error_handling(app)
    from app.blueprints.core import bp as core_bp
    from app.blueprints.auth import bp as auth_bp
    from app.blueprints.sales import bp as sales_bp
    from app.blueprints.masters import bp as masters_bp
    from app.blueprints.ledgers import bp as ledgers_bp
    from app.blueprints.ops import bp as ops_bp
    from app.blueprints.reports import bp as reports_bp
    from app.blueprints.api import bp as api_bp
    from app.blueprints.system import bp as system_bp
    from app.blueprints.misc import bp as misc_bp
    from app.blueprints.migration import bp as migration_bp
    for bp in (core_bp, auth_bp, sales_bp, masters_bp, ledgers_bp, ops_bp,
               reports_bp, api_bp, system_bp, misc_bp, migration_bp):
        if bp.name not in app.blueprints:
            app.register_blueprint(bp)
    from app import _alias_unprefixed_endpoints
    _alias_unprefixed_endpoints(app)
    load_modules(app, blueprint_dir=str(root / 'blueprints'))
    from app.blueprints.postgres_migration_review import bp as migration_review_bp
    app.register_blueprint(migration_review_bp)
    from app.services.postgres_migration_gate import register_migration_gate
    register_migration_gate(app)
    # One database, one schema: first request copies any legacy tracking
    # schema into public (verified, archive kept) or pauses app use.
    from app.services.tracking_consolidation import register_tracking_consolidation
    register_tracking_consolidation(app)
    # Every reload/fresh start re-confirms exactly one database whose public
    # tables match this build; mismatches pause app use with the names listed.
    from app.services.startup_database_check import register_startup_database_check
    register_startup_database_check(app)
    from app.hooks import register_hooks
    register_hooks(app)
    # Permanent entry numbers (entry_seq): assigned once on INSERT and never
    # updated, so editing a record cannot move it in a list.  The SQLite
    # factory installs these listeners in app/__init__.py; the PostgreSQL
    # factory must do the same or every entry made on Supabase keeps a NULL
    # entry_seq (CHG-0087).  A failure here must never stop trading: lists
    # fall back to their secondary ordering.
    try:
        from app.services.entry_seq import install_listeners as _install_entry_seq

        _install_entry_seq()
    except Exception:
        import logging

        logging.getLogger(__name__).warning(
            "Permanent entry numbering could not be installed; lists fall "
            "back to date ordering.",
            exc_info=True,
        )
    return app
