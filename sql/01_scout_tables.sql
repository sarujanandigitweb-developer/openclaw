-- ============================================================
-- OpenClaw — Scout (Agent 1) Postgres Tables
-- Path: /opt/openclaw/sql/01_scout_tables.sql
--
-- Scout owns 8 tables:
--   1. registered_agents    — Agent roster (Scout reads this)
--   2. domain_owners        — WhatsApp recipients
--   3. heartbeat_log        — One row per HEARTBEAT cycle
--   4. briefing_log         — One row per briefing sent
--   5. dashboard_snapshots  — Daily TV summary
--   6. scout_priority_queue — Working table (temp during briefing)
--   7. escalation_display   — Live TV banner table
--   8. immediate_escalation_log — Escalation audit trail
-- ============================================================


-- ============================================================
-- TABLE 1: registered_agents
-- Scout ithai read pannum — enna agents active, enna order la run pannanum
-- Tharsika ithai seed pannum with all 7 agents
-- ============================================================
CREATE TABLE IF NOT EXISTS registered_agents (
    agent_id            SERIAL PRIMARY KEY,
    agent_name          VARCHAR(100) NOT NULL,          -- 'ASIN Decay Monitor'
    agent_key           VARCHAR(50) NOT NULL UNIQUE,    -- 'decay_monitor'
    execution_order     INTEGER NOT NULL,               -- Run order in HEARTBEAT
    output_table        VARCHAR(100),                   -- 'decay_alerts'
    alert_severity_field VARCHAR(50) DEFAULT 'severity',
    alert_summary_field  VARCHAR(50) DEFAULT 'alert_summary',
    suggested_action_field VARCHAR(50) DEFAULT 'suggested_action',
    timeout_config_key  VARCHAR(100),                   -- 'agent_timeout_decay'
    active              BOOLEAN DEFAULT FALSE,          -- FALSE until agent is built
    registered_at       TIMESTAMP DEFAULT NOW(),
    last_successful_run TIMESTAMP
);

COMMENT ON TABLE registered_agents IS 
    'Agent roster — Scout reads this to know what to run. '
    'active = false means Scout skips this agent.';


-- ============================================================
-- TABLE 2: domain_owners
-- WhatsApp recipients — OM manages this, Scout reads it
-- Mani is NOT included — he monitors via TV only
-- ============================================================
CREATE TABLE IF NOT EXISTS domain_owners (
    owner_id                SERIAL PRIMARY KEY,
    name                    VARCHAR(100) NOT NULL,
    role                    VARCHAR(50) NOT NULL,       -- 'PH', 'PPC_MINI_CEO', 'OM', 'ADMIN_MANAGER'
    whatsapp_number         VARCHAR(20),                -- Phone number
    categories              TEXT[],                     -- {'lighting','mirrors'}
    agents_in_scope         TEXT[],                     -- {'decay_monitor','margin_guard'}
    receives_daily_briefing BOOLEAN DEFAULT TRUE,
    receives_weekend_alerts BOOLEAN DEFAULT FALSE,
    active                  BOOLEAN DEFAULT TRUE,
    created_at              TIMESTAMP DEFAULT NOW(),
    updated_at              TIMESTAMP DEFAULT NOW()
);

COMMENT ON TABLE domain_owners IS 
    'WhatsApp recipients for briefings. '
    'OM maintains this table. Mani NOT included — TV only.';


-- ============================================================
-- TABLE 3: heartbeat_log
-- One row per HEARTBEAT cycle — tracks start, end, agent statuses
-- ============================================================
CREATE TABLE IF NOT EXISTS heartbeat_log (
    run_id          SERIAL PRIMARY KEY,
    run_date        DATE NOT NULL,
    start_time      TIMESTAMP NOT NULL,
    end_time        TIMESTAMP,
    status          VARCHAR(20) DEFAULT 'RUNNING',      -- COMPLETE / PARTIAL / FAILED
    agent_statuses  JSONB,                              -- {"decay_monitor": "OK", "margin_guard": "TIMEOUT"}
    total_alerts    INTEGER DEFAULT 0,
    notes           TEXT,
    created_at      TIMESTAMP DEFAULT NOW()
);

COMMENT ON TABLE heartbeat_log IS 
    'One row per nightly HEARTBEAT cycle. '
    'agent_statuses JSONB tracks each agent OK/TIMEOUT/FAILED/SKIPPED.';


