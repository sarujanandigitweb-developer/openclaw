"""
OpenClaw — Dev Acceleration Database
Path: /opt/openclaw/agents/dev_acceleration/db_dev.py
"""

import os
import logging
import psycopg2
import psycopg2.extras

logger = logging.getLogger("dev_acceleration.db")

DB_HOST = os.environ.get("OPENCLAW_DB_HOST", "localhost")
DB_PORT = os.environ.get("OPENCLAW_DB_PORT", "5432")
DB_NAME = os.environ.get("OPENCLAW_DB_NAME", "openclaw")
DB_USER = os.environ.get("OPENCLAW_DB_USER", "role_dev_acceleration")
DB_PASS = os.environ.get("OPENCLAW_DB_PASS", "CHANGE_ME_dev_accel")


class DevDB:

    def __init__(self):
        self.conn = psycopg2.connect(
            host=DB_HOST, port=DB_PORT, dbname=DB_NAME,
            user=DB_USER, password=DB_PASS,
        )
        self.conn.autocommit = False

    def close(self):
        if self.conn and not self.conn.closed:
            self.conn.close()

    def get_open_prs(self):
        with self.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("""
                SELECT * FROM dev_tasks
                WHERE status = 'REVIEW' AND pr_url IS NOT NULL AND pr_merged_at IS NULL
                ORDER BY pr_opened_at ASC
            """)
            return cur.fetchall()

    def get_blocked_tasks(self):
        with self.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("""
                SELECT * FROM dev_tasks
                WHERE status = 'BLOCKED'
                ORDER BY updated_at ASC
            """)
            return cur.fetchall()

    def get_agent_build_status(self):
        with self.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("""
                SELECT agent_name, agent_key, execution_order, active, last_successful_run
                FROM registered_agents
                ORDER BY execution_order
            """)
            return cur.fetchall()

    def start_run(self):
        with self.conn.cursor() as cur:
            cur.execute("""
                INSERT INTO dev_accel_run_log (run_date, start_time, status)
                VALUES (CURRENT_DATE, NOW(), 'RUNNING')
                RETURNING run_id
            """)
            run_id = cur.fetchone()[0]
        self.conn.commit()
        return run_id

    def complete_run(self, run_id, stale_prs, test_failures, blocked_tasks):
        with self.conn.cursor() as cur:
            cur.execute("""
                UPDATE dev_accel_run_log
                SET end_time = NOW(), status = 'COMPLETE',
                    stale_prs_found = %s, test_failures_found = %s,
                    blocked_tasks_found = %s
                WHERE run_id = %s
            """, (stale_prs, test_failures, blocked_tasks, run_id))
        self.conn.commit()

    def write_alert(self, item_type, severity, description, assigned_to,
                    days_stale, agent_key, summary, action):
        with self.conn.cursor() as cur:
            cur.execute("""
                INSERT INTO dev_alerts
                (alert_date, item_type, severity, description, assigned_to,
                 days_stale, alert_summary, suggested_action)
                VALUES (CURRENT_DATE, %s, %s, %s, %s, %s, %s, %s)
            """, (item_type, severity, description, assigned_to,
                  days_stale, summary, action))
        self.conn.commit()
