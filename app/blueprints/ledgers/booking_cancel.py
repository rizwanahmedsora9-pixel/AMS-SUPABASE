"""booking_cancel — split from ledgers.py."""
from ._common import *  # noqa
from app.services.financial_write_guard import postgres_financial_write

@bp.route('/client_booking_cancel/<int:client_id>', methods=['POST'])
@login_required
@postgres_financial_write()
def client_booking_cancel(client_id):
    client = db.session.get(Client, client_id)
    if not client:
        flash('Client not found', 'danger')
        return redirect(url_for('clients'))

    from app.services.booking_cancel_plan import (
        QTY_EPSILON, _qty, build_client_booking_cancel_plan, cancel_plan_totals,
    )

    # Shared plan: remaining = booked - delivered + returned_booked, so qty
    # credited back by a booked material return is cancellable again.
    cancel_plan, _, _ = build_client_booking_cancel_plan(client)

    if not cancel_plan:
        flash('No remaining booking items to cancel.', 'info')
        return redirect(url_for('client_ledger', id=client.id))

    selected_item_ids_raw = request.form.getlist('selected_item_ids')
    selected_item_ids_csv = (request.form.get('selected_item_ids_csv') or '').strip()
    if selected_item_ids_csv:
        selected_item_ids_raw = [x.strip() for x in selected_item_ids_csv.split(',') if x.strip()]
    has_selection_ui = request.form.get('has_selection_ui') == '1'
    selected_item_ids = set()
    for raw in selected_item_ids_raw:
        try:
            selected_item_ids.add(int(raw))
        except Exception:
            continue

    if has_selection_ui:
        if not selected_item_ids:
            flash('Select at least one material row to cancel.', 'warning')
            return redirect(url_for('client_ledger', id=client.id))
        cancel_plan = [r for r in cancel_plan if r.get('item') and r['item'].id in selected_item_ids]
        if not cancel_plan:
            flash('Selected material rows are no longer available. Please review and retry.', 'warning')
            return redirect(url_for('client_ledger', id=client.id))

    cancel_total, cancel_total_qty = cancel_plan_totals(cancel_plan)

    # A zero-quantity line is retained for history, not hard-deleted.  Block
    # only if an active posted sale still consumes it (after booked returns),
    # or if an active link has lost its parent.  Gross historical allocations
    # fully credited by a return must stay linked to the posted sale.
    zeroing_rows = {
        row['item'].id: row for row in cancel_plan
        if row.get('item') and _qty(row['item'].qty) - _qty(row.get('remaining_qty')) <= QTY_EPSILON
    }
    if zeroing_rows:
        allocations = db.session.query(BookingAllocation, DirectSale, DirectSaleItem).outerjoin(
            DirectSale, BookingAllocation.sale_id == DirectSale.id,
        ).outerjoin(
            DirectSaleItem, BookingAllocation.sale_item_id == DirectSaleItem.id,
        ).filter(
            BookingAllocation.booking_item_id.in_(list(zeroing_rows)),
            or_(BookingAllocation.is_void.is_(False), BookingAllocation.is_void.is_(None)),
            BookingAllocation.qty > float(QTY_EPSILON),
        ).all()
        for allocation, sale, sale_item in allocations:
            if sale is None or sale_item is None or sale_item.sale_id != allocation.sale_id:
                blocked = True
            elif sale.is_void:
                blocked = False
            else:
                blocked = _qty(zeroing_rows[allocation.booking_item_id].get('net_allocated_qty')) > QTY_EPSILON
            if blocked:
                flash(
                    'Cancellation blocked: a booking line still has an active sale allocation. '
                    'Void or correct that sale first; no booking changes were saved.',
                    'danger'
                )
                return redirect(url_for('client_ledger', id=client.id))

    from app.services.allocation_integrity import archive_and_delete_booking_allocations

    touched_bookings = set()
    now = pk_now()
    for row in cancel_plan:
        item = row.get('item')
        remaining_qty = _qty(row.get('remaining_qty'))
        if not item or remaining_qty <= 0:
            continue
        booking = item.booking
        rate = _qty(item.price_at_time)
        amount = remaining_qty * rate
        bill_ref = (booking.manual_bill_no or booking.auto_bill_no or f"BK-{booking.id}") if booking else ''
        db.session.add(Entry(
            date=now.strftime('%Y-%m-%d'),
            time=now.strftime('%H:%M:%S'),
            type='CANCEL',
            material=item.material_name,
            client=client.name,
            client_code=client.code,
            qty=float(remaining_qty),
            bill_no=bill_ref,
            nimbus_no='Booking Cancel',
            created_by=current_user.username,
            client_category='Booking Delivery',
            transaction_category='Cancel',
            note=f"Booking cancellation|rate={rate:.6f}|amount={amount:.6f}|booking_item_id={item.id}"
        ))
        new_qty = _qty(item.qty) - remaining_qty
        # The line is never deleted: it retains material, rate and ordered qty
        # via cancelled_qty.  Only explicitly void links are archived; active
        # links remain attached to their sale even when a return offsets them.
        if new_qty <= QTY_EPSILON:
            old_allocations = BookingAllocation.query.filter_by(booking_item_id=item.id, is_void=True).all()
            if old_allocations:
                archive_and_delete_booking_allocations(
                    old_allocations,
                    reason='booking cancellation cleared an unconsumed source booking line',
                )
        item.qty = float(new_qty) if new_qty > QTY_EPSILON else 0.0
        item.cancelled_qty = float(_qty(item.cancelled_qty) + remaining_qty)
        if booking:
            touched_bookings.add(booking)

    for booking in touched_bookings:
        items = BookingItem.query.filter_by(booking_id=booking.id).all()
        new_amount = sum((i.qty or 0) * (i.price_at_time or 0) for i in items)
        booking.amount = new_amount

        bill_ref = booking.manual_bill_no or booking.auto_bill_no or f"BK-{booking.id}"
        new_pending = max(0.0, (booking.amount or 0) - (booking.discount or 0) - (booking.paid_amount or 0))
        pb = PendingBill.query.filter_by(bill_no=bill_ref, client_code=client.code).first()
        if new_pending <= 0:
            if pb:
                db.session.delete(pb)
        else:
            if pb:
                pb.amount = new_pending
                pb.client_name = booking.client_name
            else:
                db.session.add(PendingBill(
                    client_code=client.code,
                    client_name=booking.client_name,
                    bill_no=bill_ref,
                    bill_kind=parse_bill_kind(bill_ref),
                    amount=new_pending,
                    reason='Booking (Adjusted)',
                    is_manual=bool(booking.manual_bill_no),
                    created_at=pk_now().strftime('%Y-%m-%d %H:%M'),
                    created_by=current_user.username
                ))

    db.session.commit()
    flash(f'Booking cancellation applied. Total cancelled: {cancel_total_qty:.2f} items, value {cancel_total:.2f}', 'success')
    return redirect(url_for('client_ledger', id=client.id))


