-- ============================================================
-- OpenClaw — Margin Guard (Agent 3) Postgres Tables
-- Path: /opt/openclaw/sql/03_margin_tables.sql
-- Run AFTER 01_scout_tables.sql
-- ============================================================


-- Daily margin per SKU — agent writes every HEARTBEAT
CREATE TABLE IF NOT EXISTS margin_daily (
    id                  SERIAL PRIMARY KEY,
    asin                VARCHAR(20) NOT NULL,
    channel             VARCHAR(20) NOT NULL DEFAULT 'amazon_uk', -- 'amazon_uk','amazon_de','shopify'
    date                DATE NOT NULL DEFAULT CURRENT_DATE,
    selling_price       DECIMAL(10, 2),
    cogs                DECIMAL(10, 2),
    vat                 DECIMAL(10, 2),
    amazon_fees         DECIMAL(10, 2),
    postage_cost        DECIMAL(10, 2),
    ppc_cost            DECIMAL(10, 2),
    return_cost         DECIMAL(10, 2),
    replacement_cost    DECIMAL(10, 2),
    net_margin_pct      DECIMAL(8, 4),
    net_margin_gbp      DECIMAL(10, 2),
    severity_band       VARCHAR(20),                    -- PURPLE/DARK_GREEN/YELLOW/AMBER/RED
    return_rate_pct     DECIMAL(5, 4),                  -- PPC Monitor reads this
    orders_in_window    INTEGER DEFAULT 0,
    confidence_score    INTEGER,
    confidence_label    VARCHAR(20),                     -- LOW/MEDIUM/HIGH/VERIFIED
    window_watch        DECIMAL(8, 4),                  -- 7-day margin
    window_alert        DECIMAL(8, 4),                  -- 30-day margin
    window_action       DECIMAL(8, 4),                  -- 90-day margin
    category            VARCHAR(50),
    created_at          TIMESTAMP DEFAULT NOW(),
    UNIQUE (asin, channel, date)
);


-- 30-day rolling baseline
CREATE TABLE IF NOT EXISTS margin_baseline (
    id                  SERIAL PRIMARY KEY,
    asin                VARCHAR(20) NOT NULL,
    channel             VARCHAR(20) NOT NULL DEFAULT 'amazon_uk',
    baseline_margin_pct DECIMAL(8, 4),
    baseline_date       DATE NOT NULL,
    calculated_at       TIMESTAMP DEFAULT NOW(),
    UNIQUE (asin, channel)
);


-- Margin alerts — APPEND ONLY (Scout reads this)
CREATE TABLE IF NOT EXISTS margin_alerts (
    alert_id            SERIAL PRIMARY KEY,
    asin                VARCHAR(20) NOT NULL,
    channel             VARCHAR(20) DEFAULT 'amazon_uk',
    alert_date          DATE NOT NULL DEFAULT CURRENT_DATE,
    erosion_type        VARCHAR(30) NOT NULL,            -- PPC_ESCALATION/POSTAGE_INCREASE/RETURN_SPIKE/REPLACEMENT_COST/MIXED/MARGIN_DROP_UNACTIONABLE/UNKNOWN
    severity_band       VARCHAR(20) NOT NULL,
    erosion_pp          DECIMAL(8, 4),                   -- Erosion in percentage points
    current_margin_pct  DECIMAL(8, 4),
    baseline_margin_pct DECIMAL(8, 4),
    revenue_30d_gbp     DECIMAL(12, 2),
    is_high_volume_eroder BOOLEAN DEFAULT FALSE,
    is_kill_eligible    BOOLEAN DEFAULT FALSE,
    orders_in_window    INTEGER,
    confidence_label    VARCHAR(20),
    consec_periods      INTEGER DEFAULT 0,
    category            VARCHAR(50),
    alert_summary       TEXT NOT NULL,
    suggested_action    TEXT,
    resolved_yn         BOOLEAN DEFAULT FALSE,
    created_at          TIMESTAMP DEFAULT NOW()
);


-- Config change log
CREATE TABLE IF NOT EXISTS margin_config_log (
    id              SERIAL PRIMARY KEY,
    config_key      VARCHAR(100) NOT NULL,
    old_value       TEXT,
    new_value       TEXT,
    changed_by      VARCHAR(100),
    changed_at      TIMESTAMP DEFAULT NOW()
);


-- Source tables (OM/purchasing team maintains these)
CREATE TABLE IF NOT EXISTS sku_cogs (
    id                  SERIAL PRIMARY KEY,
    asin                VARCHAR(20) NOT NULL UNIQUE,
    supplier_cost_gbp   DECIMAL(10, 2) NOT NULL,
    last_updated        TIMESTAMP DEFAULT NOW(),
    updated_by          VARCHAR(100)
);

CREATE TABLE IF NOT EXISTS sku_postage_rates (
    id                  SERIAL PRIMARY KEY,
    asin                VARCHAR(20) NOT NULL,
    weight_band         VARCHAR(20),
    carrier             VARCHAR(50),
    postage_cost_gbp    DECIMAL(10, 2) NOT NULL,
    effective_from      DATE DEFAULT CURRENT_DATE,
    updated_by          VARCHAR(100),
    UNIQUE (asin, carrier, effective_from)
);

CREATE TABLE IF NOT EXISTS sku_replacements (
    id                  SERIAL PRIMARY KEY,
    asin                VARCHAR(20) NOT NULL,
    date                DATE NOT NULL DEFAULT CURRENT_DATE,
    units_replaced      INTEGER NOT NULL,
    reason_code         VARCHAR(50),
    cost_gbp            DECIMAL(10, 2),
    logged_by           VARCHAR(100),
    created_at          TIMESTAMP DEFAULT NOW()
);


-- INDEXES
CREATE INDEX IF NOT EXISTS idx_margin_daily_asin ON margin_daily(asin, date);
CREATE INDEX IF NOT EXISTS idx_margin_daily_band ON margin_daily(severity_band, date);
CREATE INDEX IF NOT EXISTS idx_margin_alerts_date ON margin_alerts(alert_date);
CREATE INDEX IF NOT EXISTS idx_margin_alerts_severity ON margin_alerts(severity_band);
CREATE INDEX IF NOT EXISTS idx_margin_alerts_type ON margin_alerts(erosion_type);
CREATE INDEX IF NOT EXISTS idx_sku_cogs_asin ON sku_cogs(asin);


-- GRANTS
GRANT SELECT ON sku_cogs TO role_margin_guard;
GRANT SELECT ON sku_postage_rates TO role_margin_guard;
GRANT SELECT ON sku_replacements TO role_margin_guard;
GRANT SELECT, INSERT ON margin_daily TO role_margin_guard;
GRANT SELECT, INSERT, UPDATE ON margin_baseline TO role_margin_guard;
GRANT SELECT, INSERT ON margin_alerts TO role_margin_guard;
GRANT SELECT, INSERT ON margin_config_log TO role_margin_guard;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO role_margin_guard;

-- Scout reads margin output
GRANT SELECT ON margin_alerts TO role_scout;
GRANT SELECT ON margin_daily TO role_scout;

-- PPC Monitor reads margin_daily for return_rate_pct
GRANT SELECT ON margin_daily TO role_ppc_monitor;
