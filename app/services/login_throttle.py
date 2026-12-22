"""In-process login throttle (AUDIT-002 / R5).

Design
------
The deployed site runs on the PythonAnywhere free tier: one worker, threads.
A process-local sliding-window counter is therefore sufficient — no Redis,
no new infrastructure, no behaviour the shop floor can feel until someone is
actually being brute-forced.

Policy: ``MAX_FAILS`` failed attempts for a (ip, username) key inside
``WINDOW_SECONDS`` locks that key for ``LOCK_SECONDS``.  The key includes the
username so a colleague fat-fingering a password does not lock out unrelated
accounts from the same office IP; the shared admin account still becomes
very hard to grind (5 tries per 15 minutes).

A restart clears the in-process counters — acceptable at this scale and
documented.  CHG-0085: on serverless hosts (Vercel) a restart is every cold
start and concurrent instances do not share memory, so ``locked_seconds``
also consults the shared ``activity_event`` login rows (the route already
writes one row per failed/blocked/successful attempt): five failures for
the same (ip, username) inside the window lock the key on *every*
instance, and a later success clears that again.  The database check is
best-effort only — any error there falls back to the in-process counter
and can never block or crash a login by itself.
Set ``AMS_LOGIN_THROTTLE=0`` to disable (break-glass, not recommended).
"""
from __future__ import annotations

import os
import threading
import time

MAX_FAILS = 5
WINDOW_SECONDS = 15 * 60
LOCK_SECONDS = 15 * 60
MAX_KEYS = 5000

_LOCK = threading.Lock()
_ATTEMPTS: dict[str, list[float]] = {}
_LOCKS: dict[str, float] = {}


def _enabled() -> bool:
    return (os.environ.get("AMS_LOGIN_THROTTLE") or "1").strip().lower() not in ("0", "false", "no", "off")


def _key(ip: str, username: str) -> str:
    return f"{(ip or '').strip()}|{(username or '').strip().lower()}"


def _prune(now: float) -> None:
    stale = [k for k, stamps in _ATTEMPTS.items() if not stamps or now - stamps[-1] > WINDOW_SECONDS]
    for k in stale:
        _ATTEMPTS.pop(k, None)
    for k, until in list(_LOCKS.items()):
        if until <= now:
            _LOCKS.pop(k, None)
    if len(_ATTEMPTS) > MAX_KEYS:
        for k, _ in sorted(_ATTEMPTS.items(), key=lambda kv: kv[1][0])[:len(_ATTEMPTS) - MAX_KEYS]:
            _ATTEMPTS.pop(k, None)


def _db_locked_seconds(ip: str, username: str) -> int:
    """Cross-instance lock state from activity_event login rows (CHG-0085).

    Counts this (ip, username) key's failed logins after its most recent
    success; at ``MAX_FAILS`` the key is locked until ``LOCK_SECONDS``
    after the latest failure.  Returns 0 on any doubt (no app context, log
    table unavailable, unparsable timestamps) — the in-process counter is
    the floor, this is only the shared ceiling.
    """
    if not ip or not username:
        return 0
    try:
        from flask import has_app_context
        if not has_app_context():
            return 0
        from datetime import datetime, timedelta
        from sqlalchemy import func
        from models import ActivityEvent, db
        from models.__base import PK_TZ, pk_model_now

        user_key = (username or '').strip().lower()
        key_filter = (
            ActivityEvent.category == 'login',
            ActivityEvent.action == 'login',
            ActivityEvent.ip == ip,
            func.lower(func.trim(ActivityEvent.entity_label)) == user_key,
        )

        def _naive(value):
            if value is None:
                return None
            if isinstance(value, str):
                try:
                    value = datetime.fromisoformat(value.strip())
                except ValueError:
                    return None
            if getattr(value, 'tzinfo', None) is not None:
                value = value.astimezone(PK_TZ).replace(tzinfo=None)
            return value

        now = pk_model_now()
        success = (
            db.session.query(ActivityEvent.occurred_at)
            .filter(*key_filter, ActivityEvent.result == 'success')
            .order_by(ActivityEvent.occurred_at.desc())
            .first()
        )
        since = _naive(success[0]) if success else None
        rows = (
            db.session.query(ActivityEvent.occurred_at)
            .filter(*key_filter, ActivityEvent.result == 'failed')
            .order_by(ActivityEvent.occurred_at.desc())
            .limit(20)
            .all()
        )
        stamps = []
        for (stamp,) in rows:
            stamp = _naive(stamp)
            if stamp is None:
                continue
            if since is not None and stamp <= since:
                continue
            if now - stamp <= timedelta(seconds=WINDOW_SECONDS):
                stamps.append(stamp)
        if len(stamps) < MAX_FAILS:
            return 0
        remaining = (stamps[0] + timedelta(seconds=LOCK_SECONDS) - now).total_seconds()
        return int(remaining) + 1 if remaining > 0 else 0
    except Exception:
        try:
            from models import db
            db.session.rollback()
        except Exception:
            pass
        return 0


def locked_seconds(ip: str, username: str) -> int:
    if not _enabled():
        return 0
    now = time.time()
    with _LOCK:
        until = _LOCKS.get(_key(ip, username))
        if until and until > now:
            return int(until - now) + 1
    # CHG-0085: another instance may hold the lock in the shared log even
    # though this process has never seen the failures (Vercel cold starts).
    db_locked = _db_locked_seconds(ip, username)
    if db_locked:
        with _LOCK:
            _LOCKS[_key(ip, username)] = time.time() + db_locked
        return db_locked
    return 0


def record_failure(ip: str, username: str) -> int:
    if not _enabled():
        return 0
    now = time.time()
    with _LOCK:
        _prune(now)
        key = _key(ip, username)
        stamps = [t for t in _ATTEMPTS.get(key, []) if now - t <= WINDOW_SECONDS]
        stamps.append(now)
        _ATTEMPTS[key] = stamps
        if len(stamps) >= MAX_FAILS:
            _LOCKS[key] = now + LOCK_SECONDS
            return LOCK_SECONDS
        return 0


def record_success(ip: str, username: str) -> None:
    with _LOCK:
        key = _key(ip, username)
        _ATTEMPTS.pop(key, None)
        _LOCKS.pop(key, None)


def reset_for_tests() -> None:
    with _LOCK:
        _ATTEMPTS.clear()
        _LOCKS.clear()
