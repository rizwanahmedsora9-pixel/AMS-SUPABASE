import os
import logging
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# PythonAnywhere may not put the project directory on sys.path when it loads
# the WSGI file.  Add it explicitly so imports work regardless of the working
# directory configured for the web app.
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ.setdefault("PUBLIC_BASE_URL", "https://still-base-ac7a.rizwanahmedsora9.workers.dev")
# The web process must not create scheduled backup/database copies.
os.environ["BACKUP_EMBEDDED_SCHEDULER"] = "0"
# ... and it must not start any background worker at all (reconcile pass, daily
# backup, maintenance).  Those belong to a scheduled task:
#     python tools/maintenance.py backup-daily
# Leaving AMS_ENABLE_BACKGROUND_WORKERS unset keeps every worker off; the flag is
# set deliberately (never here) when a process is *meant* to run them.
os.environ.pop("AMS_ENABLE_BACKGROUND_WORKERS", None)

logging.basicConfig(level=logging.INFO)


def _build_application():
    """Return the real Flask app, or a safe 500 handler if startup fails.

    Diagnostics stay in server logs.  Never send a traceback to the browser:
    driver errors can contain connection details or other sensitive data.
    """
    try:
        from app import create_app

        application_obj = create_app()
        # One line in the server log proves no background worker is running in
        # this process (scheduled work is a cron task calling tools/maintenance.py).
        logging.getLogger("wsgi").info(
            "Background workers disabled in the web process "
            "(AMS_ENABLE_BACKGROUND_WORKERS unset); backups run from the scheduled task."
        )
        return application_obj
    except Exception:  # pragma: no cover - startup diagnostics only
        logging.getLogger("wsgi").critical(
            "AMS failed to start. Check DATABASE_URL and the PostgreSQL configuration."
        )

        def fallback(environ, start_response):  # type: ignore[misc]
            body = b"AMS failed to start. Check the server logs.\n"
            start_response(
                "500 Internal Server Error",
                [
                    ("Content-Type", "text/plain; charset=utf-8"),
                    ("Content-Length", str(len(body))),
                ],
            )
            return [body]

        return fallback


# Serverless hosts (Vercel's Python runtime, and other WSGI platforms) locate
# the entrypoint with a STATIC scan of module-level names — assignments
# nested inside try/except are invisible to that scan and fail with
# PYTHON_ENTRYPOINT_NOT_FOUND.  Keep these two lines at the top level.
application = _build_application()
app = application
