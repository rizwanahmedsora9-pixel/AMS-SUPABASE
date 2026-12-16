"""WAL-mode snapshots on hosts that cannot run WAL — the production failure.

Production report (2026-12-16), the exact flash/JSON text::

    Full database import FAILED — nothing was imported; the previous data
    was NOT changed (rolled back). sqlite3.OperationalError: disk I/O error

A database created on a laptop or any local disk is a **WAL-mode** file.  On a
network filesystem (PythonAnywhere /home over NFS) the ``-shm`` shared-memory
sidecar cannot exist, so every statement that touches a page on such a file
dies with ``disk I/O error`` while rollback-journal files on the same host work
fine (see DB_CONDITION_REPORT.md §3).  Importing a WAL snapshot there died
before a single row could be read.

What the engine must do instead (this module is the regression net):

* read a single-file WAL snapshot (the browser-upload state) through the
  ``immutable=1`` fallback and import it fully;
* refuse a WAL file whose ``-wal`` sidecar still holds committed frames —
  never silently drop them — with actionable guidance;
* convert a WAL-mode *target* to the portable rollback journal before the
  write transaction when the host cannot run WAL;
* seal exports as rollback-journal ``.amsdb`` files;
* complete the Flask upload route for a WAL snapshot (the exact UI failure).

Two ways of reproducing the host fault are used: a monkeypatched plain-open
that refuses WAL-mode files the way a network filesystem does (precise, used
for target/route tests), and a real read-only directory (a WAL file whose
``-wal``/``-shm`` cannot be created fails with real sqlite errors — used once
to prove the fallback against actual sqlite behavior).
"""
import hashlib
import os
import shutil
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

import pytest

from full_db_sync import portability
from full_db_sync.engine import (
    FullDbSyncError,
    export_snapshot,
    import_snapshot,
    verify_snapshot,
)

SCHEMA = """
    CREATE TABLE user (id INTEGER PRIMARY KEY, username TEXT, password_plain TEXT);
    CREATE TABLE client (id INTEGER PRIMARY KEY, code TEXT, name TEXT);
    CREATE TABLE entry (id INTEGER PRIMARY KEY,
                        client_id INTEGER REFERENCES client(id));
    CREATE TABLE direct_sale (id INTEGER PRIMARY KEY, entry_seq INTEGER,
                              client_name TEXT);
"""


def _count(path, table):
    con = sqlite3.connect(f"{Path(path).as_uri()}?mode=ro", uri=True)
    try:
        return con.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
    finally:
        con.close()


def _rows(con, n):
    con.executemany("INSERT INTO client (code, name) VALUES (?, ?)",
                    [(f"C{i:03d}", f"Client {i}") for i in range(1, n + 1)])
    con.executemany("INSERT INTO entry (client_id) VALUES (?)", [(i,) for i in range(1, n + 1)])
    con.executemany("INSERT INTO direct_sale (entry_seq, client_name) VALUES (?, ?)",
                    [(i, f"Client {i}") for i in range(1, n + 1)])
    con.execute("INSERT INTO user (username) VALUES ('boss')")


