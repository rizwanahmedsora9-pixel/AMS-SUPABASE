#!/usr/bin/env python3
"""AMS Legacy Import - Step 1 of 3: read-only inspection of old SQLite data.

This tool NEVER writes to your old database and (in this phase) NEVER connects
to Supabase. It opens every file read-only, measures it, and writes a report
you can keep or share.

Design rule for this project: nothing may be lost silently. Every value that
cannot go into the new schema is reported with a reason, never dropped.

Run the window:      python ams_legacy_import.py
Run headless:        python ams_legacy_import.py --inspect old.db --out report
"""
from __future__ import annotations

import argparse
import base64
import csv
import datetime as dt
import hashlib
import json
import math
import os
import sqlite3
import sys
import time
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, Iterator, List, Optional, Tuple

TOOL_VERSION = "0.1.0"
CHUNK = 2000
HERE = Path(__file__).resolve().parent
EXPECTED_SCHEMA_PATH = HERE / "supabase_schema_expected.json"

# Tables that lived in the separate legacy "ams_tracking.db" file.
TRACKING_TABLES = (
    "tasker_item", "tasker_event", "tasker_deadline_reset", "tasker_cleanup_log",
    "tasker_task", "tasker_setting", "payment_promise_event", "payment_promise",
    "client_followup_event", "client_followup_note", "client_followup_tab",
)

TEXT_TYPES = ("VARCHAR", "CHAR", "TEXT", "CLOB", "STRING")
INT_TYPES = ("BIGINT", "INTEGER", "INT", "SMALLINT", "INT2", "INT4", "INT8", "SERIAL")
NUM_TYPES = INT_TYPES + ("FLOAT", "DOUBLE", "REAL", "NUMERIC", "DECIMAL")
TEMPORAL_TYPES = ("TIMESTAMPTZ", "TIMESTAMP", "DATETIME", "DATE")

SEV_TEXT_LOSS = "TEXT-LOSS RISK"
SEV_FAIL = "INSERT WILL FAIL"
SEV_DECISION = "NEEDS DECISION"
SEV_INFO = "INFO"


