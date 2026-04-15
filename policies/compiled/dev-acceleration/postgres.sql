-- OpenShell Postgres permissions for dev-acceleration
-- Role: openclaw_dev_acceleration
-- Compiled: 2026-04-15T04:50:37.776977

-- Revoke all first (deny-by-default)
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM openclaw_dev_acceleration;

GRANT SELECT ON dev_tasks TO openclaw_dev_acceleration;
GRANT SELECT ON sprint_log TO openclaw_dev_acceleration;
GRANT SELECT ON registered_agents TO openclaw_dev_acceleration;
GRANT SELECT ON dev_signals TO openclaw_dev_acceleration;
GRANT INSERT ON dev_signals TO openclaw_dev_acceleration;
GRANT SELECT ON dev_alerts TO openclaw_dev_acceleration;
GRANT INSERT ON dev_alerts TO openclaw_dev_acceleration;
GRANT SELECT ON dev_accel_run_log TO openclaw_dev_acceleration;
GRANT INSERT ON dev_accel_run_log TO openclaw_dev_acceleration;
GRANT UPDATE ON dev_accel_run_log TO openclaw_dev_acceleration;

-- Grant sequence usage
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO openclaw_dev_acceleration;