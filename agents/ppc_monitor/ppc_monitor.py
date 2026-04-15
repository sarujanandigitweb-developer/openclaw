"""
OpenClaw — PPC Monitor (Agent 4) — Main Entry Point
Path: /opt/openclaw/agents/ppc_monitor/ppc_monitor.py

Amazon PPC campaign monitoring — 12 alert types, Bleeding Giants.
"""

import sys
import os
import logging
import time
from datetime import date

sys.path.insert(0, "/opt/openclaw/agents")

from config_loader import load_config, get, get_or_default
from ppc_monitor.alert_classifier import PPCAlertClassifier
from ppc_monitor.db_ppc import PPCDB

LOG_DIR = "/opt/openclaw/logs/ppc_monitor"
os.makedirs(LOG_DIR, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.FileHandler(os.path.join(LOG_DIR, "ppc_{}.log".format(date.today().isoformat()))),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger("ppc_monitor")


def run_ppc_monitor():
    logger.info("=" * 60)
    logger.info("PPC MONITOR STARTING")
    logger.info("=" * 60)

    start_time = time.time()

    try:
        cfg = load_config("ppc_monitor")
        logger.info("Config loaded: %d keys", len(cfg))
    except RuntimeError as e:
        logger.critical("Config load failed: %s — ABORTING", e)
        return False

    try:
        db = PPCDB()
    except Exception as e:
        logger.critical("DB connection failed: %s", e)
        return False

    run_id = db.start_run()
    classifier = PPCAlertClassifier(cfg, db)

    max_alerts = get_or_default(cfg, "max_alerts_per_run", 200)

    # Get all campaign performance data
    campaigns = db.get_campaign_data()
    logger.info("Campaigns to scan: %d", len(campaigns))

    alerts_fired = 0
    bleeding_giants = 0
    stock_critical = 0
    buy_box_lost = 0
    return_rate_alerts = 0

    for campaign in campaigns:
        if alerts_fired >= max_alerts:
            logger.warning("Max alerts cap (%d) reached — stopping", max_alerts)
            break

        campaign_id = campaign["campaign_id"]
        campaign_name = campaign.get("campaign_name", "Unknown")
        campaign_type = campaign.get("campaign_type", "SP")
        asin = campaign.get("asin")
        category = (campaign.get("category") or "").lower()

        # Get ACOS target for this category
        acos_target = get_or_default(cfg, "acos_target_default", 0.20, category=category)

        # Calculate metrics
        spend = float(campaign.get("spend_gbp", 0) or 0)
        revenue = float(campaign.get("attributed_revenue_gbp", 0) or 0)
        orders = int(campaign.get("attributed_orders", 0) or 0)
        impressions = int(campaign.get("impressions", 0) or 0)
        clicks = int(campaign.get("clicks", 0) or 0)
        budget = float(campaign.get("budget_gbp", 0) or 0)

        acos = (spend / revenue * 100) if revenue > 0 else 0
        roas = (revenue / spend) if spend > 0 else 0
        ctr = (clicks / impressions * 100) if impressions > 0 else 0
        cvr = (orders / clicks * 100) if clicks > 0 else 0
        cpc = (spend / clicks) if clicks > 0 else 0
        budget_util = (spend / budget * 100) if budget > 0 else 0

        # Effective ACOS (accounting for returns)
        return_rate = float(campaign.get("return_rate_pct", 0) or 0) / 100
        effective_acos = (acos / (1 - return_rate)) if return_rate < 1 else acos

        # --- RUN ALL 12 ALERT CHECKS ---
        alerts = classifier.check_all(
            campaign=campaign,
            acos=acos,
            effective_acos=effective_acos,
            acos_target=float(acos_target) * 100,  # Convert to percentage
            roas=roas,
            spend=spend,
            revenue=revenue,
            orders=orders,
            impressions=impressions,
            clicks=clicks,
            budget=budget,
            budget_util=budget_util,
            ctr=ctr,
            cvr=cvr,
            cpc=cpc,
            return_rate=return_rate,
            category=category,
            campaign_type=campaign_type,
        )

        for alert in alerts:
            # Bleeding Giant check
            bg_min_spend = get_or_default(cfg, "bleeding_giant_min_spend_gbp", 500)
            bg_excess_pp = get_or_default(cfg, "bleeding_giant_acos_excess_pp", 5)
            spend_30d = float(campaign.get("spend_30d_gbp", spend * 30) or 0)
            is_bg = (spend_30d >= float(bg_min_spend) and
                     acos > float(acos_target) * 100 + float(bg_excess_pp))

            if is_bg:
                bleeding_giants += 1
                excess_spend = spend_30d * (acos - float(acos_target) * 100) / 100
            else:
                excess_spend = 0

            # Track special alert types
            if alert["alert_type"] == "STOCK_CRITICAL":
                stock_critical += 1
            elif alert["alert_type"] == "BUY_BOX_LOST":
                buy_box_lost += 1
            elif alert["alert_type"] == "HIGH_RETURN_RATE":
                return_rate_alerts += 1

            # Check Margin Guard for return spike coordination
            mg_spike = False
            if alert["alert_type"] == "HIGH_RETURN_RATE" and asin:
                mg_spike = db.check_margin_guard_return_spike(asin)

            # Write alert
            db.write_ppc_alert(
                campaign_id=campaign_id,
                campaign_name=campaign_name,
                asin=asin,
                category=category,
                alert_type=alert["alert_type"],
                severity=alert["severity"],
                acos_pct=acos,
                effective_acos_pct=effective_acos,
                target_acos_pct=float(acos_target) * 100,
                spend_30d=spend_30d,
                excess_spend=excess_spend,
                return_rate_pct=return_rate * 100,
                stock_units=campaign.get("stock_units_available"),
                buy_box_won=campaign.get("buy_box_won"),
                is_bleeding_giant=is_bg,
                mg_return_spike=mg_spike,
                summary=alert["summary"],
                suggested_action=alert["suggested_action"],
            )
            alerts_fired += 1

            # CRITICAL — immediate escalation
            if alert["severity"] == "CRITICAL":
                db.write_escalation(asin or campaign_name, alert["severity"],
                                    alert["alert_type"], alert["summary"])
                logger.warning("CRITICAL: %s — %s", alert["alert_type"], alert["summary"])

            logger.info("[%s] %s — %s: %s",
                        alert["severity"], campaign_name, alert["alert_type"], alert["summary"])

    elapsed = time.time() - start_time
    db.complete_run(run_id, len(campaigns), alerts_fired, bleeding_giants,
                    stock_critical, buy_box_lost, return_rate_alerts)

    logger.info("=" * 60)
    logger.info("PPC MONITOR COMPLETE")
    logger.info("Scanned: %d | Alerts: %d | Bleeding Giants: %d | Time: %.1fs",
                len(campaigns), alerts_fired, bleeding_giants, elapsed)
    logger.info("Stock Critical: %d | Buy Box Lost: %d | High Return: %d",
                stock_critical, buy_box_lost, return_rate_alerts)
    logger.info("=" * 60)

    db.close()
    return True


if __name__ == "__main__":
    success = run_ppc_monitor()
    sys.exit(0 if success else 1)
