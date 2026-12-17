#!/usr/bin/env python3
"""Generate a static source/SQLite catalog inventory without reading row data."""
import ast
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXCLUDE = {'.git', '.venv', 'venv', 'node_modules', '__pycache__', 'instance'}
PATTERN = re.compile(r'\b(?:SELECT|INSERT|UPDATE|DELETE|CREATE\s+TABLE|ALTER\s+TABLE|PRAGMA|JOIN|GROUP\s+BY|BEGIN)\b', re.I)
METHODS = {'execute', 'executemany', 'executescript', 'query', 'join', 'outerjoin', 'group_by', 'commit', 'rollback', 'connect'}


def audit_source():
    lines = []
    for path in sorted(ROOT.rglob('*.py')):
        if EXCLUDE.intersection(path.parts):
            continue
        try:
            tree = ast.parse(path.read_text(encoding='utf-8'))
        except (SyntaxError, UnicodeDecodeError):
            lines.append(f'- `{path.relative_to(ROOT)}`: could not parse; manual review required')
            continue
        parents = {}
        for node in ast.walk(tree):
            for child in ast.iter_child_nodes(node):
                parents[child] = node
        hits = {}
        for node in ast.walk(tree):
            reasons = []
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                if node.func.attr in METHODS:
                    reasons.append(node.func.attr + '()')
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and PATTERN.search(node.value):
                reasons.append('SQL-like string')
            if isinstance(node, ast.Attribute) and node.attr == 'query':
                reasons.append('.query')
            if not reasons:
                continue
            parent = node
            while parent in parents and not isinstance(parent, (ast.FunctionDef, ast.AsyncFunctionDef)):
                parent = parents[parent]
            name = parent.name if isinstance(parent, (ast.FunctionDef, ast.AsyncFunctionDef)) else '<module/class>'
            hits.setdefault(name, []).append((node.lineno, ', '.join(reasons)))
        if hits:
            lines.append(f'### `{path.relative_to(ROOT)}`')
            for name, values in sorted(hits.items()):
                lines.append(f'- `{name}`: ' + '; '.join(f'{line} ({why})' for line, why in sorted(set(values))))
    return lines


def main():
    if len(sys.argv) != 2:
        raise SystemExit('Usage: python tools/supabase_audit.py PATH_TO_SQLITE > audit.md')
    uri = Path(sys.argv[1]).resolve().as_uri() + '?mode=ro'
    with sqlite3.connect(uri, uri=True) as db:
        tables = db.execute("SELECT name, sql FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()
        print('# Supabase migration — detailed audit\n')
        print('Static heuristic: includes false positives and cannot discover all dynamic SQL, aliases or ORM relationships. Review manually. Catalog describes the supplied snapshot, not necessarily the live schema. No row data is included.\n')
        print('## Snapshot schema\n')
        for name, ddl in tables:
            quoted = '"' + name.replace('"', '""') + '"'
            print(f'### `{name}`\n\n| Column | SQLite type | Nullable | PK order | Default |\n|---|---|---|---|---|')
            for _, col, typ, notnull, default, pk in db.execute(f'PRAGMA table_info({quoted})'):
                print(f'| `{col}` | `{typ}` | {"no" if notnull or pk else "yes"} | {pk or "—"} | `{default}` |')
            print('\nForeign keys:')
            fks = db.execute(f'PRAGMA foreign_key_list({quoted})').fetchall()
            if not fks: print('- None declared')
            for fk in fks:
                print(f'- `{fk[3]}` → `{fk[2]}.{fk[4]}` (group {fk[0]}, position {fk[1]}, update {fk[5]}, delete {fk[6]})')
            print('\nSQLite DDL:')
            print('```sql\n' + (ddl or '') + ';\n```\n')
    print('## Source locations\n')
    print('\n'.join(audit_source()))


if __name__ == '__main__':
    main()