@bp.route('/client_booking_cancel_revert/<int:client_id>/<int:entry_id>', methods=['POST'])
@login_required
@postgres_financial_write()
def client_booking_cancel_revert(client_id, entry_id):
    client = db.session.get(Client, client_id)
    if not client:
        flash('Client not found', 'danger')
        return redirect(url_for('clients'))

    entry = db.session.get(Entry, entry_id)
    if not entry:
        flash('Cancellation entry not found', 'danger')
        return redirect(url_for('client_ledger', id=client.id))
    if entry.is_void:
        flash('This cancellation is already reverted.', 'info')
        return redirect(url_for('client_ledger', id=client.id))
    if (entry.type or '').upper() != 'CANCEL':
        flash('Selected row is not a booking cancellation entry.', 'warning')
        return redirect(url_for('client_ledger', id=client.id))

    client_name_norm = (client.name or '').strip().lower()
    entry_client_norm = (entry.client or '').strip().lower()
    if (entry.client_code and entry.client_code != client.code) and (entry_client_norm != client_name_norm):
        flash('Cancellation row does not belong to this client.', 'danger')
        return redirect(url_for('client_ledger', id=client.id))

    bill_ref = (entry.bill_no or entry.auto_bill_no or '').strip()
    if not bill_ref:
        flash('Cannot revert: cancellation row has no bill reference.', 'warning')
        return redirect(url_for('client_ledger', id=client.id))

    booking = Booking.query.filter(
        func.lower(func.trim(Booking.client_name)) == client_name_norm,
        or_(Booking.is_void.is_(False), Booking.is_void.is_(None)),
        or_(Booking.manual_bill_no == bill_ref, Booking.auto_bill_no == bill_ref)
    ).order_by(Booking.id.desc()).first()
    if not booking and re.fullmatch(r'BK-\d+', bill_ref, re.IGNORECASE):
        booking = Booking.query.filter(
            Booking.id == int(bill_ref.split('-', 1)[1]),
            func.lower(func.trim(Booking.client_name)) == client_name_norm,
            or_(Booking.is_void.is_(False), Booking.is_void.is_(None)),
        ).first()
    if not booking:
        flash('Cannot revert: original booking for this bill was not found.', 'warning')
        return redirect(url_for('client_ledger', id=client.id))

    material_name = (entry.material or entry.booked_material or '').strip()
    qty = float(entry.qty or 0)
    if not material_name or qty <= 0:
        flash('Cannot revert: cancellation row has invalid material/qty.', 'warning')
        return redirect(url_for('client_ledger', id=client.id))

    from app.services.booking_cancel_plan import QTY_EPSILON, _qty
    from app.services.finance_clients import _parse_cancel_booking_item_from_note

    item_id = _parse_cancel_booking_item_from_note(entry.note)
    matching_items = BookingItem.query.filter(
        BookingItem.booking_id == booking.id,
        func.lower(func.trim(BookingItem.material_name)) == material_name.lower(),
    ).order_by(BookingItem.id.asc()).all()
    rate = _parse_cancel_rate_from_note(entry.note)
    if rate is None:
        amount = _parse_cancel_amount_from_note(entry.note)
        if amount is not None and qty > 0:
            rate = float(amount) / float(qty)
    if rate is None:
        existing_item = next((row for row in matching_items if float(row.cancelled_qty or 0) > 0), None)
        if existing_item is None and matching_items:
            existing_item = matching_items[0]
        rate = float(existing_item.price_at_time or 0) if existing_item else 0.0
    if item_id is not None:
        item = next((row for row in matching_items if row.id == item_id), None)
        if item is None:
            flash('Cannot revert: the original booking line no longer matches this cancellation.', 'warning')
            return redirect(url_for('client_ledger', id=client.id))
    else:
        # Historical entries had no lot ID.  Prefer a matching rate and a line
        # with enough recorded cancellation, rather than blindly taking the
        # first of several same-material rows.
        candidates = [row for row in matching_items if rate is None or abs(float(row.price_at_time or 0) - rate) < 0.000001]
        candidates = candidates or matching_items
        item = next((row for row in candidates if float(row.cancelled_qty or 0) + 0.000001 >= qty), None)
        if item is None:
            item = next((row for row in candidates if float(row.cancelled_qty or 0) > 0), None)
        if item is None and candidates:
            item = candidates[0]
    if item:
        item.qty = float(_qty(item.qty) + _qty(qty))
        cancelled_left = _qty(item.cancelled_qty) - _qty(qty)
        item.cancelled_qty = float(cancelled_left) if cancelled_left > QTY_EPSILON else 0.0
        if float(item.price_at_time or 0) <= 0 and rate is not None and rate > 0:
            item.price_at_time = rate
    else:
        db.session.add(BookingItem(
            booking_id=booking.id,
            material_name=material_name,
            qty=qty,
            price_at_time=float(rate or 0)
        ))

    # Recompute booking amount and pending due.
    items = BookingItem.query.filter_by(booking_id=booking.id).all()
    booking.amount = sum((float(i.qty or 0) * float(i.price_at_time or 0)) for i in items)
    bill_ref_booking = booking.manual_bill_no or booking.auto_bill_no or f"BK-{booking.id}"
    new_pending = max(0.0, (booking.amount or 0) - (booking.discount or 0) - (booking.paid_amount or 0))
    pb = PendingBill.query.filter_by(bill_no=bill_ref_booking, client_code=client.code).first()
    if new_pending <= 0:
        if pb:
            db.session.delete(pb)
    else:
        if pb:
            pb.amount = new_pending
            pb.client_name = booking.client_name
            pb.is_void = False
        else:
            db.session.add(PendingBill(
                client_code=client.code,
                client_name=booking.client_name,
                bill_no=bill_ref_booking,
                bill_kind=parse_bill_kind(bill_ref_booking),
                amount=new_pending,
                reason='Booking (Adjusted)',
                is_manual=bool(booking.manual_bill_no),
                created_at=pk_now().strftime('%Y-%m-%d %H:%M'),
                created_by=current_user.username
            ))

    # Remove the cancellation row outright (policy: no void flags).  The stock
    # and pending-bill corrections above already happened, and the revert is
    # recorded in the audit log by the caller.
    db.session.delete(entry)
    db.session.commit()
    flash(f'Cancellation reverted for {material_name} ({qty:.2f}).', 'success')
    return redirect(url_for('client_ledger', id=client.id))