-- ============================================================
-- TABLE 4: briefing_log
-- One row per briefing sent — tracks content + delivery status
-- ============================================================
CREATE TABLE IF NOT EXISTS briefing_log (
    briefing_id     SERIAL PRIMARY KEY,
    run_id          INTEGER REFERENCES heartbeat_log(run_id),
    briefing_type   VARCHAR(20) NOT NULL,               -- 'DOMAIN' / 'WEEKEND_URGENT'
    recipient       VARCHAR(100) NOT NULL,              -- domain_owner name
    recipient_role  VARCHAR(50),
    sent_at         TIMESTAMP,
    delivery_status VARCHAR(20) DEFAULT 'PENDING',      -- PENDING / DELIVERED / FAILED / PENDING_CONFIG
    message_text    TEXT NOT NULL,                       -- Full briefing content (saved BEFORE send)
    retry_count     INTEGER DEFAULT 0,
    error_detail    TEXT,
    created_at      TIMESTAMP DEFAULT NOW()
);

COMMENT ON TABLE briefing_log IS 
    'Every briefing attempt logged BEFORE send. '
    'If send fails, content is not lost.';


-- ============================================================
-- TABLE 5: dashboard_snapshots
-- One row per day — TV dashboard reads this for daily summary
-- ============================================================
CREATE TABLE IF NOT EXISTS dashboard_snapshots (
    snapshot_id         SERIAL PRIMARY KEY,
    snapshot_date       DATE NOT NULL UNIQUE,
    total_issues        INTEGER DEFAULT 0,
    red_count           INTEGER DEFAULT 0,
    amber_count         INTEGER DEFAULT 0,
    yellow_count        INTEGER DEFAULT 0,
    decay_red           INTEGER DEFAULT 0,
    decay_amber         INTEGER DEFAULT 0,
    margin_red          INTEGER DEFAULT 0,
    margin_amber        INTEGER DEFAULT 0,
    ppc_alerts          INTEGER DEFAULT 0,
    dying_champions     INTEGER DEFAULT 0,
    high_volume_eroders INTEGER DEFAULT 0,
    agents_ok           INTEGER DEFAULT 0,
    agents_failed       INTEGER DEFAULT 0,
    agents_skipped      INTEGER DEFAULT 0,
    created_at          TIMESTAMP DEFAULT NOW()
);

COMMENT ON TABLE dashboard_snapshots IS 
    'Daily TV dashboard summary. Scout writes after HEARTBEAT. '
    'TV dashboard reads this table.';


-- ============================================================
-- TABLE 6: scout_priority_queue
-- Working table — Scout writes ranked issues here during assembly
-- Cleared at start of each HEARTBEAT cycle
-- ============================================================
CREATE TABLE IF NOT EXISTS scout_priority_queue (
    queue_id        SERIAL PRIMARY KEY,
    run_id          INTEGER REFERENCES heartbeat_log(run_id),
    asin            VARCHAR(20),
    product_name    VARCHAR(500),
    category        VARCHAR(50),
    agent_source    VARCHAR(50) NOT NULL,                -- 'decay_monitor', 'margin_guard', etc.
    severity        VARCHAR(20) NOT NULL,
    priority_score  DECIMAL(8, 4) NOT NULL,
    alert_summary   TEXT,
    suggested_action TEXT,
    is_dying_champion    BOOLEAN DEFAULT FALSE,
    is_high_volume_eroder BOOLEAN DEFAULT FALSE,
    is_deduplicated BOOLEAN DEFAULT FALSE,
    created_at      TIMESTAMP DEFAULT NOW()
);

COMMENT ON TABLE scout_priority_queue IS 
    'Working table during briefing assembly. '
    'Cleared at start of each cycle. Not permanent.';


-- ============================================================
-- TABLE 7: escalation_display
-- Live TV banner table — Scout writes, TV reads and displays
-- SEVERE/CRITICAL alerts go here IMMEDIATELY (not at 04:00)
-- ============================================================
CREATE TABLE IF NOT EXISTS escalation_display (
    escalation_id   SERIAL PRIMARY KEY,
    triggered_at    TIMESTAMP NOT NULL DEFAULT NOW(),
    condition_type  VARCHAR(50) NOT NULL,                -- 'RED_MARGIN', 'DYING_CHAMPION', 'PPC_OVERSPEND'
    asin            VARCHAR(20),
    severity        VARCHAR(20) NOT NULL,
    source_agent    VARCHAR(50) NOT NULL,
    display_message TEXT NOT NULL,
    acknowledged    BOOLEAN DEFAULT FALSE,
    acknowledged_by VARCHAR(100),
    acknowledged_at TIMESTAMP,
    expires_at      TIMESTAMP                           -- Auto-expire after configured minutes
);

