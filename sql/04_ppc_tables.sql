-- ============================================================
-- OpenClaw — PPC Monitor (Agent 4) Postgres Tables
-- Path: /opt/openclaw/sql/04_ppc_tables.sql
-- Run AFTER 01, 02, 03 SQL files
-- ============================================================


-- Daily PPC performance — one row per campaign/adgroup/keyword per day
CREATE TABLE IF NOT EXISTS ppc_daily (
    id                      SERIAL PRIMARY KEY,
    campaign_id             VARCHAR(50) NOT NULL,
    campaign_name           VARCHAR(500),
    campaign_type           VARCHAR(20),                 -- 'SP','SB','SD'
    ad_group_id             VARCHAR(50),
    ad_group_name           VARCHAR(500),
    keyword_id              VARCHAR(50),
    keyword_text            VARCHAR(500),
    match_type              VARCHAR(20),                 -- 'EXACT','PHRASE','BROAD'
    asin                    VARCHAR(20),
    category                VARCHAR(50),
    date                    DATE NOT NULL DEFAULT CURRENT_DATE,
    impressions             INTEGER DEFAULT 0,
    clicks                  INTEGER DEFAULT 0,
    spend_gbp               DECIMAL(10, 2) DEFAULT 0,
    attributed_revenue_gbp  DECIMAL(12, 2) DEFAULT 0,
    attributed_orders       INTEGER DEFAULT 0,
    acos_pct                DECIMAL(8, 4),
    effective_acos_pct      DECIMAL(8, 4),               -- ACOS / (1 - return_rate)
    tacos_pct               DECIMAL(8, 4),
    roas                    DECIMAL(8, 4),
    ctr_pct                 DECIMAL(8, 6),
    cvr_pct                 DECIMAL(8, 6),
    cpc_gbp                 DECIMAL(8, 4),
    budget_gbp              DECIMAL(10, 2),
    budget_util_pct         DECIMAL(5, 2),
    state                   VARCHAR(20),                 -- 'ENABLED','PAUSED','ARCHIVED'
    attribution_window_days INTEGER,                     -- 7 for SP, 14 for SB/SD
    buy_box_won             BOOLEAN,
    listing_state           VARCHAR(20),
    stock_units_available   INTEGER,
    return_rate_pct         DECIMAL(5, 4),
    created_at              TIMESTAMP DEFAULT NOW()
);


-- 30-day baseline per campaign/keyword
CREATE TABLE IF NOT EXISTS ppc_baseline (
    id                      SERIAL PRIMARY KEY,
    campaign_id             VARCHAR(50) NOT NULL,
    keyword_id              VARCHAR(50),
    baseline_acos_pct       DECIMAL(8, 4),
    baseline_spend_gbp      DECIMAL(10, 2),
    baseline_impressions    INTEGER,
    baseline_clicks         INTEGER,
    baseline_date           DATE,
    calculated_at           TIMESTAMP DEFAULT NOW(),
    UNIQUE (campaign_id, keyword_id)
);


-- PPC alerts — APPEND ONLY (Scout reads this)
CREATE TABLE IF NOT EXISTS ppc_alerts (
    alert_id                SERIAL PRIMARY KEY,
    campaign_id             VARCHAR(50),
    campaign_name           VARCHAR(500),
    ad_group_id             VARCHAR(50),
    keyword_id              VARCHAR(50),
    keyword_text            VARCHAR(500),
    match_type              VARCHAR(20),
    asin                    VARCHAR(20),
    category                VARCHAR(50),
    alert_type              VARCHAR(30) NOT NULL,         -- 12 types: BUDGET_EXHAUSTION, ACOS_SPIKE, etc.
    severity                VARCHAR(20) NOT NULL,         -- CRITICAL/HIGH/MEDIUM/LOW/WATCH
    alert_date              DATE NOT NULL DEFAULT CURRENT_DATE,
    acos_pct                DECIMAL(8, 4),
    effective_acos_pct      DECIMAL(8, 4),
    target_acos_pct         DECIMAL(8, 4),
    spend_gbp_30d           DECIMAL(12, 2),
    excess_spend_estimate_gbp DECIMAL(12, 2),
    return_rate_pct         DECIMAL(5, 4),
    stock_units_available   INTEGER,
    buy_box_won             BOOLEAN,
    confidence_score        INTEGER,
    confidence_label        VARCHAR(20),
    consec_periods          INTEGER DEFAULT 0,
    is_bleeding_giant       BOOLEAN DEFAULT FALSE,
    margin_guard_return_spike_active BOOLEAN DEFAULT FALSE,
    alert_summary           TEXT NOT NULL,
    suggested_action        TEXT NOT NULL,
    resolved_yn             BOOLEAN DEFAULT FALSE,
    created_at              TIMESTAMP DEFAULT NOW()
);


-- Search term report — daily
CREATE TABLE IF NOT EXISTS ppc_search_terms (
    id                      SERIAL PRIMARY KEY,
    search_term             VARCHAR(500) NOT NULL,
    keyword_id              VARCHAR(50),
    campaign_id             VARCHAR(50),
    ad_group_id             VARCHAR(50),
    match_type              VARCHAR(20),
    impressions             INTEGER DEFAULT 0,
    clicks                  INTEGER DEFAULT 0,
    spend_gbp               DECIMAL(10, 2) DEFAULT 0,
    attributed_revenue_gbp  DECIMAL(12, 2) DEFAULT 0,
    attributed_orders       INTEGER DEFAULT 0,
    acos_pct                DECIMAL(8, 4),
    date                    DATE NOT NULL DEFAULT CURRENT_DATE,
    has_negative_applied    BOOLEAN DEFAULT FALSE,
    created_at              TIMESTAMP DEFAULT NOW()
);


