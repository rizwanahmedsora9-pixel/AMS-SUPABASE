"""The System sidebar submenu contains ONLY Settings (operator, 2026-12-20).

Import & Export, SQLite to Online, CSV to Supabase, Legacy Data Migration
and Logs & Activity are delisted from the menu — they will be written
again later. Their routes/pages remain reachable; only the menu is clean.
"""

from app.services.sidebar_nav import LINK_BY_KEY, SIDEBAR_LINKS

REMOVED_KEYS = (
    'import_export',
    'sqlite_supabase_preview',
    'csv_to_supabase',
    'legacy_migration',
    'logs',
)


def test_system_category_lists_only_settings():
    system_keys = [link.key for link in SIDEBAR_LINKS
                   if link.default_category == 'system']
    assert system_keys == ['settings']


def test_removed_links_are_gone_from_registry():
    for key in REMOVED_KEYS:
        assert key not in LINK_BY_KEY, key


def test_settings_link_survives_with_its_access_rule():
    settings = LINK_BY_KEY['settings']
    assert settings.label == 'Settings'
    assert settings.fallback_url == '/settings'
