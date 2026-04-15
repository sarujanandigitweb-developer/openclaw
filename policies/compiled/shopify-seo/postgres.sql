-- OpenShell Postgres permissions for shopify-seo
-- Role: openclaw_shopify_seo
-- Compiled: 2026-04-15T04:50:37.793928

-- Revoke all first (deny-by-default)
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM openclaw_shopify_seo;

GRANT SELECT ON gsc_product_data TO openclaw_shopify_seo;
GRANT SELECT ON shopify_products TO openclaw_shopify_seo;
GRANT SELECT ON seo_rescue_queue TO openclaw_shopify_seo;
GRANT INSERT ON seo_rescue_queue TO openclaw_shopify_seo;
GRANT UPDATE ON seo_rescue_queue TO openclaw_shopify_seo;
GRANT SELECT ON seo_actions_log TO openclaw_shopify_seo;
GRANT INSERT ON seo_actions_log TO openclaw_shopify_seo;
GRANT SELECT ON seo_rescue_run_log TO openclaw_shopify_seo;
GRANT INSERT ON seo_rescue_run_log TO openclaw_shopify_seo;
GRANT UPDATE ON seo_rescue_run_log TO openclaw_shopify_seo;

-- Grant sequence usage
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO openclaw_shopify_seo;