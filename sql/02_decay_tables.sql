-- ============================================================
-- OpenClaw — ASIN Decay Monitor (Agent 2) Postgres Tables
-- Path: /opt/openclaw/sql/02_decay_tables.sql
-- Run AFTER 01_scout_tables.sql
-- ============================================================


-- Watchlist — PH/TL manages, agent READS ONLY
CREATE TABLE IF NOT EXISTS asin_watchlist (
    asin            VARCHAR(20) PRIMARY KEY,
    product_name    VARCHAR(500),
    category        VARCHAR(50) NOT NULL,           -- 'lighting','mirrors','textiles','home_decor'
    active          BOOLEAN DEFAULT TRUE,
    added_by        VARCHAR(100),
    added_at        TIMESTAMP DEFAULT NOW(),
    monthly_revenue_gbp DECIMAL(12, 2),
    monthly_units   INTEGER,
    parent_asin     VARCHAR(20)                     -- For parent-child variation check (v1.2)
);


-- Daily snapshots — one row per ASIN per day (data pull output)
CREATE TABLE IF NOT EXISTS asin_daily_snapshots (
    id              SERIAL PRIMARY KEY,
    asin            VARCHAR(20) NOT NULL,
    date            DATE NOT NULL,
    sessions        INTEGER,
    organic_sessions INTEGER,                       -- total - PPC clicks
    organic_session_pct DECIMAL(5, 4),              -- organic / total
    page_views      INTEGER,
    cvr             DECIMAL(8, 6),
    bsr             INTEGER,
    buy_box_pct     DECIMAL(5, 4),
    buy_box_won     BOOLEAN,                        -- PPC Monitor reads this
    units_sold      INTEGER,
    revenue_gbp     DECIMAL(12, 2),
    return_rate     DECIMAL(5, 4),
    impressions     INTEGER,                        -- v1.1 - early warning
    ctr             DECIMAL(8, 6),                  -- v1.1 - CTR signal
    listing_status  VARCHAR(20) DEFAULT 'ACTIVE',   -- ACTIVE/SUPPRESSED/INACTIVE
    days_of_stock   INTEGER,                        -- FBA inventory
    current_stock_units INTEGER,
    ppc_clicks      INTEGER,                        -- For organic split
    data_complete   BOOLEAN DEFAULT TRUE,
    missing_fields  TEXT,
    content_hash    VARCHAR(64),                    -- v1.1 - listing change detection
    created_at      TIMESTAMP DEFAULT NOW(),
    UNIQUE (asin, date)
);


-- Decay scores — agent output per scoring run
CREATE TABLE IF NOT EXISTS asin_decay_scores (
    id                  SERIAL PRIMARY KEY,
    asin                VARCHAR(20) NOT NULL,
    scored_at           TIMESTAMP NOT NULL DEFAULT NOW(),
    health_ratio        DECIMAL(5, 4),
    peak_sessions_180d  INTEGER,
    current_sessions_4w_avg DECIMAL(10, 2),
    decay_severity      VARCHAR(20),                -- OPTIMAL/MILD/MODERATE/SEVERE/INSUFFICIENT_DATA
    decay_type          VARCHAR(30),                -- TRAFFIC_DECAY/CONVERSION_DECAY/COMPETITION_DECAY/etc
    is_dying_champion   BOOLEAN DEFAULT FALSE,
    gate_to_check       VARCHAR(20),                -- G1/G2/G3/G4/G5
    seasonality_adjusted BOOLEAN DEFAULT FALSE,
    consec_periods_at_level INTEGER DEFAULT 0,
    revenue_at_risk_gbp DECIMAL(12, 2),
    confidence_score    INTEGER,
    confidence_label    VARCHAR(20),
    alert_summary       TEXT,
    suggested_action    TEXT,
    filter_status       VARCHAR(30),                -- NULL/LISTING_SUPPRESSED/STOCK_SUPPRESSED
    category            VARCHAR(50)
);


-- Decay alerts — APPEND ONLY (Scout reads this)
CREATE TABLE IF NOT EXISTS decay_alerts (
    alert_id        SERIAL PRIMARY KEY,
    asin            VARCHAR(20) NOT NULL,
    alert_date      DATE NOT NULL DEFAULT CURRENT_DATE,
    decay_severity  VARCHAR(20) NOT NULL,
    decay_type      VARCHAR(30),
    is_dying_champion BOOLEAN DEFAULT FALSE,
    health_ratio    DECIMAL(5, 4),
    category        VARCHAR(50),
    revenue_at_risk_gbp DECIMAL(12, 2),
    alert_summary   TEXT NOT NULL,
    suggested_action TEXT,
    scout_read      BOOLEAN DEFAULT FALSE,
    created_at      TIMESTAMP DEFAULT NOW()
);


