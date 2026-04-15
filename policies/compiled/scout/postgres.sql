-- OpenShell Postgres permissions for scout
-- Role: openclaw_scout
-- Compiled: 2026-04-15T04:50:37.790497

-- Revoke all first (deny-by-default)
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM openclaw_scout;

GRANT SELECT ON heartbeat_log TO openclaw_scout;
GRANT INSERT ON heartbeat_log TO openclaw_scout;
GRANT UPDATE ON heartbeat_log TO openclaw_scout;
GRANT SELECT ON briefing_log TO openclaw_scout;
GRANT INSERT ON briefing_log TO openclaw_scout;
GRANT UPDATE ON briefing_log TO openclaw_scout;
GRANT SELECT ON dashboard_snapshots TO openclaw_scout;
GRANT INSERT ON dashboard_snapshots TO openclaw_scout;
GRANT SELECT ON scout_priority_queue TO openclaw_scout;
GRANT INSERT ON scout_priority_queue TO openclaw_scout;
GRANT DELETE ON scout_priority_queue TO openclaw_scout;
GRANT SELECT ON escalation_display TO openclaw_scout;
GRANT INSERT ON escalation_display TO openclaw_scout;
GRANT UPDATE ON escalation_display TO openclaw_scout;
GRANT SELECT ON immediate_escalation_log TO openclaw_scout;
GRANT INSERT ON immediate_escalation_log TO openclaw_scout;
GRANT SELECT ON registered_agents TO openclaw_scout;
GRANT UPDATE ON registered_agents TO openclaw_scout;
GRANT SELECT ON domain_owners TO openclaw_scout;
GRANT SELECT ON decay_alerts TO openclaw_scout;
GRANT SELECT ON margin_alerts TO openclaw_scout;
GRANT SELECT ON ppc_alerts TO openclaw_scout;
GRANT SELECT ON sku_audit_alerts TO openclaw_scout;
GRANT SELECT ON dev_alerts TO openclaw_scout;
GRANT SELECT ON seo_rescue_queue TO openclaw_scout;
GRANT SELECT ON asin_daily_snapshots TO openclaw_scout;
GRANT SELECT ON margin_daily TO openclaw_scout;
GRANT SELECT ON ppc_run_log TO openclaw_scout;
GRANT SELECT ON decay_agent_run_log TO openclaw_scout;

-- Grant sequence usage
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO openclaw_scout;