"""
OpenClaw — ASIN Decay Monitor Database
Path: /opt/openclaw/agents/asin_decay/db_decay.py
"""

import os
import logging
from datetime import datetime, date, timedelta

import psycopg2
import psycopg2.extras

logger = logging.getLogger("asin_decay.db")

DB_HOST = os.environ.get("OPENCLAW_DB_HOST", "localhost")
DB_PORT = os.environ.get("OPENCLAW_DB_PORT", "5432")
DB_NAME = os.environ.get("OPENCLAW_DB_NAME", "openclaw")
DB_USER = os.environ.get("OPENCLAW_DB_USER", "role_decay_monitor")
DB_PASS = os.environ.get("OPENCLAW_DB_PASS", "CHANGE_ME_decay")


class DecayDB:

    def __init__(self):
        self.conn = psycopg2.connect(
            host=DB_HOST, port=DB_PORT, dbname=DB_NAME,
            user=DB_USER, password=DB_PASS,
        )
        self.conn.autocommit = False

    def close(self):
        if self.conn and not self.conn.closed:
            self.conn.close()

    def get_watchlist(self):
        with self.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("SELECT * FROM asin_watchlist WHERE active = true ORDER BY monthly_revenue_gbp DESC NULLS LAST")
            return cur.fetchall()

    def get_snapshots(self, asin, days=180):
        with self.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("""
                SELECT * FROM asin_daily_snapshots
                WHERE asin = %s AND date >= CURRENT_DATE - INTERVAL '%s days'
                ORDER BY date DESC
            """, (asin, days))
            return cur.fetchall()

    def get_category_avg_hr(self, category):
        with self.conn.cursor() as cur:
            cur.execute("""
                SELECT avg_health_ratio FROM category_benchmarks
                WHERE category = %s
                ORDER BY week_ending DESC LIMIT 1
            """, (category,))
            row = cur.fetchone()
            return float(row[0]) if row and row[0] else None

    def get_consecutive_periods(self, asin):
        with self.conn.cursor() as cur:
            cur.execute("""
                SELECT consec_periods_at_level FROM asin_decay_scores
                WHERE asin = %s
                ORDER BY scored_at DESC LIMIT 1
            """, (asin,))
            row = cur.fetchone()
            return int(row[0]) if row and row[0] else 0

    def start_run(self):
        with self.conn.cursor() as cur:
            cur.execute("""
                INSERT INTO decay_agent_run_log (run_date, start_time, status)
                VALUES (CURRENT_DATE, NOW(), 'RUNNING')
                RETURNING run_id
            """)
            run_id = cur.fetchone()[0]
        self.conn.commit()
        return run_id

    def complete_run(self, run_id, status, scored, insufficient, quality_fail, filtered, completeness):
        with self.conn.cursor() as cur:
            cur.execute("""
                UPDATE decay_agent_run_log
                SET end_time = NOW(), status = %s, asins_scored = %s,
                    asins_insufficient_data = %s, asins_data_quality_failure = %s,
                    asins_filter_suppressed = %s, data_completeness_pct = %s
                WHERE run_id = %s
            """, (status, scored, insufficient, quality_fail, filtered, completeness, run_id))
        self.conn.commit()

    def write_decay_score(self, asin, category, severity, health_ratio,
                          peak_sessions, current_sessions, decay_type,
                          is_dying_champion, summary, gate_to_check="",
                          consec_periods=0, seasonality_adjusted=False,
                          revenue_at_risk=None, suggested_action=""):
        with self.conn.cursor() as cur:
            cur.execute("""
                INSERT INTO asin_decay_scores
                (asin, scored_at, health_ratio, peak_sessions_180d,
                 current_sessions_4w_avg, decay_severity, decay_type,
                 is_dying_champion, gate_to_check, seasonality_adjusted,
                 consec_periods_at_level, revenue_at_risk_gbp,
                 alert_summary, suggested_action, category)
                VALUES (%s, NOW(), %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (asin, health_ratio, peak_sessions, current_sessions,
                  severity, decay_type, is_dying_champion, gate_to_check,
                  seasonality_adjusted, consec_periods, revenue_at_risk,
                  summary, suggested_action, category))
        self.conn.commit()

    def write_decay_alert(self, asin, severity, decay_type, is_dying_champion,
                          health_ratio, category, revenue_at_risk, summary, suggested_action):
        with self.conn.cursor() as cur:
            cur.execute("""
                INSERT INTO decay_alerts
                (asin, alert_date, decay_severity, decay_type, is_dying_champion,
                 health_ratio, category, revenue_at_risk_gbp, alert_summary, suggested_action)
                VALUES (%s, CURRENT_DATE, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (asin, severity, decay_type, is_dying_champion,
                  health_ratio, category, revenue_at_risk, summary, suggested_action))
        self.conn.commit()

    def write_filter_alert(self, asin, filter_status, category, summary, routing):
        with self.conn.cursor() as cur:
            cur.execute("""
                INSERT INTO decay_alerts
                (asin, alert_date, decay_severity, decay_type, is_dying_champion,
                 category, alert_summary, suggested_action)
                VALUES (%s, CURRENT_DATE, %s, %s, false, %s, %s, %s)
            """, (asin, filter_status, filter_status, category, summary, routing))
        self.conn.commit()

    def write_escalation(self, asin, severity, summary):
        with self.conn.cursor() as cur:
            cur.execute("""
                INSERT INTO escalation_display
                (triggered_at, condition_type, asin, severity,
                 source_agent, display_message, expires_at)
                VALUES (NOW(), 'SEVERE_DECAY', %s, %s, 'decay_monitor', %s,
                        NOW() + INTERVAL '120 minutes')
            """, (asin, severity, summary))
        self.conn.commit()
