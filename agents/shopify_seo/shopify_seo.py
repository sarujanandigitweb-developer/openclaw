"""
OpenClaw — Shopify SEO Rescue (Agent 7) — Main Entry Point
Path: /opt/openclaw/agents/shopify_seo/shopify_seo.py

WARNING: WRITE-CAPABLE AGENT — OpenShell required before production.

Targets underperforming Shopify products using Google Search Console data.
Generates improved titles/descriptions via Claude API.
Queues for HUMAN APPROVAL before anything goes live.
"""

import sys
import os
import logging
import time
from datetime import date

sys.path.insert(0, "/opt/openclaw/agents")

from config_loader import load_config, get, get_or_default
from shopify_seo.db_seo import SeoDB

LOG_DIR = "/opt/openclaw/logs/shopify_seo"
os.makedirs(LOG_DIR, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.FileHandler(os.path.join(LOG_DIR, "seo_{}.log".format(date.today().isoformat()))),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger("shopify_seo")


def run_shopify_seo():
    logger.info("=" * 60)
    logger.info("SHOPIFY SEO RESCUE STARTING")
    logger.info("WARNING: Write-capable agent — human approval required")
    logger.info("=" * 60)

    start_time = time.time()

    try:
        cfg = load_config("shopify_seo")
        logger.info("Config loaded: %d keys", len(cfg))
    except RuntimeError as e:
        logger.critical("Config load failed: %s — ABORTING", e)
        return False

    try:
        db = SeoDB()
    except Exception as e:
        logger.critical("DB connection failed: %s", e)
        return False

    run_id = db.start_run()

    seo_threshold = get_or_default(cfg, "seo_score_threshold", 50)
    revenue_floor = get_or_default(cfg, "protected_sku_revenue_floor", 500)
    batch_size = get_or_default(cfg, "content_generation_batch_size", 10)
    title_max = get_or_default(cfg, "title_max_chars", 70)
    meta_max = get_or_default(cfg, "meta_description_max_chars", 160)

    # Get GSC data joined with Shopify products
    products = db.get_underperforming_products(float(seo_threshold))
    logger.info("Underperforming products found: %d", len(products))

    queued = 0
    protected_skipped = 0

    for product in products[:int(batch_size)]:
        product_id = product["product_id"]
        current_title = product.get("title", "")
        revenue_30d = float(product.get("revenue_30d_gbp", 0) or 0)

        # --- PROTECTION: Skip high-revenue performing SKUs ---
        if revenue_30d >= float(revenue_floor):
            gsc_position = product.get("avg_position", 0)
            if gsc_position and gsc_position <= 10:
                protected_skipped += 1
                logger.info("PROTECTED: %s — revenue %.2f, position %.1f — skipping",
                            product_id, revenue_30d, gsc_position)
                continue

        # --- CALCULATE SEO SCORE ---
        seo_score = calculate_seo_score(product)

        # --- CLASSIFY ISSUE ---
        issue_type = classify_issue(product)

        # --- DETERMINE PRIORITY ---
        if seo_score < 20:
            priority = "CRITICAL"
        elif seo_score < 35:
            priority = "HIGH"
        elif seo_score < 50:
            priority = "MEDIUM"
        else:
            priority = "LOW"

        # --- GENERATE IMPROVED CONTENT ---
        # NOTE: In production, this calls Claude API to generate content.
        # For now, queue with placeholder — content generation added when API configured.
        proposed_title = "[AI-GENERATED] {}".format(current_title[:int(title_max) - 16])
        proposed_meta = "Improved meta description for {}".format(current_title[:int(meta_max) - 40])

        summary = "SEO score: {:.0f}/100 — {} — position: {:.1f}".format(
            seo_score,
            issue_type,
            product.get("avg_position", 0) or 0,
        )
        action = "Review proposed content. Approve or reject in dashboard."

        # --- QUEUE FOR HUMAN APPROVAL ---
        db.write_queue(
            product_id=product_id,
            product_title=current_title,
            product_url=product.get("product_url", ""),
            seo_score=seo_score,
            issue_type=issue_type,
            priority=priority,
            current_title=current_title,
            current_description=product.get("description", ""),
            current_meta_title=product.get("meta_title", ""),
            current_meta_desc=product.get("meta_description", ""),
            proposed_title=proposed_title,
            proposed_description="",
            proposed_meta_title=proposed_title[:int(title_max)],
            proposed_meta_desc=proposed_meta[:int(meta_max)],
            impressions=product.get("impressions", 0),
            clicks=product.get("clicks", 0),
            ctr=product.get("ctr", 0),
            position=product.get("avg_position", 0),
            summary=summary,
            action=action,
        )
        queued += 1

        # Log action
        db.write_action_log(
            product_id=product_id,
            action_type="GENERATED",
            action_by="agent",
            detail="SEO score: {:.0f}. Queued for human approval.".format(seo_score),
        )

        logger.info("QUEUED: %s — score %.0f — %s — %s", product_id, seo_score, issue_type, priority)

    elapsed = time.time() - start_time
    db.complete_run(run_id, len(products), queued, protected_skipped)

    logger.info("=" * 60)
    logger.info("SHOPIFY SEO RESCUE COMPLETE")
    logger.info("Scanned: %d | Queued: %d | Protected: %d | Time: %.1fs",
                len(products), queued, protected_skipped, elapsed)
    logger.info("=" * 60)

    db.close()
    return True


def calculate_seo_score(product):
    """Composite SEO score (0-100). Higher = better."""
    score = 100
    impressions = product.get("impressions", 0) or 0
    clicks = product.get("clicks", 0) or 0
    ctr = product.get("ctr", 0) or 0
    position = product.get("avg_position", 0) or 0

    if impressions < 100: score -= 30
    elif impressions < 500: score -= 15

    if ctr < 0.01: score -= 25
    elif ctr < 0.03: score -= 10

    if position > 50: score -= 25
    elif position > 20: score -= 15
    elif position > 10: score -= 5

    if clicks < 10: score -= 20
    elif clicks < 50: score -= 10

    return max(score, 0)


def classify_issue(product):
    """Classify the primary SEO issue."""
    impressions = product.get("impressions", 0) or 0
    ctr = product.get("ctr", 0) or 0
    position = product.get("avg_position", 0) or 0

    if impressions < 100:
        return "LOW_IMPRESSIONS"
    elif ctr < 0.01:
        return "LOW_CTR"
    elif position > 20:
        return "DECLINING_POSITION"
    else:
        return "POOR_META"


if __name__ == "__main__":
    success = run_shopify_seo()
    sys.exit(0 if success else 1)
