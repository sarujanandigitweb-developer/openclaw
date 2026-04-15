"""
OpenClaw — Margin Guard Database
Path: /opt/openclaw/agents/margin_guard/db_margin.py
"""

import os
import logging
import psycopg2
import psycopg2.extras

logger = logging.getLogger("margin_guard.db")

DB_HOST = os.environ.get("OPENCLAW_DB_HOST", "localhost")
DB_PORT = os.environ.get("OPENCLAW_DB_PORT", "5432")
DB_NAME = os.environ.get("OPENCLAW_DB_NAME", "openclaw")
DB_USER = os.environ.get("OPENCLAW_DB_USER", "role_margin_guard")
DB_PASS = os.environ.get("OPENCLAW_DB_PASS", "CHANGE_ME_margin")


class MarginDB:

    def __init__(self):
        self.conn = psycopg2.connect(
            host=DB_HOST, port=DB_PORT, dbname=DB_NAME,
            user=DB_USER, password=DB_PASS,
        )
        self.conn.autocommit = False

    def close(self):
        if self.conn and not self.conn.closed:
            self.conn.close()

    def get_active_skus(self):
        with self.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("""
                SELECT DISTINCT asin, category FROM asin_daily_snapshots
                WHERE date >= CURRENT_DATE - INTERVAL '7 days'
                ORDER BY asin
            """)
            return cur.fetchall()

    def get_selling_price(self, asin):
        with self.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("""
                SELECT revenue_gbp / NULLIF(units_sold, 0) AS selling_price
                FROM asin_daily_snapshots
                WHERE asin = %s AND units_sold > 0
                ORDER BY date DESC LIMIT 1
            """, (asin,))
            return cur.fetchone()

    def get_cogs(self, asin):
        with self.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("SELECT supplier_cost_gbp FROM sku_cogs WHERE asin = %s", (asin,))
            return cur.fetchone()

    def get_amazon_fees(self, asin):
        # Placeholder — needs SP-API fee estimate data in a staging table
        return {"total_fees": 0}

    def get_postage_cost(self, asin):
        with self.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("""
                SELECT postage_cost_gbp FROM sku_postage_rates
                WHERE asin = %s ORDER BY effective_from DESC LIMIT 1
            """, (asin,))
            return cur.fetchone()

    def get_ppc_cost(self, asin):
        with self.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("""
                SELECT AVG(spend_gbp) AS avg_ppc_cost
                FROM ppc_daily
                WHERE asin = %s AND date >= CURRENT_DATE - INTERVAL '7 days'
            """, (asin,))
            return cur.fetchone()

    def get_return_data(self, asin):
        with self.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("""
                SELECT return_rate FROM asin_daily_snapshots
                WHERE asin = %s AND return_rate IS NOT NULL
                ORDER BY date DESC LIMIT 1
            """, (asin,))
            return cur.fetchone()

    def get_replacement_cost(self, asin):
        with self.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("""
                SELECT AVG(cost_gbp) AS avg_replacement_cost
                FROM sku_replacements
                WHERE asin = %s AND date >= CURRENT_DATE - INTERVAL '7 days'
            """, (asin,))
            return cur.fetchone()

    def get_sales_data(self, asin):
        with self.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("""
                SELECT SUM(units_sold) AS orders_30d, SUM(revenue_gbp) AS revenue_30d
                FROM asin_daily_snapshots
                WHERE asin = %s AND date >= CURRENT_DATE - INTERVAL '30 days'
            """, (asin,))
            return cur.fetchone()

    def get_baseline(self, asin):
        with self.conn.cursor() as cur:
            cur.execute("""
                SELECT baseline_margin_pct FROM margin_baseline
                WHERE asin = %s LIMIT 1
            """, (asin,))
            row = cur.fetchone()
            return float(row[0]) if row and row[0] is not None else None

    def update_baseline(self, asin, margin_pct):
        with self.conn.cursor() as cur:
            cur.execute("""
                INSERT INTO margin_baseline (asin, baseline_margin_pct, baseline_date)
                VALUES (%s, %s, CURRENT_DATE)
                ON CONFLICT (asin, channel) DO UPDATE
                SET baseline_margin_pct = EXCLUDED.baseline_margin_pct,
                    baseline_date = CURRENT_DATE, calculated_at = NOW()
            """, (asin, margin_pct))
        self.conn.commit()

    def refresh_baselines(self):
        """30-day median baseline refresh (simplified — uses average)."""
        with self.conn.cursor() as cur:
            cur.execute("""
                INSERT INTO margin_baseline (asin, channel, baseline_margin_pct, baseline_date)
                SELECT asin, channel, AVG(net_margin_pct), CURRENT_DATE
                FROM margin_daily
                WHERE date >= CURRENT_DATE - INTERVAL '30 days'
                GROUP BY asin, channel
                ON CONFLICT (asin, channel) DO UPDATE
                SET baseline_margin_pct = EXCLUDED.baseline_margin_pct,
                    baseline_date = CURRENT_DATE, calculated_at = NOW()
            """)
        self.conn.commit()

    def get_cost_baseline(self, asin, cost_field):
        with self.conn.cursor() as cur:
            cur.execute("""
                SELECT AVG({}) FROM margin_daily
                WHERE asin = %s AND date >= CURRENT_DATE - INTERVAL '30 days'
                  AND date < CURRENT_DATE - INTERVAL '7 days'
            """.format(cost_field), (asin,))
            row = cur.fetchone()
            return float(row[0]) if row and row[0] else None

    def write_margin_daily(self, asin, margin_result, category, confidence_label):
        with self.conn.cursor() as cur:
            cur.execute("""
                INSERT INTO margin_daily
                (asin, date, selling_price, cogs, vat, amazon_fees, postage_cost,
                 ppc_cost, return_cost, replacement_cost, net_margin_pct,
                 net_margin_gbp, severity_band, return_rate_pct,
                 orders_in_window, confidence_label, category)
                VALUES (%s, CURRENT_DATE, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (asin, channel, date) DO UPDATE
                SET net_margin_pct = EXCLUDED.net_margin_pct,
                    severity_band = EXCLUDED.severity_band
            """, (asin, margin_result["selling_price"], margin_result["cogs"],
                  margin_result["vat"], margin_result["amazon_fees"],
                  margin_result["postage_cost"], margin_result["ppc_cost"],
                  margin_result["return_cost"], margin_result["replacement_cost"],
                  margin_result["net_margin_pct"], margin_result["net_margin_gbp"],
                  margin_result["severity_band"], margin_result["return_rate_pct"],
                  margin_result["orders_in_window"], confidence_label, category))
        self.conn.commit()

    def write_margin_alert(self, asin, category, erosion_type, severity_band,
                           erosion_pp, current_margin, baseline_margin, revenue_30d,
                           is_high_volume, orders, confidence_label, summary, suggested_action):
        with self.conn.cursor() as cur:
            cur.execute("""
                INSERT INTO margin_alerts
                (asin, alert_date, erosion_type, severity_band, erosion_pp,
                 current_margin_pct, baseline_margin_pct, revenue_30d_gbp,
                 is_high_volume_eroder, orders_in_window, confidence_label,
                 category, alert_summary, suggested_action)
                VALUES (%s, CURRENT_DATE, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (asin, erosion_type, severity_band, erosion_pp,
                  current_margin, baseline_margin, revenue_30d,
                  is_high_volume, orders, confidence_label,
                  category, summary, suggested_action))
        self.conn.commit()

    def write_escalation(self, asin, severity, summary):
        with self.conn.cursor() as cur:
            cur.execute("""
                INSERT INTO escalation_display
                (triggered_at, condition_type, asin, severity,
                 source_agent, display_message, expires_at)
                VALUES (NOW(), 'RED_MARGIN', %s, %s, 'margin_guard', %s,
                        NOW() + INTERVAL '120 minutes')
            """, (asin, severity, summary))
        self.conn.commit()
