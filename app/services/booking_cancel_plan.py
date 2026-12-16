"""Shared booking-cancellation plan (ledger preview + cancel POST handler).

Remaining booked qty follows the same pool rule as direct-sale validation and
the client material ledger: booked - delivered + returned_booked.  Active
sale allocations are the evidence for which lots were delivered; Entry-only
rows cover legacy dispatches.  Booked returns credit the pool without voiding
or deleting their original sale allocations.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from sqlalchemy import and_, func, or_
from sqlalchemy.orm import selectinload

from models import Booking, BookingAllocation, BookingItem, DirectSale, DirectSaleItem, Entry, MaterialReturn, db


ZERO = Decimal('0')
QTY_EPSILON = Decimal('0.000000001')
QTY_QUANTUM = Decimal('0.000000000001')


def _qty(value):
    try:
        number = Decimal(str(value if value is not None else 0))
    except (InvalidOperation, ValueError, TypeError):
        return ZERO
    return number if number.is_finite() else ZERO


def _positive(value):
    if value <= QTY_EPSILON:
        return ZERO
    # SQLite/FIFO subtraction can leave 6.699999999999999 for a stored 6.7.
    return value.quantize(QTY_QUANTUM, rounding=ROUND_HALF_UP)


def _active(column):
    # Legacy NULL flags are active, just as they are in the cancellation guard.
    return or_(column.is_(False), column.is_(None))


def _material_key(value):
    return ''.join(ch for ch in (value or '').strip().casefold() if ch.isalnum())


def _fmt_date_short(dt_val):
    if not dt_val:
        return ''
    if isinstance(dt_val, str):
        return dt_val
    try:
        return dt_val.strftime('%Y-%m-%d')
    except Exception:
        return str(dt_val)


def _cents(value):
    return int(_qty(value).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP) * 100)


def _booking_allocations(booking_item_ids):
    """Active sale allocations and their parent sale (including legacy NULL flags)."""
    if not booking_item_ids:
        return []
    return (
        db.session.query(BookingAllocation, DirectSale)
        .join(DirectSaleItem, BookingAllocation.sale_item_id == DirectSaleItem.id)
        .join(DirectSale, and_(
            BookingAllocation.sale_id == DirectSale.id,
            DirectSaleItem.sale_id == DirectSale.id,
        ))
        .filter(
            BookingAllocation.booking_item_id.in_(booking_item_ids),
            _active(BookingAllocation.is_void),
            _active(DirectSale.is_void),
        )
        .order_by(BookingAllocation.id.asc())
        .all()
    )


def _sale_refs(sale):
    return {ref.strip() for ref in (sale.manual_bill_no, sale.auto_bill_no) if ref and ref.strip()}


def _void_sale_entries(entries):
    """A void parent also voids stale Direct Sale OUT rows that still say active."""
    direct = [entry for entry in entries if (entry.nimbus_no or '').strip().lower() == 'direct sale']
    ids = {
        entry.source_id for entry in direct if entry.source_id
        and (entry.source_module or '').strip().lower() in ('', 'sales')
        and (entry.source_table or '').strip().lower() in ('', 'direct_sale')
    }
    refs = {ref.strip() for entry in direct for ref in (entry.source_bill_no, entry.bill_no, entry.auto_bill_no)
            if ref and ref.strip()}
    if not ids and not refs:
        return set()
    criteria = []
    if ids:
        criteria.append(DirectSale.id.in_(ids))
    if refs:
        criteria.extend((DirectSale.manual_bill_no.in_(refs), DirectSale.auto_bill_no.in_(refs)))
    sales = DirectSale.query.filter(or_(*criteria)).all()
    void_ids = {sale.id for sale in sales if sale.is_void}
    by_ref = defaultdict(set)
    for sale in sales:
        for ref in _sale_refs(sale):
            by_ref[ref].add(sale.id)
    ignored = set()
    for entry in direct:
        if entry.source_id in void_ids and (entry.source_module or '').strip().lower() in ('', 'sales') and (
            entry.source_table or ''
        ).strip().lower() in ('', 'direct_sale'):
            ignored.add(entry.id)
            continue
        for ref in (entry.source_bill_no, entry.bill_no, entry.auto_bill_no):
            matches = by_ref.get((ref or '').strip(), set())
            if matches and matches <= void_ids:
                ignored.add(entry.id)
                break
    return ignored


def _entry_sale_id(entry, sale_ids, refs):
    if (
        entry.source_id in sale_ids
        and (entry.source_module or '').strip().lower() in ('', 'sales')
        and (entry.source_table or '').strip().lower() in ('', 'direct_sale')
    ):
        return entry.source_id
    for ref in (entry.source_bill_no, entry.bill_no, entry.auto_bill_no):
        matches = refs.get((ref or '').strip(), set())
        if len(matches) == 1:
            return next(iter(matches))
    return None


def _return_sources(entries, client_name_norm):
    """Resolve existing return headers, without inventing return-to-lot links."""
    ids = {
        e.source_id for e in entries
        if e.source_id and (e.source_table or '').strip().lower() == 'material_return'
        and (e.source_module or '').strip().lower() in ('', 'sales')
    }
    refs = {ref.strip() for e in entries for ref in (e.bill_no, e.auto_bill_no, e.source_bill_no)
            if ref and ref.strip()}
    if not ids and not refs:
        return {}, {}
    criteria = []
    if ids:
        criteria.append(MaterialReturn.id.in_(ids))
    if refs:
        criteria.extend((MaterialReturn.manual_bill_no.in_(refs), MaterialReturn.auto_bill_no.in_(refs)))
    returns = MaterialReturn.query.filter(
        func.lower(func.trim(MaterialReturn.client_name)) == client_name_norm,
        _active(MaterialReturn.is_void),
        or_(*criteria),
    ).all()
    by_id = {ret.id: ret.source_sale_id for ret in returns if ret.source_sale_id}
    by_ref = defaultdict(set)
    for ret in returns:
        if ret.source_sale_id:
            for ref in (ret.manual_bill_no, ret.auto_bill_no):
                if ref and ref.strip():
                    by_ref[ref.strip()].add(ret.source_sale_id)
    return by_id, by_ref


def _entry_return_sale(entry, by_id, by_ref):
    if (entry.source_table or '').strip().lower() == 'material_return' and (
        entry.source_module or ''
    ).strip().lower() in ('', 'sales') and entry.source_id in by_id:
        return by_id[entry.source_id]
    for ref in (entry.source_bill_no, entry.bill_no, entry.auto_bill_no):
        matches = by_ref.get((ref or '').strip(), set())
        if len(matches) == 1:
            return next(iter(matches))
    return None


def _legacy_deliveries(entries, allocations_by_sale, sale_refs):
    """Count Entry-only deliveries without double-counting a linked sale.

    A known sale's entries are compared to that sale's allocations per material.
    For old Direct Sale entries with neither ID nor bill, only the excess beyond
    the still-unmatched allocation quantity is treated as an extra dispatch.
    Other OUT rows (manual dispatches) are always separate.
    """
    linked = defaultdict(Decimal)
    extra = defaultdict(Decimal)
    ambiguous = defaultdict(Decimal)
    for entry in entries:
        key = _material_key(entry.booked_material or entry.material)
        if not key or key not in allocations_by_sale:
            continue
        qty = _positive(_qty(entry.qty))
        if not qty:
            continue
        if (entry.nimbus_no or '').strip().lower() != 'direct sale':
            extra[key] += qty
            continue
        sale_id = _entry_sale_id(entry, allocations_by_sale[key], sale_refs.get(key, {}))
        if sale_id is not None:
            linked[(key, sale_id)] += qty
        elif entry.source_id or entry.source_bill_no or entry.bill_no or entry.auto_bill_no:
            extra[key] += qty
        else:
            ambiguous[key] += qty

    for key, sales in allocations_by_sale.items():
        total = ZERO
        covered = ZERO
        for sale_id, allocated in sales.items():
            entry_qty = linked[(key, sale_id)]
            total += allocated
            covered += min(allocated, entry_qty)
            extra[key] += _positive(entry_qty - allocated)
        extra[key] += _positive(ambiguous[key] - _positive(total - covered))
    return extra


def _restore_allocations(credit, ordered_allocations, net_allocated, allocation_remaining, sale_id=None):
    """Restore aggregate return credit to available allocations, newest first."""
    remaining = _positive(credit)
    for allocation, item_key, _sale_id in reversed(ordered_allocations):
        if sale_id is not None and _sale_id != sale_id:
            continue
        if remaining <= ZERO:
            break
        take = min(remaining, allocation_remaining[allocation.id])
        if take > ZERO:
            allocation_remaining[allocation.id] -= take
            net_allocated[item_key] -= take
            remaining -= take
    return _positive(remaining)


def cancel_plan_totals(rows):
    """Sum already-rounded line values and return the quantity at UI precision."""
    total = sum((_qty(row.get('amount')) for row in rows), ZERO)
    quantity = sum((_qty(row.get('remaining_qty')) for row in rows), ZERO)
    return float(total.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)), float(
        quantity.quantize(Decimal('0.001'), rounding=ROUND_HALF_UP)
    )


def build_client_booking_cancel_plan(client):
    """Compute cancellable booking lines for a client (newest-first per material).

    Known allocations are authoritative for lot placement, including when a
    booked return exists.  The return itself remains an aggregate pool credit:
    if its header identifies a sale with known lots for this material, those
    lots are restored first; otherwise unallocated legacy dispatches are netted
    first, then known lots newest-first.  This is not a persisted return-to-lot
    provenance link.  For wholly legacy materials, dispatch minus return is
    replayed FIFO, as before.
    """
    client_name_norm = (client.name or '').strip().lower()
    client_match = func.lower(func.trim(Entry.client)) == client_name_norm
    if client.code:
        client_match = or_(Entry.client_code == client.code, client_match)

    booking_items = BookingItem.query.options(selectinload(BookingItem.booking)).join(Booking).filter(
        func.lower(func.trim(Booking.client_name)) == client_name_norm,
        _active(Booking.is_void),
    ).order_by(Booking.date_posted.asc(), Booking.id.asc(), BookingItem.id.asc()).all()
    if not booking_items:
        return [], 0.0, 0.0

    delivered_entries = Entry.query.filter(
        client_match, Entry.type == 'OUT', _active(Entry.is_void),
        or_(
            func.lower(func.trim(func.coalesce(Entry.nimbus_no, ''))) != 'direct sale',
            func.lower(func.trim(func.coalesce(Entry.client_category, ''))) == 'booking delivery',
        ),
    ).all()
    void_entries = _void_sale_entries(delivered_entries)
    if void_entries:
        delivered_entries = [entry for entry in delivered_entries if entry.id not in void_entries]
    booked_return_entries = Entry.query.filter(
        client_match, Entry.type == 'IN', _active(Entry.is_void),
        Entry.nimbus_no == 'Material Return',
        or_(Entry.transaction_category == 'Booked Return', Entry.client_category == 'Booked Return'),
    ).all()

    items_by_material = defaultdict(list)
    item_keys = {}
    for item in booking_items:
        key = _material_key(item.material_name)
        if key:
            item_keys[item.id] = key
            items_by_material[key].append(item)

    allocations_by_material = defaultdict(list)
    allocations_by_sale = defaultdict(lambda: defaultdict(Decimal))
    sale_refs = defaultdict(lambda: defaultdict(set))
    net_allocated = defaultdict(Decimal)
    allocation_remaining = {}
    for allocation, sale in _booking_allocations(list(item_keys)):
        key = item_keys[allocation.booking_item_id]
        qty = _positive(_qty(allocation.qty))
        if not qty:
            continue
        allocations_by_material[key].append((allocation, allocation.booking_item_id, sale.id))
        allocations_by_sale[key][sale.id] += qty
        allocation_remaining[allocation.id] = qty
        net_allocated[allocation.booking_item_id] += qty
        for ref in _sale_refs(sale):
            sale_refs[key][ref].add(sale.id)

    legacy = _legacy_deliveries(delivered_entries, allocations_by_sale, sale_refs)
    delivered_totals = defaultdict(Decimal)
    for entry in delivered_entries:
        key = _material_key(entry.booked_material or entry.material)
        if key and key not in allocations_by_sale:
            delivered_totals[key] += _positive(_qty(entry.qty))

    return_ids, return_refs = (
        _return_sources(booked_return_entries, client_name_norm) if allocations_by_sale else ({}, {})
    )
    targeted_returns = defaultdict(lambda: defaultdict(Decimal))
    generic_returns = defaultdict(Decimal)
    for entry in booked_return_entries:
        key = _material_key(entry.booked_material or entry.material)
        qty = _positive(_qty(entry.qty))
        if not key or not qty:
            continue
        sale_id = _entry_return_sale(entry, return_ids, return_refs)
        if sale_id in allocations_by_sale.get(key, {}):
            targeted_returns[key][sale_id] += qty
        else:
            generic_returns[key] += qty

    rows = []
    for key, items in items_by_material.items():
        items.sort(key=lambda x: (x.booking.date_posted or datetime.min, x.booking.id or 0, x.id or 0))
        known = allocations_by_material.get(key, [])
        leftover = []
        if known:
            for sale_id, credit in targeted_returns.get(key, {}).items():
                generic_returns[key] += _restore_allocations(
                    credit, known, net_allocated, allocation_remaining, sale_id=sale_id,
                )
            unallocated = _positive(legacy[key] - generic_returns[key])
            remaining_credit = _positive(generic_returns[key] - legacy[key])
            _restore_allocations(remaining_credit, known, net_allocated, allocation_remaining)
            for item in items:
                booked = _positive(_qty(item.qty))
                allocated = net_allocated[item.id]
                available = _positive(booked - allocated)
                legacy_consumed = min(available, unallocated)
                unallocated = _positive(unallocated - legacy_consumed)
                remaining = _positive(available - legacy_consumed)
                if remaining > ZERO:
                    leftover.append((item, remaining))
        else:
            remaining_delivered = _positive(delivered_totals[key] - generic_returns[key])
            for item in items:
                booked = _positive(_qty(item.qty))
                consumed = min(booked, remaining_delivered)
                remaining_delivered = _positive(remaining_delivered - consumed)
                remaining = _positive(booked - consumed)
                if remaining > ZERO:
                    leftover.append((item, remaining))

        leftover.reverse()
        for item, remaining_qty in leftover:
            rate = _qty(item.price_at_time)
            amount = _cents(remaining_qty * rate) / 100.0
            booking = item.booking
            bill_ref = (booking.manual_bill_no or booking.auto_bill_no or f"BK-{booking.id}") if booking else ''
            rows.append({
                'item': item,
                'item_id': item.id,
                'material': item.material_name or '',
                'bill_no': bill_ref,
                'booking_date': _fmt_date_short(booking.date_posted if booking else None),
                'remaining_qty': float(remaining_qty),
                'rate': float(rate),
                'amount': amount,
                'net_allocated_qty': float(_positive(net_allocated[item.id])),
            })

    total, quantity = cancel_plan_totals(rows)
    return rows, total, quantity
