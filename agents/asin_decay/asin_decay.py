"""
OpenClaw — ASIN Decay Monitor (Agent 2) — Main Entry Point
Path: /opt/openclaw/agents/asin_decay/asin_decay.py

Watchlist ASINs oda session decay detect pannum.
Health Ratio calculate pannum, decay type classify pannum,
Dying Champions identify pannum.

Run: python3 /opt/openclaw/agents/asin_decay/asin_decay.py
"""

import sys
import os
import logging
import time
from datetime import datetime, date

sys.path.insert(0, "/opt/openclaw/agents")

from config_loader import load_config, get, get_or_default
from asin_decay.pre_filters import PreFilters
from asin_decay.health_ratio import HealthRatioCalculator
from asin_decay.decay_classifier import DecayClassifier
from asin_decay.dying_champions import DyingChampionDetector
from asin_decay.db_decay import DecayDB

LOG_DIR = "/opt/openclaw/logs/asin_decay"
os.makedirs(LOG_DIR, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.FileHandler(os.path.join(LOG_DIR, "decay_{}.log".format(date.today().isoformat()))),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger("asin_decay")


def run_decay_monitor():
    logger.info("=" * 60)
    logger.info("ASIN DECAY MONITOR STARTING")
    logger.info("=" * 60)

    start_time = time.time()

    # Config load
    try:
        cfg = load_config("asin_decay")
        logger.info("Config loaded: %d keys", len(cfg))
    except RuntimeError as e:
        logger.critical("Config load failed: %s — ABORTING", e)
        return False

    # DB connect
    try:
        db = DecayDB()
    except Exception as e:
        logger.critical("DB connection failed: %s", e)
        return False

    # Run log start
    run_id = db.start_run()

    # Get watchlist
    watchlist = db.get_watchlist()
    if not watchlist:
        logger.warning("Watchlist is empty — nothing to score")
        db.complete_run(run_id, "COMPLETE", 0, 0, 0, 0, 100.0)
        db.close()
        return True

    logger.info("Watchlist: %d ASINs to score", len(watchlist))

    # Init modules
    pre_filters = PreFilters(cfg, db)
    hr_calc = HealthRatioCalculator(cfg, db)
    classifier = DecayClassifier(cfg)
    champion_detector = DyingChampionDetector(cfg, db)

    # Counters
    scored = 0
    insufficient = 0
    data_quality_fail = 0
    filter_suppressed = 0
    alerts_written = 0
    data_available = 0

    # Process each watchlist ASIN
    for asin_row in watchlist:
        asin = asin_row["asin"]
        category = asin_row.get("category", "").lower()

        # Get daily snapshot data
        snapshots = db.get_snapshots(asin, days=180)
        if snapshots:
            data_available += 1

        # --- PRE-SCORING FILTERS (run BEFORE Health Ratio) ---
        filter_result = pre_filters.run_all(asin, category, snapshots)

        if filter_result["filtered"]:
            filter_suppressed += 1
            # Write filter-specific alert (not decay alert)
            db.write_filter_alert(
                asin=asin,
                filter_status=filter_result["status"],
                category=category,
                summary=filter_result["summary"],
                routing=filter_result["routing"],
            )
            logger.info("ASIN %s — FILTERED: %s", asin, filter_result["status"])
            continue

        # --- DATA SUFFICIENCY CHECK ---
        min_history = get_or_default(cfg, "hr_min_history", 30)
        if len(snapshots) < min_history:
            insufficient += 1
            db.write_decay_score(
                asin=asin,
                category=category,
                severity="INSUFFICIENT_DATA",
                health_ratio=None,
                peak_sessions=None,
                current_sessions=None,
                decay_type=None,
                is_dying_champion=False,
                summary="Only {} days of data (need {})".format(len(snapshots), min_history),
            )
            logger.info("ASIN %s — INSUFFICIENT_DATA (%d days)", asin, len(snapshots))
            continue

        # --- HEALTH RATIO CALCULATION ---
        hr_result = hr_calc.calculate(asin, category, snapshots)

        if hr_result["error"]:
            data_quality_fail += 1
            db.write_decay_score(
                asin=asin,
                category=category,
                severity="DATA_QUALITY_FAILURE",
                health_ratio=None,
                peak_sessions=None,
                current_sessions=None,
                decay_type=None,
                is_dying_champion=False,
                summary=hr_result["error"],
            )
            logger.warning("ASIN %s — DATA_QUALITY_FAILURE: %s", asin, hr_result["error"])
            continue

        health_ratio = hr_result["health_ratio"]
        severity = hr_result["severity"]

        # --- SEASONALITY ADJUSTMENT ---
        if severity != "OPTIMAL":
            category_avg_hr = db.get_category_avg_hr(category)
            if category_avg_hr and health_ratio > category_avg_hr:
                logger.info("ASIN %s — HR %.2f > category avg %.2f — GAINING_SHARE", asin, health_ratio, category_avg_hr)
                severity = "OPTIMAL"
                hr_result["seasonality_adjusted"] = True

            # Seasonal exception months check
            seasonal_key = "seasonal_exception_months_{}".format(category.replace(" ", ""))
            seasonal_months_str = get(cfg, seasonal_key) or ""
            current_month = date.today().month
            seasonal_months = [int(m.strip()) for m in seasonal_months_str.split(",") if m.strip()]
            suppress_alerts = get_or_default(cfg, "seasonal_suppress_alerts", True)

            if current_month in seasonal_months and suppress_alerts:
                logger.info("ASIN %s — seasonal exception month %d — alerts suppressed", asin, current_month)
                hr_result["seasonality_adjusted"] = True

        # --- DECAY TYPE CLASSIFICATION ---
        decay_type = "NONE"
        gate_to_check = ""
        if severity != "OPTIMAL":
            class_result = classifier.classify(asin, snapshots, hr_result)
            decay_type = class_result["decay_type"]
            gate_to_check = class_result["gate_to_check"]

        # --- DYING CHAMPION DETECTION ---
        is_dying_champion = False
        if severity != "OPTIMAL":
            is_dying_champion = champion_detector.check(asin, category, snapshots, hr_result)

        # --- CONSECUTIVE ESCALATION ---
        consec_periods = db.get_consecutive_periods(asin)
        if severity == "MILD":
            consec_periods += 1
            threshold = get_or_default(cfg, "consec_mild_to_moderate", 3)
            if consec_periods >= threshold:
                severity = "MODERATE"
                logger.info("ASIN %s — consecutive escalation MILD->MODERATE (%d periods)", asin, consec_periods)
        elif severity == "MODERATE":
            consec_periods += 1
            threshold = get_or_default(cfg, "consec_moderate_to_severe", 2)
            if consec_periods >= threshold:
                severity = "SEVERE"
                logger.info("ASIN %s — consecutive escalation MODERATE->SEVERE (%d periods)", asin, consec_periods)
        elif severity == "OPTIMAL":
            reset = get_or_default(cfg, "consec_reset_on_recovery", True)
            if reset:
                consec_periods = 0

        # --- BUILD ALERT SUMMARY ---
        summary = "HR={:.0%} (peak: {}, current: {:.0f})".format(
            health_ratio,
            hr_result.get("peak_sessions", "?"),
            hr_result.get("current_sessions", 0),
        )
        if decay_type and decay_type != "NONE":
            summary += " — {} — check {}".format(decay_type, gate_to_check)
        if is_dying_champion:
            summary += " — DYING CHAMPION"

        suggested_action = classifier.get_suggested_action(decay_type, gate_to_check)

        # --- WRITE SCORE ---
        db.write_decay_score(
            asin=asin,
            category=category,
            severity=severity,
            health_ratio=health_ratio,
            peak_sessions=hr_result.get("peak_sessions"),
            current_sessions=hr_result.get("current_sessions"),
            decay_type=decay_type,
            is_dying_champion=is_dying_champion,
            gate_to_check=gate_to_check,
            consec_periods=consec_periods,
            seasonality_adjusted=hr_result.get("seasonality_adjusted", False),
            revenue_at_risk=asin_row.get("monthly_revenue_gbp"),
            summary=summary,
            suggested_action=suggested_action,
        )
        scored += 1

        # --- WRITE ALERT (if not OPTIMAL) ---
        if severity != "OPTIMAL":
            db.write_decay_alert(
                asin=asin,
                severity=severity,
                decay_type=decay_type,
                is_dying_champion=is_dying_champion,
                health_ratio=health_ratio,
                category=category,
                revenue_at_risk=asin_row.get("monthly_revenue_gbp"),
                summary=summary,
                suggested_action=suggested_action,
            )
            alerts_written += 1

            # SEVERE — immediate escalation
            if severity == "SEVERE":
                db.write_escalation(asin, severity, summary)
                logger.warning("SEVERE ESCALATION: %s — %s", asin, summary)

        logger.info("ASIN %s — %s (HR: %.2f) %s%s",
                     asin, severity, health_ratio,
                     decay_type if decay_type != "NONE" else "",
                     " [DYING CHAMPION]" if is_dying_champion else "")

    # --- COMPLETE RUN ---
    elapsed = time.time() - start_time
    completeness = (data_available / len(watchlist) * 100) if watchlist else 100

    # Data completeness gate (80%)
    if completeness < 80:
        logger.warning("Data completeness %.1f%% — below 80%% threshold — PARTIAL_RUN", completeness)

    status = "COMPLETE" if completeness >= 80 else "PARTIAL"
    db.complete_run(run_id, status, scored, insufficient, data_quality_fail, filter_suppressed, completeness)

    logger.info("=" * 60)
    logger.info("ASIN DECAY MONITOR COMPLETE")
    logger.info("Scored: %d | Insufficient: %d | Quality fail: %d | Filtered: %d",
                scored, insufficient, data_quality_fail, filter_suppressed)
    logger.info("Alerts written: %d | Duration: %.1fs", alerts_written, elapsed)
    logger.info("=" * 60)

    db.close()
    return True


if __name__ == "__main__":
    success = run_decay_monitor()
    sys.exit(0 if success else 1)