COMMENT ON TABLE escalation_display IS 
    'Live TV banner for immediate escalations. '
    'SEVERE alerts appear here INSTANTLY — does not wait for 04:00.';


-- ============================================================
-- TABLE 8: immediate_escalation_log
-- Permanent audit trail for every immediate escalation
-- ============================================================
CREATE TABLE IF NOT EXISTS immediate_escalation_log (
    log_id          SERIAL PRIMARY KEY,
    escalation_id   INTEGER REFERENCES escalation_display(escalation_id),
    triggered_at    TIMESTAMP NOT NULL DEFAULT NOW(),
    condition_type  VARCHAR(50) NOT NULL,
    asin            VARCHAR(20),
    source_agent    VARCHAR(50) NOT NULL,
    recipient       VARCHAR(100),
    delivery_status VARCHAR(20) DEFAULT 'PENDING',
    whatsapp_sent   BOOLEAN DEFAULT FALSE,
    created_at      TIMESTAMP DEFAULT NOW()
);

COMMENT ON TABLE immediate_escalation_log IS 
    'Permanent audit trail — every immediate escalation recorded.';


-- ============================================================
-- INDEXES for performance
-- ============================================================
CREATE INDEX IF NOT EXISTS idx_heartbeat_date ON heartbeat_log(run_date);
CREATE INDEX IF NOT EXISTS idx_briefing_run ON briefing_log(run_id);
CREATE INDEX IF NOT EXISTS idx_dashboard_date ON dashboard_snapshots(snapshot_date);
CREATE INDEX IF NOT EXISTS idx_priority_run ON scout_priority_queue(run_id);
CREATE INDEX IF NOT EXISTS idx_priority_score ON scout_priority_queue(priority_score DESC);
CREATE INDEX IF NOT EXISTS idx_escalation_active ON escalation_display(acknowledged, expires_at);
CREATE INDEX IF NOT EXISTS idx_registered_active ON registered_agents(active, execution_order);


-- ============================================================
-- SEED DATA: Register all 7 agents
-- active = false until each agent is built and confirmed
-- ============================================================
INSERT INTO registered_agents (agent_name, agent_key, execution_order, output_table, timeout_config_key, active)
VALUES
    ('Scout',                'scout',              0, NULL,              NULL,                    true),
    ('ASIN Decay Monitor',   'decay_monitor',      1, 'decay_alerts',   'agent_timeout_decay',   false),
    ('Margin Guard',         'margin_guard',       2, 'margin_alerts',  'agent_timeout_margin',  false),
    ('PPC Monitor',          'ppc_monitor',        3, 'ppc_alerts',     'agent_timeout_ppc',     false),
    ('SKU Auditor',          'sku_auditor',        4, 'sku_audit_alerts','agent_timeout_sku',    false),
    ('Dev Acceleration',     'dev_acceleration',   5, 'dev_alerts',     'agent_timeout_dev',     false),
    ('Shopify SEO Rescue',   'shopify_seo_rescue', 6, 'seo_queue',     'agent_timeout_seo',     false)
ON CONFLICT (agent_key) DO NOTHING;


-- ============================================================
-- GRANT permissions to role_scout
-- ============================================================
GRANT SELECT ON registered_agents TO role_scout;
GRANT SELECT ON domain_owners TO role_scout;
GRANT SELECT, INSERT ON heartbeat_log TO role_scout;
GRANT SELECT, INSERT ON briefing_log TO role_scout;
GRANT SELECT, INSERT ON dashboard_snapshots TO role_scout;
GRANT SELECT, INSERT, DELETE ON scout_priority_queue TO role_scout;
GRANT SELECT, INSERT, UPDATE ON escalation_display TO role_scout;
GRANT SELECT, INSERT ON immediate_escalation_log TO role_scout;

-- Scout reads ALL agent output tables (granted after those tables are created)
-- See: 02_decay_tables.sql, 03_margin_tables.sql, 04_ppc_tables.sql

GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO role_scout;
