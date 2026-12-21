"""other — split from ledgers.py."""
from ._common import *  # noqa

from app.services.decision_ledger import (
    _material_values,
    build_category_summary,
    parse_entry_dt,
    resolve_ledger_period,
)


# --- Decision Ledger: as-of time filter -----------------------------------
#
# ``Entry.date`` is a free-text ``String(20)`` column, so it can never be
# compared as a SQL string: a legacy ``15-11-2026`` row sorts *after*
# ``2026-11-01`` and would silently leak across a date window.  Every entry
# date therefore goes through ``parse_entry_dt`` and is compared in Python.


def _entry_on_or_before(entry, cutoff):
    """As-of test for ``Entry`` rows.

    Undated legacy rows are always kept — an ERP ledger must not hide value
    just because a date is missing, and ``filter_ledger_rows`` makes the same
    choice for ``datetime.min`` rows.
    """
    if cutoff is None:
        return True
    dt = parse_entry_dt(getattr(entry, 'date', None), getattr(entry, 'time', None))
    return dt is None or dt <= cutoff


def _scope(query, column, cutoff):
    """Apply the as-of window to a dated source (NULL dates stay in scope)."""
    if cutoff is None:
        return query
    return query.filter(or_(column <= cutoff, column.is_(None)))


def _client_snapshots(clients, cutoff):
    """Financial + material position for EVERY client as of ``cutoff``.

    ``cutoff is None`` means all time.  This is the batched replacement for
    the old per-client ``_client_snapshot``, which ran ~10 queries per
    client (three separate ``bookings_q.all()`` calls among them) — on a
    remote PostgreSQL a page of any size took minutes.  A fixed number of
    grouped queries now serves the whole roster, and the per-client rules
    are reproduced key-for-key: bookings/payments match the client name
    exactly, direct sales match case-insensitively, waive-offs use
    ``lower(trim(name))`` with the legacy ``Payment.discount`` fallback,
    entries match by name OR code with their dates parsed in Python, and
    the opening-balance cutoff rule is unchanged.
    """
    if not clients:
        return []

    # --- Financial aggregates: one grouped query per source ---------------
    bookings_map = {}
    for name, amt, paid, disc in _scope(
        db.session.query(Booking.client_name,
                         func.sum(Booking.amount),
                         func.sum(Booking.paid_amount),
                         func.sum(Booking.discount))
        .filter(Booking.is_void == False)
        .group_by(Booking.client_name), Booking.date_posted, cutoff):
        bookings_map[name] = (float(amt or 0), float(paid or 0), float(disc or 0))

    payments_map = {}
    for name, amt in _scope(
        db.session.query(Payment.client_name, func.sum(Payment.amount))
        .filter(Payment.is_void == False)
        .group_by(Payment.client_name), Payment.date_posted, cutoff):
        payments_map[name] = float(amt or 0)

    ds_map = {}
    for name, amt, paid, disc in _scope(
        db.session.query(func.lower(DirectSale.client_name),
                         func.sum(DirectSale.amount),
                         func.sum(DirectSale.paid_amount),
                         func.sum(DirectSale.discount))
        .filter(DirectSale.is_void == False)
        .group_by(func.lower(DirectSale.client_name)), DirectSale.date_posted, cutoff):
        ds_map[name] = (float(amt or 0), float(paid or 0), float(disc or 0))

    # --- Waive-offs + legacy Payment.discount fallback (waive.py rules) ---
    # Any failure here degrades to "no waive-off" for everyone — the old
    # per-client call swallowed its own errors the same way.
    waive_map = {}
    legacy_map = {}
    try:
        from models import WaiveOff
        waive_q = WaiveOff.query.filter(
            WaiveOff.is_void == False,
            # DirectSale discounts are accounted from DirectSale.discount separately.
            ~func.lower(func.coalesce(WaiveOff.note, '')).like('[direct_sale_discount:%'),
            # Ignore orphan rows that reference a deleted payment.
            or_(WaiveOff.payment_id.is_(None),
                exists().where(Payment.id == WaiveOff.payment_id)),
        )
        if cutoff is not None:
            waive_q = waive_q.filter(WaiveOff.date_posted <= cutoff)
        for k, amt in waive_q.with_entities(
                func.lower(func.trim(WaiveOff.client_name)),
                func.sum(WaiveOff.amount)).group_by(
                func.lower(func.trim(WaiveOff.client_name))).all():
            if k:
                waive_map[k] = float(amt or 0)
        represented = {}
        for k, pid in waive_q.with_entities(
                func.lower(func.trim(WaiveOff.client_name)),
                WaiveOff.payment_id).filter(WaiveOff.payment_id.isnot(None)).all():
            if k and pid is not None:
                represented.setdefault(k, set()).add(pid)
        legacy_q = Payment.query.filter(Payment.is_void == False,
                                        Payment.discount > 0)
        if cutoff is not None:
            legacy_q = legacy_q.filter(Payment.date_posted <= cutoff)
        for k, pid, disc in legacy_q.with_entities(
                func.lower(func.trim(Payment.client_name)),
                Payment.id, Payment.discount).all():
            if not k or pid in represented.get(k, ()):
                continue
            legacy_map[k] = legacy_map.get(k, 0.0) + float(disc or 0)
    except Exception:
        try:
            db.session.rollback()
        except Exception:
            pass
        waive_map, legacy_map = {}, {}

    # --- Booking lots (one ordered fetch for the whole roster) -----------
    booking_items = _scope(
        db.session.query(BookingItem, Booking.client_name)
        .join(Booking)
        .filter(Booking.is_void == False),
        Booking.date_posted, cutoff,
    ).order_by(Booking.date_posted.asc(), Booking.id.asc(),
               BookingItem.id.asc()).all()
    items_by_client = {}
    for item, b_client_name in booking_items:
        items_by_client.setdefault(b_client_name, []).append(item)

    # Allocations are intentionally NOT date-scoped (the old per-client
    # query never applied the cutoff either).
    allocated_by_item = {}
    item_ids = [item.id for item, _ in booking_items]
    if item_ids:
        for item_id, qty in db.session.query(
                BookingAllocation.booking_item_id,
                func.sum(BookingAllocation.qty)
        ).join(DirectSale, BookingAllocation.sale_id == DirectSale.id).filter(
            BookingAllocation.booking_item_id.in_(item_ids),
            BookingAllocation.is_void == False, DirectSale.is_void == False
        ).group_by(BookingAllocation.booking_item_id).all():
            allocated_by_item[item_id] = float(qty or 0)

    # --- Entries: matched by client name OR client code ------------------
    # Entry.date is free text, so the as-of test stays in Python exactly as
    # before (_entry_on_or_before); only the client match moves out of SQL.
    out_entries = Entry.query.filter(
        Entry.type == 'OUT',
        Entry.is_void == False
    ).filter(
        or_(
            func.coalesce(Entry.nimbus_no, '') != 'Direct Sale',
            Entry.client_category == 'Booking Delivery'
        )
    ).all()
    return_entries = Entry.query.filter(
        Entry.type == 'IN',
        Entry.is_void == False,
        Entry.nimbus_no == 'Material Return',
        or_(
            Entry.transaction_category == 'Booked Return',
            Entry.client_category == 'Booked Return',
        )
    ).all()
    by_name = {}
    by_code = {}
    for c in clients:
        by_name.setdefault(c.name, []).append(c)
        if c.code:
            by_code.setdefault(c.code, []).append(c)
    out_by_client = {id(c): [] for c in clients}
    ret_by_client = {id(c): [] for c in clients}

    def _attach(entries, sink):
        for e in entries:
            matched = []
            seen = set()
            for c in by_name.get(e.client, ()):
                if id(c) not in seen:
                    seen.add(id(c))
                    matched.append(c)
            if e.client_code:
                for c in by_code.get(e.client_code, ()):
                    if id(c) not in seen:
                        seen.add(id(c))
                        matched.append(c)
            for c in matched:
                sink[id(c)].append(e)

    _attach(out_entries, out_by_client)
    _attach(return_entries, ret_by_client)

    # --- Assemble each client's row with the original per-client rules ----
    rows = []
    for client in clients:
        b_debit, b_credit, b_discount = bookings_map.get(
            client.name, (0.0, 0.0, 0.0))
        p_credit = payments_map.get(client.name, 0.0)
        ds_debit, ds_credit, ds_discount = ds_map.get(
            (client.name or '').lower(), (0.0, 0.0, 0.0))
        norm = (client.name or '').strip().lower()
        p_discount = waive_map.get(norm, 0.0) + legacy_map.get(norm, 0.0)

        opening_balance = _to_float_or_zero(getattr(client, 'opening_balance', 0))
        # The opening balance is a business start date, not a transaction: as
        # of a cutoff it counts only once it was posted.  Undated legacy
        # openings count.
        if cutoff is not None:
            opening_dt = getattr(client, 'opening_balance_date', None)
            if opening_dt is not None and opening_dt > cutoff:
                opening_balance = 0.0
        opening_debit = opening_balance if opening_balance > 0 else 0
        opening_credit = abs(opening_balance) if opening_balance < 0 else 0

        total_debit = b_debit + ds_debit + opening_debit
        total_credit = (b_credit + p_credit + ds_credit + ds_discount
                        + b_discount + p_discount + opening_credit)
        balance = total_debit - total_credit

        material_labels = {}
        client_items = items_by_client.get(client.name, [])
        booked_map = {}
        items_by_material = {}
        for item in client_items:
            key = _material_norm_key(item.material_name)
            if not key:
                continue
            booked_map[key] = booked_map.get(key, 0.0) + float(item.qty or 0)
            items_by_material.setdefault(key, []).append(item)
            material_labels.setdefault(key, (item.material_name or '').strip())

        dispatched_map = {}
        for e in out_by_client.get(id(client), ()):
            if not _entry_on_or_before(e, cutoff):
                continue
            key = _material_norm_key(e.booked_material or e.material)
            if key:
                dispatched_map[key] = dispatched_map.get(key, 0) + float(e.qty or 0)
                material_labels.setdefault(
                    key, (e.booked_material or e.material or '').strip())

        # Booked-material returns credit qty back into the booking pool (see
        # the original note: without this the summary printed a negative
        # remaining after a return + cancel).
        returned_map = {}
        for e in ret_by_client.get(id(client), ()):
            if not _entry_on_or_before(e, cutoff):
                continue
            key = _material_norm_key(e.booked_material or e.material)
            if key:
                returned_map[key] = returned_map.get(key, 0) + float(e.qty or 0)

        materials_summary = []
        total_remaining_qty = 0
        total_reserved_cost = 0
        total_booked_cost = 0
        total_dispatched_cost = 0
        all_mats = set(booked_map.keys()) | set(dispatched_map.keys())

        for m in sorted(all_mats,
                        key=lambda x: str(material_labels.get(x, x)).lower()):
            b = booked_map.get(m, 0)
            # Net of booked returns; never below zero — an over-return leaves
            # the full booked obligation standing, as in booking_cancel_plan.
            d = max(0.0, dispatched_map.get(m, 0) - returned_map.get(m, 0))
            rem = b - d
            booked_cost, dispatched_cost, remaining_cost, unpriced_qty = _material_values(
                items_by_material.get(m, []), d, allocated_by_item)
            if b > 0 or d > 0 or rem != 0:
                materials_summary.append({
                    'name': material_labels.get(m, m),
                    'booked': b,
                    'dispatched': d,
                    'remaining': rem,
                    'unpriced_qty': unpriced_qty,
                    'booked_cost': booked_cost,
                    'dispatched_cost': dispatched_cost,
                    'remaining_cost': remaining_cost
                })
                total_remaining_qty += rem
                total_reserved_cost += remaining_cost
                total_booked_cost += booked_cost
                total_dispatched_cost += dispatched_cost

        rows.append({
            'client': client,
            'financial': {
                'debit': total_debit,
                'credit': total_credit,
                'balance': balance
            },
            'materials': materials_summary,
            'material_totals': {
                'total_remaining_qty': total_remaining_qty,
                'total_reserved_cost': total_reserved_cost,
                'total_booked_cost': total_booked_cost,
                'total_dispatched_cost': total_dispatched_cost
            }
        })
    return rows


