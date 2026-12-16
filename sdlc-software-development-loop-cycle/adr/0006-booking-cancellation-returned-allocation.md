---
title: ADR-0006 — Preserve active sale allocations when cancelling returned booked quantity
doc_version: 1.0.0
last_updated: 2026-12-16
owner: UNVERIFIED
status: accepted
update_triggers: booking cancellation or booked-return allocation policy change
---

# ADR-0006: Preserve active sale allocations when cancelling returned booked quantity

- **Date:** 2026-12-16
- **Status:** Accepted
- **Context:** The Client Ledger cancellation route checked raw active `booking_allocation`
  rows before zeroing a lot. A booked return credits the pool but does not void the original
  sale allocation; the check therefore rejected legitimate cancellations, including the
  Mirza Imtiaz booking in the provided snapshot (13.5 returned steel units).
- **Decision:** Use effective allocation consumption after booked-return credits for the
  cancellation preflight. Keep the booking line (even at zero) and preserve active sale
  allocations as audit history; archive only explicitly void links when a lot is zeroed.
  Keep genuinely active, still-consumed sales and broken active parents blocking. Record
  the exact booking-item ID on new cancellation notes so revert restores the right lot and
  decrements `cancelled_qty`.
- **Consequences:** No schema migration or destructive data repair is needed. Existing
  booked returns remain aggregate credits; when a return header identifies a known sale,
  that sale's lots are preferred. Otherwise, legacy Entry-only dispatches are netted first,
  then known lots newest-first; this is not a persisted return-to-allocation provenance link.
  The broader exact FIFO/return provenance plan remains separate.
- **Evidence:** `app/services/booking_cancel_plan.py`, `app/blueprints/ledgers/booking_cancel.py`,
  `tests/test_booking_cancellation.py` (including a temporary copy of the supplied snapshot).

## Change History (append-only)

| Date | Change | By | Related CHANGELOG entry |
|------|--------|----|-------------------------|
| 2026-12-16 | Recorded return-aware cancellation and active-allocation preservation | AI agent (Arena) | CHG-0010 |
