-- ============================================================
-- OpenClaw — Dev Acceleration (Agent 6) Postgres Tables
-- Path: /opt/openclaw/sql/06_dev_acceleration_tables.sql
-- Run AFTER 01_scout_tables.sql
--
-- Dev Acceleration — monitors internal dev pipeline
-- Stale PRs, failing tests, build issues, agent build progress
-- ============================================================

-- Role create pannu
DO $$ BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'role_dev_acceleration') THEN
        CREATE ROLE role_dev_acceleration LOGIN PASSWORD 'CHANGE_ME_dev_accel';
    END IF;
END $$;

COMMENT ON ROLE role_dev_acceleration IS
    'Dev Acceleration — SELECT on dev task tables/sprint log/registered_agents, '
    'INSERT on dev_signals/dev_alerts. Read-only agent.';


-- Dev signals — agent output, Scout reads this
CREATE TABLE IF NOT EXISTS dev_signals (
    signal_id           SERIAL PRIMARY KEY,
    signal_date         DATE NOT NULL DEFAULT CURRENT_DATE,
    item_type           VARCHAR(50) NOT NULL,            -- 'STALE_PR','TEST_FAILURE','BUILD_TIMEOUT','BLOCKED_TASK','AGENT_BUILD_DELAY'
    severity            VARCHAR(20) NOT NULL,            -- 'CRITICAL','HIGH','MEDIUM','LOW'
    description         TEXT NOT NULL,
    assigned_to         VARCHAR(100),
    days_stale          INTEGER,
    sprint_name         VARCHAR(100),
    agent_key           VARCHAR(50),                     -- If related to an agent build
    alert_summary       TEXT NOT NULL,
    suggested_action    TEXT,
    scout_read          BOOLEAN DEFAULT FALSE,
    created_at          TIMESTAMP DEFAULT NOW()
);


-- Dev alerts — Scout reads this for briefing
CREATE TABLE IF NOT EXISTS dev_alerts (
    alert_id            SERIAL PRIMARY KEY,
    alert_date          DATE NOT NULL DEFAULT CURRENT_DATE,
    item_type           VARCHAR(50) NOT NULL,
    severity            VARCHAR(20) NOT NULL,
    description         TEXT NOT NULL,
    assigned_to         VARCHAR(100),
    days_stale          INTEGER,
    alert_summary       TEXT NOT NULL,
    suggested_action    TEXT,
    scout_read          BOOLEAN DEFAULT FALSE,
    created_at          TIMESTAMP DEFAULT NOW()
);


-- Internal dev task tables (dev team maintains these)
CREATE TABLE IF NOT EXISTS dev_tasks (
    task_id             SERIAL PRIMARY KEY,
    task_name           VARCHAR(500) NOT NULL,
    assigned_to         VARCHAR(100),
    agent_key           VARCHAR(50),                     -- Which agent this task belongs to
    status              VARCHAR(30) DEFAULT 'TODO',      -- 'TODO','IN_PROGRESS','REVIEW','DONE','BLOCKED'
    priority            VARCHAR(20) DEFAULT 'MEDIUM',
    sprint_name         VARCHAR(100),
    created_at          TIMESTAMP DEFAULT NOW(),
    updated_at          TIMESTAMP DEFAULT NOW(),
    due_date            DATE,
    completed_at        TIMESTAMP,
    blocked_reason      TEXT,
    pr_url              VARCHAR(500),
    pr_opened_at        TIMESTAMP,
    pr_merged_at        TIMESTAMP
);


-- Sprint log
CREATE TABLE IF NOT EXISTS sprint_log (
    sprint_id           SERIAL PRIMARY KEY,
    sprint_name         VARCHAR(100) NOT NULL UNIQUE,
    start_date          DATE NOT NULL,
    end_date            DATE NOT NULL,
    status              VARCHAR(20) DEFAULT 'ACTIVE',    -- 'PLANNED','ACTIVE','COMPLETED'
    total_tasks         INTEGER DEFAULT 0,
    completed_tasks     INTEGER DEFAULT 0,
    blocked_tasks       INTEGER DEFAULT 0,
    notes               TEXT,
    created_at          TIMESTAMP DEFAULT NOW()
);


-- Agent run log
CREATE TABLE IF NOT EXISTS dev_accel_run_log (
    run_id              SERIAL PRIMARY KEY,
    run_date            DATE NOT NULL DEFAULT CURRENT_DATE,
    start_time          TIMESTAMP NOT NULL DEFAULT NOW(),
    end_time            TIMESTAMP,
    status              VARCHAR(20) DEFAULT 'RUNNING',
    stale_prs_found     INTEGER DEFAULT 0,
    test_failures_found INTEGER DEFAULT 0,
    blocked_tasks_found INTEGER DEFAULT 0,
    duration_seconds    INTEGER,
    notes               TEXT,
    created_at          TIMESTAMP DEFAULT NOW()
);


-- INDEXES
CREATE INDEX IF NOT EXISTS idx_dev_signals_date ON dev_signals(signal_date);
CREATE INDEX IF NOT EXISTS idx_dev_alerts_date ON dev_alerts(alert_date);
CREATE INDEX IF NOT EXISTS idx_dev_tasks_status ON dev_tasks(status);
CREATE INDEX IF NOT EXISTS idx_dev_tasks_agent ON dev_tasks(agent_key);


-- GRANTS
GRANT SELECT ON dev_tasks TO role_dev_acceleration;
GRANT SELECT ON sprint_log TO role_dev_acceleration;
GRANT SELECT ON registered_agents TO role_dev_acceleration;
GRANT SELECT, INSERT ON dev_signals TO role_dev_acceleration;
GRANT SELECT, INSERT ON dev_alerts TO role_dev_acceleration;
GRANT SELECT, INSERT ON dev_accel_run_log TO role_dev_acceleration;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO role_dev_acceleration;

-- Scout reads Dev Acceleration output
GRANT SELECT ON dev_alerts TO role_scout;
GRANT SELECT ON dev_signals TO role_scout;
GRANT SELECT ON dev_accel_run_log TO role_scout;
