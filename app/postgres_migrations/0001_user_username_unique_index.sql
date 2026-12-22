-- CHG-0085: one account per username (case/space-insensitive) on PostgreSQL.
-- Login already resolves any legacy duplicate rows defensively (active
-- twin first); this index stops new duplicates -- including manual
-- Supabase table-editor inserts -- at the database level.
CREATE UNIQUE INDEX IF NOT EXISTS ix_user_username_lower_trim_unique ON public."user" ((lower(trim(username))));