# --------------------------------------------------------------------------- #
# expected target schema
# --------------------------------------------------------------------------- #
def load_expected() -> Dict[str, dict]:
    if not EXPECTED_SCHEMA_PATH.is_file():
        return {}
    try:
        payload = json.loads(EXPECTED_SCHEMA_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return payload.get("tables", {})


def type_family(decl: str) -> str:
    decl = (decl or "").upper()
    if any(t in decl for t in TEXT_TYPES):
        return "text"
    if "BOOL" in decl:
        return "bool"
    if decl.startswith("DATE") or "TIMESTAMP" in decl or "DATETIME" in decl:
        return "temporal"
    if any(t in decl for t in NUM_TYPES):
        return "number"
    if "BLOB" in decl or decl == "":
        return "binary"
    return "other"


def varchar_limit(decl: str) -> Optional[int]:
    decl = (decl or "").upper()
    if "(" not in decl or ")" not in decl:
        return None
    inner = decl[decl.index("(") + 1: decl.rindex(")")].split(",")[0].strip()
    if not inner.isdigit():
        return None
    return int(inner) if any(t in decl for t in ("CHAR", "VARCHAR")) else None


# --------------------------------------------------------------------------- #
# canonical value encoding: the backbone of "not a single word lost"
# --------------------------------------------------------------------------- #
def decode_text(raw: bytes) -> Tuple[str, bool]:
    """Decode UTF-8 exactly. Returns (text, ok); ok=False => invalid bytes."""
    try:
        return raw.decode("utf-8"), True
    except UnicodeDecodeError:
        return raw.decode("utf-8", "surrogateescape"), False


def canon_cell(value: Any) -> Tuple[str, bool]:
    """Return (canonical text, is_valid_utf8). Order-free, type-tagged."""
    if value is None:
        return "N", True
    if isinstance(value, bytes):
        text, ok = decode_text(value)
        if ok:
            return "s:" + text, True
        return "u:" + base64.b64encode(value).decode("ascii"), False
    if isinstance(value, bool):
        return "i:%d" % int(value), True
    if isinstance(value, int):
        return "i:%d" % value, True
    if isinstance(value, float):
        if math.isnan(value):
            return "f:nan", True
        if math.isinf(value):
            return "f:inf" if value > 0 else "f:-inf", True
        if value == 0.0:
            return "f:0", True
        return "f:" + format(value, ".17g"), True
    return "s:" + str(value), True


def cell_text(value: Any) -> Optional[str]:
    """The text as a human typed it, or None when the value is NULL."""
    if value is None:
        return None
    if isinstance(value, bytes):
        text, _ = decode_text(value)
        return text
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return repr(value)
        return str(int(value)) if value.is_integer() else repr(value)
    return str(value)


def row_digest(values: Iterable[Any]) -> Tuple[bytes, bytes]:
    encoded = "\x1f".join(canon_cell(v)[0] for v in values)
    digest = hashlib.sha256(encoded.encode("utf-8", "surrogateescape")).digest()
    return digest, encoded.encode("utf-8", "surrogateescape")


def safe_text(text: Any) -> str:
    """Make any decoded text safe to write to a UTF-8 file or a console.

    Old SQLite files sometimes contain bytes that are not valid UTF-8. We keep
    those bytes exactly in the mirror, but reports must never crash, so lone
    surrogates are written out as visible escapes.
    """
    if not isinstance(text, str):
        text = str(text)
    return text.encode("utf-8", "surrogateescape").decode("utf-8", "backslashreplace")


def sanitize(value: Any) -> Any:
    if isinstance(value, str):
        return safe_text(value)
    if isinstance(value, dict):
        return {sanitize(k): sanitize(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [sanitize(v) for v in value]
    return value


def quote(name: str) -> str:
    return '"' + str(name).replace('"', '""') + '"'


# --------------------------------------------------------------------------- #
# reading a source database
# --------------------------------------------------------------------------- #
class SourceError(RuntimeError):
    pass


def file_facts(path: Path) -> Dict[str, Any]:
    facts: Dict[str, Any] = {"path": str(path), "exists": path.is_file()}
    if not path.is_file():
        return facts
    facts["size_bytes"] = path.stat().st_size
    try:
        with path.open("rb") as fh:
            facts["sha256"] = hashlib.sha256(fh.read()).hexdigest()
            fh.seek(0)
            facts["sqlite_header"] = fh.read(16) == b"SQLite format 3\x00"
    except OSError as exc:
        facts["read_error"] = str(exc)
    for suffix in ("-wal", "-shm"):
        side = path.with_name(path.name + suffix)
        facts["sidecar" + suffix] = side.stat().st_size if side.is_file() else 0
    return facts


def connect_ro(path: Path) -> sqlite3.Connection:
    if not path.is_file():
        raise SourceError(f"File not found: {path}")
    facts = file_facts(path)
    if not facts.get("size_bytes"):
        raise SourceError(f"{path.name} is empty (0 bytes).")
    if not facts.get("sqlite_header"):
        raise SourceError(f"{path.name} is not a SQLite database (bad file header).")
    try:
        con = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=10.0)
        con.text_factory = bytes  # exact bytes; we decode ourselves
        con.execute("SELECT count(*) FROM sqlite_master").fetchone()
    except sqlite3.DatabaseError as exc:
        raise SourceError(
            f"Could not open {path.name} read-only: {exc}. If the app is open, close it, "
            "or copy the .db together with its -wal and -shm files into a new folder."
        ) from exc
    return con


def list_tables(con: sqlite3.Connection) -> List[str]:
    rows = con.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()
    return [decode_text(r[0])[0] for r in rows]


def table_columns(con: sqlite3.Connection, table: str) -> List[Dict[str, Any]]:
    cols = []
    for cid, name, decl, notnull, dflt, pk in con.execute(f"PRAGMA table_info({quote(table)})"):
        cols.append({
            "order": cid,
            "name": decode_text(name)[0],
            "decl": (decode_text(decl)[0] if decl else "").upper(),
            "not_null": bool(notnull),
            "default": decode_text(dflt)[0] if dflt is not None else None,
            "pk_order": pk,
        })
    return cols


def count_rows(con: sqlite3.Connection, table: str) -> int:
    return int(con.execute(f"SELECT count(*) FROM {quote(table)}").fetchone()[0])


def iter_rows(con: sqlite3.Connection, table: str, names: List[str], pk: List[str]) -> Iterator[List[Any]]:
    order = ""
    if pk and all(p in names for p in pk):
        order = " ORDER BY " + ", ".join(quote(p) for p in pk)
    cursor = con.execute(f"SELECT {', '.join(quote(n) for n in names)} FROM {quote(table)}{order}")
    while True:
        batch = cursor.fetchmany(CHUNK)
        if not batch:
            return
        for row in batch:
            yield list(row)


# --------------------------------------------------------------------------- #
# per-table measurement + hazards
# --------------------------------------------------------------------------- #
TEMPORAL_FORMATS = (
    "%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d",
    "%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M", "%Y/%m/%d",
    "%d/%m/%Y", "%d-%m-%Y", "%m/%d/%Y", "%d.%m.%Y", "%Y%m%d",
)
BIGINT_RANGE = (-(2 ** 63), 2 ** 63 - 1)


def parse_temporal(text: str) -> bool:
    cleaned = text.strip()
    if not cleaned:
        return True
    if cleaned.endswith("Z"):
        cleaned = cleaned[:-1] + "+00:00"
    try:
        dt.datetime.fromisoformat(cleaned)
        return True
    except ValueError:
        pass
    for fmt in TEMPORAL_FORMATS:
        try:
            dt.datetime.strptime(cleaned, fmt)
            return True
        except ValueError:
            continue
    return False


def numeric_problem(value: Any, is_integer_target: bool) -> Optional[str]:
    """Return a reason string when the value cannot become a PostgreSQL number."""
    try:
        if isinstance(value, bool):
            return None
        if isinstance(value, int):
            number = float(value)
        elif isinstance(value, float):
            if math.isnan(value) or math.isinf(value):
                return "not a finite number"
            number = value
        else:
            text = cell_text(value)
            if text is None or not text.strip():
                return None
            number = float(text.strip().replace(",", ""))
        if math.isnan(number) or math.isinf(number):
            return "not a finite number"
        if is_integer_target:
            if number != int(number):
                return "has decimals but the column is a whole number"
            if not BIGINT_RANGE[0] <= int(number) <= BIGINT_RANGE[1]:
                return "is outside the 64-bit integer range"
    except (TypeError, ValueError):
        return "is not a number at all"
    return None


def sql_duplicates(con: sqlite3.Connection, table: str, cols: List[str]) -> Dict[str, Any]:
    """Duplicate groups for a UNIQUE key in the target schema."""
    if not all(isinstance(c, str) for c in cols):
        return {"groups": 0, "samples": []}
    select = ", ".join(quote(c) for c in cols)
    try:
        total = con.execute(
            f"SELECT count(*) FROM (SELECT 1 FROM {quote(table)} GROUP BY {select} "
            f"HAVING count(*) > 1)"
        ).fetchone()[0]
        samples = con.execute(
            f"SELECT {select}, count(*) AS n FROM {quote(table)} GROUP BY {select} "
            f"HAVING n > 1 ORDER BY n DESC LIMIT 5"
        ).fetchall()
    except sqlite3.DatabaseError:
        return {"groups": 0, "samples": [], "error": "query failed"}
    shown = []
    for row in samples:
        shown.append([safe_text(decode_text(v)[0]) if isinstance(v, bytes) else v for v in row])
    return {"groups": int(total), "samples": shown}


def normalised_duplicates(con: sqlite3.Connection, table: str, col: str) -> int:
    """Duplicates after trim+lower, matching Postgres lower(trim(...)) indexes."""
    try:
        return int(con.execute(
            f"SELECT count(*) FROM (SELECT 1 FROM {quote(table)} WHERE {quote(col)} IS NOT NULL "
            f"GROUP BY lower(trim({quote(col)})) HAVING count(*) > 1)"
        ).fetchone()[0])
    except sqlite3.DatabaseError:
        return 0


def analyse_table(con: sqlite3.Connection, table: str, expected: Dict[str, dict],
                  report: Callable[[str], None]) -> Dict[str, Any]:
    columns = table_columns(con, table)
    names = [c["name"] for c in columns]
    pk = [c["name"] for c in sorted((c for c in columns if c["pk_order"]),
                                    key=lambda c: c["pk_order"])]
    target = expected.get(table)
    target_cols = {c["name"]: c for c in target["columns"]} if target else {}
    issues: List[Dict[str, Any]] = []

    info: Dict[str, Any] = {
        "name": table, "rows": 0, "columns": columns, "primary_key": pk,
        "stream_sha256": None, "multiset_sha256": None, "text": {},
        "blob_cells": 0, "invalid_utf8_cells": 0, "issues": issues,
        "in_target_schema": target is not None,
        "missing_target_columns": [], "columns_without_home": [],
        "target_required_missing": [],
    }

    # ---- schema comparison (before touching rows) -------------------------
    if target is None:
        issues.append({
            "severity": SEV_DECISION, "kind": "TABLE_NOT_IN_NEW_SCHEMA", "column": "", "count": 1,
            "detail": "Table exists in the old file but not in the new Supabase schema; its rows "
                      "can only be kept in the raw mirror.",
        })
        info["columns_without_home"] = names
    else:
        info["missing_target_columns"] = [n for n in target_cols if n not in names]
        info["columns_without_home"] = [n for n in names if n not in target_cols]
        for col in target["columns"]:
            if (col["name"] in info["missing_target_columns"] and col["not_null"]
                    and not col["identity"] and not col["has_default"]):
                info["target_required_missing"].append(col["name"])
                issues.append({
                    "severity": SEV_FAIL, "kind": "REQUIRED_COLUMN_NOT_IN_OLD_DATA",
                    "column": col["name"], "count": 1,
                    "detail": f"New column {table}.{col['name']} is NOT NULL with no default, and "
                              "the old file has no such column. A value must be chosen.",
                })
        if info["columns_without_home"]:
            issues.append({
                "severity": SEV_DECISION, "kind": "COLUMN_NOT_IN_NEW_SCHEMA", "column": "",
                "count": len(info["columns_without_home"]),
                "detail": "Old columns with no column in the new schema (kept in raw mirror): "
                          + ", ".join(info["columns_without_home"][:20]),
            })
        if info["missing_target_columns"] and not info["target_required_missing"]:
            issues.append({
                "severity": SEV_INFO, "kind": "NEW_COLUMN_WILL_BE_EMPTY", "column": "",
                "count": len(info["missing_target_columns"]),
                "detail": "Columns the new schema added that the old file does not have "
                          "(they will be empty for old rows): "
                          + ", ".join(info["missing_target_columns"][:20]),
            })

    if not pk:
        issues.append({
            "severity": SEV_DECISION, "kind": "NO_PRIMARY_KEY", "column": "", "count": 1,
            "detail": "No primary key: rows can be mirrored but not safely upserted into the app table.",
        })

    # ---- one pass over every row -----------------------------------------
    rows = 0
    stream = hashlib.sha256()
    multiset = 0
    blobs = 0
    bad_utf8 = 0
    census = {k: 0 for k in (
        "text_cells", "chars", "words", "non_ascii", "leading_or_trailing_space",
        "control_chars", "zero_width", "carriage_return", "empty_string", "nulls")}
    utf8_samples: Dict[str, List[str]] = {}
    bad_values: Dict[Tuple[str, str], List[str]] = {}
    bad_counts: Dict[Tuple[str, str], int] = {}

    def note_bad(kind: str, column: str, text: str) -> None:
        key = (kind, column)
        bad_counts[key] = bad_counts.get(key, 0) + 1
        if len(bad_values.setdefault(key, [])) < 3:
            bad_values[key].append(text[:80])

    try:
        for row in iter_rows(con, table, names, pk):
            rows += 1
            encoded = "\x1f".join(canon_cell(v)[0] for v in row)
            blob = encoded.encode("utf-8", "surrogateescape")
            stream.update(b"|" + blob)
            multiset = (multiset + int.from_bytes(hashlib.sha256(blob).digest(), "big")) % (1 << 256)
            for value, column in zip(row, columns):
                declared = type_family(column["decl"])
                spec = target_cols.get(column["name"])
                planned = type_family(spec["type"]) if spec else declared
                if isinstance(value, bytes):
                    text, ok = decode_text(value)
                    if declared == "binary" or planned == "binary":
                        blobs += 1
                        continue
                    if not ok:
                        bad_utf8 += 1
                        if len(utf8_samples.get(column["name"], [])) < 3:
                            utf8_samples.setdefault(column["name"], []).append(
                                base64.b64encode(value).decode("ascii")[:60])
                        continue
                else:
                    text = cell_text(value)
                if text is None:
                    census["nulls"] += 1
                    continue
                census["text_cells"] += 1
                census["chars"] += len(text)
                census["words"] += len(text.split())
                if any(ord(ch) > 127 for ch in text):
                    census["non_ascii"] += 1
                if text != text.strip():
                    census["leading_or_trailing_space"] += 1
                if any(ch in "\u200b\u200c\u200d\ufeff" for ch in text):
                    census["zero_width"] += 1
                if "\r" in text:
                    census["carriage_return"] += 1
                if any(ord(ch) < 32 and ch not in "\t\n\r" for ch in text):
                    census["control_chars"] += 1
                if text == "":
                    census["empty_string"] += 1
                if spec:
                    if planned == "temporal" and not parse_temporal(text):
                        note_bad("INVALID_DATE_TIME", column["name"], text)
                    elif planned == "number":
                        problem = numeric_problem(
                            value, any(t in spec["type"].upper() for t in INT_TYPES))
                        if problem:
                            note_bad("UNUSABLE_NUMBER", column["name"], problem + ": " + text)
            if rows % 50000 == 0:
                report(f"  {table}: {rows:,} rows read")
    except sqlite3.DatabaseError as exc:
        issues.append({
            "severity": SEV_FAIL, "kind": "READ_ERROR", "column": "", "count": rows,
            "detail": f"Stopped reading after {rows:,} rows: {exc}",
        })

    info["rows"] = rows
    info["stream_sha256"] = stream.hexdigest()
    info["multiset_sha256"] = format(multiset, "064x")
    info["text"] = census
    info["blob_cells"] = blobs
    info["invalid_utf8_cells"] = bad_utf8

    if bad_utf8:
        issues.append({
            "severity": SEV_TEXT_LOSS, "kind": "INVALID_UTF8_TEXT",
            "column": ", ".join(sorted(utf8_samples)[:10]), "count": bad_utf8,
            "detail": "Text that is not valid UTF-8: PostgreSQL text cannot hold it, so the exact "
                      "bytes are kept in the raw mirror. Examples (base64): "
                      + json.dumps(utf8_samples)[:300],
        })
    if blobs:
        issues.append({
            "severity": SEV_DECISION, "kind": "BINARY_DATA", "column": "", "count": blobs,
            "detail": "Binary values found (files stored inside the old database); these belong in "
                      "Supabase Storage, not a text column.",
        })
    for (kind, column), count in sorted(bad_counts.items()):
        issues.append({
            "severity": SEV_FAIL, "kind": kind, "column": column, "count": count,
            "detail": f"{count} value(s) cannot become the new column type. Examples: "
                      + json.dumps(bad_values[(kind, column)])[:300],
        })
    if census["leading_or_trailing_space"]:
        issues.append({
            "severity": SEV_INFO, "kind": "EDGE_WHITESPACE", "column": "",
            "count": census["leading_or_trailing_space"],
            "detail": "Cells with leading/trailing spaces. They will be preserved exactly as typed.",
        })
    if census["empty_string"]:
        issues.append({
            "severity": SEV_INFO, "kind": "EMPTY_STRING_VS_NULL", "column": "",
            "count": census["empty_string"],
            "detail": "Empty text cells (kept as empty text, not converted to NULL).",
        })

    # ---- target-schema hazards that SQL answers cheaply -------------------
    if target is not None:
        for column in columns:
            name = column["name"]
            spec = target_cols.get(name)
            if not spec:
                continue
            limit = spec.get("length")
            if limit and type_family(column["decl"]) == "text":
                try:
                    count, maximum = con.execute(
                        f"SELECT count(*), max(length({quote(name)})) FROM {quote(table)} "
                        f"WHERE length({quote(name)}) > ?", (limit,)).fetchone()
                except sqlite3.DatabaseError:
                    continue
                if count:
                    issues.append({
                        "severity": SEV_TEXT_LOSS, "kind": "TEXT_TOO_LONG_FOR_TARGET_COLUMN",
                        "column": name, "count": int(count),
                        "detail": f"{count} rows are longer than VARCHAR({limit}) "
                                  f"(longest {maximum} characters); PostgreSQL would reject or "
                                  f"truncate them.",
                    })
            if type_family(spec["type"]) == "bool":
                try:
                    count = con.execute(
                        f"SELECT count(*) FROM {quote(table)} WHERE {quote(name)} IS NOT NULL "
                        f"AND {quote(name)} NOT IN (0, 1, '0', '1', 'true', 'false', "
                        f"'TRUE', 'FALSE', 'True', 'False')").fetchone()[0]
                except sqlite3.DatabaseError:
                    count = 0
                if count:
                    issues.append({
                        "severity": SEV_FAIL, "kind": "INVALID_BOOLEAN", "column": name,
                        "count": int(count),
                        "detail": "Values are not 0/1, so a boolean column would reject them.",
                    })
        for check in target.get("checks", []):
            col = check["column"]
            if col not in names:
                continue
            allowed = check["allowed"]
            placeholders = ", ".join("?" for _ in allowed)
            try:
                count = con.execute(
                    f"SELECT count(*) FROM {quote(table)} WHERE {quote(col)} IS NOT NULL "
                    f"AND {quote(col)} NOT IN ({placeholders})", allowed).fetchone()[0]
            except sqlite3.DatabaseError:
                count = 0
            if count:
                issues.append({
                    "severity": SEV_FAIL, "kind": "CHECK_CONSTRAINT_VIOLATION", "column": col,
                    "count": int(count),
                    "detail": f"Values outside {allowed} are rejected by the new CHECK rule.",
                })
        for unique_cols in target.get("unique", []):
            if not all(c in names for c in unique_cols):
                continue
            dup = sql_duplicates(con, table, unique_cols)
            if dup["groups"]:
                issues.append({
                    "severity": SEV_FAIL, "kind": "DUPLICATE_UNIQUE_KEY",
                    "column": ", ".join(unique_cols), "count": dup["groups"],
                    "detail": f"{dup['groups']} duplicated key group(s) on "
                              f"({', '.join(unique_cols)}); on merge these clash with the UNIQUE "
                              f"rule. Examples: {json.dumps(dup['samples'])[:300]}",
                })
            if len(unique_cols) == 1:
                norm = normalised_duplicates(con, table, unique_cols[0])
                if norm:
                    issues.append({
                        "severity": SEV_DECISION, "kind": "DUPLICATE_AFTER_TRIM_LOWER",
                        "column": unique_cols[0], "count": norm,
                        "detail": f"{norm} group(s) differ only by spaces/case; the new database "
                                  "may treat them as one value.",
                    })

    # ---- foreign keys ----------------------------------------------------
    try:
        bad = con.execute(f"PRAGMA foreign_key_check({quote(table)})").fetchall()
    except sqlite3.DatabaseError:
        bad = []
    if bad:
        parents = sorted({decode_text(r[2])[0] for r in bad})
        issues.append({
            "severity": SEV_FAIL, "kind": "ORPHANED_FOREIGN_KEY", "column": "",
            "count": len(bad),
            "detail": f"{len(bad)} row(s) point at a parent row that does not exist "
                      f"(parents: {', '.join(parents[:6])}). Foreign keys will reject them; the "
                      "mirror keeps them.",
        })

    return info



# --------------------------------------------------------------------------- #
# file-level inspection
# --------------------------------------------------------------------------- #
def inspect_file(path: Path, expected: Dict[str, dict],
                 report: Callable[[str], None] = lambda message: None,
                 sample_rows: int = 0) -> Dict[str, Any]:
    start = time.time()
    facts = file_facts(path)
    out: Dict[str, Any] = {"file": facts, "tool_version": TOOL_VERSION, "tables": [], "issues": []}
    con = connect_ro(path)
    try:
        report(f"Reading {path.name} ...")
        out["sqlite_version"] = sqlite3.sqlite_version
        for pragma in ("page_size", "page_count", "freelist_count", "user_version",
                       "application_id", "encoding", "journal_mode"):
            try:
                value = con.execute(f"PRAGMA {pragma}").fetchone()[0]
                out[pragma] = decode_text(value)[0] if isinstance(value, bytes) else value
            except sqlite3.DatabaseError:
                out[pragma] = None
        try:
            quick = con.execute("PRAGMA quick_check(5)").fetchall()
        except sqlite3.DatabaseError as exc:
            quick = [["quick_check failed", str(exc)]]
        out["quick_check"] = [decode_text(r[0])[0] for r in quick]

        tables = list_tables(con)
        out["table_count"] = len(tables)
        report(f"{len(tables)} table(s) found. Measuring each one ...")
        for index, table in enumerate(tables, 1):
            report(f"[{index}/{len(tables)}] {table}")
            out["tables"].append(analyse_table(con, table, expected, report))
            if sample_rows:
                out["tables"][-1]["samples"] = sample_three(con, table, sample_rows)

        present = {t["name"] for t in out["tables"]}
        out["missing_from_source"] = sorted(set(expected) - present) if expected else []
        out["tracking_tables_present"] = sorted(present & set(TRACKING_TABLES))
    finally:
        con.close()

    issues = [i for t in out["tables"] for i in t["issues"]]
    out["issues"] = issues
    out["totals"] = {
        "tables": len(out["tables"]),
        "rows": sum(t["rows"] for t in out["tables"]),
        "chars": sum(t["text"]["chars"] for t in out["tables"]),
        "words": sum(t["text"]["words"] for t in out["tables"]),
        "non_ascii_cells": sum(t["text"]["non_ascii"] for t in out["tables"]),
        "invalid_utf8_cells": sum(t["invalid_utf8_cells"] for t in out["tables"]),
        "issue_counts": {sev: sum(1 for i in issues if i["severity"] == sev)
                         for sev in (SEV_TEXT_LOSS, SEV_FAIL, SEV_DECISION, SEV_INFO)},
        "duration_seconds": round(time.time() - start, 1),
    }
    return out


def sample_three(con: sqlite3.Connection, table: str, limit: int) -> List[Dict[str, str]]:
    names = [c["name"] for c in table_columns(con, table)]
    rows = []
    try:
        cursor = con.execute(f"SELECT {', '.join(quote(n) for n in names)} FROM {quote(table)} LIMIT ?",
                             (limit,))
        for row in cursor.fetchall():
            rows.append({n: (cell_text(v) or "")[:120] for n, v in zip(names, row)})
    except sqlite3.DatabaseError:
        return []
    return rows


def find_sibling_databases(main_path: Path) -> List[Dict[str, Any]]:
    """Look in the same folder for the separate tracking database and friends."""
    found = []
    folder = main_path.parent
    for candidate in sorted(folder.glob("*.db")) + sorted(folder.glob("*.sqlite")):
        if candidate.resolve() == main_path.resolve():
            continue
        entry = {"path": str(candidate), "size_bytes": candidate.stat().st_size, "tables": [],
                 "is_tracking": False}
        try:
            con = connect_ro(candidate)
            try:
                entry["tables"] = list_tables(con)
                entry["row_counts"] = {t: count_rows(con, t) for t in entry["tables"][:200]}
            finally:
                con.close()
        except (SourceError, sqlite3.DatabaseError) as exc:
            entry["error"] = str(exc)
        entry["is_tracking"] = bool(set(entry["tables"]) & set(TRACKING_TABLES))
        found.append(entry)
    return found


# --------------------------------------------------------------------------- #
# target (Supabase) preflight - read only
# --------------------------------------------------------------------------- #
def redact_database_url(url: str) -> Dict[str, Any]:
    """Show where we are connecting without ever echoing the password."""
    info: Dict[str, Any] = {"url_ok": False}
    if not url:
        return info
    try:
        from urllib.parse import urlsplit, unquote
        parts = urlsplit(url)
    except ValueError:
        return info
    if parts.scheme not in ("postgres", "postgresql"):
        return info
    info.update({
        "url_ok": True,
        "host": parts.hostname or "",
        "port": parts.port or 5432,
        "database": (parts.path or "/postgres").lstrip("/") or "postgres",
        "user": unquote(parts.username or "") or "postgres",
        "has_password": bool(parts.password),
        "sslmode": "require" if "sslmode=require" in (parts.query or "") else "prefer",
    })
    return info


def connect_target(url: str, timeout: int = 15):
    """Open a Postgres connection, with a message that names the real problem."""
    try:
        import psycopg2  # noqa: PLC0415 - optional dependency, step 2 only
    except ImportError as exc:
        raise SourceError(
            "The PostgreSQL driver is not installed. Run this once in a terminal:\n"
            "    python -m pip install psycopg2-binary\n"
            "then open the tool again."
        ) from exc
    if not url:
        raise SourceError("No database connection string was given.")
    info = redact_database_url(url)
    if not info.get("url_ok"):
        raise SourceError("That does not look like a PostgreSQL URL. It must start with "
                          "postgresql:// and come from Supabase → Project Settings → "
                          "Database → Connection string → URI.")
    try:
        return psycopg2.connect(url, connect_timeout=timeout,
                                application_name="ams_legacy_import")
    except Exception as exc:  # noqa: BLE001 - driver raises its own hierarchy
        message = str(exc).strip().replace("\n", " ")
        hint = ""
        if "password authentication failed" in message:
            hint = (" The password is wrong (or it is the anon/service key instead of the "
                    "database password).")
        elif "could not translate host name" in message or "Name or service not known" in message:
            hint = " The host name in the connection string is not reachable from this PC."
        elif "timeout" in message.lower():
            hint = " No answer in time: check the internet connection or a firewall."
        elif "does not exist" in message and "database" in message:
            hint = " The database name in the string is wrong; Supabase default is 'postgres'."
        elif "SSL" in message or "ssl" in message:
            hint = " SSL negotiation failed; use the Session pooler connection string."
        raise SourceError(f"Could not connect to {info['host']}:{info['port']}: {message}.{hint}") from exc


def target_inventory(url: str, expected: Dict[str, dict],
                     report: Callable[[str], None] = lambda message: None) -> Dict[str, Any]:
    """Read-only look at the destination: emptiness, drift, sequences, permissions."""
    info = redact_database_url(url)
    result: Dict[str, Any] = {
        "target": info, "tool_version": TOOL_VERSION,
        "created": dt.datetime.now().isoformat(timespec="seconds"),
        "tables": [], "issues": [], "verdict": {},
        "expected_table_count": len(expected),
    }
    con = connect_target(url)
    con.set_session(readonly=True, autocommit=True)
    try:
        with con.cursor() as cur:
            cur.execute("select version(), current_database(), current_user, "
                        "current_setting('server_version_num')::int")
            version, database, user, version_num = cur.fetchone()
            cur.execute("select coalesce(inet_server_addr()::text, 'socket'), "
                        "coalesce(inet_server_port(), 0)")
            address, port = cur.fetchone()
            report(f"Connected to {database} as {user} on {address}:{port}")
            result.update({
                "server_version": version, "database": database, "user": user,
                "server_version_num": version_num, "address": address, "port": port,
            })

            cur.execute("""
                SELECT c.relname, c.relrowsecurity, c.reltuples::bigint,
                       pg_catalog.obj_description(c.oid, 'pg_class')
                FROM pg_catalog.pg_class c
                JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname = 'public' AND c.relkind = 'r'
                ORDER BY c.relname
            """)
            real_tables = cur.fetchall()
            result["actual_table_count"] = len(real_tables)

            names = [row[0] for row in real_tables]
            counts: Dict[str, Any] = {}
            for index, name in enumerate(names, 1):
                report(f"counting rows in public.{name} ({index}/{len(names)})")
                try:
                    cur.execute(f"SELECT count(*) FROM public.{quote(name)}")
                    counts[name] = int(cur.fetchone()[0])
                except Exception as exc:  # noqa: BLE001
                    con.rollback() if not con.autocommit else None
                    counts[name] = {"error": str(exc).strip().split("\n")[0][:120]}

            cur.execute("""
                SELECT table_name, column_name, data_type, character_maximum_length,
                       is_nullable, column_default, is_identity, is_generated
                FROM information_schema.columns WHERE table_schema = 'public'
                ORDER BY table_name, ordinal_position
            """)
            columns: Dict[str, List[str]] = {}
            for table_name, column_name, *_rest in cur.fetchall():
                columns.setdefault(table_name, []).append(column_name)

            cur.execute("""
                SELECT c.relname, a.attname,
                       pg_get_serial_sequence(format('public.%I', c.relname), a.attname)
                FROM pg_catalog.pg_class c
                JOIN pg_catalog.pg_attribute a ON a.attrelid = c.oid
                JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname = 'public' AND c.relkind = 'r'
                  AND a.attnum > 0 AND NOT a.attisdropped AND a.attidentity <> ''
            """)
            identity_columns = cur.fetchall()

            permissions = {}
            for name in names:
                # quote in Python: psycopg2 would read %I inside a query as a placeholder
                qualified = f"public.{quote(name)}"
                cur.execute("SELECT has_table_privilege(current_user, %s, 'INSERT'), "
                            "has_table_privilege(current_user, %s, 'SELECT')",
                            (qualified, qualified))
                permissions[name] = cur.fetchone()

            rls = {row[0]: bool(row[1]) for row in real_tables}
            non_empty = {name: count for name, count in counts.items()
                         if isinstance(count, int) and count > 0}

            # sequences: the trap after a manual delete, and after explicit-ID inserts
            sequence_state = {}
            for table_name, column_name, sequence in identity_columns:
                if not sequence:
                    continue
                cur.execute(f"SELECT last_value, is_called FROM {sequence}")
                last_value, is_called = cur.fetchone()
                maximum = None
                if isinstance(counts.get(table_name), int) and counts[table_name] > 0:
                    try:
                        cur.execute(f"SELECT max({quote(column_name)}) FROM "
                                    f"public.{quote(table_name)}")
                        maximum = cur.fetchone()[0]
                    except Exception:  # noqa: BLE001
                        maximum = None
                sequence_state[f"{table_name}.{column_name}"] = {
                    "sequence": sequence, "last_value": int(last_value),
                    "is_called": bool(is_called),
                    "max_existing_id": int(maximum) if maximum is not None else None,
                }
            result["sequences"] = sequence_state

        issues: List[Dict[str, Any]] = []
        expected_tables = set(expected)
        actual_tables = set(names)
        for name in sorted(expected_tables - actual_tables):
            issues.append({
                "severity": SEV_FAIL, "kind": "TABLE_MISSING_IN_TARGET", "table": name,
                "column": "", "count": 1,
                "detail": "The new schema is missing this table; the old rows cannot be "
                          "imported until it exists.",
            })
        for name in sorted(actual_tables - expected_tables):
            issues.append({
                "severity": SEV_INFO, "kind": "EXTRA_TABLE_IN_TARGET", "table": name,
                "column": "", "count": 1,
                "detail": "The database has a table that supabase_schema.sql does not describe.",
            })
        for name in sorted(actual_tables & expected_tables):
            target_cols = {c["name"] for c in expected[name]["columns"]}
            actual_cols = set(columns.get(name, []))
            missing = sorted(target_cols - actual_cols)
            if missing:
                issues.append({
                    "severity": SEV_FAIL, "kind": "COLUMN_MISSING_IN_TARGET", "table": name,
                    "column": ", ".join(missing[:10]), "count": len(missing),
                    "detail": "Columns defined in supabase_schema.sql but absent from the live "
                              "database.",
                })
            extra = sorted(actual_cols - target_cols)
            if extra:
                issues.append({
                    "severity": SEV_INFO, "kind": "EXTRA_COLUMN_IN_TARGET", "table": name,
                    "column": ", ".join(extra[:10]), "count": len(extra),
                    "detail": "Live columns not in supabase_schema.sql; harmless, noted for drift.",
                })
        for name, count in sorted(non_empty.items()):
            issues.append({
                "severity": SEV_DECISION, "kind": "TARGET_TABLE_NOT_EMPTY", "table": name,
                "column": "", "count": count,
                "detail": f"The destination already holds {count} row(s); the import must merge "
                          f"into them instead of restoring cleanly.",
            })
        for key, state in sorted(sequence_state.items()):
            table_name = key.split(".")[0]
            count = counts.get(table_name)
            if isinstance(count, int) and count == 0 and state["is_called"] and state["last_value"] > 1:
                issues.append({
                    "severity": SEV_INFO, "kind": "IDENTITY_SEQUENCE_AHEAD", "table": table_name,
                    "column": key.split(".")[1], "count": state["last_value"],
                    "detail": f"Table is empty but its id counter is at {state['last_value']} "
                              f"(rows were deleted by hand). New rows will start after that "
                              f"number; history is not affected.",
                })
            if state["max_existing_id"] is not None and state["last_value"] < state["max_existing_id"]:
                issues.append({
                    "severity": SEV_FAIL, "kind": "IDENTITY_SEQUENCE_BEHIND", "table": table_name,
                    "column": key.split(".")[1], "count": state["last_value"],
                    "detail": f"The id counter is at {state['last_value']} but the table already "
                              f"contains id {state['max_existing_id']}. The next insert would "
                              f"collide; the counter must be moved forward.",
                })
        for name, (can_insert, can_select) in sorted(permissions.items()):
            if not can_insert:
                issues.append({
                    "severity": SEV_FAIL, "kind": "NO_INSERT_PERMISSION", "table": name,
                    "column": "", "count": 1,
                    "detail": "This database user may not insert into this table.",
                })
            if rls.get(name) and not can_insert:
                issues.append({
                    "severity": SEV_INFO, "kind": "ROW_LEVEL_SECURITY_ON", "table": name,
                    "column": "", "count": 1,
                    "detail": "Row Level Security is on for this table; a direct postgres "
                              "connection bypasses it, a limited role does not.",
                })

        result["issues"] = issues
        result["tables"] = [{
            "name": row[0], "rows": counts.get(row[0]), "rls": rls.get(row[0], False),
            "in_schema_file": row[0] in expected_tables,
            "can_insert": permissions.get(row[0], (None, None))[0],
        } for row in real_tables]
        total_rows = sum(c for c in counts.values() if isinstance(c, int))
        empty_tables = sum(1 for c in counts.values() if c == 0)
        result["verdict"] = {
            "total_rows": total_rows,
            "empty_tables": empty_tables,
            "non_empty_tables": len(non_empty),
            "is_empty": total_rows == 0,
            "blockers": sum(1 for i in issues if i["severity"] == SEV_FAIL),
            "decisions": sum(1 for i in issues if i["severity"] == SEV_DECISION),
            "infos": sum(1 for i in issues if i["severity"] == SEV_INFO),
        }
    finally:
        con.close()
    return result


def render_target_summary(result: Dict[str, Any]) -> str:
    target = result.get("target", {})
    verdict = result.get("verdict", {})
    lines = [
        "AMS LEGACY IMPORT - SUPABASE TARGET CHECK (read only)",
        "=" * 60,
        f"Created      : {result.get('created')}",
        f"Host         : {target.get('host')}:{target.get('port')} "
        f"(ssl {target.get('sslmode')})",
        f"Database     : {result.get('database')}",
        f"Connected as : {result.get('user')}",
        f"Server       : {str(result.get('server_version'))[:60]}",
        "",
        f"Tables in database : {result.get('actual_table_count')}",
        f"Tables in schema   : {result.get('expected_table_count', 0)} (supabase_schema.sql)",
        f"Rows in total      : {verdict.get('total_rows', 0):,}",
        f"Empty tables       : {verdict.get('empty_tables', 0)}",
        f"Tables with data   : {verdict.get('non_empty_tables', 0)}",
        "",
    ]
    if verdict.get("is_empty"):
        lines += [
            "VERDICT: the destination is EMPTY.",
            "  Your old data can be restored with its original IDs, so bill numbers,",
            "  links and ledgers stay exactly as they were.",
        ]
    else:
        lines += [
            "VERDICT: the destination already holds data.",
            "  The import will merge: existing rows are never overwritten, and any old row",
            "  whose ID is already taken gets a new ID with the old->new link recorded.",
        ]
    blockers = [i for i in result.get("issues", []) if i["severity"] in (SEV_FAIL, SEV_DECISION)]
    if blockers:
        lines += ["", "Things to look at before importing:"]
        for issue in blockers[:25]:
            lines.append(f"  [{issue['severity']}] {issue['table']}"
                         f"{('.' + issue['column']) if issue.get('column') else ''} "
                         f"- {issue['kind']} ({issue['count']})")
    lines += ["", "No changes were made to the database."]
    return "\n".join(lines)


def write_target_report(result: Dict[str, Any], out_dir: Path) -> List[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    json_path = out_dir / "target_report.json"
    json_path.write_text(json.dumps(sanitize(result), indent=1, ensure_ascii=False,
                                    default=json_safe), encoding="utf-8")
    written.append(json_path)
    summary_path = out_dir / "target_summary.txt"
    summary_path.write_text(safe_text(render_target_summary(result)), encoding="utf-8")
    written.append(summary_path)
    return written


# --------------------------------------------------------------------------- #
# report writing
# --------------------------------------------------------------------------- #
def json_safe(value: Any) -> Any:
    """Last line of defence: the report must never fail to save.

    Bytes are kept as base64 so an undecodable value is still recoverable.
    """
    if isinstance(value, bytes):
        return {"__bytes_base64__": base64.b64encode(value).decode("ascii")}
    if isinstance(value, Path):
        return str(value)
    return repr(value)


def write_report(payload: Dict[str, Any], out_dir: Path) -> List[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []

    json_path = out_dir / "inspection_report.json"
    json_path.write_text(json.dumps(sanitize(payload), indent=1, ensure_ascii=False,
                                     default=json_safe), encoding="utf-8")
    written.append(json_path)

    tables_path = out_dir / "tables.csv"
    with tables_path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["file", "table", "rows", "columns", "primary_key", "in_new_schema",
                         "chars", "words", "non_ascii_cells", "invalid_utf8_cells",
                         "stream_sha256", "multiset_sha256"])
        for source in payload["sources"]:
            for table in source["tables"]:
                writer.writerow([
                    Path(source["file"]["path"]).name, table["name"], table["rows"],
                    len(table["columns"]), " ".join(table["primary_key"]),
                    "yes" if table["in_target_schema"] else "NO",
                    table["text"]["chars"], table["text"]["words"],
                    table["text"]["non_ascii"], table["invalid_utf8_cells"],
                    table["stream_sha256"], table["multiset_sha256"],
                ])
    written.append(tables_path)

    issues_path = out_dir / "issues.csv"
    with issues_path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["file", "table", "severity", "kind", "column", "count", "detail"])
        for source in payload["sources"]:
            for table in source["tables"]:
                for issue in table["issues"]:
                    writer.writerow([Path(source["file"]["path"]).name, table["name"],
                                     issue["severity"], issue["kind"], issue.get("column", ""),
                                     issue["count"], safe_text(issue["detail"])])
    written.append(issues_path)

    summary_path = out_dir / "summary.txt"
    summary_path.write_text(safe_text(render_summary(payload)), encoding="utf-8")
    written.append(summary_path)
    return written


def render_summary(payload: Dict[str, Any]) -> str:
    lines = [
        "AMS LEGACY IMPORT - READ-ONLY INSPECTION",
        "=" * 60,
        f"Tool version : {payload.get('tool_version')}",
        f"Created      : {dt.datetime.now().isoformat(timespec='seconds')}",
        f"New schema   : {payload.get('expected_schema', {}).get('table_count', 'unknown')} tables "
        f"from supabase_schema.sql",
        "",
    ]
    total_rows = total_chars = total_words = 0
    sev = {SEV_TEXT_LOSS: 0, SEV_FAIL: 0, SEV_DECISION: 0, SEV_INFO: 0}
    for source in payload["sources"]:
        facts = source["file"]
        totals = source["totals"]
        total_rows += totals["rows"]
        total_chars += totals["chars"]
        total_words += totals["words"]
        for key, value in totals["issue_counts"].items():
            sev[key] = sev.get(key, 0) + value
        lines += [
            "-" * 60,
            f"FILE: {facts['path']}",
            f"  size {facts.get('size_bytes', 0):,} bytes | sha256 {facts.get('sha256', '')[:32]}...",
            f"  sqlite {source.get('sqlite_version')} | journal {source.get('journal_mode')} | "
            f"encoding {source.get('encoding')}",
            f"  quick_check: {'ok' if source.get('quick_check') == ['ok'] else source.get('quick_check')}",
            f"  dangling -wal: {facts.get('sidecar-wal', 0):,} bytes"
            + ("  <-- data may still be only in the WAL file" if facts.get("sidecar-wal") else ""),
            f"  tables {totals['tables']} | rows {totals['rows']:,} | "
            f"characters {totals['chars']:,} | words {totals['words']:,}",
            f"  cells with non-ASCII text (Urdu/Arabic/emoji): {totals['non_ascii_cells']:,} "
            f"| undecodable cells: {totals['invalid_utf8_cells']:,}",
            "",
            "  Largest / heaviest tables:",
        ]
        heavy = sorted(source["tables"], key=lambda t: (t["rows"], t["text"]["chars"]), reverse=True)[:10]
        for table in heavy:
            lines.append(f"    {table['name']:<28} rows {table['rows']:>9,}  "
                         f"chars {table['text']['chars']:>12,}  words {table['text']['words']:>10,}")
        unknown = [t["name"] for t in source["tables"] if not t["in_target_schema"]]
        if unknown:
            lines += ["", "  Tables with no home in the new schema (raw-mirror only): "
                      + ", ".join(unknown)]
        if source.get("siblings"):
            lines += ["", "  Other databases in the same folder:"]
            for sibling in source["siblings"]:
                flag = "  <-- looks like the tracking database" if sibling["is_tracking"] else ""
                lines.append(f"    {Path(sibling['path']).name} ({sibling['size_bytes']:,} bytes, "
                             f"{len(sibling['tables'])} tables){flag}")
        tracking = source.get("tracking_tables_present") or []
        if tracking:
            lines += ["", "  Tracking tables already inside this file: " + ", ".join(tracking)]

    lines += ["", "=" * 60, f"TOTAL: rows {total_rows:,} | characters {total_chars:,} | "
                            f"words {total_words:,}", ""]
    for key in (SEV_TEXT_LOSS, SEV_FAIL, SEV_DECISION, SEV_INFO):
        lines.append(f"{key:<18} {sev.get(key, 0)} item(s)")
    lines += [
        "",
        "Severity meanings",
        "  TEXT-LOSS RISK   text would be truncated or cannot be stored as text",
        "  INSERT WILL FAIL rows break a NOT NULL / UNIQUE / CHECK / foreign-key rule",
        "  NEEDS DECISION   the data has no automatic home; a human must choose",
        "  INFO             preserved exactly, listed for completeness",
        "",
        "Nothing was written to the old database and nothing was sent to Supabase.",
    ]
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# command line
# --------------------------------------------------------------------------- #
def run_inspection(main_db: Path, tracking_db: Optional[Path], out_dir: Path,
                   report: Callable[[str], None] = print,
                   include_samples: bool = False) -> Dict[str, Any]:
    expected = load_expected()
    payload: Dict[str, Any] = {
        "tool_version": TOOL_VERSION,
        "created": dt.datetime.now().isoformat(timespec="seconds"),
        "expected_schema": {
            "table_count": len(expected),
            "source": "supabase_schema.sql",
            "tracking_tables": list(TRACKING_TABLES),
        },
        "sources": [],
    }
    paths = [main_db] + ([tracking_db] if tracking_db else [])
    for path in paths:
        source = inspect_file(path, expected, report, 3 if include_samples else 0)
        if path is main_db:
            report("Looking for other databases in the same folder ...")
            source["siblings"] = find_sibling_databases(path)
        payload["sources"].append(source)
    payload["totals"] = {
        "rows": sum(s["totals"]["rows"] for s in payload["sources"]),
        "chars": sum(s["totals"]["chars"] for s in payload["sources"]),
        "words": sum(s["totals"]["words"] for s in payload["sources"]),
    }
    written = write_report(payload, out_dir)
    report("")
    report(render_summary(payload))
    report("")
    for path in written:
        report(f"wrote {path}")
    return payload


def say(message: str) -> None:
    try:
        print(message)
    except UnicodeEncodeError:
        print(message.encode("utf-8", "backslashreplace").decode("ascii", "backslashreplace"))


def build_selftest_database(path: Path) -> None:
    """A deliberately awkward little database, so the tool can prove itself."""
    if path.exists():
        path.unlink()
    con = sqlite3.connect(str(path))
    con.executescript(
        """
        CREATE TABLE client (id INTEGER PRIMARY KEY, name TEXT, note TEXT, is_active BOOLEAN,
                             created_at TIMESTAMP);
        CREATE TABLE entry (id INTEGER PRIMARY KEY, date VARCHAR(20), client VARCHAR(100),
                            qty FLOAT, bill_no VARCHAR(50), note VARCHAR(500),
                            created_at TIMESTAMP);
        CREATE TABLE delivery_person (id INTEGER PRIMARY KEY, name VARCHAR(100) NOT NULL);
        CREATE TABLE legacy_only (id INTEGER PRIMARY KEY, memo TEXT, blob_col BLOB);
        CREATE TABLE no_pk (a TEXT, b TEXT);
        CREATE TABLE fk_child (id INTEGER PRIMARY KEY, entry_id BIGINT REFERENCES entry(id));
        """
    )
    con.executemany("INSERT INTO client VALUES (?,?,?,?,?)", [
        (1, "احمد سیمنٹ ٹریڈرز", "  spaces kept  ", 1, "2024-01-05 10:00:00"),
        (2, "Ali Traders", "", 0, "not-a-date"),
        (3, "Emoji 😀 client", None, "maybe", None),
    ])
    con.executemany("INSERT INTO entry VALUES (?,?,?,?,?,?,?)", [
        (1, "2024-01-05", "احمد", 12.5, "B-001", "short note", "2024-01-05"),
        (2, "2024-01-06", "Ali", 10.25, "B-002", "اردو نوٹ " * 80, None),
    ])
    con.executemany("INSERT INTO delivery_person VALUES (?,?)",
                    [(1, "Rashid"), (2, "Rashid"), (3, "rashid ")])
    con.execute("INSERT INTO legacy_only VALUES (1, 'kept nowhere else', ?)",
                (sqlite3.Binary(b"\xff\xfe\x00binary"),))
    con.execute("INSERT INTO no_pk VALUES ('a', 'b')")
    con.executemany("INSERT INTO fk_child VALUES (?,?)", [(1, 1), (2, 99)])
    con.commit()
    con.execute("INSERT INTO client (id, name, note, is_active) "
                "VALUES (4, CAST(X'FFFE41' AS TEXT), 'invalid bytes', 1)")
    con.commit()
    con.close()


def selftest(verbose: bool = True) -> int:
    """Run the inspector on a synthetic database and check every expectation."""
    import tempfile

    expectations = {
        "TEXT_TOO_LONG_FOR_TARGET_COLUMN": "a 720-character note in a VARCHAR(500) column",
        "DUPLICATE_UNIQUE_KEY": "two delivery people both named Rashid",
        "DUPLICATE_AFTER_TRIM_LOWER": "'Rashid' vs 'rashid '",
        "INVALID_UTF8_TEXT": "text bytes that are not UTF-8",
        "BINARY_DATA": "a BLOB column",
        "ORPHANED_FOREIGN_KEY": "a child row pointing at a missing entry",
        "INVALID_DATE_TIME": "the date 'not-a-date'",
        "INVALID_BOOLEAN": "the boolean value 'maybe'",
        "TABLE_NOT_IN_NEW_SCHEMA": "a table the new schema does not have",
        "NO_PRIMARY_KEY": "a table without a primary key",
        "EDGE_WHITESPACE": "leading/trailing spaces",
        "EMPTY_STRING_VS_NULL": "an empty string cell",
    }
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        db = folder / "selftest.db"
        build_selftest_database(db)
        expected = load_expected()
        if not expected:
            say("FAIL: supabase_schema_expected.json is missing next to the tool.")
            return 2
        payload = inspect_file(db, expected, lambda m: None)
        found = {i["kind"] for t in payload["tables"] for i in t["issues"]}
        missing = [k for k in expectations if k not in found]
        total_words = payload["totals"]["words"]
        total_chars = payload["totals"]["chars"]
        if verbose:
            say(f"Self-test database: {payload['totals']['tables']} tables, "
                f"{payload['totals']['rows']} rows, {total_words} words, {total_chars} characters")
            for kind, description in expectations.items():
                mark = "OK   " if kind in found else "MISS "
                say(f"  [{mark}] {kind:<32} {description}")
            say(f"  [OK   ] fingerprints: {sum(1 for t in payload['tables'] if t['multiset_sha256'])}"
                " table(s) hashed for later verification")
        if missing:
            say(f"FAIL: {len(missing)} expected detection(s) missing: {', '.join(missing)}")
            return 1
        say(f"PASS: all {len(expectations)} checks detected, tool works on this PC.")
        return 0


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Read-only inspection of the old SQLite data.")
    parser.add_argument("--inspect", type=Path, metavar="DB", help="main old SQLite file")
    parser.add_argument("--tracking", type=Path, metavar="DB", help="separate tracking SQLite file")
    parser.add_argument("--out", type=Path, metavar="DIR", help="folder for the report")
    parser.add_argument("--samples", action="store_true",
                        help="include 3 sample rows per table in the JSON report")
    parser.add_argument("--check-target", metavar="DATABASE_URL",
                        help="read-only check of the Supabase destination")
    parser.add_argument("--selftest", action="store_true",
                        help="prove the tool works using a small built-in test database")
    parser.add_argument("--gui", action="store_true", help="open the window (default with no arguments)")
    args = parser.parse_args(argv)
    if args.check_target:
        out = args.out or (Path.cwd() / "ams_import_report")
        try:
            result = target_inventory(args.check_target, load_expected(), say)
        except SourceError as exc:
            say(f"ERROR: {exc}")
            return 2
        for path in write_target_report(result, out):
            say(f"wrote {path}")
        say("")
        say(render_target_summary(result))
        return 0
    if args.selftest:
        return selftest()
    if args.inspect:
        out = args.out or (Path.cwd() / "ams_import_report")
        try:
            run_inspection(args.inspect, args.tracking, out, say, args.samples)
        except SourceError as exc:
            say(f"ERROR: {exc}")
            return 2
        return 0
    return launch_gui()


# --------------------------------------------------------------------------- #
# window
# --------------------------------------------------------------------------- #
def launch_gui() -> int:
    import queue
    import threading
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    root = tk.Tk()
    root.title(f"AMS Legacy Import — Step 1 of 3: Inspect old data (read-only)  v{TOOL_VERSION}")
    root.geometry("1180x720")
    root.minsize(940, 600)

    main_var = tk.StringVar()
    tracking_var = tk.StringVar()
    out_var = tk.StringVar(value=str(Path.home() / "ams_import_report"))
    samples_var = tk.BooleanVar(value=False)
    db_var = tk.StringVar()
    show_db_var = tk.BooleanVar(value=False)
    remember_db_var = tk.BooleanVar(value=False)
    saved_url = HERE / "dburl.local.txt"
    if saved_url.is_file():
        try:
            db_var.set(saved_url.read_text(encoding="utf-8").strip())
            remember_db_var.set(True)
        except OSError:
            pass
    status_var = tk.StringVar(value="Choose your old .db file, then press Inspect.")
    messages: "queue.Queue[Tuple[str, Any]]" = queue.Queue()
    state: Dict[str, Any] = {"payload": None, "running": False}

    style = ttk.Style()
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    style.configure("Head.TLabel", font=("Segoe UI", 10, "bold"))
    style.configure("Note.TLabel", foreground="#444")
    style.configure("Warn.TLabel", foreground="#a33")

    header = ttk.Frame(root, padding=(12, 10, 12, 0))
    header.pack(fill="x")
    ttk.Label(header, text="Step 1 — Inspect the old data (nothing is changed)", style="Head.TLabel").pack(anchor="w")
    ttk.Label(
        header, style="Note.TLabel", wraplength=1120, justify="left",
        text=("This step only reads your old SQLite files and writes a report. It does not modify "
              "them and does not connect to Supabase. The report proves how many tables, rows, "
              "characters and words exist, and lists every value that will need a decision."),
    ).pack(anchor="w", pady=(2, 8))

    chooser = ttk.Frame(root, padding=(12, 0, 12, 6))
    chooser.pack(fill="x")
    chooser.columnconfigure(1, weight=1)

    ttk.Label(chooser, text="Main old database:").grid(row=0, column=0, sticky="w", pady=2)
    ttk.Entry(chooser, textvariable=main_var).grid(row=0, column=1, sticky="we", padx=6, pady=2)
    ttk.Button(chooser, text="Browse…", command=lambda: browse(main_var, True)).grid(row=0, column=2, pady=2)

    ttk.Label(chooser, text="Tracking database:").grid(row=1, column=0, sticky="w", pady=2)
    ttk.Entry(chooser, textvariable=tracking_var).grid(row=1, column=1, sticky="we", padx=6, pady=2)
    track_buttons = ttk.Frame(chooser)
    track_buttons.grid(row=1, column=2, sticky="w")
    ttk.Button(track_buttons, text="Browse…", command=lambda: browse(tracking_var, False)).pack(side="left")
    ttk.Button(track_buttons, text="Find beside main", command=lambda: autofind()).pack(side="left", padx=4)

    ttk.Label(chooser, text="Report folder:").grid(row=2, column=0, sticky="w", pady=2)
    ttk.Entry(chooser, textvariable=out_var).grid(row=2, column=1, sticky="we", padx=6, pady=2)
    ttk.Button(chooser, text="Choose…", command=lambda: choose_out()).grid(row=2, column=2, pady=2)

    options = ttk.Frame(root, padding=(12, 0, 12, 6))
    options.pack(fill="x")
    ttk.Checkbutton(options, variable=samples_var,
                    text="Include 3 sample rows per table in the report (easier for me to map columns; "
                         "sample rows may contain customer names)"
                    ).pack(side="left")

    actions = ttk.Frame(root, padding=(12, 0, 12, 6))
    actions.pack(fill="x")
    run_button = ttk.Button(actions, text="Inspect (read-only)", command=lambda: start())
    run_button.pack(side="left")
    ttk.Button(actions, text="Open report folder", command=lambda: open_out()).pack(side="left", padx=6)
    ttk.Button(actions, text="Copy summary", command=lambda: copy_summary()).pack(side="left")
    progress = ttk.Progressbar(actions, mode="indeterminate", length=220)
    progress.pack(side="right")
    ttk.Label(actions, textvariable=status_var, style="Note.TLabel").pack(side="right", padx=10)

    notebook = ttk.Notebook(root)
    notebook.pack(fill="both", expand=True, padx=12, pady=(0, 6))

    tables_tab = ttk.Frame(notebook)
    notebook.add(tables_tab, text="1. Tables & content census")
    table_cols = ("file", "table", "rows", "cols", "pk", "schema", "chars", "words", "nonascii", "issues")
    tables_tree = ttk.Treeview(tables_tab, columns=table_cols, show="headings", height=18)
    for col, width, label in (
        ("file", 110, "file"), ("table", 200, "table"), ("rows", 80, "rows"),
        ("cols", 50, "cols"), ("pk", 70, "primary key"), ("schema", 70, "in schema?"),
        ("chars", 90, "characters"), ("words", 80, "words"), ("nonascii", 70, "non-ASCII"),
        ("issues", 60, "issues"),
    ):
        tables_tree.heading(col, text=label)
        tables_tree.column(col, width=width, anchor="e" if col in ("rows", "cols", "chars", "words", "nonascii", "issues") else "w")
    tables_scroll = ttk.Scrollbar(tables_tab, orient="vertical", command=tables_tree.yview)
    tables_tree.configure(yscrollcommand=tables_scroll.set)
    tables_tree.pack(side="left", fill="both", expand=True)
    tables_scroll.pack(side="right", fill="y")

    issues_tab = ttk.Frame(notebook)
    notebook.add(issues_tab, text="2. Problems & decisions")
    issue_cols = ("severity", "file", "table", "column", "kind", "count")
    issues_tree = ttk.Treeview(issues_tab, columns=issue_cols, show="headings", height=15)
    for col, width, label in (
        ("severity", 130, "severity"), ("file", 110, "file"), ("table", 170, "table"),
        ("column", 150, "column"), ("kind", 230, "kind"), ("count", 70, "rows"),
    ):
        issues_tree.heading(col, text=label)
        issues_tree.column(col, width=width, anchor="e" if col == "count" else "w")
    issues_body = ttk.Frame(issues_tab)
    issues_body.pack(side="top", fill="both", expand=True)
    issues_scroll = ttk.Scrollbar(issues_body, orient="vertical", command=issues_tree.yview)
    issues_tree.configure(yscrollcommand=issues_scroll.set)
    issues_tree.pack(in_=issues_body, side="left", fill="both", expand=True)
    issues_scroll.pack(in_=issues_body, side="right", fill="y")
    detail = tk.Text(issues_tab, height=6, wrap="word")
    detail.configure(state="disabled")

    def show_detail(event=None):
        selection = issues_tree.selection()
        if not selection:
            return
        item = issues_tree.item(selection[0], "values")
        key = (item[1], item[2], item[4], item[3])
        text = state["details"].get(key, "No extra detail.")
        detail.configure(state="normal")
        detail.delete("1.0", "end")
        detail.insert("1.0", text)
        detail.configure(state="disabled")

    issues_tree.bind("<<TreeviewSelect>>", show_detail)
    detail.pack(fill="x")

    log_tab = ttk.Frame(notebook)
    notebook.add(log_tab, text="3. Log")
    log = tk.Text(log_tab, wrap="none")
    log_scroll = ttk.Scrollbar(log_tab, orient="vertical", command=log.yview)
    log.configure(yscrollcommand=log_scroll.set)
    log.pack(side="left", fill="both", expand=True)
    log_scroll.pack(side="right", fill="y")

    target_tab = ttk.Frame(notebook, padding=10)
    notebook.add(target_tab, text="Supabase target (read-only)")
    ttk.Label(
        target_tab, style="Note.TLabel", wraplength=1100, justify="left",
        text=("Paste the connection string from Supabase → Project Settings → Database → "
              "Connection string → URI (use the Session pooler, port 5432). It is used only "
              "on this PC, is never written into the report, and is only saved if you tick "
              "the box. This check only reads: it proves whether the destination is really "
              "empty and whether its id counters will collide with your old bill numbers."),
    ).pack(anchor="w")

    url_row = ttk.Frame(target_tab)
    url_row.pack(fill="x", pady=6)
    url_entry = ttk.Entry(url_row, textvariable=db_var, show="•")
    url_entry.pack(side="left", fill="x", expand=True)

    def toggle_show():
        url_entry.configure(show="" if show_db_var.get() else "•")

    ttk.Checkbutton(url_row, text="show", variable=show_db_var,
                    command=toggle_show).pack(side="left", padx=4)

    remember = ttk.Checkbutton(
        url_row, text="remember on this PC", variable=remember_db_var,
        command=lambda: save_url())
    remember.pack(side="left", padx=4)

    target_actions = ttk.Frame(target_tab)
    target_actions.pack(fill="x", pady=(0, 6))
    target_button = ttk.Button(target_actions, text="Check target (read-only)",
                               command=lambda: start_target())
    target_button.pack(side="left")
    target_progress = ttk.Progressbar(target_actions, mode="indeterminate", length=160)
    target_progress.pack(side="left", padx=8)

    target_body = ttk.Frame(target_tab)
    target_body.pack(fill="both", expand=True)
    target_cols = ("table", "rows", "schema", "insert", "rls")
    target_tree = ttk.Treeview(target_body, columns=target_cols, show="headings")
    for col, width, label in (("table", 260, "table"), ("rows", 90, "rows"),
                              ("schema", 90, "in schema"), ("insert", 90, "may insert"),
                              ("rls", 70, "RLS")):
        target_tree.heading(col, text=label)
        target_tree.column(col, width=width,
                           anchor="e" if col == "rows" else "w")
    target_scroll = ttk.Scrollbar(target_body, orient="vertical", command=target_tree.yview)
    target_tree.configure(yscrollcommand=target_scroll.set)
    target_tree.pack(side="left", fill="both", expand=True)
    target_scroll.pack(side="right", fill="y")
    target_summary = tk.Text(target_tab, height=9, wrap="word")
    target_summary.pack(fill="x", pady=(6, 0))

    plan_tab = ttk.Frame(notebook, padding=16)
    notebook.add(plan_tab, text="Next steps (not built yet)")
    plan = tk.Text(plan_tab, wrap="word", height=12)
    plan.insert("1.0", (
        "STEP 2 — Map & import (next)\n"
        "  • Copy every row of every table into a raw mirror schema (legacy_import.*) as exact JSON,\n"
        "    so even unmatched columns and tables survive inside Supabase.\n"
        "  • Insert into the real app tables with your original IDs where they are free; where an ID\n"
        "    already exists in Supabase, the row gets a new ID and the old→new link is recorded, so\n"
        "    nothing is overwritten and nothing is disconnected.\n"
        "  • Bill numbers, names, notes and dates stay exactly as typed.\n"
        "  • Every row that breaks a rule is reported and kept, never silently fixed or dropped.\n\n"
        "STEP 3 — Verify\n"
        "  • Re-count rows and recompute the content fingerprint inside Supabase and compare with\n"
        "    this report: same rows, same characters, same words, table by table.\n"
    ))
    plan.configure(state="disabled")
    plan.pack(fill="both", expand=True)

    state["details"] = {}

    def browse(var, is_main):
        path = filedialog.askopenfilename(
            title="Select the old SQLite database",
            filetypes=[("SQLite database", "*.db *.sqlite *.sqlite3 *.amsdb"), ("All files", "*.*")],
        )
        if not path:
            return
        var.set(path)
        if is_main:
            guess_tracking(path)

    def guess_tracking(main_path: str):
        folder = Path(main_path).parent
        for name in ("ams_tracking.db", "tracking.db", "ams_tracking.sqlite"):
            candidate = folder / name
            if candidate.is_file():
                tracking_var.set(str(candidate))
                status_var.set(f"Found tracking database beside the main file: {candidate.name}")
                return

    def autofind():
        main_path = main_var.get().strip()
        if not main_path:
            messagebox.showinfo("Choose the main file first", "Select the main old database first.")
            return
        found = find_sibling_databases(Path(main_path))
        tracking = [f for f in found if f["is_tracking"]]
        if tracking:
            tracking_var.set(tracking[0]["path"])
            status_var.set(f"Using {Path(tracking[0]['path']).name} as the tracking database.")
        elif found:
            names = ", ".join(Path(f["path"]).name for f in found)
            messagebox.showinfo("No tracking database found",
                                f"Other databases in that folder: {names}\n"
                                "None of them contains the tasker / payment-promise tables.")
        else:
            messagebox.showinfo("Nothing found", "No other SQLite files in that folder.")

    def choose_out():
        folder = filedialog.askdirectory(title="Where should the report be saved?")
        if folder:
            out_var.set(folder)

    def open_out():
        folder = Path(out_var.get())
        if not folder.is_dir():
            messagebox.showinfo("No report yet", "Run the inspection first.")
            return
        try:
            if os.name == "nt":
                os.startfile(str(folder))  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                os.system(f'open "{folder}"')
            else:
                os.system(f'xdg-open "{folder}" >/dev/null 2>&1 &')
        except Exception as exc:  # pragma: no cover - desktop only
            messagebox.showerror("Could not open folder", str(exc))

    def copy_summary():
        path = Path(out_var.get()) / "summary.txt"
        if not path.is_file():
            return
        root.clipboard_clear()
        root.clipboard_append(path.read_text(encoding="utf-8"))
        status_var.set("Summary copied to the clipboard.")

    def log_line(message):
        log.insert("end", message + "\n")
        log.see("end")

    def start():
        if state["running"]:
            return
        main_path = main_var.get().strip()
        if not main_path:
            messagebox.showwarning("No file chosen", "Choose your old .db file first.")
            return
        if not Path(main_path).is_file():
            messagebox.showerror("File not found", main_path)
            return
        tracking_path = tracking_var.get().strip()
        if tracking_path and not Path(tracking_path).is_file():
            messagebox.showerror("Tracking file not found", tracking_path)
            return
        state["running"] = True
        run_button.configure(state="disabled")
        progress.start(12)
        status_var.set("Inspecting …")
        log.delete("1.0", "end")
        tables_tree.delete(*tables_tree.get_children())
        issues_tree.delete(*issues_tree.get_children())
        state["details"] = {}
        out_dir = Path(out_var.get())
        samples = samples_var.get()

        def worker():
            try:
                payload = run_inspection(Path(main_path),
                                         Path(tracking_path) if tracking_path else None,
                                         out_dir, lambda m: messages.put(("log", m)), samples)
                messages.put(("done", payload))
            except Exception as exc:  # noqa: BLE001 - surfaced in the window
                messages.put(("error", f"{type(exc).__name__}: {exc}"))

        threading.Thread(target=worker, daemon=True).start()

    def fill_tables(payload):
        for source in payload["sources"]:
            fname = Path(source["file"]["path"]).name
            for table in source["tables"]:
                tables_tree.insert("", "end", values=(
                    fname, table["name"], f"{table['rows']:,}", len(table["columns"]),
                    " ".join(table["primary_key"]) or "—",
                    "yes" if table["in_target_schema"] else "NO",
                    f"{table['text']['chars']:,}", f"{table['text']['words']:,}",
                    f"{table['text']['non_ascii']:,}", len(table["issues"]),
                ))

    def fill_issues(payload):
        for source in payload["sources"]:
            fname = Path(source["file"]["path"]).name
            for table in source["tables"]:
                for issue in table["issues"]:
                    key = (fname, table["name"], issue["kind"], issue.get("column", ""))
                    state["details"][key] = issue["detail"]
                    issues_tree.insert("", "end", values=(
                        issue["severity"], fname, table["name"], issue.get("column", ""),
                        issue["kind"], f"{issue['count']:,}",
                    ))


    def save_url():
        if remember_db_var.get() and db_var.get().strip():
            try:
                saved_url.write_text(db_var.get().strip(), encoding="utf-8")
                status_var.set("Connection string saved on this PC (dburl.local.txt).")
            except OSError as exc:
                messagebox.showerror("Could not save", str(exc))
        elif saved_url.exists():
            try:
                saved_url.unlink()
                status_var.set("Saved connection string deleted.")
            except OSError:
                pass

    def start_target():
        url = db_var.get().strip()
        if not url:
            messagebox.showwarning("No connection string",
                                   "Paste the Supabase connection URI first.")
            return
        target_button.configure(state="disabled")
        target_progress.start(12)
        target_tree.delete(*target_tree.get_children())
        target_summary.configure(state="normal")
        target_summary.delete("1.0", "end")
        target_summary.insert("1.0", "Checking the destination (read-only) ...")
        target_summary.configure(state="disabled")
        save_url()

        def worker():
            try:
                result = target_inventory(url, load_expected(),
                                          lambda m: messages.put(("log", m)))
                messages.put(("target_done", result))
            except SourceError as exc:
                messages.put(("target_error", str(exc)))
            except Exception as exc:  # noqa: BLE001
                messages.put(("target_error", f"{type(exc).__name__}: {exc}"))

        threading.Thread(target=worker, daemon=True).start()

    def show_target(result):
        for table in result["tables"]:
            target_tree.insert("", "end", values=(
                table["name"], f"{table['rows']:,}" if isinstance(table["rows"], int) else "?",
                "yes" if table["in_schema_file"] else "NO",
                "yes" if table["can_insert"] else "NO",
                "on" if table["rls"] else "",
            ))
        target_summary.configure(state="normal")
        target_summary.delete("1.0", "end")
        target_summary.insert("1.0", render_target_summary(result))
        target_summary.configure(state="disabled")
        verdict = result["verdict"]
        status_var.set(
            f"Target: {verdict['total_rows']:,} existing row(s), "
            f"{verdict['empty_tables']} empty table(s), {verdict['blockers']} blocker(s)."
        )
        try:
            written = write_target_report(result, Path(out_var.get()))
            for path in written:
                log_line(f"wrote {path}")
        except OSError as exc:
            log_line(f"could not write target report: {exc}")

    def poll():
        try:
            while True:
                kind, payload = messages.get_nowait()
                if kind == "log":
                    log_line(payload)
                    status_var.set(payload.strip()[:120])
                elif kind == "done":
                    state["running"] = False
                    state["payload"] = payload
                    run_button.configure(state="normal")
                    progress.stop()
                    fill_tables(payload)
                    fill_issues(payload)
                    counts = payload["totals"]
                    worst = sum(1 for s in payload["sources"]
                                for t in s["tables"] for i in t["issues"]
                                if i["severity"] in (SEV_TEXT_LOSS, SEV_FAIL))
                    status_var.set(
                        f"Done: {counts['rows']:,} rows, {counts['chars']:,} characters, "
                        f"{counts['words']:,} words fingerprinted; {worst} item(s) to look at."
                    )
                    log_line("")
                    log_line(render_summary(payload))
                    notebook.select(0)
                    messagebox.showinfo(
                        "Inspection finished",
                        f"{counts['rows']:,} rows measured.\n"
                        f"{counts['words']:,} words and {counts['chars']:,} characters fingerprinted.\n\n"
                        f"Report saved in:\n{out_var.get()}",
                    )
                elif kind == "error":
                    state["running"] = False
                    run_button.configure(state="normal")
                    progress.stop()
                    status_var.set("Failed.")
                    log_line("ERROR " + payload)
                    messagebox.showerror("Inspection failed", payload)
                elif kind == "target_done":
                    target_button.configure(state="normal")
                    target_progress.stop()
                    show_target(payload)
                    messagebox.showinfo(
                        "Target check finished",
                        render_target_summary(payload),
                    )
                elif kind == "target_error":
                    target_button.configure(state="normal")
                    target_progress.stop()
                    log_line("TARGET ERROR " + payload)
                    target_summary.configure(state="normal")
                    target_summary.delete("1.0", "end")
                    target_summary.insert("1.0", payload)
                    target_summary.configure(state="disabled")
                    messagebox.showerror("Could not check the target", payload)
        except queue.Empty:
            pass
        root.after(120, poll)

    root.after(120, poll)
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
