"""Optional HTTPS client for the in-progress Supabase migration.

The existing application still uses SQLite; importing this module does not
change its database. Never expose a privileged key to a browser.
"""
import os
from functools import lru_cache

from dotenv import load_dotenv


@lru_cache(maxsize=1)
def get_supabase_client():
    """Create the client on first use, after loading the local environment."""
    load_dotenv()
    url = os.environ.get("SUPABASE_URL")
    key = os.environ.get("SUPABASE_KEY")
    if not url or not key:
        raise RuntimeError("SUPABASE_URL and SUPABASE_KEY must be configured")
    from supabase import create_client
    return create_client(url, key)


def health_check():
    """Check HTTPS/PostgREST using a minimal query; requires client-table access.

    Exceptions propagate so configuration, proxy, authorization and schema
    failures are not mistaken for a successful connection.
    """
    get_supabase_client().table("client").select("id").limit(1).execute()
    return True
