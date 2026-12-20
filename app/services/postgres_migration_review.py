"""Versioned PostgreSQL migrations: reviewed manifests and transactional execution.

Migration files are trusted application code, not user uploads. Only a narrow
set of truly additive DDL runs without approval. Other supported DDL requires an
admin confirmation tied to the migration's ID and exact checksum.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

from pglast import ast, enums, parse_sql
from pglast.stream import RawStream
from sqlalchemy import text

MIGRATIONS_DIR = Path(__file__).resolve().parents[1] / 'postgres_migrations'
_ID = re.compile(r'^[0-9]{4}_[a-z0-9_]+$')
_HASH = re.compile(r'^[0-9a-f]{64}$')
_SCHEMAS = {'public', 'tracking'}
_ALLOWED_TYPES = {'int2', 'int4', 'int8', 'smallint', 'integer', 'bigint',
                  'text', 'varchar', 'bool', 'boolean', 'numeric', 'date',
                  'timestamp', 'timestamptz', 'float4', 'float8', 'uuid',
                  'serial', 'bigserial', 'smallserial'}


class MigrationReviewError(ValueError):
    """A migration or its history cannot safely be applied."""


@dataclass(frozen=True)
class Migration:
    id: str
    description: str
    risk: str
    checksum: str
    filename: str
    sql: str


def _schema_relation(relation):
    if (not isinstance(relation, ast.RangeVar) or relation.schemaname not in _SCHEMAS
            or not relation.relname or relation.relpersistence != 'p'):
        raise MigrationReviewError('Migration tables must use the public or tracking schema.')
    return relation.schemaname, relation.relname


def _safe_column(column, *, new_table):
    if not isinstance(column, ast.ColumnDef) or not column.colname or column.raw_default is not None:
        return False
    typename = column.typeName
    if typename is None or typename.setof or typename.pct_type or typename.arrayBounds:
        return False
    names = [part.sval for part in typename.names or () if isinstance(part, ast.String)]
    if len(names) == 2 and names[0] == 'pg_catalog':
        names = names[1:]
    if len(names) != 1 or names[0] not in _ALLOWED_TYPES:
        return False
    if not new_table and names[0] in ('serial', 'bigserial', 'smallserial'):
        return False
    if any(not isinstance(mod, ast.A_Const) or not isinstance(mod.val, ast.Integer) for mod in typename.typmods or ()):
        return False
    if column.identity not in ('\x00', None) or column.generated not in ('\x00', None):
        return False
    allowed = {enums.ConstrType.CONSTR_NOTNULL, enums.ConstrType.CONSTR_PRIMARY,
               enums.ConstrType.CONSTR_UNIQUE} if new_table else set()
    return not (column.is_not_null and not new_table) and all(
        isinstance(constraint, ast.Constraint) and constraint.contype in allowed
        for constraint in column.constraints or ()
    )


def validate_sql(sql, risk):
    """Validate supported transactional DDL. No arbitrary SQL or SQL uploads."""
    try:
        parsed = parse_sql(sql)
    except Exception as exc:
        raise MigrationReviewError('Migration SQL is invalid.') from exc
    if not parsed:
        raise MigrationReviewError('Migration SQL is empty.')
    for raw in parsed:
        stmt = raw.stmt
        if isinstance(stmt, ast.CreateStmt):
            _schema_relation(stmt.relation)
            if (stmt.if_not_exists or stmt.inhRelations or stmt.partspec or stmt.partbound
                    or stmt.ofTypename or stmt.accessMethod or stmt.options):
                raise MigrationReviewError('Unsupported CREATE TABLE options.')
            if risk == 'additive':
                for element in stmt.tableElts or ():
                    if isinstance(element, ast.ColumnDef) and _safe_column(element, new_table=True):
                        continue
                    if isinstance(element, ast.Constraint) and element.contype in {
                            enums.ConstrType.CONSTR_PRIMARY, enums.ConstrType.CONSTR_UNIQUE}:
                        continue
                    raise MigrationReviewError('Automatic CREATE TABLE contains an unsupported constraint or column.')
        elif isinstance(stmt, ast.AlterTableStmt):
            schema, name = _schema_relation(stmt.relation)
            if risk == 'approval_required' and schema == 'public' and name == 'user':
                raise MigrationReviewError('Changes to user accounts are not supported by this updater.')
            if risk == 'additive' and any(
                command.subtype != enums.AlterTableType.AT_AddColumn
                or not _safe_column(command.def_, new_table=False)
                or command.missing_ok for command in stmt.cmds or ()
            ):
                raise MigrationReviewError('Automatic ALTER TABLE can only add nullable columns without defaults.')
        elif isinstance(stmt, ast.DropStmt) and risk == 'approval_required':
            if stmt.removeType not in (enums.ObjectType.OBJECT_TABLE, enums.ObjectType.OBJECT_INDEX):
                raise MigrationReviewError('Only table or index drops are supported.')
            if stmt.behavior == enums.DropBehavior.DROP_CASCADE:
                raise MigrationReviewError('DROP CASCADE is not supported.')
            for obj in stmt.objects or ():
                names = [part.sval for part in obj if isinstance(part, ast.String)]
                if len(names) != 2 or names[0] not in _SCHEMAS or names[1] == 'user':
                    raise MigrationReviewError('Drop target must be a named application table or index.')
        elif isinstance(stmt, ast.IndexStmt) and risk == 'approval_required':
            _schema_relation(stmt.relation)
            if stmt.concurrent:
                raise MigrationReviewError('Concurrent indexes cannot run transactionally.')
        elif isinstance(stmt, ast.RenameStmt) and risk == 'approval_required':
            schema, name = _schema_relation(stmt.relation)
            if schema == 'public' and (name == 'user' or stmt.newname == 'user'):
                raise MigrationReviewError('Changes to user accounts are not supported by this updater.')
        else:
            raise MigrationReviewError('Unsupported migration statement; only reviewed transactional DDL is allowed.')
    return parsed


def load_manifest(directory=None):
    """Load ordered migration registry and verify SQL bytes and safety policy."""
    directory = Path(directory or MIGRATIONS_DIR)
    try:
        entries = json.loads((directory / 'manifest.json').read_text(encoding='utf-8'))
    except (OSError, UnicodeError, ValueError) as exc:
        raise MigrationReviewError('Migration manifest cannot be read.') from exc
    if not isinstance(entries, list):
        raise MigrationReviewError('Migration manifest must contain a list.')
    result = []
    for item in entries:
        if not isinstance(item, dict) or set(item) != {'id', 'description', 'risk', 'checksum', 'filename'}:
            raise MigrationReviewError('Invalid migration manifest entry.')
        mid, description, risk, checksum, filename = (item[k] for k in ('id', 'description', 'risk', 'checksum', 'filename'))
        if (not isinstance(mid, str) or not _ID.fullmatch(mid)
                or not isinstance(description, str) or not description.strip() or len(description) > 300
                or risk not in ('additive', 'approval_required')
                or not isinstance(checksum, str) or not _HASH.fullmatch(checksum)
                or filename != mid + '.sql'):
            raise MigrationReviewError('Invalid migration metadata.')
        try:
            path = (directory / filename).resolve(strict=True)
            if path.parent != directory.resolve():
                raise MigrationReviewError('Migration file must stay in the migrations directory.')
            content = path.read_bytes()
            sql = content.decode('utf-8')
        except (OSError, UnicodeError) as exc:
            raise MigrationReviewError('Migration file cannot be read.') from exc
        if hashlib.sha256(content).hexdigest() != checksum:
            raise MigrationReviewError('Migration file checksum does not match the manifest.')
        validate_sql(sql, risk)
        result.append(Migration(mid, description.strip(), risk, checksum, filename, sql))
    ids = [item.id for item in result]
    if ids != sorted(set(ids)) or len({m.id[:4] for m in result}) != len(result):
        raise MigrationReviewError('Migration identifiers must be unique and ordered.')
    return result


def review_history(connection, migrations):
    if connection.dialect.name != 'postgresql':
        raise MigrationReviewError('PostgreSQL is required.')
    table = connection.execute(text("SELECT EXISTS (SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = 'ams_migration' AND c.relname = 'history' AND c.relkind = 'r')")).scalar_one()
    if not table:
        return {'state': 'uninitialized', 'migrations': migrations, 'pending': migrations}
    rows = connection.execute(text('SELECT migration_id, checksum, risk FROM ams_migration.history ORDER BY migration_id')).all()
    applied = [(row[0], row[1], row[2]) for row in rows]
    expected = [(m.id, m.checksum, m.risk) for m in migrations]
    if applied != expected[:len(applied)]:
        raise MigrationReviewError('Migration history does not match the reviewed manifest.')
    return {'state': 'recorded', 'migrations': migrations, 'pending': migrations[len(applied):]}


def secure_table(connection, schema, name):
    """Make a freshly created table private: RLS on, no Supabase-role access.

    Shared by the migration gate and the startup check's automatic creation
    of missing tables — a new table must never be readable by ``anon`` or
    ``authenticated`` before an administrator reviews it.
    """
    quote = connection.dialect.identifier_preparer.quote
    table = f'{quote(schema)}.{quote(name)}'
    connection.exec_driver_sql(f'ALTER TABLE {table} ENABLE ROW LEVEL SECURITY')
    connection.exec_driver_sql(f'REVOKE ALL ON TABLE {table} FROM PUBLIC')
    roles = connection.execute(text("SELECT rolname FROM pg_roles WHERE rolname IN ('anon', 'authenticated')")).scalars().all()
    for role in roles:
        connection.exec_driver_sql(f'REVOKE ALL ON TABLE {table} FROM {quote(role)}')
    # SERIAL / identity sequences can inherit Supabase default grants too.
    sequences = connection.execute(text("""
        SELECT seq_ns.nspname, seq.relname
        FROM pg_class seq
        JOIN pg_namespace seq_ns ON seq_ns.oid = seq.relnamespace
        JOIN pg_depend dep ON dep.objid = seq.oid AND dep.deptype IN ('a', 'i')
        JOIN pg_class tbl ON tbl.oid = dep.refobjid
        JOIN pg_namespace tbl_ns ON tbl_ns.oid = tbl.relnamespace
        WHERE seq.relkind = 'S' AND tbl_ns.nspname = :schema AND tbl.relname = :name
    """), {'schema': schema, 'name': name}).all()
    for seq_schema, seq_name in sequences:
        sequence = f'{quote(seq_schema)}.{quote(seq_name)}'
        connection.exec_driver_sql(f'REVOKE ALL ON SEQUENCE {sequence} FROM PUBLIC')
        for role in roles:
            connection.exec_driver_sql(f'REVOKE ALL ON SEQUENCE {sequence} FROM {quote(role)}')


def _secure_new_table(connection, relation):
    """Secure a table referenced by a migration's AST relation node."""
    schema, name = _schema_relation(relation)
    secure_table(connection, schema, name)