def _build_db(path, *, journal, rows=3, keep_frames=False):
    """AMS-shaped database in the requested journal mode.

    ``keep_frames=True`` returns a *copy* of the file whose ``-wal`` sidecar
    still holds committed-but-uncheckpointed frames (the state of a database
    that was copied while in use).  A clean close checkpoints the WAL away,
    which is exactly what produces the dangerous single-file WAL state.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(path))
    con.execute(f"PRAGMA journal_mode={journal}")
    con.execute("PRAGMA wal_autocheckpoint=0")
    con.executescript(SCHEMA)
    _rows(con, rows)
    con.commit()
    if keep_frames:
        copy = path.with_name(path.stem + ".frames" + path.suffix)
        shutil.copy2(path, copy)
        shutil.copy2(str(path) + "-wal", str(copy) + "-wal")
        con.close()
        return copy
    con.close()
    for side in (str(path) + "-wal", str(path) + "-shm"):
        Path(side).unlink(missing_ok=True)  # only leftovers; clean close removes them
    return path


@contextmanager
def host_without_wal(monkeypatch):
    """Simulate a host where opening a WAL-mode file always fails.

    Network filesystems (PythonAnywhere /home over NFS) cannot provide the
    ``-shm`` shared-memory sidecar WAL needs: every open of a WAL file raises
    ``OperationalError("disk I/O error")`` while rollback-journal files work
    normally.  ``immutable=1`` reads are not routed through the patched helper
    and keep working — matching real sqlite, which skips the WAL machinery for
    immutable files.
    """
    real = portability.open_plain

    def guarded(path, mode="ro", timeout=120.0):
        if portability.journal_flag(path) == "wal":
            raise sqlite3.OperationalError("disk I/O error")
        return real(path, mode=mode, timeout=timeout)

    monkeypatch.setattr(portability, "open_plain", guarded)
    yield


# ---------------------------------------------------------------------------
# Engine-level recovery
# ---------------------------------------------------------------------------
def test_single_file_wal_snapshot_imports_via_immutable_fallback(tmp_path, monkeypatch):
    with host_without_wal(monkeypatch):
        source = _build_db(tmp_path / "from_laptop.amsdb", journal="WAL")
        assert portability.journal_flag(source) == "wal"
        digest = hashlib.sha256(source.read_bytes()).digest()
        target = _build_db(tmp_path / "target.db", journal="DELETE", rows=1)

        report = import_snapshot(source, target, backup_target=False)

        assert report["verification"] == "PASS"
        assert report["rows_inserted"] == {
            "user": 1, "client": 3, "entry": 3, "direct_sale": 3,
        }
        assert hashlib.sha256(source.read_bytes()).digest() == digest
        with closing(sqlite3.connect(f"{target.as_uri()}?mode=ro", uri=True)) as db:
            assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
            assert db.execute("SELECT COUNT(*) FROM direct_sale").fetchone() == (3,)


def test_wal_frames_are_never_silently_dropped(tmp_path, monkeypatch):
    with host_without_wal(monkeypatch):
        source = _build_db(tmp_path / "in_use.amsdb", journal="WAL", keep_frames=True)
        assert portability.journal_flag(source) == "wal"
        assert portability.wal_frames_present(source)
        target = _build_db(tmp_path / "target.db", journal="DELETE", rows=1)

        with pytest.raises(FullDbSyncError, match="-wal") as excinfo:
            import_snapshot(source, target, backup_target=False)

        assert "Nothing was imported" in str(excinfo.value)
        with closing(sqlite3.connect(f"{target.as_uri()}?mode=ro", uri=True)) as db:
            assert db.execute("SELECT COUNT(*) FROM direct_sale").fetchone() == (1,)


def test_wal_frames_merge_normally_on_a_healthy_host(tmp_path):
    source = _build_db(tmp_path / "in_use.amsdb", journal="WAL", keep_frames=True)
    assert portability.wal_frames_present(source)
    target = _build_db(tmp_path / "target.db", journal="DELETE", rows=1)

    report = import_snapshot(source, target, backup_target=False)

    assert report["verification"] == "PASS"
    assert report["rows_inserted"]["direct_sale"] == 3


def test_wal_target_is_converted_before_the_write_transaction(tmp_path, monkeypatch):
    with host_without_wal(monkeypatch):
        source = _build_db(tmp_path / "old.amsdb", journal="DELETE", rows=3)
        target = _build_db(tmp_path / "target.db", journal="WAL", rows=1)
        assert portability.journal_flag(target) == "wal"

        report = import_snapshot(source, target, backup_target=True)

        assert report["verification"] == "PASS"
        assert portability.journal_flag(target) == "rollback"
        with closing(sqlite3.connect(f"{target.as_uri()}?mode=ro", uri=True)) as db:
            assert db.execute("PRAGMA journal_mode").fetchone()[0] == "delete"
            assert db.execute("SELECT COUNT(*) FROM direct_sale").fetchone() == (3,)
        # The automatic backup must be openable on this host too.
        backup = Path(report["backup_path"])
        assert portability.journal_flag(backup) == "rollback"
        assert verify_snapshot(backup, expect_meta=False)["ok"]


def test_export_seals_wal_source_into_rollback_snapshot(tmp_path, monkeypatch):
    with host_without_wal(monkeypatch):
        source = _build_db(tmp_path / "live.amsdb", journal="WAL", rows=3)

        report = export_snapshot(source, out_path=tmp_path / "out.amsdb")

        assert report["ok"]
        out = Path(report["out_path"])
        assert portability.journal_flag(out) == "rollback"
        assert not (Path(str(out) + "-wal")).exists()
        assert verify_snapshot(out)["ok"]


def test_readonly_directory_falls_back_with_real_sqlite(tmp_path):
    """Real-sqlite proof: a WAL file whose sidecars cannot be created (the
    exact network-filesystem fault) imports via the immutable fallback."""
    media = tmp_path / "readonly_media"
    media.mkdir()
    source = _build_db(media / "from_laptop.amsdb", journal="WAL")
    digest = hashlib.sha256(source.read_bytes()).digest()
    target = _build_db(tmp_path / "target.db", journal="DELETE", rows=1)
    os.chmod(media, 0o555)
    try:
        report = import_snapshot(source, target, backup_target=False)
        assert report["verification"] == "PASS"
        assert report["rows_inserted"]["direct_sale"] == 3
    finally:
        os.chmod(media, 0o755)
    assert hashlib.sha256(source.read_bytes()).digest() == digest


def test_readonly_directory_frames_still_refused_with_real_sqlite(tmp_path):
    media = tmp_path / "readonly_media"
    media.mkdir()
    source = _build_db(media / "in_use.amsdb", journal="WAL", keep_frames=True)
    target = _build_db(tmp_path / "target.db", journal="DELETE", rows=1)
    os.chmod(media, 0o555)
    try:
        with pytest.raises(FullDbSyncError, match="-wal"):
            import_snapshot(source, target, backup_target=False)
    finally:
        os.chmod(media, 0o755)


# ---------------------------------------------------------------------------
# The exact UI failure: uploading a WAL snapshot through the import route
# ---------------------------------------------------------------------------
def test_ui_upload_of_wal_snapshot_completes(tmp_path, monkeypatch):
    from app import create_app
    from blueprints.import_export import _pages_import_export_page as page

    monkeypatch.setenv("APP_DB_PATH", str(tmp_path / "current.db"))
    monkeypatch.setenv("AMS_SCHEMA_VERSION", "v44")
    monkeypatch.setenv("DB_HEALTH_SNAPSHOT_PATH", str(tmp_path / "health_snapshot.json"))
    monkeypatch.setenv("SECRET_KEY", "isolated-test-secret")
    monkeypatch.setenv("DEFAULT_ADMIN_USER", "RehearsalAdmin")
    monkeypatch.setenv("DEFAULT_ADMIN_PASSWORD", "Rehearsal-test-only-pass!")
    monkeypatch.setenv("FULL_DB_SYNC_ENABLED", "1")
    # Production hosts (PythonAnywhere) run the rollback journal; the target
    # must be in the same state the failed import ran against.
    monkeypatch.setenv("SQLITE_JOURNAL_MODE", "DELETE")
    monkeypatch.setattr(page, "_validate_pandas_installed", lambda: False)
    config = {"INSTANCE_PATH": tmp_path / "instance",
              "ENABLE_BACKGROUND_WORKERS": False,
              "DAILY_BACKUP_SCHEDULER": False, "SESSION_COOKIE_SECURE": False}
    app = create_app(config)
    assert not app.config.get("AMS_BOOTSTRAP_ERROR")

    def csrf(client):
        with client.session_transaction() as sess:
            return sess["_csrf_token"]

    client = app.test_client()
    assert client.get("/login").status_code == 200
    assert client.post("/login", data={
        "_csrf_token": csrf(client), "username": "RehearsalAdmin",
        "password": "Rehearsal-test-only-pass!",
    }).status_code == 302

    # A realistic snapshot: the same schema as the live database (as every
    # real .amsdb is), plus business rows, converted to WAL mode exactly the
    # way a database created on a laptop/local disk arrives.
    upload = tmp_path / "from_laptop.amsdb"
    shutil.copy(tmp_path / "current.db", upload)
    con = sqlite3.connect(str(upload))
    con.execute("PRAGMA journal_mode=WAL")
    con.executemany("INSERT INTO client (code, name) VALUES (?, ?)",
                    [(f"WAL{i:03d}", f"WAL Client {i}") for i in range(1, 4)])
    con.executemany("INSERT INTO entry (client, client_code) VALUES (?, ?)",
                    [(f"WAL Client {i}", f"WAL{i:03d}") for i in range(1, 4)])
    con.executemany(
        "INSERT INTO direct_sale (entry_seq, client_name, client_code, amount) "
        "VALUES (?, ?, ?, ?)",
        [(i, f"WAL Client {i}", f"WAL{i:03d}", 100.0) for i in range(1, 4)])
    con.commit()
    con.close()
    for side in (str(upload) + "-wal", str(upload) + "-shm"):
        Path(side).unlink(missing_ok=True)  # clean close already removed them
    assert portability.journal_flag(upload) == "wal"
    expected_clients = _count(upload, "client")
    expected_sales = _count(upload, "direct_sale")

    with host_without_wal(monkeypatch):
        with upload.open("rb") as fh:
            response = client.post("/import_export/full_db_import", data={
                "_csrf_token": csrf(client), "mode": "clean_replace",
                "file": (fh, upload.name),
            }, headers={"X-Requested-With": "fetch", "Accept": "application/json"})

    assert response.status_code == 200, response.data
    payload = response.get_json()
    assert payload["ok"] is True, payload
    assert payload["status"] == "ok"
    assert payload["rolled_back"] is False
    assert payload["report_name"]

    report_path = Path(app.config["IMPORT_REPORTS_DIR"]) / payload["report_name"]
    assert report_path.exists()
    with closing(sqlite3.connect(
            f"{(tmp_path / 'current.db').as_uri()}?mode=ro", uri=True)) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("SELECT COUNT(*) FROM direct_sale").fetchone()[0] == expected_sales
        assert db.execute("SELECT COUNT(*) FROM client").fetchone()[0] == expected_clients
