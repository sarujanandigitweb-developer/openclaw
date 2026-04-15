"""
OpenClaw — SKU Auditor Database
Path: /opt/openclaw/agents/sku_auditor/db_sku.py
"""

import os
import logging
import psycopg2
import psycopg2.extras

logger = logging.getLogger("sku_auditor.db")

DB_HOST = os.environ.get("OPENCLAW_DB_HOST", "localhost")
DB_PORT = os.environ.get("OPENCLAW_DB_PORT", "5432")
DB_NAME = os.environ.get("OPENCLAW_DB_NAME", "openclaw")
DB_USER = os.environ.get("OPENCLAW_DB_USER", "role_sku_auditor")
DB_PASS = os.environ.get("OPENCLAW_DB_PASS", "CHANGE_ME_sku_auditor")


class SkuAuditorDB:

    def __init__(self):
        self.conn = psycopg2.connect(
            host=DB_HOST, port=DB_PORT, dbname=DB_NAME,
            user=DB_USER, password=DB_PASS,
        )
        self.conn.autocommit = False

    def close(self):
        if self.conn and not self.conn.closed:
            self.conn.close()

    def get_all_skus(self):
        with self.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("""
                SELECT DISTINCT ON (a.asin)
                    a.asin, a.listing_status, a.sessions, a.revenue_gbp,
                    m.net_margin_pct, m.severity_band,
                    w.category, w.monthly_revenue_gbp AS revenue_30d
                FROM asin_daily_snapshots a
                LEFT JOIN margin_daily m ON a.asin = m.asin AND m.date = CURRENT_DATE
                LEFT JOIN asin_watchlist w ON a.asin = w.asin
                WHERE a.date >= CURRENT_DATE - INTERVAL '7 days'
                ORDER BY a.asin, a.date DESC
            """)
            return cur.fetchall()

    def start_run(self):
        with self.conn.cursor() as cur:
            cur.execute("""
                INSERT INTO sku_auditor_run_log (run_date, start_time, status)
                VALUES (CURRENT_DATE, NOW(), 'RUNNING')
                RETURNING run_id
            """)
            run_id = cur.fetchone()[0]
        self.conn.commit()
        return run_id

    def complete_run(self, run_id, total_scanned, issues_found, nnv_count):
        with self.conn.cursor() as cur:
            cur.execute("""
                UPDATE sku_auditor_run_log
                SET end_time = NOW(), status = 'COMPLETE',
                    total_skus_scanned = %s, issues_found = %s, nnv_skus_found = %s
                WHERE run_id = %s
            """, (total_scanned, issues_found, nnv_count, run_id))
        self.conn.commit()

    def write_audit_log(self, asin, category, audit_type, severity, description,
                        completeness_pct, image_count, bullet_count, review_count,
                        has_aplus, is_nnv, margin, revenue, action):
        with self.conn.cursor() as cur:
            cur.execute("""
                INSERT INTO sku_audit_log
                (asin, category, audit_date, audit_type, severity, issue_description,
                 listing_completeness_pct, image_count, bullet_count, review_count,
                 has_aplus_content, is_nnv, net_margin_pct, monthly_revenue_gbp, suggested_action)
                VALUES (%s, %s, CURRENT_DATE, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (asin, category, audit_type, severity, description,
                  completeness_pct, image_count, bullet_count, review_count,
                  has_aplus, is_nnv, margin, revenue, action))
        self.conn.commit()

    def write_alert(self, asin, category, audit_type, severity, description, summary, action):
        with self.conn.cursor() as cur:
            cur.execute("""
                INSERT INTO sku_audit_alerts
                (asin, alert_date, audit_type, severity, issue_description,
                 alert_summary, suggested_action, category)
                VALUES (%s, CURRENT_DATE, %s, %s, %s, %s, %s, %s)
            """, (asin, audit_type, severity, description, summary, action, category))
        self.conn.commit()
