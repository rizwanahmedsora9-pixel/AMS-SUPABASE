-- Fix: "there is no unique or exclusion constraint matching the
-- ON CONFLICT specification" when saving a sale (SQLSTATE 42P10).
--
-- Cause: the live bill_counter table was created from the SQLAlchemy model,
-- which had only a plain index on namespace. PostgreSQL refuses the
-- allocator's INSERT ... ON CONFLICT (namespace) without a unique constraint,
-- so every save needing an auto bill number rolled back. Business data is
-- intact -- the failure happened before the document row was inserted.
--
-- Execute in the Supabase SQL Editor. Take a backup first and stop app
-- writers while it runs. Safe to run more than once: it normalizes blank
-- namespaces, folds any duplicate counter rows (keeping the lowest id and
-- the MAX(count) per namespace, so no issued bill number can be reused),
-- then adds the missing unique index. This is the same index the app's
-- reviewed postgres migration 0002_bill_counter_namespace_unique_index
-- creates; running this script first makes that approval a no-op.
--
-- Note: current app code no longer requires this index to save documents
-- (billing.get_next_bill_no works without it). Running this script is the
-- permanent database-level fix; it is not urgent once the fixed code is
-- deployed.

BEGIN;

-- 1. Normalize namespaces (NULL/blank -> 'GEN', otherwise upper(trim(...))).
UPDATE public."bill_counter"
SET namespace = CASE
        WHEN btrim(coalesce(namespace, '')) = '' THEN 'GEN'
        ELSE upper(btrim(namespace))
    END;

-- 2. Fold the maximum count of each namespace into its lowest-id row.
UPDATE public."bill_counter" AS c
SET count = s.max_count
FROM (
    SELECT namespace, MIN(id) AS keep_id, MAX(count) AS max_count
    FROM public."bill_counter"
    GROUP BY namespace
) AS s
WHERE c.id = s.keep_id;

-- 3. Delete the remaining duplicate rows.
DELETE FROM public."bill_counter" AS c
USING (
    SELECT namespace, MIN(id) AS keep_id
    FROM public."bill_counter"
    GROUP BY namespace
) AS s
WHERE c.namespace = s.namespace AND c.id <> s.keep_id;

-- 4. Add the missing unique index.
CREATE UNIQUE INDEX IF NOT EXISTS uq_bill_counter_namespace
    ON public."bill_counter" (namespace);

COMMIT;

-- Verify: this must return zero rows (no namespace left duplicated).
SELECT namespace, count(*) AS rows_per_namespace
FROM public."bill_counter"
GROUP BY namespace
HAVING count(*) > 1;
