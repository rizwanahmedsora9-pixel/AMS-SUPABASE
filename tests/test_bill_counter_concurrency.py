"""ISSUE-AMS-DB-006 — bill_counter concurrency-safe allocation.

Reproduction first (mandate step 7), run on a throwaway copy of the production
snapshot before this fix existed (see STEP7_BILL_COUNTER_2026-12-16.md):

* ``blueprints.accounts.extra.get_next_bill_no`` (read-then-write, no write
  lock before the read) under 8-way concurrency: **67 of 80 allocations were
  duplicates** (``SB-SL-1973`` issued eight times).
* ``app.services.billing.get_next_bill_no`` (atomic, write-lock-first):
  80/80 unique — but it inserted a **new bill_counter row per allocation**
  because the table had no unique index, so ``INSERT OR IGNORE`` never ignored
  and every allocation's ``UPDATE ... WHERE namespace`` rewrote all 972 rows.

The fix under test:

1. the accounts-package shadow delegates to the atomic allocator and the
   package-local read-then-write stack is gone;
2. concurrent allocation issues unique bill numbers and keeps exactly one
   counter row per namespace;
3. ``_ensure_bill_counter_single_row`` collapses duplicates keeping MAX(count)
   (counters only move forward — no issued bill number can be reissued),
   creates the unique index, and is idempotent;
4. the allocator floors at the highest issued sequence + 1.

Run:  python -m pytest tests/test_bill_counter_concurrency.py -q
"""
from __future__ import annotations

import inspect
import threading

import pytest
from sqlalchemy import text

from app import create_app, db
from app.services.billing import AUTO_BILL_NAMESPACES, get_next_bill_no
from app.services.schema import _ensure_bill_counter_single_row
from models import DirectSale

ADMIN = "BillCounterAdmin"
PW = "bill-counter-test-pw"
NS = AUTO_BILL_NAMESPACES["DIRECT_SALE"]  # 'SL'


@pytest.fixture
def desk(tmp_path, monkeypatch):
    """Fresh app + empty database (pattern shared with the other route tests)."""
    monkeypatch.setenv("APP_DB_PATH", str(tmp_path / "bill_counter.db"))
    monkeypatch.setenv("AMS_SCHEMA_VERSION", "v44")
    monkeypatch.setenv("DB_HEALTH_SNAPSHOT_PATH", str(tmp_path / "health.json"))
    monkeypatch.setenv("SECRET_KEY", "bill-counter-test")
    monkeypatch.setenv("DEFAULT_ADMIN_USER", ADMIN)
    monkeypatch.setenv("DEFAULT_ADMIN_PASSWORD", PW)
    app = create_app({
        "TESTING": True,
        "INSTANCE_PATH": tmp_path / "instance",
        "ENABLE_BACKGROUND_WORKERS": False,
        "DAILY_BACKUP_SCHEDULER": False,
        "SESSION_COOKIE_SECURE": False,
    })
    assert not app.config.get("AMS_BOOTSTRAP_ERROR")
    yield app


def _counter_rows(app, ns=NS):
    with app.app_context():
        return db.session.execute(
            text("SELECT namespace, count FROM bill_counter WHERE namespace = :ns"),
            {"ns": ns},
        ).fetchall()


def test_accounts_shadow_delegates_to_atomic_allocator(desk):
    """The racy package-local allocator is gone; the name delegates to billing."""
    import blueprints.accounts.extra as extra
    import blueprints.accounts.helpers as helpers

    src = inspect.getsource(extra.get_next_bill_no)
    assert "app.services.billing" in src, "accounts must delegate to the atomic allocator"
    # The read-then-write stack that reproduced 67/80 duplicates is removed.
    assert not hasattr(helpers, "_get_or_create_bill_counter")
    assert not hasattr(helpers, "_sync_bill_counter_with_db")
    assert not hasattr(helpers, "_max_existing_seq_for_namespace")


def test_concurrent_allocation_unique_and_single_counter_row(desk):
    """N threads x M allocations -> unique bill numbers, exactly 1 counter row."""
    with desk.app_context():
        _ensure_bill_counter_single_row()  # unique index in place (fresh DB: no-op delete)

    n_threads, n_each = 4, 5
    results = [[] for _ in range(n_threads)]
    errors = []
    barrier = threading.Barrier(n_threads)

    def worker(i):
        try:
            barrier.wait(timeout=10)
            for _ in range(n_each):
                with desk.app_context():
                    no = get_next_bill_no(NS)
                    db.session.commit()
                    results[i].append(no)
        except Exception as e:  # noqa: BLE001 — surfaced via assertion below
            errors.append(f"t{i}: {type(e).__name__}: {e}")

    ts = [threading.Thread(target=worker, args=(i,)) for i in range(n_threads)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()

    assert not errors, errors
    flat = [x for r in results for x in r]
    assert len(flat) == n_threads * n_each
    assert len(set(flat)) == len(flat), f"duplicate bill numbers: {sorted(flat)}"
    assert all(no.startswith(f"SB-{NS}-") for no in flat), flat[:3]
    # INSERT OR IGNORE now really ignores: still one row per namespace.
    assert len(_counter_rows(desk)) == 1


def test_ensure_dedupes_keeping_max_count_and_is_idempotent(desk):
    with desk.app_context():
        db.session.execute(text(
            "INSERT INTO bill_counter (namespace, count) VALUES "
            "(:ns, 1000), (:ns, 1750), (:ns, 1200), ('ZZ', 1300)"
        ), {"ns": NS})
        db.session.commit()
        assert len(_counter_rows(desk)) == 3

        _ensure_bill_counter_single_row()
        rows = _counter_rows(desk)
        assert len(rows) == 1, rows
        assert int(rows[0][1]) == 1750, "survivor must keep MAX(count) — never move a counter down"
        zz = db.session.execute(
            text("SELECT count FROM bill_counter WHERE namespace = 'ZZ'")
        ).fetchall()
        assert len(zz) == 1 and int(zz[0][0]) == 1300, "other namespaces untouched"

        # unique index exists
        idx = db.session.execute(text("PRAGMA index_list('bill_counter')")).fetchall()
        names = {r[1] for r in idx}
        assert "uq_bill_counter_namespace" in names, names

        # idempotent: second run changes nothing
        _ensure_bill_counter_single_row()
        assert len(_counter_rows(desk)) == 1
        assert int(_counter_rows(desk)[0][1]) == 1750


def test_allocator_never_reissues_an_existing_bill(desk):
    """Counter floors at highest-issued + 1 even when the stored count is stale."""
    with desk.app_context():
        _ensure_bill_counter_single_row()
        db.session.execute(text(
            "INSERT INTO bill_counter (namespace, count) VALUES (:ns, 1000)"
        ), {"ns": NS})
        # An already-issued bill number lives on a committed sale.
        sale = DirectSale(auto_bill_no=f"SB-{NS}-1500", client_name="Floor Test")
        db.session.add(sale)
        db.session.commit()

        no = get_next_bill_no(NS)
        db.session.commit()

    assert no == f"SB-{NS}-1501", f"must floor at max issued + 1, got {no}"
    # and the existing bill is untouched
    with desk.app_context():
        still = db.session.execute(
            text("SELECT auto_bill_no FROM direct_sale WHERE client_name = 'Floor Test'")
        ).scalar()
    assert still == f"SB-{NS}-1500"
