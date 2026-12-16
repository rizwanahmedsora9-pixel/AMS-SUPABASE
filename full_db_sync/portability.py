"""Journal-mode portability helpers — keep SQLite working on every host.

The failure this module exists for (production, 2026-12-16):

    Full database import FAILED — nothing was imported; the previous data
    was NOT changed (rolled back). sqlite3.OperationalError: disk I/O error

A database created on a laptop or any local disk is a **WAL-mode** file
(SQLite's default there).  WAL needs the ``-shm`` shared-memory sidecar, and a
network filesystem (PythonAnywhere ``/home`` over NFS, SMB shares, …) cannot
provide it — so *every* statement on such a file dies with ``disk I/O error``
(or ``unable to open database file`` / ``attempt to write a readonly
database``), while rollback-journal files on the same host work fine.
Uploading a WAL-mode snapshot to such a host therefore failed before a single
row could be read.

The helpers here recover from exactly that state, without ever losing data:

* :func:`open_robust` — when a read-only open cannot start (WAL machinery
  unusable) and the file carries **no** ``-wal`` frames to lose, it re-opens
  the self-contained main database with ``immutable=1``, which skips the WAL
  machinery entirely.  If ``-wal`` frames exist they are never silently
  dropped: the caller gets an explained :class:`FullDbSyncError`.
* :func:`force_rollback_mode` / :func:`ensure_writable` — convert a WAL file
  to the portable rollback journal before writing on it (the same conversion
  the AMS boot applies on PythonAnywhere), first with the documented
  ``PRAGMA journal_mode=DELETE`` and, where even that cannot open the file,
  by rewriting the two journal-mode header bytes (safe exactly when no
  ``-wal`` frames exist).
* :func:`explain_sqlite_error` — turn a bare ``OperationalError`` into
  actionable guidance (network FS + WAL, disk/quota full, corrupt file)
  instead of a bare traceback line.

Pure stdlib, no package imports (so ``engine``, ``tracking`` and the tests can
all share it without circularity).
"""
from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path
from urllib.parse import quote

__all__ = [
    "FullDbSyncError",
    "ensure_writable",
    "explain_sqlite_error",
    "force_rollback_mode",
    "journal_flag",
    "open_plain",
    "open_robust",
    "wal_frames_present",
]


class FullDbSyncError(Exception):
    """Raised when a snapshot/import cannot be performed safely."""


_SQLITE_MAGIC = b"SQLite format 3\x00"


def journal_flag(path) -> str:
    """Journal mode of *path* read straight from the file header.

    ``"wal"`` / ``"rollback"`` / ``"unknown"`` (not a readable SQLite file).
    Bytes 18/19 of the header are the file-format write/read version: 2 marks
    WAL, 1 the rollback journal.  No sqlite connection is opened, so this
    works even where SQLite itself refuses the file.
    """
    try:
        with open(Path(path), "rb") as fh:
            head = fh.read(20)
    except OSError:
        return "unknown"
    if len(head) < 20 or head[:16] != _SQLITE_MAGIC:
        return "unknown"
    return "wal" if (head[18] == 2 or head[19] == 2) else "rollback"


def wal_frames_present(path) -> bool:
    """True when a ``-wal`` sidecar next to *path* holds (or may hold) frames."""
    wal = Path(str(path) + "-wal")
    try:
        return wal.is_file() and wal.stat().st_size > 0
    except OSError:
        return False


def explain_sqlite_error(exc: BaseException, path=None) -> str:
    """Actionable explanation for a storage-level SQLite failure."""
    text = str(exc).lower()
    where = f" ({Path(path).name})" if path else ""
    if "disk i/o" in text or "unable to open" in text:
        return (
            f"SQLite could not access the file{where}. The usual cause is a "
            "WAL-mode database (the default when the file was created on a "
            "laptop or local disk) on a network filesystem such as "
            "PythonAnywhere /home over NFS: WAL needs the -shm shared-memory "
            "sidecar, which such filesystems cannot provide. Other causes: "
            "the disk is full or out of quota, or the file is corrupt. "
            "Actions: free disk space, then make sure the file is not stuck "
            "in WAL mode — on a machine where it opens, run "
            "\"sqlite3 <file> 'PRAGMA journal_mode=DELETE;'\" (or export a "
            "fresh .amsdb snapshot from the app) and retry."
        )
    if "readonly" in text or "read-only" in text:
        return (
            f"SQLite must write to the file{where} (journal/lock files count) "
            "but the location is read-only. Move the database to a writable "
            "directory, or fix the file/directory permissions."
        )
    if "full" in text or "quota" in text or "space" in text:
        return (
            f"The disk or account quota is full while writing{where}. Free "
            "space (old pre_full_db_import_*.db backups in instance/migration "
            "and daily backups are the usual consumers) and retry — nothing "
            "was committed."
        )
    if "malformed" in text or "not a database" in text or "corrupt" in text:
        return (
            f"The file{where} is not a readable SQLite database (corrupt or "
            "truncated upload). Re-download / re-export the snapshot and "
            "retry. A .db copied while its -wal file existed is missing "
            "committed transactions — restore the -wal next to it first."
        )
    return f"SQLite error{where}: {exc}"


def open_plain(path, mode: str = "ro", timeout: float = 120.0) -> sqlite3.Connection:
    """Open a sqlite connection.  ``mode`` in {ro, rw, rwc} via file: URI."""
    uri = f"file:{quote(Path(path).as_posix())}?mode={mode}"
    con = sqlite3.connect(uri, uri=True, timeout=timeout, isolation_level=None)
    con.execute(f"PRAGMA busy_timeout={int(timeout * 1000)}")
    return con


