-- OpenShell Postgres permissions for sku-auditor
-- Role: openclaw_sku_auditor
-- Compiled: 2026-04-15T04:50:37.797376

-- Revoke all first (deny-by-default)
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM openclaw_sku_auditor;

GRANT SELECT ON asin_daily_snapshots TO openclaw_sku_auditor;
GRANT SELECT ON margin_daily TO openclaw_sku_auditor;
GRANT SELECT ON sku_cogs TO openclaw_sku_auditor;
GRANT SELECT ON asin_watchlist TO openclaw_sku_auditor;
GRANT SELECT ON sku_audit_log TO openclaw_sku_auditor;
GRANT INSERT ON sku_audit_log TO openclaw_sku_auditor;
GRANT SELECT ON sku_flags TO openclaw_sku_auditor;
GRANT INSERT ON sku_flags TO openclaw_sku_auditor;
GRANT SELECT ON sku_audit_alerts TO openclaw_sku_auditor;
GRANT INSERT ON sku_audit_alerts TO openclaw_sku_auditor;
GRANT SELECT ON sku_auditor_run_log TO openclaw_sku_auditor;
GRANT INSERT ON sku_auditor_run_log TO openclaw_sku_auditor;
GRANT UPDATE ON sku_auditor_run_log TO openclaw_sku_auditor;

-- Grant sequence usage
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO openclaw_sku_auditor;