from io import BytesIO
from types import SimpleNamespace

import pytest
from flask import Flask
from werkzeug.datastructures import FileStorage
from werkzeug.exceptions import NotFound

from app.services import files_pdf, supabase_storage
from app.blueprints.misc import extra


def test_configured_storage_receives_validated_photo(monkeypatch):
    monkeypatch.setenv('SUPABASE_URL', 'https://example.invalid')
    calls = []
    monkeypatch.setattr(supabase_storage, 'upload_photo', lambda data, mime, **kw: calls.append((data, mime)) or 'photos/' + 'a'*32 + '.png')
    app = Flask(__name__)
    with app.test_request_context('/'):
        result = files_pdf.save_photo(FileStorage(stream=BytesIO(b'\x89PNG\r\n\x1a\npayload'), filename='photo.png'))
    assert result == 'photos/' + 'a'*32 + '.png'
    assert calls == [(b'\x89PNG\r\n\x1a\npayload', 'image/png')]


def test_failed_storage_upload_does_not_fall_back(monkeypatch):
    monkeypatch.setenv('SUPABASE_URL', 'https://example.invalid')
    def fail(*args, **kwargs): raise RuntimeError('unavailable')
    monkeypatch.setattr(supabase_storage, 'upload_photo', fail)
    with Flask(__name__).test_request_context('/'):
        with pytest.raises(RuntimeError, match='unavailable'):
            files_pdf.save_photo(FileStorage(stream=BytesIO(b'\xff\xd8\xffpayload'), filename='photo.jpg'))


def test_upload_route_signs_only_recorded_storage_keys(monkeypatch):
    monkeypatch.setenv('SUPABASE_URL', 'https://example.invalid')
    monkeypatch.setattr(supabase_storage, 'signed_photo_url', lambda key: 'https://example.invalid/signed')
    class Query:
        def filter(self, clause): return self
        def first(self): return (1,)
    monkeypatch.setattr(extra, 'db', SimpleNamespace(session=SimpleNamespace(query=lambda *args: Query())))
    with Flask(__name__).test_request_context('/'):
        response = extra.uploaded_file.__wrapped__('photos/' + 'a'*32 + '.jpg')
        assert response.status_code == 302 and response.location == 'https://example.invalid/signed'
        assert response.headers['Cache-Control'] == 'private, no-store'
        with pytest.raises(NotFound): extra.uploaded_file.__wrapped__('photos/../sensitive')
        with pytest.raises(NotFound): extra.uploaded_file.__wrapped__('legacy.jpg')


def test_delivery_photo_upload_updates_delivery_and_commits(monkeypatch):
    from app.services import permissions
    monkeypatch.setattr(permissions, '_user_can', lambda flag: flag == 'can_manage_sales')
    monkeypatch.setattr(files_pdf, 'save_photo', lambda uploaded: 'photos/' + 'a'*32 + '.png')
    delivery = SimpleNamespace(photo_path=None)
    class Session:
        def get(self, model, key):
            assert key == 15
            return delivery
        def commit(self): self.committed = True
    session = Session()
    monkeypatch.setattr(extra, 'db', SimpleNamespace(session=session))
    app = Flask(__name__)
    app.add_url_rule('/uploads/<path:filename>', endpoint='uploaded_file', view_func=lambda filename: '')
    with app.test_request_context('/', method='POST', data={'photo': (BytesIO(b'png'), 'x.png')}):
        result = extra.delivery_photo_upload.__wrapped__(15)
        assert result.status_code == 200
        assert result.get_json()['photo_url'].endswith('photos/' + 'a'*32 + '.png')
    assert delivery.photo_path == 'photos/' + 'a'*32 + '.png'
    assert session.committed
