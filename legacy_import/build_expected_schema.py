#!/usr/bin/env python3
"""Regenerate supabase_schema_expected.json from the repo's supabase_schema.sql.

Developer tool: the desktop importer only reads the generated JSON, so it can
compare an old SQLite file against the target schema without a database
connection. Re-run this after any change to supabase_schema.sql:

    python legacy_import/build_expected_schema.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCHEMA_SQL = REPO / "supabase_schema.sql"
OUT = Path(__file__).resolve().parent / "supabase_schema_expected.json"

CREATE_RE = re.compile(r'^CREATE TABLE public\."(?P<name>[^"]+)" \((?P<body>.*?)^\);', re.M | re.S)
UNIQUE_INDEX_RE = re.compile(
    r'^CREATE UNIQUE INDEX "?(?P<idx>[^"\s]+)"? ON public\."(?P<table>[^"]+)" \((?P<cols>.*)\);',
    re.M | re.S,
)
CHECK_IN_RE = re.compile(r'CHECK \(\s*"?(?P<col>\w+)"? IN \((?P<vals>[^)]*)\)\s*\)')
TYPE_RE = re.compile(r'^(?P<base>[A-Za-z_][A-Za-z0-9_ ]*?)(?:\((?P<arg>\d+(?:,\s*\d+)?)\))?$')

TABLE_CONSTRAINT_PREFIXES = ("PRIMARY KEY", "UNIQUE", "CONSTRAINT", "FOREIGN KEY", "CHECK")


def base_type(raw: str) -> tuple[str, int | None]:
    raw = " ".join(raw.split())
    m = TYPE_RE.match(raw)
    if not m:
        return raw.upper(), None
    base = m.group("base").upper()
    arg = m.group("arg")
    length = None
    if arg and ("CHAR" in base or "VARCHAR" in base):
        length = int(arg.split(",")[0])
    return base, length


def split_top_level(text: str) -> list[str]:
    parts, depth, buf = [], 0, []
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append("".join(buf))
            buf = []
            continue
        buf.append(ch)
    if "".join(buf).strip():
        parts.append("".join(buf))
    return [p.strip() for p in parts if p.strip()]


def parse_column(raw: str) -> dict | None:
    text = " ".join(raw.split())
    if text.upper().startswith(TABLE_CONSTRAINT_PREFIXES):
        return None
    m = re.match(r'^"?(?P<name>[A-Za-z_][A-Za-z0-9_]*)"?\s+(?P<rest>.+)$', text)
    if not m:
        return None
    name, rest = m.group("name"), m.group("rest")
    # The type is everything up to the first constraint keyword.
    stop = re.search(
        r"\s+(GENERATED|NOT NULL|NULL|DEFAULT|PRIMARY KEY|UNIQUE|REFERENCES|CHECK|COLLATE)\b",
        rest,
        re.I,
    )
    type_text = rest[: stop.start()] if stop else rest
    constraints = rest[stop.start():] if stop else ""
    base, length = base_type(type_text)
    return {
        "name": name,
        "type": base,
        "length": length,
        "not_null": bool(re.search(r"\bNOT NULL\b", constraints, re.I)),
        "identity": bool(re.search(r"\bIDENTITY\b", constraints, re.I)),
        "has_default": bool(re.search(r"\bDEFAULT\b", constraints, re.I)),
        "primary_key": bool(re.search(r"\bPRIMARY KEY\b", constraints, re.I)),
    }


def table_constraints(body: str) -> tuple[list[str], list[list[str]], list[dict]]:
    pks: list[str] = []
    uniques: list[list[str]] = []
    checks: list[dict] = []
    for part in split_top_level(body):
        text = " ".join(part.split())
        pk = re.match(r'(?:CONSTRAINT "?\w+"? )?PRIMARY KEY \(([^)]*)\)', text, re.I)
        if pk:
            pks = [c.strip().strip('"') for c in pk.group(1).split(",")]
            continue
        uq = re.match(r'(?:CONSTRAINT "?\w+"? )?UNIQUE \(([^)]*)\)', text, re.I)
        if uq:
            cols = [c.strip().strip('"') for c in uq.group(1).split(",")]
            if all(re.fullmatch(r"\w+", c) for c in cols):
                uniques.append(cols)
            continue
        chk = CHECK_IN_RE.search(text)
        if chk:
            vals = [v.strip().strip("'") for v in chk.group("vals").split(",") if v.strip()]
            checks.append({"column": chk.group("col"), "allowed": vals})
    return pks, uniques, checks


def parse_table_chunks(sql: str) -> list[tuple[str, str]]:
    """Return (table_name, column_body) by slicing between CREATE TABLE headers.

    Slicing is used instead of one big non-greedy regex because a body-only
    regex can run past a table that follows a single-line CREATE TABLE.
    """
    headers = list(re.finditer(r'^CREATE TABLE public\."(?P<name>[^"]+)"\s*\(', sql, re.M))
    out: list[tuple[str, str]] = []
    for i, header in enumerate(headers):
        stop = headers[i + 1].start() if i + 1 < len(headers) else len(sql)
        chunk = sql[header.end(): stop]
        close = re.search(r'\)\s*;', chunk)
        if not close:
            raise ValueError(f'unterminated CREATE TABLE for {header.group("name")!r}')
        out.append((header.group("name"), chunk[: close.start()]))
    return out


def main() -> int:
    sql = SCHEMA_SQL.read_text(encoding="utf-8")
    schema: dict[str, dict] = {}
    for name, body in parse_table_chunks(sql):
        columns = [c for c in (parse_column(p) for p in split_top_level(body)) if c]
        pks, uniques, checks = table_constraints(body)
        if not pks:
            pks = [c["name"] for c in columns if c["primary_key"]]
        schema[name] = {
            "columns": columns,
            "primary_key": pks,
            "unique": uniques,
            "checks": checks,
        }

    for m in UNIQUE_INDEX_RE.finditer(sql):
        table, cols_text = m.group("table"), m.group("cols")
        cols = [c.strip().strip('"') for c in cols_text.split(",")]
        if table not in schema:
            continue
        if not all(re.fullmatch(r"\w+", c) for c in cols):
            continue  # expression index (e.g. lower(trim(username))); noted separately
        if cols not in schema[table]["unique"]:
            schema[table]["unique"].append(cols)

    declared = set(re.findall(r'CREATE TABLE public\."([^"]+)"', sql))
    if declared != set(schema):
        raise ValueError(f'parser coverage mismatch: missing {sorted(declared - set(schema))}, '
                         f'extra {sorted(set(schema) - declared)}')
    empty = sorted(k for k, v in schema.items() if not v["columns"])
    if empty:
        raise ValueError(f'tables with no parsed columns: {empty}')

    payload = {
        "source": SCHEMA_SQL.name,
        "table_count": len(schema),
        "column_count": sum(len(t["columns"]) for t in schema.values()),
        "tables": schema,
    }
    OUT.write_text(json.dumps(payload, indent=1, sort_keys=True), encoding="utf-8")
    print(f"wrote {OUT.name} :: {payload['table_count']} tables, "
          f"{payload['column_count']} columns")
    return 0


if __name__ == "__main__":
    sys.exit(main())
