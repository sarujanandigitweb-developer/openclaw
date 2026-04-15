-- OpenShell Postgres permissions for margin-guard
-- Role: openclaw_margin_guard
-- Compiled: 2026-04-15T04:50:37.780686

-- Revoke all first (deny-by-default)
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM openclaw_margin_guard;

GRANT SELECT ON sku_cogs TO openclaw_margin_guard;
GRANT SELECT ON sku_postage_rates TO openclaw_margin_guard;
GRANT SELECT ON sku_replacements TO openclaw_margin_guard;
GRANT SELECT ON asin_daily_snapshots TO openclaw_margin_guard;
GRANT SELECT ON margin_daily TO openclaw_margin_guard;
GRANT INSERT ON margin_daily TO openclaw_margin_guard;
GRANT SELECT ON margin_baseline TO openclaw_margin_guard;
GRANT INSERT ON margin_baseline TO openclaw_margin_guard;
GRANT UPDATE ON margin_baseline TO openclaw_margin_guard;
GRANT SELECT ON margin_alerts TO openclaw_margin_guard;
GRANT INSERT ON margin_alerts TO openclaw_margin_guard;
GRANT SELECT ON margin_config_log TO openclaw_margin_guard;
GRANT INSERT ON margin_config_log TO openclaw_margin_guard;
GRANT INSERT ON escalation_display TO openclaw_margin_guard;

-- Grant sequence usage
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO openclaw_margin_guard;