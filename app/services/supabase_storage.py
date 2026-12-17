"""Private Supabase photo Storage helpers.

Store object keys, not expiring signed URLs. Callers must authorize access before
issuing a fresh signed URL.
"""
from uuid import uuid4

BUCKET = 'erp-uploads'
SIGNATURES = {
    'image/jpeg': ('.jpg', lambda b: b.startswith(b'\xff\xd8\xff')),
    'image/png': ('.png', lambda b: b.startswith(b'\x89PNG\r\n\x1a\n')),
    'image/gif': ('.gif', lambda b: b.startswith((b'GIF87a', b'GIF89a'))),
    'image/webp': ('.webp', lambda b: len(b) >= 12 and b[:4] == b'RIFF' and b[8:12] == b'WEBP'),
}


def upload_photo(data, content_type, *, max_bytes, client=None):
    """Upload validated bytes to a pre-created *private* bucket; return its key.

    Exceptions from Storage propagate. Nothing falls back to local disk after a
    failed upload. This helper does not decide authorization or delete orphans.
    """
    if not isinstance(data, bytes) or not data or len(data) > max_bytes:
        raise ValueError('Photo is empty, too large, or not bytes')
    rule = SIGNATURES.get(content_type)
    if not rule or not rule[1](data):
        raise ValueError('Unsupported or invalid photo')
    if client is None:
        from supabase_client import get_supabase_client
        client = get_supabase_client()
    object_key = f'photos/{uuid4().hex}{rule[0]}'
    client.storage.from_(BUCKET).upload(
        object_key, data, {'content-type': content_type, 'upsert': 'false'}
    )
    return object_key


def signed_photo_url(object_key, *, expires_in=300, client=None):
    """Sign an object key after caller-side authorization; never persist URL."""
    if not isinstance(object_key, str) or not object_key.startswith('photos/') or '..' in object_key:
        raise ValueError('Invalid photo key')
    if not isinstance(expires_in, int) or not 1 <= expires_in <= 3600:
        raise ValueError('Invalid URL lifetime')
    if client is None:
        from supabase_client import get_supabase_client
        client = get_supabase_client()
    result = client.storage.from_(BUCKET).create_signed_url(object_key, expires_in)
    return result['signedURL']
