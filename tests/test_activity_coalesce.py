"""ISSUE-AMS-DB-007 — coalesce duplicate activity_event rows for one entity per request.

Reproduction first (mandate step 8), on a throwaway copy with the pre-fix code:

* one Material edited across 3 flushes in a single request produced
  **3 rows** — ``create:Material`` + two ``update:Material`` rows for the same
  entity (intermediate states of the same field), exactly the pattern the
  forensic report measured as "3 rows within 3 µs for one PendingBill edit";
* a second entity flushed in the same request produced its own row
  (multi-entity control — must be preserved).

The fix coalesces repeats of the SAME (kind, entity instance) within one
request buffer, merging changed-field lists (first ``before``, last ``after``)
so nothing about the change is lost — while every distinct entity keeps its
own row. Cross-request repeats (user saves twice) are untouched: the buffer
lives for exactly one request.

Run:  python -m pytest tests/test_activity_coalesce.py -q
"""
from __future__ import annotations

import json

import pytest
from sqlalchemy import text

from app import create_app, db
from models import Client, Material

ADMIN = "ActivityCoalesceAdmin"
PW = "activity-coalesce-test-pw"


@pytest.fixture
def desk(tmp_path, monkeypatch):
    """Fresh app + empty database (pattern shared with the other route tests)."""
    monkeypatch.setenv("APP_DB_PATH", str(tmp_path / "activity_coalesce.db"))
    monkeypatch.setenv("AMS_SCHEMA_VERSION", "v44")
    monkeypatch.setenv("DB_HEALTH_SNAPSHOT_PATH", str(tmp_path / "health.json"))
    monkeypatch.setenv("SECRET_KEY", "activity-coalesce-test")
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


def _rows(app, entity_type, label):
    with app.app_context():
        return db.session.execute(
            text(
                "SELECT action, summary, changed_json FROM activity_event "
                "WHERE entity_type = :t AND entity_label = :l ORDER BY id"
            ),
            {"t": entity_type, "l": label},
        ).fetchall()


def test_same_entity_multi_flush_coalesced_to_one_update(desk):
    """3 flushes of one Material in one request -> create + ONE update row."""
    with desk.test_request_context(
        "/masters/add_material", environ_base={"REMOTE_ADDR": "127.0.0.1"}
    ):
        m = Material(code="COAL-1", name="v1")
        db.session.add(m)
        db.session.flush()                    # create
        m.name = "v2"
        db.session.flush()                    # update 1
        m.name = "v3"
        db.session.flush()                    # update 2 (duplicate carrier)
        db.session.commit()

    rows = _rows(desk, "Material", "COAL-1")
    actions = [r[0] for r in rows]
    assert actions == ["create:Material", "update:Material"], (
        f"expected create + one coalesced update, got {actions}"
    )


def test_merged_update_keeps_every_changed_field(desk):
    """Coalescing must not lose fields changed in earlier flushes."""
    with desk.test_request_context(
        "/masters/add_material", environ_base={"REMOTE_ADDR": "127.0.0.1"}
    ):
        m = Material(code="COAL-2", name="before")
        db.session.add(m)
        db.session.flush()
        m.name = "after-name"                 # flush 1: changes `name`
        db.session.flush()
        m.total = 42                          # flush 2: changes `total`
        db.session.flush()
        db.session.commit()

    rows = _rows(desk, "Material", "COAL-2")
    updates = [r for r in rows if r[0] == "update:Material"]
    assert len(updates) == 1, f"expected 1 update row, got {len(updates)}"
    changed = json.loads(updates[0][1 + 1] or "[]")  # changed_json
    fields = {c["field"] for c in changed}
    assert {"name", "total"} <= fields, f"merged row lost fields: {fields}"


def test_multi_entity_flush_keeps_one_row_per_entity(desk):
    """Different entities in the same flush each keep their own row."""
    with desk.test_request_context(
        "/x", environ_base={"REMOTE_ADDR": "127.0.0.1"}
    ):
        m = Material(code="MULTI-1", name="m")
        c = Client(name="Multi Client", code="MULTI-C1")
        db.session.add_all([m, c])
        db.session.flush()
        db.session.commit()

    assert len(_rows(desk, "Material", "MULTI-1")) == 1
    # Client label fields are ('name', 'code') — the label is the name.
    assert len(_rows(desk, "Client", "Multi Client")) == 1


def test_repeats_across_requests_are_not_suppressed(desk):
    """Two separate saves = two requests = two rows (coalescing is per-request)."""
    with desk.test_request_context(
        "/x", environ_base={"REMOTE_ADDR": "127.0.0.1"}
    ):
        m = Material(code="TWICE-1", name="v1")
        db.session.add(m)
        db.session.flush()
        m.name = "v2"
        db.session.flush()
        db.session.commit()
    with desk.test_request_context(
        "/x", environ_base={"REMOTE_ADDR": "127.0.0.1"}
    ):
        m = Material.query.filter_by(code="TWICE-1").one()
        m.name = "v3"
        db.session.flush()
        db.session.commit()

    rows = _rows(desk, "Material", "TWICE-1")
    actions = [r[0] for r in rows]
    assert actions == ["create:Material", "update:Material", "update:Material"], actions
