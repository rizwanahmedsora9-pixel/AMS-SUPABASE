# Legacy import — Step 1: inspect (read-only)

A small desktop tool (Python + tkinter) that reads your **old SQLite data** and produces a
report proving what is inside it — before anything is sent to Supabase.

**This step cannot damage your data.** It opens every database read-only, never writes to them,
and does not connect to Supabase at all.

---

## Why this exists

Your old data is the only copy. The goal is: **every table, row, character and word must arrive
in Supabase, and anything that cannot arrive must be reported — never silently dropped.**

Before importing, we need facts about the old file: which tables it has, how many rows, which
columns the new schema does not have, which text is longer than the new column allows, which
names would collide with rows already in Supabase. That is what this tool measures.

---

## How to run it (Windows)

1. Install Python 3 if you don't have it: <https://www.python.org/downloads/windows/>
   During setup **tick “Add python.exe to PATH”**. (tkinter is included in that installer.)
2. Double-click **`Run Self-Test.bat`** first.
   It runs the tool against a fake database and should print `PASS`. If it says Python was not
   found, install Python as above.
3. Double-click **`Run Legacy Import Tool.bat`**.
4. **Main old database:** choose your real file, e.g. `ahmed_cement_v44_fresh.db`.
5. **Tracking database:** click **Find beside main**. Your Tasker / Payment Promises / Client
   Follow Up data lives in a separate `ams_tracking.db` — if that file sits next to the main one
   it will be picked up automatically. *If it isn't found, tell me before importing: those notes
   and promises are your words too.*
6. **Report folder:** leave the default (your user folder → `ams_import_report`).
7. Press **Inspect (read-only)** and wait. 200,000 rows take a few seconds; a large database may
   take a few minutes.
8. When it finishes: the **Tables** tab shows every table with rows / characters / words, and the
   **Problems & decisions** tab lists everything that needs a human decision. Click any line to
   read the explanation underneath.

Close the AMS app first if it is running, so nothing is mid-write.


---

## Step 1b: check the Supabase destination (read-only)

The **“Supabase target (read-only)”** tab answers three questions before anything is written:

1. **Is it really empty?** Every table is counted. Your notes say the old settings/users rows were
   deleted by hand — this proves it, table by table, instead of trusting memory.
2. **Will the id counters collide?** Deleting rows by hand does **not** reset Postgres identity
   counters, and inserting old rows with explicit ids leaves the counter behind. Both directions
   are reported (`IDENTITY_SEQUENCE_AHEAD` / `IDENTITY_SEQUENCE_BEHIND`), because
   `IDENTITY_SEQUENCE_BEHIND` means the next new bill would fail with a duplicate key.
3. **Does the live schema match `supabase_schema.sql`?** Missing tables/columns are listed, plus
   which tables this database user may actually insert into (and whether Row Level Security is on).

Paste the connection string from **Supabase → Project Settings → Database → Connection string →
URI**, and prefer the **Session pooler (port 5432)**; the transaction pooler (6543) cannot hold an
import inside one transaction.

The string stays on your PC. It is never written into any report. It is only saved to
`dburl.local.txt` if you tick **remember on this PC** (that file is git-ignored — never commit it).

Headless equivalent:

```
python ams_legacy_import.py --check-target "postgresql://postgres:PASSWORD@host:5432/postgres" --out "C:\path\report"
```

It writes `target_report.json` and `target_summary.txt`. The driver is needed only for this tab:

```
python -m pip install psycopg2-binary
```

The verdict decides the import strategy:

- **empty** → restore with your **original IDs**, so bill numbers, links and ledgers stay identical.
- **already has data** → merge: nothing is overwritten, old rows whose id is taken get a new id and
  the old→new link is recorded, bill numbers stay as typed.

---

## What the report contains

Four files in the report folder:

| File | What it is |
|------|------------|
| `summary.txt` | Human summary: file fingerprints, row/character/word totals, biggest tables, problem counts |
| `inspection_report.json` | Full machine report, including per-table content fingerprints. **This is the proof used later to verify the import** |
| `tables.csv` | One line per table: rows, columns, primary key, characters, words, fingerprint |
| `issues.csv` | One line per problem: severity, table, column, kind, row count, explanation |

### Severity meanings

- **TEXT-LOSS RISK** — text would be truncated or cannot be stored as text (e.g. a 720-character
  note in a `VARCHAR(500)` column, or bytes that are not valid UTF-8). These are exactly the
  “single word” cases.
- **INSERT WILL FAIL** — rows break a NOT NULL / UNIQUE / CHECK / foreign-key rule. They are still
  preserved in the raw mirror; they just cannot go straight into the app table unchanged.
- **NEEDS DECISION** — the data has no automatic home (unmatched table or column, blob files, a
  table with no primary key). A person must choose how to keep it.
- **INFO** — preserved exactly, listed only so nothing is invisible (edge whitespace, empty
  strings, columns the new schema added).

---

## Why nothing can be lost

1. **Fingerprints.** Every table gets a SHA-256 over all of its cells in canonical form (NULLs,
   numbers, whitespace, Urdu/Arabic text, emoji, even invalid bytes encoded explicitly). After the
   import we recompute the same fingerprint inside Supabase and compare. Same fingerprint = same
   content, table by table.
2. **Word census.** Total characters and words are counted, so “not a single word missing” becomes
   a number you can check, not a promise.
3. **Raw mirror (next step).** Every row will also be copied into a `legacy_import` schema in
   Supabase as exact JSON — including columns and tables the new app has no place for. That copy
   is the safety net even if a mapping turns out wrong.
4. **No silent fixes.** The tool never “cleans” names, never trims spaces, never drops a column
   because it did not understand it. Problems are reported and kept.

---

## What to send back

Send me the whole report folder (or at least `summary.txt`, `tables.csv` and `issues.csv`).
`inspection_report.json` is the most useful one — it is what the verification step will compare
against.

If the issues list contains weird columns, tick **“Include 3 sample rows per table in the report”**
and re-run, so I can see real examples. Only do that if you are comfortable sending sample rows;
otherwise skip it and I will ask you about specific columns by name.

**Never send your Supabase password or connection string in chat.** In the next step the tool will
ask for it on your machine and keep it there.

---

## Self-test / command line

```
Run Self-Test.bat                                        # proves the tool works here
python ams_legacy_import.py --selftest                    # same, from a terminal
python ams_legacy_import.py --inspect "C:\path\old.db" --out "C:\path\report"
python ams_legacy_import.py --inspect "C:\path\old.db" --tracking "C:\path\ams_tracking.db" --out "C:\path\report"
```

Exit code `0` on success, `2` when the file cannot be opened (with the reason printed).

---

## Files here

| File | Purpose |
|------|---------|
| `ams_legacy_import.py` | The tool. Step 1 implementation; steps 2 (import) and 3 (verify) are planned in the same file |
| `supabase_schema_expected.json` | The target schema, extracted from `supabase_schema.sql` (100 tables, 1,333 columns) so the tool can compare without a database connection |
| `build_expected_schema.py` | Developer script that regenerates the JSON after any schema change |
| `Run Legacy Import Tool.bat` | Windows launcher |
| `Run Self-Test.bat` | Windows launcher for the self-test |
| `dburl.local.txt` | Optional, created only if you tick “remember on this PC”. Contains your connection string — **never commit or share this file** |
