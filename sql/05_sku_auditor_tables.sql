-- ============================================================
-- OpenClaw — SKU Auditor (Agent 5) Postgres Tables
-- Path: /opt/openclaw/sql/05_sku_auditor_tables.sql
-- Run AFTER 01_scout_tables.sql
--
-- SKU Auditor — full catalogue audit for listing health
-- Missing images, incomplete bullets, suppressed listings,
-- low reviews, poor A+ content, NNV (Negative Net Value) SKUs
-- ============================================================

-- Role create pannu
DO $$ BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'role_sku_auditor') THEN
        CREATE ROLE role_sku_auditor LOGIN PASSWORD 'CHANGE_ME_sku_auditor';
    END IF;
END $$;

COMMENT ON ROLE role_sku_auditor IS
    'SKU Auditor — SELECT on SKU catalogue/listing data/margin_daily, '
    'INSERT on sku_audit_log/sku_flags. Read-only agent.';


-- SKU audit log — full audit results per run
CREATE TABLE IF NOT EXISTS sku_audit_log (
    id                  SERIAL PRIMARY KEY,
    asin                VARCHAR(20) NOT NULL,
    product_name        VARCHAR(500),
    category            VARCHAR(50),
    audit_date          DATE NOT NULL DEFAULT CURRENT_DATE,
    audit_type          VARCHAR(50) NOT NULL,            -- 'MISSING_IMAGE','INCOMPLETE_BULLETS','SUPPRESSED','LOW_REVIEWS','NO_APLUS','NNV'
    severity            VARCHAR(20) NOT NULL,            -- 'CRITICAL','HIGH','MEDIUM','LOW'
    issue_description   TEXT NOT NULL,
    listing_completeness_pct DECIMAL(5, 2),
    image_count         INTEGER,
    bullet_count        INTEGER,
    review_count        INTEGER,
    review_avg_rating   DECIMAL(3, 2),
    has_aplus_content   BOOLEAN,
    is_nnv              BOOLEAN DEFAULT FALSE,           -- Negative Net Value
    net_margin_pct      DECIMAL(8, 4),                   -- From margin_daily
    monthly_revenue_gbp DECIMAL(12, 2),
    suggested_action    TEXT,
    resolved_yn         BOOLEAN DEFAULT FALSE,
    created_at          TIMESTAMP DEFAULT NOW()
);


-- SKU flags — Scout reads this for briefing
CREATE TABLE IF NOT EXISTS sku_flags (
    flag_id             SERIAL PRIMARY KEY,
    asin                VARCHAR(20) NOT NULL,
    flag_date           DATE NOT NULL DEFAULT CURRENT_DATE,
    flag_type           VARCHAR(50) NOT NULL,
    severity            VARCHAR(20) NOT NULL,
    category            VARCHAR(50),
    alert_summary       TEXT NOT NULL,
    suggested_action    TEXT,
    scout_read          BOOLEAN DEFAULT FALSE,
    created_at          TIMESTAMP DEFAULT NOW()
);


-- SKU audit alerts — append only, Scout reads
CREATE TABLE IF NOT EXISTS sku_audit_alerts (
    alert_id            SERIAL PRIMARY KEY,
    asin                VARCHAR(20) NOT NULL,
    alert_date          DATE NOT NULL DEFAULT CURRENT_DATE,
    audit_type          VARCHAR(50) NOT NULL,
    severity            VARCHAR(20) NOT NULL,
    issue_description   TEXT,
    alert_summary       TEXT NOT NULL,
    suggested_action    TEXT,
    category            VARCHAR(50),
    scout_read          BOOLEAN DEFAULT FALSE,
    created_at          TIMESTAMP DEFAULT NOW()
);


-- Agent run log
CREATE TABLE IF NOT EXISTS sku_auditor_run_log (
    run_id              SERIAL PRIMARY KEY,
    run_date            DATE NOT NULL DEFAULT CURRENT_DATE,
    start_time          TIMESTAMP NOT NULL DEFAULT NOW(),
    end_time            TIMESTAMP,
    status              VARCHAR(20) DEFAULT 'RUNNING',
    total_skus_scanned  INTEGER DEFAULT 0,
    issues_found        INTEGER DEFAULT 0,
    nnv_skus_found      INTEGER DEFAULT 0,
    duration_seconds    INTEGER,
    notes               TEXT,
    created_at          TIMESTAMP DEFAULT NOW()
);


-- INDEXES
CREATE INDEX IF NOT EXISTS idx_sku_audit_asin ON sku_audit_log(asin, audit_date);
CREATE INDEX IF NOT EXISTS idx_sku_audit_type ON sku_audit_log(audit_type);
CREATE INDEX IF NOT EXISTS idx_sku_flags_date ON sku_flags(flag_date);
CREATE INDEX IF NOT EXISTS idx_sku_alerts_date ON sku_audit_alerts(alert_date);


-- GRANTS
GRANT SELECT ON margin_daily TO role_sku_auditor;
GRANT SELECT ON sku_cogs TO role_sku_auditor;
GRANT SELECT, INSERT ON sku_audit_log TO role_sku_auditor;
GRANT SELECT, INSERT ON sku_flags TO role_sku_auditor;
GRANT SELECT, INSERT ON sku_audit_alerts TO role_sku_auditor;
GRANT SELECT, INSERT ON sku_auditor_run_log TO role_sku_auditor;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO role_sku_auditor;

-- Scout reads SKU Auditor output
GRANT SELECT ON sku_audit_alerts TO role_scout;
GRANT SELECT ON sku_flags TO role_scout;
GRANT SELECT ON sku_auditor_run_log TO role_scout;
