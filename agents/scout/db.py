"""
OpenClaw — Scout Database Module
Path: /opt/openclaw/agents/scout/db.py

Ella Postgres queries ithu la irukum.
Scout ithai use pannum tables read/write panna.
"""

import os
import logging
from datetime import datetime, date, timedelta

import psycopg2
import psycopg2.extras

logger = logging.getLogger("scout.db")

# Database connection — environment variables la irunthu read pannum
DB_HOST = os.environ.get("OPENCLAW_DB_HOST", "localhost")
DB_PORT = os.environ.get("OPENCLAW_DB_PORT", "5432")
DB_NAME = os.environ.get("OPENCLAW_DB_NAME", "openclaw")
DB_USER = os.environ.get("OPENCLAW_DB_USER", "role_scout")
DB_PASS = os.environ.get("OPENCLAW_DB_PASS", "CHANGE_ME_scout")


class ScoutDB:
    """Scout oda database operations ellaam ithu la irukum."""

    def __init__(self):
        try:
            self.conn = psycopg2.connect(
                host=DB_HOST,
                port=DB_PORT,
                dbname=DB_NAME,
                user=DB_USER,
                password=DB_PASS,
            )
            self.conn.autocommit = False
            logger.info("DB connected: %s@%s/%s", DB_USER, DB_HOST, DB_NAME)
        except psycopg2.Error as e:
            logger.critical("DB connection failed: %s", e)
            raise

    def close(self):
        if self.conn and not self.conn.closed:
            self.conn.close()
            logger.info("DB connection closed")

    # ==========================================================
    # REGISTERED AGENTS
    # ==========================================================
    def get_active_agents(self):
        """Active agents list return pannum, execution_order la sorted."""
        with self.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("""
                SELECT agent_id, agent_name, agent_key, execution_order,
                       output_table, alert_severity_field, alert_summary_field,
                       suggested_action_field, timeout_config_key, active
                FROM registered_agents
                WHERE active = true
                ORDER BY execution_order
            """)
            return cur.fetchall()

    def update_agent_last_run(self, agent_key):
        """Agent oda last_successful_run timestamp update pannum."""
        with self.conn.cursor() as cur:
            cur.execute("""
                UPDATE registered_agents
                SET last_successful_run = NOW()
                WHERE agent_key = %s
            """, (agent_key,))
        self.conn.commit()

    # ==========================================================
    # DOMAIN OWNERS
    # ==========================================================
    def get_domain_owners(self, daily_briefing=False, weekend_alerts=False):
        """Domain owners return pannum — filter by briefing type."""
        with self.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            if daily_briefing:
                cur.execute("""
                    SELECT * FROM domain_owners
                    WHERE active = true AND receives_daily_briefing = true
                """)
            elif weekend_alerts:
                cur.execute("""
                    SELECT * FROM domain_owners
                    WHERE active = true AND receives_weekend_alerts = true
                """)
            else:
                cur.execute("SELECT * FROM domain_owners WHERE active = true")
            return cur.fetchall()

    # ==========================================================
    # HEARTBEAT LOG
    # ==========================================================
    def start_heartbeat_run(self, run_date):
        """New HEARTBEAT run start pannum, run_id return pannum."""
        with self.conn.cursor() as cur:
            cur.execute("""
                INSERT INTO heartbeat_log (run_date, start_time, status)
                VALUES (%s, NOW(), 'RUNNING')
                RETURNING run_id
            """, (run_date,))
            run_id = cur.fetchone()[0]
        self.conn.commit()
        return run_id

    def complete_heartbeat_run(self, run_id, agent_statuses, total_alerts):
        """HEARTBEAT run complete pannum — status update pannum."""
        import json
        status = "COMPLETE"
        for key, val in agent_statuses.items():
            if val in ("FAILED", "TIMEOUT"):
                status = "PARTIAL"
                break

        with self.conn.cursor() as cur:
            cur.execute("""
                UPDATE heartbeat_log
                SET end_time = NOW(),
                    status = %s,
                    agent_statuses = %s,
                    total_alerts = %s
                WHERE run_id = %s
            """, (status, json.dumps(agent_statuses), total_alerts, run_id))
        self.conn.commit()

    # ==========================================================
    # READ AGENT ALERTS
    # ==========================================================
    def read_agent_alerts(self, table_name, severity_field, summary_field,
                          action_field, agent_key):
        """
        Any agent oda alert table read pannum.
        Today oda alerts mattum return pannum.
        """
        # SQL injection prevent panna — table name validate pannu
        allowed_tables = [
            "decay_alerts", "margin_alerts", "ppc_alerts",
            "sku_audit_alerts", "dev_alerts", "seo_rescue_queue",
            "sku_flags",
        ]
        if table_name not in allowed_tables:
            logger.error("Invalid table name: %s", table_name)
            return []

        with self.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            # Today oda alerts read pannu
            query = """
                SELECT * FROM {}
                WHERE created_at >= CURRENT_DATE
                ORDER BY created_at DESC
            """.format(table_name)
            cur.execute(query)
            rows = cur.fetchall()

        # Standardise field names for priority ranker
        alerts = []
        for row in rows:
            alert = dict(row)
            alert["agent_source"] = agent_key
            alert["severity"] = str(alert.get(severity_field, "UNKNOWN")).upper()
            alert["alert_summary"] = alert.get(summary_field, "No summary")
            alert["suggested_action"] = alert.get(action_field, "")
            alerts.append(alert)

        return alerts

    # ==========================================================
    # PRIORITY QUEUE
    # ==========================================================
    def clear_priority_queue(self, run_id):
        """Previous run oda queue clear pannum."""
        with self.conn.cursor() as cur:
            cur.execute("DELETE FROM scout_priority_queue WHERE run_id = %s", (run_id,))
        self.conn.commit()

    def write_priority_queue(self, run_id, alert):
        """Ranked alert oru row ah priority queue la write pannum."""
        with self.conn.cursor() as cur:
            cur.execute("""
                INSERT INTO scout_priority_queue
                (run_id, asin, category, agent_source, severity,
                 priority_score, alert_summary, suggested_action,
                 is_dying_champion, is_high_volume_eroder, is_deduplicated)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                run_id,
                alert.get("asin"),
                alert.get("category"),
                alert.get("agent_source"),
                alert.get("severity"),
                alert.get("priority_score", 0),
                alert.get("alert_summary"),
                alert.get("suggested_action"),
                alert.get("is_dying_champion", False),
                alert.get("is_high_volume_eroder", False),
                alert.get("is_deduplicated", False),
            ))
        self.conn.commit()

    # ==========================================================
    # ESCALATION DISPLAY (TV Banner)
    # ==========================================================
    def write_escalation_display(self, alert, expiry_mins):
        """Immediate TV banner write pannum — SEVERE/CRITICAL alerts ku."""
        with self.conn.cursor() as cur:
            cur.execute("""
                INSERT INTO escalation_display
                (triggered_at, condition_type, asin, severity,
                 source_agent, display_message, expires_at)
                VALUES (NOW(), %s, %s, %s, %s, %s, NOW() + INTERVAL '%s minutes')
            """, (
                alert.get("alert_type", alert.get("severity", "CRITICAL")),
                alert.get("asin"),
                alert.get("severity"),
                alert.get("agent_source"),
                alert.get("alert_summary", "Immediate escalation"),
                expiry_mins,
            ))
        self.conn.commit()

    # ==========================================================
    # DASHBOARD SNAPSHOTS
    # ==========================================================
    def write_dashboard_snapshot(self, snapshot_date, snapshot):
        """Daily TV dashboard summary write pannum."""
        with self.conn.cursor() as cur:
            cur.execute("""
                INSERT INTO dashboard_snapshots
                (snapshot_date, total_issues, red_count, amber_count, yellow_count,
                 decay_red, decay_amber, margin_red, margin_amber, ppc_alerts,
                 dying_champions, high_volume_eroders, agents_ok, agents_failed, agents_skipped)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (snapshot_date) DO UPDATE SET
                    total_issues = EXCLUDED.total_issues,
                    red_count = EXCLUDED.red_count,
                    amber_count = EXCLUDED.amber_count,
                    agents_ok = EXCLUDED.agents_ok,
                    agents_failed = EXCLUDED.agents_failed
            """, (
                snapshot_date,
                snapshot.get("total_issues", 0),
                snapshot.get("red_count", 0),
                snapshot.get("amber_count", 0),
                snapshot.get("yellow_count", 0),
                snapshot.get("decay_red", 0),
                snapshot.get("decay_amber", 0),
                snapshot.get("margin_red", 0),
                snapshot.get("margin_amber", 0),
                snapshot.get("ppc_alerts", 0),
                snapshot.get("dying_champions", 0),
                snapshot.get("high_volume_eroders", 0),
                snapshot.get("agents_ok", 0),
                snapshot.get("agents_failed", 0),
                snapshot.get("agents_skipped", 0),
            ))
        self.conn.commit()

    # ==========================================================
    # BRIEFING LOG
    # ==========================================================
    def log_briefing(self, run_id, briefing_type, recipient, recipient_role, message_text):
        """
        Briefing content FIRST log pannum — send fail aanalum content safe.
        briefing_id return pannum.
        """
        with self.conn.cursor() as cur:
            cur.execute("""
                INSERT INTO briefing_log
                (run_id, briefing_type, recipient, recipient_role,
                 message_text, delivery_status)
                VALUES (%s, %s, %s, %s, %s, 'PENDING')
                RETURNING briefing_id
            """, (run_id, briefing_type, recipient, recipient_role, message_text))
            briefing_id = cur.fetchone()[0]
        self.conn.commit()
        return briefing_id

    def update_briefing_status(self, briefing_id, status):
        """Briefing delivery status update pannum."""
        with self.conn.cursor() as cur:
            cur.execute("""
                UPDATE briefing_log
                SET delivery_status = %s, sent_at = NOW()
                WHERE briefing_id = %s
            """, (status, briefing_id))
        self.conn.commit()

    # ==========================================================
    # WEEKEND SUMMARY HELPER
    # ==========================================================
    def get_weekend_alerts(self):
        """Saturday + Sunday alerts return pannum (Monday briefing ku)."""
        today = date.today()
        saturday = today - timedelta(days=2)
        sunday = today - timedelta(days=1)

        alerts = []
        allowed_tables = [
            "decay_alerts", "margin_alerts", "ppc_alerts",
            "sku_audit_alerts", "dev_alerts",
        ]
        for table in allowed_tables:
            try:
                with self.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                    query = """
                        SELECT * FROM {}
                        WHERE created_at >= %s AND created_at < %s
                        ORDER BY created_at
                    """.format(table)
                    cur.execute(query, (saturday, today))
                    rows = cur.fetchall()
                    for row in rows:
                        alert = dict(row)
                        alert["agent_source"] = table.replace("_alerts", "").replace("_queue", "")
                        alerts.append(alert)
            except Exception as e:
                logger.error("Weekend alerts read failed for %s: %s", table, e)

        return alerts