def open_robust(path, mode: str = "ro", timeout: float = 120.0) -> sqlite3.Connection:
    """Open *path* for reading even where the WAL machinery cannot run.

    The probe (``SELECT 1``) forces a WAL-mode file to start its read
    machinery *here*, so a host without working ``-shm`` support fails at
    open time instead of mid-import.  When that happens:

    * a ``-wal`` sidecar with frames is **never** silently dropped — the
      caller gets an explained :class:`FullDbSyncError`;
    * a single-file WAL database is re-opened with ``immutable=1`` (the main
      file is self-contained at its last checkpoint — the state every browser
      upload is in by construction);
    * anything else gets an explained :class:`FullDbSyncError`.
    """
    if mode != "ro":
        return open_plain(path, mode=mode, timeout=timeout)
    con = None
    try:
        con = open_plain(path, mode="ro", timeout=timeout)
        # Probe with a statement that actually forces the pager/WAL machinery
        # (SELECT 1 is optimized to a constant and never touches the file —
        # the fault would then surface mid-import instead of here).
        con.execute("PRAGMA journal_mode").fetchone()
        return con
    except sqlite3.OperationalError as exc:
        if con is not None:
            try:
                con.close()
            except sqlite3.Error:
                pass
        if wal_frames_present(path):
            raise FullDbSyncError(
                f"Cannot read {Path(path).name}: it is a WAL-mode database and "
                "its -wal file holds committed transactions that this host "
                f"cannot read ({exc}). Copy the database together with its "
                "-wal/-shm files to a machine where it opens, run "
                "\"PRAGMA journal_mode=DELETE;\" on it there, and import the "
                "converted file (or a fresh .amsdb export) instead. Nothing "
                "was imported."
            ) from exc
        if journal_flag(path) != "wal":
            raise FullDbSyncError(explain_sqlite_error(exc, path)) from exc
        uri = f"file:{quote(Path(path).as_posix())}?mode=ro&immutable=1"
        try:
            con = sqlite3.connect(uri, uri=True, timeout=timeout,
                                  isolation_level=None)
            con.execute(f"PRAGMA busy_timeout={int(timeout * 1000)}")
            con.execute("PRAGMA journal_mode").fetchone()
        except sqlite3.OperationalError as exc2:
            raise FullDbSyncError(explain_sqlite_error(exc2, path)) from exc2
        return con


def force_rollback_mode(path) -> str:
    """Switch *path* out of WAL mode so it opens on any filesystem.

    Preferred: ``PRAGMA journal_mode=DELETE`` (checkpoints the WAL properly).
    Fallback for hosts where the WAL machinery itself is unusable and the
    pragma cannot run: rewrite the two journal-mode header bytes (2 -> 1).
    The fallback skips the checkpoint, so it is only safe when no ``-wal``
    file holds committed frames — which is re-checked here and guaranteed by
    the callers (:func:`open_robust` only falls back in that state).

    Returns how the file was handled: ``"pragma"`` or ``"header"``.
    """
    path = Path(path)
    if journal_flag(path) == "unknown":
        raise FullDbSyncError(
            f"{path.name} is not a readable SQLite database — refusing to "
            "rewrite its journal-mode header."
        )
    try:
        with closing(open_plain(path, mode="rw", timeout=60.0)) as con:
            got = con.execute("PRAGMA journal_mode=DELETE").fetchone()
            if got and str(got[0]).lower() == "delete":
                return "pragma"
    except sqlite3.Error:
        pass
    if wal_frames_present(path):
        raise FullDbSyncError(
            f"Cannot convert {path.name} from WAL to the rollback journal on "
            "this host: its -wal file holds committed transactions that "
            "cannot be merged here. Copy the database together with its "
            "-wal/-shm files to a machine where it opens, run "
            "\"PRAGMA journal_mode=DELETE;\" there, and use the converted "
            "file. Nothing was imported."
        )
    with open(path, "r+b") as fh:
        fh.seek(18)
        fh.write(b"\x01\x01")
    return "header"


def ensure_writable(path, timeout: float = 120.0) -> sqlite3.Connection:
    """Open *path* read-write on THIS host, converting WAL first if needed.

    Probes a real write lock up front.  When the probe fails on a WAL-mode
    file (network filesystem: the WAL/-shm machinery cannot run here) the
    file is converted to the portable rollback journal first — the same
    conversion the AMS boot applies on PythonAnywhere — and the open is
    retried once.  Rollback-journal files that fail the probe are a real
    storage fault and get an explained :class:`FullDbSyncError`.
    """
    path = Path(path)
    con = None
    try:
        con = open_plain(path, mode="rw", timeout=timeout)
        con.execute("BEGIN IMMEDIATE")
        con.execute("ROLLBACK")
        return con
    except sqlite3.OperationalError as exc:
        if con is not None:
            try:
                con.close()
            except sqlite3.Error:
                pass
        if journal_flag(path) == "wal":
            force_rollback_mode(path)
            try:
                con = open_plain(path, mode="rw", timeout=timeout)
                con.execute("BEGIN IMMEDIATE")
                con.execute("ROLLBACK")
                return con
            except sqlite3.OperationalError as exc2:
                if con is not None:
                    try:
                        con.close()
                    except sqlite3.Error:
                        pass
                raise FullDbSyncError(explain_sqlite_error(exc2, path)) from exc2
        raise FullDbSyncError(explain_sqlite_error(exc, path)) from exc
