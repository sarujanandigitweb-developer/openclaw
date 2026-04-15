"""
OpenClaw — PPC Monitor Database
Path: /opt/openclaw/agents/ppc_monitor/db_ppc.py
"""

import os
import logging
import psycopg2
import psycopg2.extras

logger = logging.getLogger("ppc_monitor.db")

DB_HOST = os.environ.get("OPENCLAW_DB_HOST", "localhost")
DB_PORT = os.environ.get("OPENCLAW_DB_PORT", "5432")
DB_NAME = os.environ.get("OPENCLAW_DB_NAME", "openclaw")
DB_USER = os.environ.get("OPENCLAW_DB_USER", "role_ppc_monitor")
DB_PASS = os.environ.get("OPENCLAW_DB_PASS", "CHANGE_ME_ppc")


class PPCDB:

    def __init__(self):
        self.conn = psycopg2.connect(
            host=DB_HOST, port=DB_PORT, dbname=DB_NAME,
            user=DB_USER, password=DB_PASS,
        )
        self.conn.autocommit = False

    def close(self):
        if self.conn and not self.conn.closed:
            self.conn.close()

    def get_campaign_data(self):
        """Get latest campaign performance data from ppc_daily."""
        with self.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("""
                SELECT pd.*,
                       ads.buy_box_won,
                       ads.current_stock_units AS stock_units_available,
                       md.return_rate_pct
                FROM ppc_daily pd
                LEFT JOIN asin_daily_snapshots ads
                    ON pd.asin = ads.asin AND ads.date = CURRENT_DATE
                LEFT JOIN margin_daily md
                    ON pd.asin = md.asin AND md.date = CURRENT_DATE
                WHERE pd.date = CURRENT_DATE
                ORDER BY pd.spend_gbp DESC
            """)
            return cur.fetchall()

    def check_margin_guard_return_spike(self, asin):
        """Margin Guard RETURN_SPIKE alert irukka nu check pannum."""
        with self.conn.cursor() as cur:
            cur.execute("""
                SELECT COUNT(*) FROM margin_alerts
                WHERE asin = %s AND erosion_type = 'RETURN_SPIKE'
                AND alert_date = CURRENT_DATE
            """, (asin,))
            row = cur.fetchone()
            return row[0] > 0 if row else False

    def start_run(self):
        with self.conn.cursor() as cur:
            cur.execute("""
                INSERT INTO ppc_run_log (run_date, start_time, status)
                VALUES (CURRENT_DATE, NOW(), 'RUNNING')
                RETURNING run_id
            """)
            run_id = cur.fetchone()[0]
        self.conn.commit()
        return run_id

    def complete_run(self, run_id, campaigns_scanned, alerts_fired,
                     bleeding_giants, stock_critical, buy_box_lost, return_rate_alerts):
        with self.conn.cursor() as cur:
            cur.execute("""
                UPDATE ppc_run_log
                SET end_time = NOW(), status = 'COMPLETE',
                    campaigns_scanned = %s, alerts_fired = %s,
                    bleeding_giants = %s, stock_critical_count = %s,
                    buy_box_lost_count = %s, return_rate_alerts = %s
                WHERE run_id = %s
            """, (campaigns_scanned, alerts_fired, bleeding_giants,
                  stock_critical, buy_box_lost, return_rate_alerts, run_id))
        self.conn.commit()

    def write_ppc_alert(self, campaign_id, campaign_name, asin, category,
                        alert_type, severity, acos_pct, effective_acos_pct,
                        target_acos_pct, spend_30d, excess_spend, return_rate_pct,
                        stock_units, buy_box_won, is_bleeding_giant, mg_return_spike,
                        summary, suggested_action):
        with self.conn.cursor() as cur:
            cur.execute("""
                INSERT INTO ppc_alerts
                (campaign_id, campaign_name, asin, category,
                 alert_type, severity, alert_date,
                 acos_pct, effective_acos_pct, target_acos_pct,
                 spend_gbp_30d, excess_spend_estimate_gbp,
                 return_rate_pct, stock_units_available, buy_box_won,
                 is_bleeding_giant, margin_guard_return_spike_active,
                 alert_summary, suggested_action)
                VALUES (%s, %s, %s, %s, %s, %s, CURRENT_DATE,
                        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (campaign_id, campaign_name, asin, category,
                  alert_type, severity,
                  acos_pct, effective_acos_pct, target_acos_pct,
                  spend_30d, excess_spend,
                  return_rate_pct, stock_units, buy_box_won,
                  is_bleeding_giant, mg_return_spike,
                  summary, suggested_action))
        self.conn.commit()

    def write_escalation(self, asin_or_campaign, severity, alert_type, summary):
        with self.conn.cursor() as cur:
            cur.execute("""
                INSERT INTO escalation_display
                (triggered_at, condition_type, asin, severity,
                 source_agent, display_message, expires_at)
                VALUES (NOW(), %s, %s, %s, 'ppc_monitor', %s,
                        NOW() + INTERVAL '120 minutes')
            """, (alert_type, asin_or_campaign, severity, summary))
        self.conn.commit()
