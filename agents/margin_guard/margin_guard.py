"""
OpenClaw — Margin Guard (Agent 3) — Main Entry Point
Path: /opt/openclaw/agents/margin_guard/margin_guard.py

Every SKU oda true net margin calculate pannum.
Erosion detect pannum, classify pannum, alert pannum.
"""

import sys
import os
import logging
import time
from datetime import date

sys.path.insert(0, "/opt/openclaw/agents")

from config_loader import load_config, get, get_or_default
from margin_guard.margin_calculator import MarginCalculator
from margin_guard.erosion_classifier import ErosionClassifier
from margin_guard.db_margin import MarginDB

LOG_DIR = "/opt/openclaw/logs/margin_guard"
os.makedirs(LOG_DIR, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.FileHandler(os.path.join(LOG_DIR, "margin_{}.log".format(date.today().isoformat()))),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger("margin_guard")


def run_margin_guard():
    logger.info("=" * 60)
    logger.info("MARGIN GUARD STARTING")
    logger.info("=" * 60)

    start_time = time.time()

    try:
        cfg = load_config("margin_guard")
        logger.info("Config loaded: %d keys", len(cfg))
    except RuntimeError as e:
        logger.critical("Config load failed: %s — ABORTING", e)
        return False

    try:
        db = MarginDB()
    except Exception as e:
        logger.critical("DB connection failed: %s", e)
        return False

    calculator = MarginCalculator(cfg, db)
    classifier = ErosionClassifier(cfg, db)

    # Get all active SKUs from margin source data
    skus = db.get_active_skus()
    logger.info("SKUs to process: %d", len(skus))

    alerts_written = 0
    skus_processed = 0
    high_volume_count = 0

    for sku in skus:
        asin = sku["asin"]
        category = (sku.get("category") or "").lower()

        # --- CALCULATE MARGIN ---
        margin_result = calculator.calculate(asin, category)
        if margin_result.get("error"):
            logger.warning("ASIN %s — margin calc error: %s", asin, margin_result["error"])
            continue

        net_margin_pct = margin_result["net_margin_pct"]
        severity_band = margin_result["severity_band"]

        # --- CONFIDENCE CHECK ---
        orders = margin_result.get("orders_in_window", 0)
        min_orders_classify = get_or_default(cfg, "min_orders_for_classification", 20)
        min_orders_alert = get_or_default(cfg, "min_orders_for_alert", 30)

        if orders < min_orders_classify:
            confidence_label = "INSUFFICIENT_DATA"
        elif orders < get_or_default(cfg, "conf_threshold_medium", 30):
            confidence_label = "LOW"
        elif orders < get_or_default(cfg, "conf_threshold_high", 75):
            confidence_label = "MEDIUM"
        elif orders < get_or_default(cfg, "conf_threshold_verified", 150):
            confidence_label = "HIGH"
        else:
            confidence_label = "VERIFIED"

        # --- WRITE DAILY MARGIN ---
        db.write_margin_daily(asin, margin_result, category, confidence_label)
        skus_processed += 1

        # --- BASELINE COMPARISON ---
        baseline = db.get_baseline(asin)
        if baseline is None:
            db.update_baseline(asin, net_margin_pct)
            continue

        erosion_pp = baseline - net_margin_pct
        erosion_threshold = get_or_default(cfg, "erosion_threshold_pp", 3.0, category=category)

        if erosion_pp < erosion_threshold:
            continue  # No erosion — skip

        if orders < min_orders_alert:
            continue  # Not enough orders for alert

        # --- CLASSIFY EROSION TYPE ---
        erosion_type = classifier.classify(asin, category, margin_result, baseline)

        # --- HIGH-VOLUME ERODER CHECK ---
        revenue_threshold = get_or_default(cfg, "high_volume_revenue_threshold_gbp", 2000)
        revenue_30d = margin_result.get("revenue_30d_gbp", 0)
        is_high_volume = revenue_30d >= revenue_threshold

        if is_high_volume:
            high_volume_count += 1

        # --- BUILD ALERT ---
        summary = "Margin {:.1f}% (baseline {:.1f}%) — eroded {:.1f}pp — {}".format(
            net_margin_pct * 100, baseline * 100, erosion_pp * 100, erosion_type
        )
        suggested_action = classifier.get_suggested_action(erosion_type)

        db.write_margin_alert(
            asin=asin,
            category=category,
            erosion_type=erosion_type,
            severity_band=severity_band,
            erosion_pp=erosion_pp,
            current_margin=net_margin_pct,
            baseline_margin=baseline,
            revenue_30d=revenue_30d,
            is_high_volume=is_high_volume,
            orders=orders,
            confidence_label=confidence_label,
            summary=summary,
            suggested_action=suggested_action,
        )
        alerts_written += 1

        # RED — immediate escalation
        if severity_band == "RED":
            db.write_escalation(asin, severity_band, summary)
            logger.warning("RED BAND: %s — %s", asin, summary)

        logger.info("ASIN %s — %s margin=%.1f%% erosion=%.1fpp %s%s",
                     asin, severity_band, net_margin_pct * 100, erosion_pp * 100,
                     erosion_type, " [HIGH-VOL]" if is_high_volume else "")

    # Update baselines
    db.refresh_baselines()

    elapsed = time.time() - start_time
    logger.info("=" * 60)
    logger.info("MARGIN GUARD COMPLETE")
    logger.info("Processed: %d | Alerts: %d | High-Volume: %d | Time: %.1fs",
                skus_processed, alerts_written, high_volume_count, elapsed)
    logger.info("=" * 60)

    db.close()
    return True


if __name__ == "__main__":
    success = run_margin_guard()
    sys.exit(0 if success else 1)
