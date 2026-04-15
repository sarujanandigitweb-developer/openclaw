-- ============================================================
-- OpenShell — Phase 3 & 4 Postgres Tables
-- Path: /opt/openclaw/sql/08_openshell_tables.sql
-- ============================================================

-- agent_permissions — source of truth for what each agent can do
CREATE TABLE IF NOT EXISTS agent_permissions (
    agent_name      VARCHAR(100) NOT NULL,
    allowed_action  VARCHAR(20) NOT NULL,       -- SELECT | INSERT | UPDATE | DELETE
    allowed_table   VARCHAR(100) NOT NULL,
    created_at      TIMESTAMP DEFAULT NOW(),
    updated_at      TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (agent_name, allowed_action, allowed_table)
);

COMMENT ON TABLE agent_permissions IS
    'OpenShell: single source of truth for agent DB permissions. '
    'Must always match YAML policy files.';

-- violations — stores all violation events for historical analysis
CREATE TABLE IF NOT EXISTS violations (
    id              SERIAL PRIMARY KEY,
    agent_name      VARCHAR(100) NOT NULL,
    resource_type   VARCHAR(20) NOT NULL,       -- filesystem | network | postgres
    blocked_resource VARCHAR(500) NOT NULL,
    severity        VARCHAR(20) NOT NULL,       -- warn | critical
    action_taken    VARCHAR(50),                -- blocked | logged | alerted
    whatsapp_sent   BOOLEAN DEFAULT FALSE,
    timestamp       TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_violations_agent ON violations(agent_name);
CREATE INDEX IF NOT EXISTS idx_violations_time ON violations(timestamp);
CREATE INDEX IF NOT EXISTS idx_violations_severity ON violations(severity);

COMMENT ON TABLE violations IS
    'OpenShell: every sandbox violation logged here. '
    'Violation watcher daemon writes to this + sends WhatsApp.';

-- Row-Level Security on sensitive tables
ALTER TABLE sku_cogs ENABLE ROW LEVEL SECURITY;
CREATE POLICY agent_read_cogs ON sku_cogs FOR SELECT
    USING (EXISTS (
        SELECT 1 FROM agent_permissions
        WHERE agent_name = current_user
        AND allowed_table = 'sku_cogs'
        AND allowed_action = 'SELECT'
    ));

ALTER TABLE sku_postage_rates ENABLE ROW LEVEL SECURITY;
CREATE POLICY agent_read_postage ON sku_postage_rates FOR SELECT
    USING (EXISTS (
        SELECT 1 FROM agent_permissions
        WHERE agent_name = current_user
        AND allowed_table = 'sku_postage_rates'
        AND allowed_action = 'SELECT'
    ));
