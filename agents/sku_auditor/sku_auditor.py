"""
OpenClaw — SKU Auditor (Agent 5) — Main Entry Point
Path: /opt/openclaw/agents/sku_auditor/sku_auditor.py

Full SKU catalogue audit:
- Missing images
- Incomplete bullet points
- Suppressed listings
- Low review count
- Poor A+ content coverage
- NNV (Negative Net Value) SKUs
"""

import sys
import os
import logging
import time
from datetime import date

sys.path.insert(0, "/opt/openclaw/agents")

from config_loader import load_config, get, get_or_default
from sku_auditor.db_sku import SkuAuditorDB

LOG_DIR = "/opt/openclaw/logs/sku_auditor"
os.makedirs(LOG_DIR, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.FileHandler(os.path.join(LOG_DIR, "sku_{}.log".format(date.today().isoformat()))),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger("sku_auditor")


def run_sku_auditor():
    logger.info("=" * 60)
    logger.info("SKU AUDITOR STARTING")
    logger.info("=" * 60)

    start_time = time.time()

    try:
        cfg = load_config("sku_auditor")
        logger.info("Config loaded: %d keys", len(cfg))
    except RuntimeError as e:
        logger.critical("Config load failed: %s — ABORTING", e)
        return False

    try:
        db = SkuAuditorDB()
    except Exception as e:
        logger.critical("DB connection failed: %s", e)
        return False

    run_id = db.start_run()

    # Get full SKU catalogue from asin_daily_snapshots
    skus = db.get_all_skus()
    logger.info("SKUs to audit: %d", len(skus))

    min_completeness = get_or_default(cfg, "min_listing_completeness_pct", 80)
    nnv_threshold = get_or_default(cfg, "nnv_threshold", 0)
    issues_found = 0
    nnv_count = 0

    for sku in skus:
        asin = sku["asin"]
        category = sku.get("category", "")
        audit_issues = []

        # --- CHECK 1: Missing images ---
        image_count = sku.get("image_count") or 0
        if image_count < 5:
            severity = "HIGH" if image_count < 2 else "MEDIUM"
            audit_issues.append({
                "audit_type": "MISSING_IMAGE",
                "severity": severity,
                "description": "Only {} images (minimum 5 recommended)".format(image_count),
                "action": "Add {} more product images.".format(5 - image_count),
            })

        # --- CHECK 2: Incomplete bullets ---
        bullet_count = sku.get("bullet_count") or 0
        if bullet_count < 5:
            audit_issues.append({
                "audit_type": "INCOMPLETE_BULLETS",
                "severity": "MEDIUM",
                "description": "Only {} bullet points (need 5)".format(bullet_count),
                "action": "Write {} more keyword-rich bullet points.".format(5 - bullet_count),
            })

        # --- CHECK 3: Suppressed listing ---
        listing_status = (sku.get("listing_status") or "ACTIVE").upper()
        if listing_status != "ACTIVE":
            audit_issues.append({
                "audit_type": "SUPPRESSED",
                "severity": "CRITICAL",
                "description": "Listing status: {} — not visible to customers".format(listing_status),
                "action": "Check Seller Central for compliance issues. Fix immediately.",
            })

        # --- CHECK 4: Low review count ---
        review_count = sku.get("review_count") or 0
        if review_count < 10:
            audit_issues.append({
                "audit_type": "LOW_REVIEWS",
                "severity": "LOW",
                "description": "Only {} reviews".format(review_count),
                "action": "Enrol in Vine or Request a Review programme.",
            })

        # --- CHECK 5: No A+ content ---
        has_aplus = sku.get("has_aplus_content")
        if has_aplus is False:
            audit_issues.append({
                "audit_type": "NO_APLUS",
                "severity": "MEDIUM",
                "description": "No A+ (Enhanced Brand Content) on listing",
                "action": "Create A+ content to improve conversion rate.",
            })

        # --- CHECK 6: NNV (Negative Net Value) ---
        margin = sku.get("net_margin_pct")
        if margin is not None and margin < float(nnv_threshold):
            revenue = sku.get("revenue_30d") or 0
            audit_issues.append({
                "audit_type": "NNV",
                "severity": "HIGH",
                "description": "Negative Net Value — margin {:.1f}%, revenue {:.2f}".format(
                    margin * 100 if margin else 0, revenue),
                "action": "Review pricing and costs. Consider discontinuing if unrecoverable.",
            })
            nnv_count += 1

        # --- LISTING COMPLETENESS SCORE ---
        completeness = 0
        if image_count >= 5: completeness += 25
        elif image_count >= 3: completeness += 15
        if bullet_count >= 5: completeness += 25
        elif bullet_count >= 3: completeness += 15
        if review_count >= 10: completeness += 25
        elif review_count >= 5: completeness += 15
        if has_aplus: completeness += 25

        # Write audit results
        for issue in audit_issues:
            db.write_audit_log(
                asin=asin,
                category=category,
                audit_type=issue["audit_type"],
                severity=issue["severity"],
                description=issue["description"],
                completeness_pct=completeness,
                image_count=image_count,
                bullet_count=bullet_count,
                review_count=review_count,
                has_aplus=has_aplus,
                is_nnv=(issue["audit_type"] == "NNV"),
                margin=margin,
                revenue=sku.get("revenue_30d"),
                action=issue["action"],
            )

            # Write to sku_audit_alerts (Scout reads this)
            summary = "{} — {} — {}".format(asin, issue["audit_type"], issue["description"])
            db.write_alert(
                asin=asin,
                category=category,
                audit_type=issue["audit_type"],
                severity=issue["severity"],
                description=issue["description"],
                summary=summary,
                action=issue["action"],
            )
            issues_found += 1

        if audit_issues:
            logger.info("ASIN %s — %d issues (completeness: %d%%)", asin, len(audit_issues), completeness)

    elapsed = time.time() - start_time
    db.complete_run(run_id, len(skus), issues_found, nnv_count)

    logger.info("=" * 60)
    logger.info("SKU AUDITOR COMPLETE")
    logger.info("Scanned: %d | Issues: %d | NNV: %d | Time: %.1fs",
                len(skus), issues_found, nnv_count, elapsed)
    logger.info("=" * 60)

    db.close()
    return True


if __name__ == "__main__":
    success = run_sku_auditor()
    sys.exit(0 if success else 1)
