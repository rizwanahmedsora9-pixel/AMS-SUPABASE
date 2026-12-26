"""HTTP routes: auth."""
from __future__ import annotations

from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, send_file, Response, make_response, send_from_directory, abort, session
from flask_login import login_required, login_user, logout_user, current_user
from datetime import datetime, date, timedelta
from sqlalchemy import func, case, text, or_, and_, exists, not_
from types import SimpleNamespace
from decimal import Decimal, ROUND_HALF_UP
import os, io, json, re, logging, calendar, zipfile

from werkzeug.security import check_password_hash, generate_password_hash

from models import *
from app.services.api import *  # noqa
from utils.audit import audit_log

bp = Blueprint('auth', __name__)

@bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    if request.method == 'POST':
        username = (request.form.get('username') or '').strip()
        username_norm = username.lower()
        password = str(request.form.get('password') or '')
        remember = (request.form.get('remember_me') or '').lower() in ('1', 'true', 'on', 'yes')
        from app.services import login_throttle
        _client_ip = (request.headers.get('X-Forwarded-For') or request.remote_addr or '').split(',')[0].strip()
        _ua_raw = (request.headers.get('User-Agent') or '').strip()
        _ua_short = (_ua_raw[:60] + '…') if len(_ua_raw) > 60 else _ua_raw
        _locked_for = login_throttle.locked_seconds(_client_ip, username_norm)
        if _locked_for:
            logging.getLogger('auth').warning('Login blocked by throttle ip=%s username=%s', _client_ip, username)
            try:
                from app.services.activity_capture import log_event
                log_event(
                    'login', 'login', result='blocked', module='auth',
                    entity_type='User', entity_label=(username or '')[:200],
                    summary=f'Login blocked by throttle for "{username}" from {_client_ip} '
                            f'({max(1, _locked_for // 60 + 1)} min lock)',
                )
            except Exception:
                pass
            flash(f'Too many failed attempts. Try again in about {max(1, _locked_for // 60 + 1)} minutes.', 'danger')
            return render_template('login.html'), 429
        user = None
        matches = []
        lookup_error = None
        for _attempt in range(2):
            try:
                # CHG-0084: username has NO unique constraint (manual Supabase
                # table-editor inserts can duplicate a name). Verify the typed
                # password against EVERY case-insensitive match, oldest row
                # first, so a password set on any twin row still authenticates.
                matches = User.query.filter(func.lower(func.trim(User.username)) == username_norm).order_by(User.id.asc()).all()
                lookup_error = None
                break
            except Exception as exc:  # noqa: BLE001 - mapped to a clean 503 below
                lookup_error = exc
                try:
                    db.session.rollback()
                except Exception:
                    pass
                # CHG-0085: one retry for a transient database failure (pooler
                # restart, dropped connection) so a brief Supabase blip does
                # not turn into a failed sign-in.  Permanent errors (missing
                # table, bad credentials) go straight to the 503 below.
                if _attempt == 0:
                    try:
                        from app.services.errors import is_transient_db_error
                        _transient = is_transient_db_error(exc)
                    except Exception:
                        _transient = False
                    if _transient:
                        import time as _time
                        _time.sleep(0.5)
                        continue
                break
        if lookup_error is not None:
            # e.g. a database that failed to bootstrap ("no such table: user").
            # Show an actionable message instead of a bare HTTP 500.
            logging.getLogger('auth').error(
                "Login lookup failed (%s)", type(lookup_error).__name__,
                exc_info=lookup_error)
            flash(
                'Login is temporarily unavailable because the database could not '
                'be read. Please contact the administrator.',
                'danger',
            )
            return render_template('login.html'), 503

        def _verify_and_upgrade_password(u, raw_password):
            raw_password = str(raw_password or '')
            if not u or not raw_password:
                return False

            stored_hash = (getattr(u, 'password_hash', None) or '').strip()
            stored_plain = (getattr(u, 'password_plain', None) or '').strip()
            # Manual inserts sometimes store the literal strings 'null' or
            # 'none' instead of an empty value — treat those as "no password
            # set", never as a credential that can match typed input.
            if stored_hash.lower() in ('null', 'none'):
                stored_hash = ''
            if stored_plain.lower() in ('null', 'none'):
                stored_plain = ''

            # 1) Normal Werkzeug hash verification.
            if stored_hash:
                try:
                    if check_password_hash(stored_hash, raw_password):
                        # A successful hash login no longer needs the legacy
                        # plaintext fallback. Clear it without logging either
                        # value; a commit failure must not lock the user out.
                        if stored_plain:
                            try:
                                u.password_plain = None
                                db.session.commit()
                            except Exception:
                                db.session.rollback()
                        return True
                except Exception:
                    # Some legacy DBs stored plaintext in password_hash; fall back below.
                    pass

            # 2) Legacy plaintext fallbacks (upgrade on success).
            legacy_match = False
            if stored_plain and stored_plain == raw_password:
                legacy_match = True
            elif stored_hash and stored_hash == raw_password:
                legacy_match = True

            if legacy_match:
                try:
                    u.password_hash = generate_password_hash(raw_password)
                    u.password_plain = None
                    db.session.commit()
                except Exception:
                    db.session.rollback()
                return True

            return False

        # Verify against every twin row — first match wins.  CHG-0085:
        # active rows are tried before suspended ones (oldest first within
        # each group).  Previously the oldest matching row won outright, so
        # a suspended twin sharing the password permanently locked out its
        # active twin ("Account suspended" for a healthy account).  If no
        # active row matches but a suspended one does, the fail-closed
        # suspended branch below still applies.
        user = None
        _ordered_candidates = (
            [c for c in matches if c.is_active]
            + [c for c in matches if not c.is_active]
        )
        for _candidate in _ordered_candidates:
            if _verify_and_upgrade_password(_candidate, password):
                user = _candidate
                break

        if user is not None:
            login_throttle.record_success(_client_ip, username_norm)
            if not user.is_active:
                try:
                    from app.services.activity_capture import log_event
                    log_event(
                        'login', 'login', result='blocked', module='auth',
                        entity_type='User', entity_id=getattr(user, 'id', None),
                        entity_label=user.username,
                        summary=f'Suspended account "{user.username}" tried to sign in from {_client_ip}',
                    )
                except Exception:
                    pass
                flash('Account suspended', 'danger')
                return render_template('login.html')
            # Start every sign-in from a clean session: keys left behind by a
            # previous login on this browser (role, custom data) must never
            # leak into the new identity.  Honour the remember-me checkbox
            # instead of forcing it on for everyone.
            session.clear()
            login_user(user, remember=remember)
            # CHG-0084: a stale remember_token from a previous identity on
            # this browser must not survive a no-remember sign-in (it is
            # ignored while this session lives, but would auto-resurrect the
            # old user later). Re-arm cookie deletion unless remember was
            # checked — login_user's after-request hook honours `_remember`.
            if not remember:
                session['_remember'] = 'clear'
            session.permanent = True
            session['role'] = user.role
            # Bind this browser session to the password that just verified.
            # Changing the password later invalidates it (see load_user).
            from utils.sessions import password_fingerprint
            session['pw_fp'] = password_fingerprint(user)
            # Session bookkeeping is best-effort: a failure here must never
            # turn a successful login into an HTTP 500.
            try:
                from utils.sessions import open_login_session
                open_login_session(user)
            except Exception:
                try:
                    db.session.rollback()
                except Exception:
                    pass
                logging.getLogger('auth').exception(
                    "Could not record the login session for %s", user.username
                )
            try:
                from app.services.activity_capture import log_event
                from app.services.presence import record_heartbeat
                log_event(
                    'login', 'login', result='success', module='auth',
                    entity_type='User', entity_id=getattr(user, 'id', None),
                    entity_label=user.username,
                    summary=f'{user.username} signed in from {_client_ip}'
                            + (f' ({_ua_short})' if _ua_short else ''),
                )
                # First presence beat immediately, so the Users tab shows the
                # new session as ONLINE the moment the dashboard renders.
                record_heartbeat(user, path=request.path, title='Signing in',
                                 visible=True, idle_sec=0)
            except Exception:
                pass
            next_url = request.args.get('next') or ''
            if not next_url.startswith('/') or next_url.startswith('//'):
                next_url = ''
            return redirect(next_url or url_for('index'))
        login_throttle.record_failure(_client_ip, username_norm)
        try:
            from app.services.activity_capture import log_event
            log_event(
                'login', 'login', result='failed', module='auth',
                entity_type='User', entity_label=(username or '')[:200],
                summary=f'Failed sign-in for "{username}" from {_client_ip}'
                        f' (account {"exists" if matches else "not found"})',
            )
        except Exception:
            pass
        try:
            logging.getLogger('auth').info(
                "Login failed username=%s exists=%s has_hash=%s",
                username,
                bool(matches),
                bool(getattr(matches[0] if matches else None, 'password_hash', None))
            )
        except Exception:
            pass
        flash('Invalid Credentials', 'danger')
    return render_template('login.html')