def _overall_material_summary(snapshot_rows):
    """Sum every client snapshot into one flat, category-ready material list."""
    overall_map = {}
    for row in snapshot_rows:
        for mat in row['materials']:
            key = _material_norm_key(mat['name'])
            if key not in overall_map:
                overall_map[key] = dict(name=mat['name'], booked=0, dispatched=0,
                                        remaining=0, booked_cost=0, dispatched_cost=0,
                                        remaining_cost=0, unpriced_qty=0)
            for field in ('booked', 'dispatched', 'remaining', 'booked_cost',
                          'dispatched_cost', 'remaining_cost', 'unpriced_qty'):
                overall_map[key][field] += mat[field]
    return sorted(overall_map.values(), key=lambda m: m['name'].lower())


@bp.route('/decision_ledger')
@login_required
def decision_ledger():
    # --- Time filter (as-of snapshot) ---
    # ``date_to`` is the as-of date: booked and delivered are both measured up
    # to it, so remaining stays "what was still owed on that day".  An
    # optional ``date_from`` adds an opening snapshot taken at the end of the
    # previous day, so the page can show opening + movement = closing.
    period = resolve_ledger_period(
        request.args.get('date_from'),
        request.args.get('date_to'),
        today=pk_today(),
    )

    # The client population does not depend on the dates: a client deactivated
    # later must still appear in an as-of view of an earlier date, so a dated
    # request lifts the active-only filter.  Date filtering never decides *who*
    # is listed — a client added today may legitimately hold backdated
    # bookings, so only the figures are re-scoped, never the roster.
    if period.has_range:
        clients = Client.query.all()
    else:
        clients = Client.query.filter_by(is_active=True).all()

    client_financial_summary = _client_snapshots(clients, period.cutoff_to)

    # Opening snapshot (end of the day before ``date_from``).  It is the same
    # function at an earlier instant, so ``opening + movement == closing``
    # holds by construction rather than by a second, drifty subtraction.
    opening_rows = {}
    if period.cutoff_from_exclusive is not None:
        opening_rows = {
            row['client'].id: row
            for row in _client_snapshots(clients, period.cutoff_from_exclusive)
        }
        for row in client_financial_summary:
            prior = opening_rows.get(row['client'].id)
            row['opening'] = {
                'balance': prior['financial']['balance'] if prior else 0,
                'movement': row['financial']['balance'] - (
                    prior['financial']['balance'] if prior else 0),
            }

    # --- Filters & Pagination (Client Summary) ---
    q = request.args.get('q', '').strip()
    category_filter = request.args.get('category', '').strip()
    balance_filter = request.args.get('balance', 'all').strip().lower()
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    per_page = min(max(per_page, 5), 100)

    def _match(row):
        if q:
            ql = q.lower()
            if ql not in (row['client'].name or '').lower() and ql not in (row['client'].code or '').lower():
                return False
        if category_filter and (row['client'].category or '') != category_filter:
            return False
        bal = row['financial']['balance']
        if balance_filter == 'debit' and bal <= 0:
            return False
        if balance_filter == 'credit' and bal >= 0:
            return False
        if balance_filter == 'zero' and bal != 0:
            return False
        return True

    filtered = [r for r in client_financial_summary if _match(r)]
    total = len(filtered)
    total_pages = max(1, (total + per_page - 1) // per_page)
    if page < 1:
        page = 1
    if page > total_pages:
        page = total_pages
    start = (page - 1) * per_page
    end = start + per_page
    paged = filtered[start:end]

    # Overall figures cover every client in scope (the whole business),
    # independent of the client filters and pagination — but they DO follow the
    # dates, which the card subtitle now states instead of claiming otherwise.
    overall_material_summary = _overall_material_summary(client_financial_summary)
    overall_totals = {field: sum(m[field] for m in overall_material_summary)
                      for field in ('booked_cost', 'dispatched_cost', 'remaining_cost', 'unpriced_qty')}

    # Opening + movement, derived from the two real snapshots only, so the
    # arithmetic can never disagree with the table on screen.
    period_totals = None
    if opening_rows:
        opening_summary = _overall_material_summary(
            [opening_rows.get(row['client'].id, row) for row in client_financial_summary])
        opening_totals = {field: sum(m[field] for m in opening_summary)
                          for field in ('booked_cost', 'dispatched_cost', 'remaining_cost')}
        period_totals = {
            'opening': opening_totals,
            'movement': {field: overall_totals[field] - opening_totals[field]
                         for field in opening_totals},
            'closing': {field: overall_totals[field] for field in opening_totals},
        }

    # Presentation grouping only: buckets the figures computed above under the
    # Material-Master categories.  No number is recomputed or re-allocated
    # here, so the All-Categories totals stay identical to the flat summary.
    category_summary = build_category_summary(overall_material_summary, _material_norm_key)

    category_options = sorted({c.category for c in clients if c.category})
    for default_cat in ['General', 'Open Khata', 'Walking-Customer', 'Misc']:
        if default_cat not in category_options:
            category_options.append(default_cat)
    category_options = sorted(category_options, key=lambda x: str(x).lower())

    return render_template('decision_ledger.html',
                           overall_material_summary=overall_material_summary,
                           category_summary=category_summary,
                           data=paged,
                           q=q,
                           category_filter=category_filter,
                           balance_filter=balance_filter,
                           page=page,
                           per_page=per_page,
                           total=total,
                           total_pages=total_pages,
                           categories=category_options,
                           overall_totals=overall_totals,
                           period=period,
                           period_totals=period_totals)


@bp.route('/material_ledger/<int:mat_id>')
@login_required
def material_ledger_page(mat_id):
    material = Material.query.get_or_404(mat_id)

    # Fetch all entries
    entries = Entry.query.filter_by(material=material.name, is_void=False).all()

    # Helper to parse date for sorting
    def parse_entry_datetime(e):
        d_str = e.date or ""
        t_str = e.time or "00:00:00"
        try:
            return datetime.strptime(f"{d_str} {t_str}", '%Y-%m-%d %H:%M:%S')
        except ValueError:
            pass
        try:
            return datetime.strptime(f"{d_str} {t_str}", '%d-%m-%Y %H:%M:%S')
        except ValueError:
            pass
        return datetime.min

    # Sort by Date/Time, then ID to ensure stable sort
    entries.sort(key=lambda x: (parse_entry_datetime(x), x.id))

    history = []
    running_balance = 0

    for e in entries:
        qty_add = e.qty if e.type == 'IN' else 0
        qty_delivered = e.qty if e.type == 'OUT' else 0
        running_balance += (qty_add - qty_delivered)

        date_display = e.date
        try:
            dt = datetime.strptime(e.date, '%Y-%m-%d')
            date_display = dt.strftime('%d-%m-%Y')
        except (ValueError, TypeError):
            pass

        history.append({
            'date': date_display,
            'item': e.material,
            'bill_no': e.bill_no or e.auto_bill_no or '',
            'note': (e.note or '').strip(),
            'add': qty_add,
            'delivered': qty_delivered,
            'balance': running_balance
        })

    clients = Client.query.filter_by(is_active=True).order_by(Client.name.asc()).all()
    all_materials = Material.query.order_by(Material.name.asc()).all()

    return render_template('material_ledger.html',
                           material=material,
                           history=history,
                           clients=clients,
                           materials=all_materials)