-- Budget utilisation tracking
CREATE TABLE IF NOT EXISTS ppc_budget_log (
    id                      SERIAL PRIMARY KEY,
    campaign_id             VARCHAR(50) NOT NULL,
    date                    DATE NOT NULL DEFAULT CURRENT_DATE,
    daily_budget_gbp        DECIMAL(10, 2),
    spend_at_midday_gbp     DECIMAL(10, 2),
    spend_end_of_day_gbp    DECIMAL(10, 2),
    budget_util_pct_midday  DECIMAL(5, 2),
    budget_util_pct_eod     DECIMAL(5, 2),
    exhaustion_alert_fired  BOOLEAN DEFAULT FALSE,
    created_at              TIMESTAMP DEFAULT NOW(),
    UNIQUE (campaign_id, date)
);


-- Agent run log
CREATE TABLE IF NOT EXISTS ppc_run_log (
    run_id              SERIAL PRIMARY KEY,
    run_date            DATE NOT NULL DEFAULT CURRENT_DATE,
    start_time          TIMESTAMP NOT NULL DEFAULT NOW(),
    end_time            TIMESTAMP,
    status              VARCHAR(20) DEFAULT 'RUNNING',   -- COMPLETE/PARTIAL/FAILED
    campaigns_scanned   INTEGER DEFAULT 0,
    alerts_fired        INTEGER DEFAULT 0,
    bleeding_giants     INTEGER DEFAULT 0,
    stock_critical_count INTEGER DEFAULT 0,
    buy_box_lost_count  INTEGER DEFAULT 0,
    return_rate_alerts  INTEGER DEFAULT 0,
    errors              TEXT,
    partial_run_yn      BOOLEAN DEFAULT FALSE,
    created_at          TIMESTAMP DEFAULT NOW()
);


-- Daily summary for TV dashboard
CREATE TABLE IF NOT EXISTS ppc_daily_summary (
    id                      SERIAL PRIMARY KEY,
    summary_date            DATE NOT NULL UNIQUE,
    campaigns_scanned       INTEGER DEFAULT 0,
    alerts_critical         INTEGER DEFAULT 0,
    alerts_high             INTEGER DEFAULT 0,
    alerts_medium           INTEGER DEFAULT 0,
    alerts_low              INTEGER DEFAULT 0,
    alerts_watch            INTEGER DEFAULT 0,
    bleeding_giants_active  INTEGER DEFAULT 0,
    biggest_acos_overrun_campaign VARCHAR(500),
    biggest_acos_overrun_pct DECIMAL(8, 4),
    total_excess_spend_gbp  DECIMAL(12, 2),
    stock_critical_count    INTEGER DEFAULT 0,
    stock_warning_count     INTEGER DEFAULT 0,
    buy_box_lost_count      INTEGER DEFAULT 0,
    high_return_rate_count  INTEGER DEFAULT 0,
    last_successful_run     TIMESTAMP,
    created_at              TIMESTAMP DEFAULT NOW()
);


-- INDEXES
CREATE INDEX IF NOT EXISTS idx_ppc_daily_campaign ON ppc_daily(campaign_id, date);
CREATE INDEX IF NOT EXISTS idx_ppc_daily_asin ON ppc_daily(asin, date);
CREATE INDEX IF NOT EXISTS idx_ppc_alerts_date ON ppc_alerts(alert_date);
CREATE INDEX IF NOT EXISTS idx_ppc_alerts_type ON ppc_alerts(alert_type);
CREATE INDEX IF NOT EXISTS idx_ppc_alerts_severity ON ppc_alerts(severity);
CREATE INDEX IF NOT EXISTS idx_ppc_search_date ON ppc_search_terms(date);
CREATE INDEX IF NOT EXISTS idx_ppc_budget_date ON ppc_budget_log(campaign_id, date);


-- GRANTS
GRANT SELECT, INSERT ON ppc_daily TO role_ppc_monitor;
GRANT SELECT, INSERT, UPDATE ON ppc_baseline TO role_ppc_monitor;
GRANT SELECT, INSERT ON ppc_alerts TO role_ppc_monitor;
GRANT SELECT, INSERT ON ppc_search_terms TO role_ppc_monitor;
GRANT SELECT, INSERT ON ppc_budget_log TO role_ppc_monitor;
GRANT SELECT, INSERT ON ppc_run_log TO role_ppc_monitor;
GRANT SELECT, INSERT ON ppc_daily_summary TO role_ppc_monitor;
GRANT INSERT ON escalation_display TO role_ppc_monitor;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO role_ppc_monitor;

-- PPC Monitor reads from other agents
GRANT SELECT ON asin_daily_snapshots TO role_ppc_monitor;
GRANT SELECT ON domain_owners TO role_ppc_monitor;

-- Scout reads PPC output
GRANT SELECT ON ppc_alerts TO role_scout;
GRANT SELECT ON ppc_run_log TO role_scout;
GRANT SELECT ON ppc_daily_summary TO role_scout;