@bp.route('/root/recovery', methods=['GET', 'POST'])
def root_recovery():
    require_root()
    root_username = os.environ.get('ROOT_USERNAME', 'root')
    if request.method == 'POST':
        username = (request.form.get('username') or '').strip()
        recovery_code = (request.form.get('recovery_code') or '').strip().upper()
        new_password = str(request.form.get('new_password') or '')
        confirm_password = str(request.form.get('confirm_password') or '')

        if username != root_username:
            flash('Recovery failed. Invalid credentials.', 'danger')
            return render_template('root_recovery.html', root_username=root_username)
        if not recovery_code or not new_password:
            flash('Recovery code and new password are required.', 'danger')
            return render_template('root_recovery.html', root_username=root_username)
        if len(new_password) < 8:
            flash('New password must be at least 8 characters.', 'danger')
            return render_template('root_recovery.html', root_username=root_username)
        if new_password != confirm_password:
            flash('Password confirmation does not match.', 'danger')
            return render_template('root_recovery.html', root_username=root_username)

        # CHG-0085: reset EVERY row for this username (case-insensitively).
        # ``username`` has no unique constraint, so duplicate root rows are
        # possible; resetting only ``.first()`` left the twin's old password
        # working — a silent way back into a supposedly recovered account.
        root_users = (
            User.query
            .filter(func.lower(func.trim(User.username)) == root_username.strip().lower())
            .order_by(User.id.asc())
            .all()
        )
        if not root_users:
            flash('Root account not found.', 'danger')
            return render_template('root_recovery.html', root_username=root_username)

        hit = _consume_root_recovery_code(root_username, recovery_code)
        if not hit:
            flash('Invalid or already used recovery code.', 'danger')
            return render_template('root_recovery.html', root_username=root_username)

        new_hash = generate_password_hash(new_password)
        for root_user in root_users:
            root_user.password_hash = new_hash
            root_user.password_plain = None
        db.session.commit()
        flash('Root password reset successful. Please login with new password.', 'success')
        return redirect(url_for('login'))

    return render_template('root_recovery.html', root_username=root_username)


