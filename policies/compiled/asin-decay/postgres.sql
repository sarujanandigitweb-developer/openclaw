-- OpenShell Postgres permissions for asin-decay
-- Role: openclaw_asin_decay
-- Compiled: 2026-04-15T04:50:37.773537

-- Revoke all first (deny-by-default)
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM openclaw_asin_decay;

GRANT SELECT ON asin_watchlist TO openclaw_asin_decay;
GRANT SELECT ON asin_daily_snapshots TO openclaw_asin_decay;
GRANT INSERT ON asin_daily_snapshots TO openclaw_asin_decay;
GRANT UPDATE ON asin_daily_snapshots TO openclaw_asin_decay;
GRANT SELECT ON category_benchmarks TO openclaw_asin_decay;
GRANT INSERT ON category_benchmarks TO openclaw_asin_decay;
GRANT SELECT ON asin_decay_scores TO openclaw_asin_decay;
GRANT INSERT ON asin_decay_scores TO openclaw_asin_decay;
GRANT SELECT ON decay_alerts TO openclaw_asin_decay;
GRANT INSERT ON decay_alerts TO openclaw_asin_decay;
GRANT SELECT ON decay_agent_run_log TO openclaw_asin_decay;
GRANT INSERT ON decay_agent_run_log TO openclaw_asin_decay;
GRANT UPDATE ON decay_agent_run_log TO openclaw_asin_decay;
GRANT SELECT ON keyword_tracking TO openclaw_asin_decay;
GRANT INSERT ON keyword_tracking TO openclaw_asin_decay;
GRANT SELECT ON listing_change_log TO openclaw_asin_decay;
GRANT INSERT ON listing_change_log TO openclaw_asin_decay;
GRANT INSERT ON escalation_display TO openclaw_asin_decay;

-- Grant sequence usage
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO openclaw_asin_decay;