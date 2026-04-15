-- ============================================================
-- OpenClaw — Shopify SEO Rescue (Agent 7) Postgres Tables
-- Path: /opt/openclaw/sql/07_shopify_seo_tables.sql
-- Run AFTER 01_scout_tables.sql
--
-- Shopify SEO Rescue — the ONLY write-capable agent
-- Generates improved titles/descriptions via Claude API
-- Queues for HUMAN APPROVAL before anything goes live
-- OpenShell MUST be in place before production deployment
-- ============================================================

-- Role create pannu
DO $$ BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'role_shopify_seo') THEN
        CREATE ROLE role_shopify_seo LOGIN PASSWORD 'CHANGE_ME_shopify_seo';
    END IF;
END $$;

COMMENT ON ROLE role_shopify_seo IS
    'Shopify SEO Rescue — SELECT on GSC data/Shopify catalogue, '
    'INSERT on seo_rescue_queue/seo_actions_log. '
    'WRITE-CAPABLE agent — OpenShell required before production.';


-- SEO rescue queue — WRITE-CAPABLE (human approval required)
-- Ithu thaan the only table where an agent writes content
-- that COULD go live — but only after human approval
CREATE TABLE IF NOT EXISTS seo_rescue_queue (
    queue_id            SERIAL PRIMARY KEY,
    product_id          VARCHAR(50) NOT NULL,             -- Shopify product ID
    product_title       VARCHAR(500),
    product_url         VARCHAR(1000),
    category            VARCHAR(50),
    seo_score           DECIMAL(5, 2),                    -- Composite SEO score
    issue_type          VARCHAR(50) NOT NULL,             -- 'LOW_CTR','LOW_IMPRESSIONS','DECLINING_POSITION','POOR_META'
    priority            VARCHAR(20) NOT NULL,             -- 'CRITICAL','HIGH','MEDIUM','LOW'

    -- Current content
    current_title       VARCHAR(500),
    current_description TEXT,
    current_meta_title  VARCHAR(200),
    current_meta_desc   VARCHAR(500),

    -- Proposed content (Claude API generated)
    proposed_title      VARCHAR(500),
    proposed_description TEXT,
    proposed_meta_title VARCHAR(200),
    proposed_meta_desc  VARCHAR(500),

    -- GSC metrics
    gsc_impressions_30d INTEGER,
    gsc_clicks_30d      INTEGER,
    gsc_ctr             DECIMAL(8, 6),
    gsc_avg_position    DECIMAL(6, 2),

    -- Approval workflow
    approval_status     VARCHAR(20) DEFAULT 'PENDING',    -- 'PENDING','APPROVED','REJECTED','DEPLOYED'
    approved_by         VARCHAR(100),
    approved_at         TIMESTAMP,
    deployed_at         TIMESTAMP,
    rejection_reason    TEXT,

    alert_summary       TEXT NOT NULL,
    suggested_action    TEXT,
    scout_read          BOOLEAN DEFAULT FALSE,
    created_at          TIMESTAMP DEFAULT NOW(),
    updated_at          TIMESTAMP DEFAULT NOW()
);

COMMENT ON TABLE seo_rescue_queue IS
    'WRITE-CAPABLE queue — human approval REQUIRED before deployment. '
    'approval_status must be APPROVED before any content goes live.';


-- SEO actions log — permanent audit trail
CREATE TABLE IF NOT EXISTS seo_actions_log (
    action_id           SERIAL PRIMARY KEY,
    queue_id            INTEGER REFERENCES seo_rescue_queue(queue_id),
    product_id          VARCHAR(50) NOT NULL,
    action_type         VARCHAR(30) NOT NULL,             -- 'GENERATED','APPROVED','REJECTED','DEPLOYED','ROLLED_BACK'
    action_by           VARCHAR(100),                     -- 'agent' or human name
    action_detail       TEXT,
    previous_content    JSONB,                            -- Snapshot before change
    new_content         JSONB,                            -- Snapshot after change
    created_at          TIMESTAMP DEFAULT NOW()
);


-- GSC data snapshots (Google Search Console)
CREATE TABLE IF NOT EXISTS gsc_product_data (
    id                  SERIAL PRIMARY KEY,
    product_id          VARCHAR(50) NOT NULL,
    product_url         VARCHAR(1000),
    date                DATE NOT NULL DEFAULT CURRENT_DATE,
    impressions         INTEGER DEFAULT 0,
    clicks              INTEGER DEFAULT 0,
    ctr                 DECIMAL(8, 6),
    avg_position        DECIMAL(6, 2),
    top_queries         JSONB,                            -- Top 10 search queries
    created_at          TIMESTAMP DEFAULT NOW(),
    UNIQUE (product_id, date)
);


-- Shopify product catalogue snapshot
CREATE TABLE IF NOT EXISTS shopify_products (
    id                  SERIAL PRIMARY KEY,
    product_id          VARCHAR(50) NOT NULL UNIQUE,
    title               VARCHAR(500),
    description         TEXT,
    meta_title          VARCHAR(200),
    meta_description    VARCHAR(500),
    product_type        VARCHAR(100),
    tags                TEXT,
    status              VARCHAR(20) DEFAULT 'active',
    revenue_30d_gbp     DECIMAL(12, 2),
    last_synced_at      TIMESTAMP DEFAULT NOW()
);


-- Agent run log
CREATE TABLE IF NOT EXISTS seo_rescue_run_log (
    run_id              SERIAL PRIMARY KEY,
    run_date            DATE NOT NULL DEFAULT CURRENT_DATE,
    start_time          TIMESTAMP NOT NULL DEFAULT NOW(),
    end_time            TIMESTAMP,
    status              VARCHAR(20) DEFAULT 'RUNNING',
    products_scanned    INTEGER DEFAULT 0,
    products_queued     INTEGER DEFAULT 0,
    content_generated   INTEGER DEFAULT 0,
    protected_skus_skipped INTEGER DEFAULT 0,
    duration_seconds    INTEGER,
    notes               TEXT,
    created_at          TIMESTAMP DEFAULT NOW()
);


-- INDEXES
CREATE INDEX IF NOT EXISTS idx_seo_queue_status ON seo_rescue_queue(approval_status);
CREATE INDEX IF NOT EXISTS idx_seo_queue_priority ON seo_rescue_queue(priority);
CREATE INDEX IF NOT EXISTS idx_seo_actions_product ON seo_actions_log(product_id);
CREATE INDEX IF NOT EXISTS idx_gsc_product_date ON gsc_product_data(product_id, date);
CREATE INDEX IF NOT EXISTS idx_shopify_products_id ON shopify_products(product_id);


-- GRANTS
GRANT SELECT ON gsc_product_data TO role_shopify_seo;
GRANT SELECT ON shopify_products TO role_shopify_seo;
GRANT SELECT, INSERT, UPDATE ON seo_rescue_queue TO role_shopify_seo;
GRANT SELECT, INSERT ON seo_actions_log TO role_shopify_seo;
GRANT SELECT, INSERT ON seo_rescue_run_log TO role_shopify_seo;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO role_shopify_seo;

-- Scout reads SEO output
GRANT SELECT ON seo_rescue_queue TO role_scout;
GRANT SELECT ON seo_rescue_run_log TO role_scout;