def apply_pending(engine, *, approval=None):
    """Apply safe changes and optionally one precisely approved DDL, atomically.

    approval is (migration_id, checksum, administrator name), matched again
    after obtaining the cross-process transaction lock. Never infer schema diffs.
    """
    migrations = load_manifest()
    with engine.begin() as connection:
        if connection.dialect.name != 'postgresql':
            raise MigrationReviewError('PostgreSQL is required.')
        connection.exec_driver_sql("SET LOCAL lock_timeout = '8s'")
        connection.exec_driver_sql("SELECT pg_advisory_xact_lock(hashtext('ams_postgres_schema_migrations'))")
        # The separate schema is technical migration history, not business data;
        # online business resets touch only public and tracking.
        status = review_history(connection, migrations)
        if status['state'] == 'uninitialized':
            if connection.execute(text("SELECT to_regnamespace('ams_migration')")).scalar_one() is not None:
                raise MigrationReviewError('Migration metadata schema exists without its history table.')
            connection.exec_driver_sql('CREATE SCHEMA ams_migration')
            connection.exec_driver_sql('CREATE TABLE ams_migration.history ('
                                       'migration_id text PRIMARY KEY, checksum text NOT NULL, '
                                       'risk text NOT NULL, approved_by text, '
                                       'applied_at timestamptz NOT NULL DEFAULT now())')
            connection.exec_driver_sql('ALTER TABLE ams_migration.history ENABLE ROW LEVEL SECURITY')
            connection.exec_driver_sql('REVOKE ALL ON SCHEMA ams_migration FROM PUBLIC')
            connection.exec_driver_sql('REVOKE ALL ON TABLE ams_migration.history FROM PUBLIC')
            roles = connection.execute(text("SELECT rolname FROM pg_roles WHERE rolname IN ('anon', 'authenticated')")).scalars().all()
            quote = connection.dialect.identifier_preparer.quote
            for role in roles:
                connection.exec_driver_sql(f'REVOKE ALL ON SCHEMA ams_migration FROM {quote(role)}')
                connection.exec_driver_sql(f'REVOKE ALL ON TABLE ams_migration.history FROM {quote(role)}')
            status = review_history(connection, migrations)
        pending = status['pending']
        if approval and (not pending or pending[0].risk != 'approval_required'
                         or (pending[0].id, pending[0].checksum) != tuple(approval[:2])):
            raise MigrationReviewError('The update changed or was already applied. Reload the page.')
        for migration in pending:
            approved_by = None
            if migration.risk == 'approval_required':
                if not approval:
                    break
                approved_by = approval[2]
                approval = None  # approval authorizes precisely one migration
            for raw in validate_sql(migration.sql, migration.risk):
                statement = RawStream()(raw.stmt)
                connection.exec_driver_sql(statement, execution_options={'no_parameters': True})
                if isinstance(raw.stmt, ast.CreateStmt):
                    _secure_new_table(connection, raw.stmt.relation)
            connection.execute(text('INSERT INTO ams_migration.history '
                                    '(migration_id, checksum, risk, approved_by) '
                                    'VALUES (:id, :checksum, :risk, :approved_by)'),
                               {'id': migration.id, 'checksum': migration.checksum,
                                'risk': migration.risk, 'approved_by': approved_by})
        return review_history(connection, migrations)


def check_for_updates(engine):
    """Fast read-only check; obtain the migration lock only when work is needed."""
    migrations = load_manifest()
    with engine.connect() as connection:
        status = review_history(connection, migrations)
    pending = status['pending']
    if status['state'] == 'uninitialized' or (pending and pending[0].risk == 'additive'):
        return apply_pending(engine)
    return status
