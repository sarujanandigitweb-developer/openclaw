"""
OpenClaw — Shopify SEO Rescue Database
Path: /opt/openclaw/agents/shopify_seo/db_seo.py
"""

import os
import logging
import psycopg2
import psycopg2.extras

logger = logging.getLogger("shopify_seo.db")

DB_HOST = os.environ.get("OPENCLAW_DB_HOST", "localhost")
DB_PORT = os.environ.get("OPENCLAW_DB_PORT", "5432")
DB_NAME = os.environ.get("OPENCLAW_DB_NAME", "openclaw")
DB_USER = os.environ.get("OPENCLAW_DB_USER", "role_shopify_seo")
DB_PASS = os.environ.get("OPENCLAW_DB_PASS", "CHANGE_ME_shopify_seo")


class SeoDB:

    def __init__(self):
        self.conn = psycopg2.connect(
            host=DB_HOST, port=DB_PORT, dbname=DB_NAME,
            user=DB_USER, password=DB_PASS,
        )
        self.conn.autocommit = False

    def close(self):
        if self.conn and not self.conn.closed:
            self.conn.close()

    def get_underperforming_products(self, score_threshold):
        with self.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("""
                SELECT sp.product_id, sp.title, sp.description,
                       sp.meta_title, sp.meta_description, sp.product_type,
                       sp.revenue_30d_gbp,
                       g.impressions, g.clicks, g.ctr, g.avg_position,
                       sp.status AS product_url
                FROM shopify_products sp
                LEFT JOIN (
                    SELECT product_id,
                           SUM(impressions) AS impressions,
                           SUM(clicks) AS clicks,
                           AVG(ctr) AS ctr,
                           AVG(avg_position) AS avg_position
                    FROM gsc_product_data
                    WHERE date >= CURRENT_DATE - INTERVAL '30 days'
                    GROUP BY product_id
                ) g ON sp.product_id = g.product_id
                WHERE sp.status = 'active'
                ORDER BY g.avg_position DESC NULLS LAST
            """)
            return cur.fetchall()

    def start_run(self):
        with self.conn.cursor() as cur:
            cur.execute("""
                INSERT INTO seo_rescue_run_log (run_date, start_time, status)
                VALUES (CURRENT_DATE, NOW(), 'RUNNING')
                RETURNING run_id
            """)
            run_id = cur.fetchone()[0]
        self.conn.commit()
        return run_id

    def complete_run(self, run_id, scanned, queued, protected):
        with self.conn.cursor() as cur:
            cur.execute("""
                UPDATE seo_rescue_run_log
                SET end_time = NOW(), status = 'COMPLETE',
                    products_scanned = %s, products_queued = %s,
                    protected_skus_skipped = %s
                WHERE run_id = %s
            """, (scanned, queued, protected, run_id))
        self.conn.commit()

    def write_queue(self, product_id, product_title, product_url, seo_score,
                    issue_type, priority, current_title, current_description,
                    current_meta_title, current_meta_desc, proposed_title,
                    proposed_description, proposed_meta_title, proposed_meta_desc,
                    impressions, clicks, ctr, position, summary, action):
        with self.conn.cursor() as cur:
            cur.execute("""
                INSERT INTO seo_rescue_queue
                (product_id, product_title, product_url, seo_score,
                 issue_type, priority,
                 current_title, current_description, current_meta_title, current_meta_desc,
                 proposed_title, proposed_description, proposed_meta_title, proposed_meta_desc,
                 gsc_impressions_30d, gsc_clicks_30d, gsc_ctr, gsc_avg_position,
                 approval_status, alert_summary, suggested_action)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, 'PENDING', %s, %s)
            """, (product_id, product_title, product_url, seo_score,
                  issue_type, priority,
                  current_title, current_description, current_meta_title, current_meta_desc,
                  proposed_title, proposed_description, proposed_meta_title, proposed_meta_desc,
                  impressions, clicks, ctr, position,
                  summary, action))
        self.conn.commit()

    def write_action_log(self, product_id, action_type, action_by, detail):
        with self.conn.cursor() as cur:
            cur.execute("""
                INSERT INTO seo_actions_log
                (product_id, action_type, action_by, action_detail)
                VALUES (%s, %s, %s, %s)
            """, (product_id, action_type, action_by, detail))
        self.conn.commit()