@bp.route('/root/recovery_codes', methods=['GET', 'POST'])
@login_required
def root_recovery_codes():
    require_root()
    root_username = os.environ.get('ROOT_USERNAME', 'root')
    generated_codes = []

    if request.method == 'POST':
        action = (request.form.get('action') or '').strip().lower()
        if action == 'generate':
            note = (request.form.get('note') or '').strip()
            generated_codes = _create_root_recovery_codes(username=root_username, count=10, note=note)
            db.session.commit()
            audit_log(current_user, None, 'root.recovery_codes.generate', f'count=10 username={root_username}')
            flash('New offline recovery codes generated. Save them now; they will not be shown again.', 'success')
        elif action == 'revoke_unused':
            deleted = RootRecoveryCode.query.filter(
                RootRecoveryCode.username == root_username,
                RootRecoveryCode.used_at.is_(None)
            ).delete(synchronize_session=False)
            db.session.commit()
            audit_log(current_user, None, 'root.recovery_codes.revoke', f'deleted={deleted} username={root_username}')
            flash(f'Revoked {deleted} unused recovery codes.', 'warning')

    codes = RootRecoveryCode.query.filter(
        RootRecoveryCode.username == root_username
    ).order_by(RootRecoveryCode.created_at.desc()).all()
    unused_count = sum(1 for c in codes if c.used_at is None)
    used_count = sum(1 for c in codes if c.used_at is not None)

    return render_template(
        'root_recovery_codes.html',
        root_username=root_username,
        generated_codes=generated_codes,
        unused_count=unused_count,
        used_count=used_count,
        codes=codes
    )


