"""AMS application entrypoint.

This file is only:

  * ``app`` / ``application``  — the Flask app (created by the factory)
  * a local development server
"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

# Load the local project configuration without overriding explicitly supplied
# process variables. Never print the contents: DATABASE_URL contains credentials.
load_dotenv(Path(__file__).resolve().parent / ".env", override=False)

# PostgreSQL web processes must not run the SQLite-oriented worker jobs.
os.environ.setdefault("AMS_ENABLE_BACKGROUND_WORKERS", "0")

from app import create_app

# The WSGI application (tools and external loaders import ``app``).
app = create_app()
application = app


if __name__ == "__main__":
    # Werkzeug's debugger allows arbitrary code execution for anyone who can
    # reach the port, and this server binds 0.0.0.0 (the whole LAN). Keep it
    # off unless AMS_DEBUG=1 is set explicitly.
    debug_mode = (os.environ.get("AMS_DEBUG") or "").strip() == "1"

    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "5000") or "5000"),
        debug=debug_mode,
        use_reloader=False,
    )
