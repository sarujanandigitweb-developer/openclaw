-- OpenShell Postgres permissions for ppc-monitor
-- Role: openclaw_ppc_monitor
-- Compiled: 2026-04-15T04:50:37.784947

-- Revoke all first (deny-by-default)
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM openclaw_ppc_monitor;

GRANT SELECT ON asin_daily_snapshots TO openclaw_ppc_monitor;
GRANT SELECT ON margin_daily TO openclaw_ppc_monitor;
GRANT SELECT ON margin_alerts TO openclaw_ppc_monitor;
GRANT SELECT ON domain_owners TO openclaw_ppc_monitor;
GRANT SELECT ON ppc_daily TO openclaw_ppc_monitor;
GRANT INSERT ON ppc_daily TO openclaw_ppc_monitor;
GRANT SELECT ON ppc_baseline TO openclaw_ppc_monitor;
GRANT INSERT ON ppc_baseline TO openclaw_ppc_monitor;
GRANT UPDATE ON ppc_baseline TO openclaw_ppc_monitor;
GRANT SELECT ON ppc_alerts TO openclaw_ppc_monitor;
GRANT INSERT ON ppc_alerts TO openclaw_ppc_monitor;
GRANT SELECT ON ppc_search_terms TO openclaw_ppc_monitor;
GRANT INSERT ON ppc_search_terms TO openclaw_ppc_monitor;
GRANT SELECT ON ppc_budget_log TO openclaw_ppc_monitor;
GRANT INSERT ON ppc_budget_log TO openclaw_ppc_monitor;
GRANT SELECT ON ppc_run_log TO openclaw_ppc_monitor;
GRANT INSERT ON ppc_run_log TO openclaw_ppc_monitor;
GRANT UPDATE ON ppc_run_log TO openclaw_ppc_monitor;
GRANT SELECT ON ppc_daily_summary TO openclaw_ppc_monitor;
GRANT INSERT ON ppc_daily_summary TO openclaw_ppc_monitor;
GRANT INSERT ON escalation_display TO openclaw_ppc_monitor;

-- Grant sequence usage
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO openclaw_ppc_monitor;