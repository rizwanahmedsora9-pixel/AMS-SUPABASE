"""Exercise the notification endpoint against isolated databases, never Supabase."""
import atexit
import tempfile
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from flask import Flask
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, create_engine
from sqlalchemy.orm import declarative_base, relationship, scoped_session, sessionmaker

from app.blueprints import api


@pytest.mark.parametrize('database, column_type', [
    ('postgresql', 'text'), ('postgresql', 'timestamp without time zone'), ('sqlite', 'datetime')
])
def test_due_poll_supports_existing_timestamp_storage(database, column_type, monkeypatch):
    with tempfile.TemporaryDirectory(prefix='ams-due-test-') as tmp:
        server = None
        if database == 'postgresql':
            pgserver = pytest.importorskip('pgserver')
            server = pgserver.get_server(Path(tmp) / 'pg', cleanup_mode='stop')
            url = server.get_uri().replace('postgresql+psycopg://', 'postgresql+psycopg2://').replace('postgresql://', 'postgresql+psycopg2://')
        else:
            url = 'sqlite://'
        engine = create_engine(url)
        try:
            with engine.begin() as c:
                c.exec_driver_sql('CREATE TABLE pending_bill (id integer primary key, client_name text, bill_no text, amount integer, is_paid boolean, is_void boolean)')
                c.exec_driver_sql(f'CREATE TABLE follow_up_reminder (id integer primary key, pending_bill_id integer references pending_bill(id), remind_at {column_type}, note text, is_done boolean, alerted_at {column_type})')
                c.exec_driver_sql("INSERT INTO pending_bill VALUES (1,'Client','B1',10,false,false), (2,'Paid','B2',20,true,false)")
                c.exec_driver_sql("INSERT INTO follow_up_reminder VALUES (1,1,'2026-12-18 09:00:00','due',false,NULL), (2,1,'2026-12-19 09:00:00','future',false,NULL), (3,2,'2026-12-18 09:00:00','paid',false,NULL), (4,1,'2026-12-18 08:00:00','alerted',false,'2026-12-18 09:05:00')")
            Base = declarative_base()
            session = scoped_session(sessionmaker(bind=engine))
            Base.query = session.query_property()
            class Bill(Base):
                __tablename__ = 'pending_bill'
                id = Column(Integer, primary_key=True)
                client_name = Column(String)
                bill_no = Column(String)
                amount = Column(Integer)
                is_paid = Column(Boolean)
                is_void = Column(Boolean)
            class Reminder(Base):
                __tablename__ = 'follow_up_reminder'
                id = Column(Integer, primary_key=True)
                pending_bill_id = Column(Integer, ForeignKey('pending_bill.id'))
                remind_at = Column(DateTime)
                note = Column(String)
                is_done = Column(Boolean)
                alerted_at = Column(DateTime)
                pending_bill = relationship(Bill)
            monkeypatch.setattr(api, 'db', SimpleNamespace(session=session))
            monkeypatch.setattr(api, 'FollowUpReminder', Reminder)
            monkeypatch.setattr(api, 'PendingBill', Bill)
            monkeypatch.setattr(api, 'pk_now', lambda: datetime(2026, 12, 18, 12, 0))
            app = Flask(__name__)
            with app.test_request_context('/api/notifications/due'):
                result = api.api_notifications_due.__wrapped__().get_json()
            assert result == [{'id': 1, 'client': 'Client', 'bill_no': 'B1', 'amount': 10.0, 'note': 'due', 'remind_at': '2026-12-18 09:00'}]
            session.remove()
            with engine.connect() as c:
                assert c.exec_driver_sql('SELECT count(*) FROM follow_up_reminder WHERE alerted_at IS NOT NULL').scalar_one() == 1
        finally:
            engine.dispose()
            if server:
                server.cleanup()
                atexit.unregister(server._cleanup)
