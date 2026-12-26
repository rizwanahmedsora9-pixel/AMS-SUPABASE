"""Normalise date and datetime columns that arrive as text.

On some deployments (PostgreSQL text columns, values copied from other
systems) a ``Date`` or ``DateTime`` column reaches Python as a ``str``.  Templates
and code then call ``.strftime`` on it and the whole page fails with a 500.

This module converts such values once, when a row is loaded, so every page
sees real ``date``/``datetime`` objects.  Values that cannot be read become
``None`` (blank on screen) instead of crashing the page.  The conversion writes
only the in-memory attribute: it never marks the row dirty, so nothing is saved
back to the database on its own.
"""
from __future__ import annotations

import logging
from datetime import date

from sqlalchemy import Date, DateTime, event
from sqlalchemy import inspect as sa_inspect

from app.services.time_money import coerce_datetime

_log = logging.getLogger(__name__)
_installed: set[type] = set()
# Per-model map of date-typed attributes, computed once: the normaliser runs on
# every row load, so it must not re-inspect the mapper each time.
_columns_by_class: dict[type, dict[str, bool]] = {}


def _date_columns(cls):
    """Return ``{attribute_name: is_date_only}`` for the date-typed columns of *cls*."""
    columns = {}
    for attr in sa_inspect(cls).column_attrs:
        for column in attr.columns:
            if isinstance(column.type, DateTime):
                columns[attr.key] = False
            elif isinstance(column.type, Date):
                columns[attr.key] = True
    return columns


def _normalise_loaded(target, *_args):
    cls = type(target)
    keys = _columns_by_class.get(cls)
    if keys is None:
        keys = _columns_by_class[cls] = _date_columns(cls)
    if not keys:
        return
    for key, date_only in keys.items():
        value = target.__dict__.get(key)
        if not isinstance(value, str):
            continue
        converted = coerce_datetime(value)
        if converted is None:
            target.__dict__[key] = None
        elif date_only:
            target.__dict__[key] = converted.date() if isinstance(converted, date) else None
        else:
            target.__dict__[key] = converted


def install_text_date_normalizers(db):
    """Attach the normaliser to every mapped model.  Safe to call more than once."""
    installed = 0
    for mapper in db.Model.registry.mappers:
        cls = mapper.class_
        if cls in _installed or not _date_columns(cls):
            continue
        _columns_by_class[cls] = _date_columns(cls)
        event.listen(cls, 'load', _normalise_loaded)
        event.listen(cls, 'refresh', _normalise_loaded)
        _installed.add(cls)
        installed += 1
    _log.debug('text-date normalisers installed on %d model(s)', installed)
    return installed
