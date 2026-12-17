"""Offline validation of private Storage helpers, not route integration."""
import pytest
from app.services import supabase_storage as storage


class FakeBucket:
    def __init__(self): self.calls = []
    def upload(self, path, data, options): self.calls.append((path, data, options))
    def create_signed_url(self, path, expires): return {'signedURL': 'https://example.invalid/signed'}


class FakeClient:
    def __init__(self):
        self.storage = self
        self.bucket = FakeBucket()
    def from_(self, name):
        assert name == 'erp-uploads'
        return self.bucket


def test_upload_private_object_and_sign():
    client = FakeClient()
    data = b'\x89PNG\r\n\x1a\nmore bytes'
    key = storage.upload_photo(data, 'image/png', max_bytes=100, client=client)
    assert key.startswith('photos/') and key.endswith('.png')
    assert client.bucket.calls[0] == (key, data, {'content-type': 'image/png', 'upsert': 'false'})
    assert storage.signed_photo_url(key, client=client) == 'https://example.invalid/signed'


@pytest.mark.parametrize('data,content_type,max_bytes', [
    (b'', 'image/png', 100), (b'not png', 'image/png', 100),
    (b'\xff\xd8\xffdata', 'image/jpeg', 3), (b'text', 'text/html', 100),
])
def test_reject_invalid_photos(data, content_type, max_bytes):
    with pytest.raises(ValueError):
        storage.upload_photo(data, content_type, max_bytes=max_bytes, client=FakeClient())


def test_failed_upload_never_falls_back_locally():
    client = FakeClient()
    def fail(*a, **kw): raise RuntimeError('storage unavailable')
    client.bucket.upload = fail
    with pytest.raises(RuntimeError, match='storage unavailable'):
        storage.upload_photo(b'\xff\xd8\xffx', 'image/jpeg', max_bytes=100, client=client)


def test_reject_bad_signed_keys_and_expirations():
    with pytest.raises(ValueError): storage.signed_photo_url('../sensitive', client=FakeClient())
    with pytest.raises(ValueError): storage.signed_photo_url('photos/a.jpg', expires_in=0, client=FakeClient())
