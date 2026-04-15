SET ROLE openclaw_margin_guard;
SELECT * FROM ppc_campaigns LIMIT 1;
-- Expected: ERROR: permission denied for table ppc_campaigns
