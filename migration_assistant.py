#!/usr/bin/env python3
"""Guided staging migration. No schema or source-data changes are automated."""
import os
from pathlib import Path

from dotenv import load_dotenv

from migrate_sqlite_to_supabase import check_direct_target, direct_postgres_import


def main():
    root = Path(__file__).resolve().parent
    load_dotenv(root / '.env', override=False)
    primary = root / 'back' / 'ahmed_cement_v44_fresh.db'
    tracking = root / 'back' / 'ams_tracking.db'
    for path in (primary, tracking):
        if not path.is_file():
            print(f'Missing backup: {path.name} in the back folder.')
            return 1
    url = os.environ.get('DATABASE_URL')
    if not url:
        print('DATABASE_URL is missing from the environment or .env file.')
        return 1
    print('Checking both backups and the destination without changing data...')
    try:
        issues = check_direct_target(primary, tracking, url)
        if issues:
            print('No import was attempted. Resolve the issues above before continuing.')
            return 1
        print('\nThe destination passed basic checks, not a full integrity or security review.')
        print('This will copy real records and user accounts into the configured database.')
        print('Use ONLY a disposable staging project with restricted access and all writers stopped.')
        print('Database sequence values can change even if an import fails.')
        if input('Type IMPORT to proceed, or press Enter to stop: ').strip() != 'IMPORT':
            print('Stopped; no import was attempted.')
            return 0
        direct_postgres_import(primary, tracking, url)
        print('Do not use for business until counts, constraints and financial totals are reconciled.')
        return 0
    except Exception as error:
        # Driver messages can contain URLs, parameters or row contents. Do not
        # expose those to the terminal or to users asking for troubleshooting.
        print(f'Migration stopped ({type(error).__name__}). Do not retry or clear tables yet.')
        code = getattr(error, 'pgcode', None)
        diagnostic = getattr(error, 'diag', None)
        if code:
            print(f'Database error code: {code}')
        if diagnostic:
            for label, attribute in (('Schema', 'schema_name'), ('Table', 'table_name'),
                                     ('Column', 'column_name'), ('Constraint', 'constraint_name')):
                value = getattr(diagnostic, attribute, None)
                if value:
                    print(f'{label}: {value}')
        print('No source files were modified. Target sequence values may have changed.')
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
