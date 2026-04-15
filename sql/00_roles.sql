-- ============================================================
-- OpenClaw — Postgres Roles (Per-Agent Security Isolation)
-- Run this FIRST before creating any tables
-- Path: /opt/openclaw/sql/00_roles.sql
--
-- Each agent ku separate role — oru agent vera agent oda
-- tables la write panna MUDIYADHU
-- ============================================================

-- ============================================================
-- ROLE 1: Scout (Orchestrator)
-- Ella agent tables um READ pannum, own tables la WRITE pannum
-- ============================================================
DO $$ BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'role_scout') THEN
        CREATE ROLE role_scout LOGIN PASSWORD 'CHANGE_ME_scout';
    END IF;
END $$;

COMMENT ON ROLE role_scout IS 
    'Scout orchestrator — SELECT on all agent output tables, '
    'INSERT on heartbeat_log/briefing_log/dashboard_snapshots/escalation tables';


-- ============================================================
-- ROLE 2: ASIN Decay Monitor
-- asin_watchlist READ, own tables la WRITE
-- ============================================================
DO $$ BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'role_decay_monitor') THEN
        CREATE ROLE role_decay_monitor LOGIN PASSWORD 'CHANGE_ME_decay';
    END IF;
END $$;

COMMENT ON ROLE role_decay_monitor IS 
    'ASIN Decay Monitor — SELECT on watchlist/snapshots/benchmarks, '
    'INSERT on decay_scores/decay_alerts/run_log, '
    'INSERT on escalation_display for SEVERE alerts';


-- ============================================================
-- ROLE 3: Margin Guard
-- Pricing/cost tables READ, own margin tables la WRITE
-- ============================================================
DO $$ BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'role_margin_guard') THEN
        CREATE ROLE role_margin_guard LOGIN PASSWORD 'CHANGE_ME_margin';
    END IF;
END $$;

COMMENT ON ROLE role_margin_guard IS 
    'Margin Guard — SELECT on pricing/fees/PPC/returns/COGS tables, '
    'INSERT on margin_daily/margin_alerts, UPDATE on margin_baseline only';


-- ============================================================
-- ROLE 4: PPC Monitor
-- Advertising staging tables READ, own PPC tables la WRITE
-- ============================================================
DO $$ BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'role_ppc_monitor') THEN
        CREATE ROLE role_ppc_monitor LOGIN PASSWORD 'CHANGE_ME_ppc';
    END IF;
END $$;

COMMENT ON ROLE role_ppc_monitor IS 
    'PPC Monitor — SELECT on advertising staging/asin_daily_snapshots/margin_daily, '
    'INSERT on ppc_daily/ppc_alerts/ppc_search_terms/ppc_budget_log';


-- ============================================================
-- NOTE: Passwords MUST be changed before production!
-- Store in environment variables or secrets manager — NEVER in code
-- ============================================================