@bp.route('/logout', methods=['POST'])
@login_required
def logout():
    # CHG-0084: emit the signed-out event FIRST, while actor (current_user)
    # and session_sid (ams_sid) are still live — after logout_user() the
    # actor is anonymous and close_login_session pops the sid.
    try:
        from app.services.activity_capture import log_event
        log_event(
            'login', 'logout', result='logout', module='auth',
            entity_type='User', entity_id=getattr(current_user, 'id', None),
            entity_label=getattr(current_user, 'username', None),
            summary=f'{getattr(current_user, "username", "?")} signed out',
        )
    except Exception:
        pass
    # Bookkeeping must never block the logout itself: if closing the
    # tracked session fails, the user still has to end up signed out —
    # a half-done logout is how a shared browser keeps showing the
    # previous user.
    try:
        from utils.sessions import close_login_session
        close_login_session(current_user)
    except Exception:
        try:
            db.session.rollback()
        except Exception:
            pass
        logging.getLogger('auth').exception(
            "Could not close the login session for %s",
            getattr(current_user, 'username', '?'),
        )
    try:
        logout_user()
    except Exception:
        logging.getLogger('auth').exception("logout_user failed")
    # Wipe every remaining key of this identity, but keep the remember
    # cookie's deletion marker: flask-login's after_request hook reads
    # session['_remember'] == 'clear' to actually delete the cookie, and
    # without it the old user would be silently re-authenticated later.
    session.clear()
    if 'remember_token' in request.cookies:
        session['_remember'] = 'clear'
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))


@bp.route('/root/backup-settings')
@login_required
def root_backup_settings():
    require_root()
    row = _get_or_create_root_backup_settings()
    history_rows = RootBackupEmailHistory.query.order_by(RootBackupEmailHistory.created_at.desc()).limit(200).all()
    return render_template('root_backup_settings.html', row=row, history_rows=history_rows)


@bp.route('/root/backup-settings/save', methods=['POST'])
@login_required
def root_backup_settings_save():
    require_root()
    row = _get_or_create_root_backup_settings()

    row.enabled = ('enabled' in request.form)
    row.frequency = 'hourly'
    row.recipient_emails = (request.form.get('recipient_emails') or '').strip()
    row.include_full_raw_xlsx = ('include_full_raw_xlsx' in request.form)
    row.include_sqlite_db = ('include_sqlite_db' in request.form)
    row.subject_prefix = (request.form.get('subject_prefix') or 'PWARE Root Backup').strip() or 'PWARE Root Backup'
    try:
        keep_count = int(request.form.get('keep_history_count') or row.keep_history_count or 200)
    except Exception:
        keep_count = 200
    row.keep_history_count = max(10, min(5000, keep_count))

    if not row.include_full_raw_xlsx and not row.include_sqlite_db:
        flash('Select at least one backup payload (XLSX or DB).', 'danger')
        return redirect(url_for('root_backup_settings'))

    db.session.commit()
    _cleanup_root_backup_history(row.keep_history_count)
    flash('Root backup settings updated.', 'success')
    return redirect(url_for('root_backup_settings'))


@bp.route('/root/backup-settings/send-now', methods=['POST'])
@login_required
def root_backup_settings_send_now():
    require_root()
    ok, msg = _send_hourly_all_tenants_backup_email(trigger_type='manual-send-now', force_send=True)
    flash(msg, 'success' if ok else 'danger')
    return redirect(url_for('root_backup_settings'))


@bp.route('/root/backup-settings/history/download/<int:history_id>')
@login_required
def root_backup_settings_history_download(history_id):
    require_root()
    row = db.session.get(RootBackupEmailHistory, history_id)
    if not row:
        flash('History record not found.', 'danger')
        return redirect(url_for('root_backup_settings'))
    fpath = (row.backup_path or '').strip()
    if not fpath or not os.path.exists(fpath):
        flash('Backup ZIP not found on disk.', 'danger')
        return redirect(url_for('root_backup_settings'))
    if os.path.isdir(fpath):
        # Official backups are private directories. Build the legacy download
        # in memory so no second persistent ZIP can accumulate.
        payload = io.BytesIO()
        with zipfile.ZipFile(payload, mode='w', compression=zipfile.ZIP_DEFLATED) as archive:
            for root, _, names in os.walk(fpath):
                for name in sorted(names):
                    item = os.path.join(root, name)
                    archive.write(item, os.path.relpath(item, fpath))
        payload.seek(0)
        download = payload
    else:
        download = fpath
    return send_file(
        download,
        as_attachment=True,
        download_name=_download_filename('ROOTBACKUP', 'zip'),
        mimetype='application/zip'
    )


@bp.route('/root/backup-settings/history/clear', methods=['POST'])
@login_required
def root_backup_settings_history_clear():
    require_root()
    rows = RootBackupEmailHistory.query.all()
    removed = 0
    for r in rows:
        fpath = (r.backup_path or '').strip()
        if fpath and os.path.exists(fpath):
            try:
                os.remove(fpath)
            except Exception:
                pass
        db.session.delete(r)
        removed += 1
    db.session.commit()
    flash(f'Cleared root backup history ({removed} record(s)).', 'success')
    return redirect(url_for('root_backup_settings'))