-- Agent run log — audit trail
CREATE TABLE IF NOT EXISTS decay_agent_run_log (
    run_id                  SERIAL PRIMARY KEY,
    run_date                DATE NOT NULL,
    start_time              TIMESTAMP NOT NULL DEFAULT NOW(),
    end_time                TIMESTAMP,
    status                  VARCHAR(20) DEFAULT 'RUNNING',  -- COMPLETE/PARTIAL/FAILED
    asins_scored            INTEGER DEFAULT 0,
    asins_insufficient_data INTEGER DEFAULT 0,
    asins_data_quality_failure INTEGER DEFAULT 0,
    asins_filter_suppressed INTEGER DEFAULT 0,
    data_completeness_pct   DECIMAL(5, 2),
    duration_seconds        INTEGER,
    notes                   TEXT,
    created_at              TIMESTAMP DEFAULT NOW()
);


-- Category benchmarks — weekly averages
CREATE TABLE IF NOT EXISTS category_benchmarks (
    id              SERIAL PRIMARY KEY,
    category        VARCHAR(50) NOT NULL,
    week_ending     DATE NOT NULL,
    avg_cvr         DECIMAL(8, 6),
    avg_health_ratio DECIMAL(5, 4),
    asin_count      INTEGER,
    calculated_at   TIMESTAMP DEFAULT NOW(),
    UNIQUE (category, week_ending)
);


-- v1.1 tables (create now, used when features enabled)
CREATE TABLE IF NOT EXISTS keyword_tracking (
    id              SERIAL PRIMARY KEY,
    asin            VARCHAR(20) NOT NULL,
    keyword         VARCHAR(500) NOT NULL,
    rank_position   INTEGER,
    indexed         BOOLEAN DEFAULT TRUE,
    checked_at      TIMESTAMP DEFAULT NOW(),
    source          VARCHAR(30)                     -- 'brand_analytics'/'helium10'
);

CREATE TABLE IF NOT EXISTS listing_change_log (
    id              SERIAL PRIMARY KEY,
    asin            VARCHAR(20) NOT NULL,
    change_date     DATE NOT NULL DEFAULT CURRENT_DATE,
    field_changed   VARCHAR(100),
    changed_by      VARCHAR(20),                    -- 'PH'/'Amazon'/'auto'
    previous_hash   VARCHAR(64),
    new_hash        VARCHAR(64),
    is_amazon_override BOOLEAN DEFAULT FALSE,
    created_at      TIMESTAMP DEFAULT NOW()
);


-- INDEXES
CREATE INDEX IF NOT EXISTS idx_snapshots_asin_date ON asin_daily_snapshots(asin, date);
CREATE INDEX IF NOT EXISTS idx_decay_scores_asin ON asin_decay_scores(asin, scored_at);
CREATE INDEX IF NOT EXISTS idx_decay_alerts_date ON decay_alerts(alert_date);
CREATE INDEX IF NOT EXISTS idx_decay_alerts_severity ON decay_alerts(decay_severity);
CREATE INDEX IF NOT EXISTS idx_watchlist_category ON asin_watchlist(category, active);


-- GRANTS
GRANT SELECT ON asin_watchlist TO role_decay_monitor;
GRANT SELECT, INSERT, UPDATE ON asin_daily_snapshots TO role_decay_monitor;
GRANT SELECT, INSERT ON asin_decay_scores TO role_decay_monitor;
GRANT SELECT, INSERT ON decay_alerts TO role_decay_monitor;
GRANT SELECT, INSERT ON decay_agent_run_log TO role_decay_monitor;
GRANT SELECT, INSERT ON category_benchmarks TO role_decay_monitor;
GRANT SELECT, INSERT ON keyword_tracking TO role_decay_monitor;
GRANT SELECT, INSERT ON listing_change_log TO role_decay_monitor;
GRANT INSERT ON escalation_display TO role_decay_monitor;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO role_decay_monitor;

-- Scout reads decay output
GRANT SELECT ON decay_alerts TO role_scout;
GRANT SELECT ON asin_decay_scores TO role_scout;
GRANT SELECT ON decay_agent_run_log TO role_scout;
GRANT SELECT ON asin_daily_snapshots TO role_scout;
