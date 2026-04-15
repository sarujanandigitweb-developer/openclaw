"""
OpenClaw — ASIN Decay Pre-Scoring Filters
Path: /opt/openclaw/agents/asin_decay/pre_filters.py

3 CRITICAL filters — run BEFORE Health Ratio.
Without these, agent generates false SEVERE alerts in Week 1.

Filter 1: Listing Suppression (Amazon removed listing)
Filter 2: Stock-Out Suppression (low/zero FBA stock)
Filter 3: PPC/Organic Session Split (PPC inflating sessions)
"""

import logging
from config_loader import get, get_or_default

logger = logging.getLogger("asin_decay.pre_filters")


class PreFilters:

    def __init__(self, cfg, db):
        self.cfg = cfg
        self.db = db

    def run_all(self, asin, category, snapshots):
        """
        3 filters sequential ah run pannum.
        Any filter trigger aana — Health Ratio SKIP, separate alert fire.
        """
        # Filter 1: Listing Suppression (highest priority)
        if get_or_default(self.cfg, "listing_status_check_enabled", True):
            result = self._check_listing_suppression(asin, snapshots)
            if result["filtered"]:
                return result

        # Filter 2: Stock-Out
        if get_or_default(self.cfg, "stock_suppress_enabled", True):
            result = self._check_stock_out(asin, snapshots)
            if result["filtered"]:
                return result

        # Filter 3: PPC/Organic Split (adjusts data, doesn't filter)
        if get_or_default(self.cfg, "hr_use_organic_sessions", True):
            self._apply_organic_split(asin, snapshots)

        return {"filtered": False}

    def _check_listing_suppression(self, asin, snapshots):
        """
        Filter 1: Listing status != ACTIVE na, LISTING_SUPPRESSED classify pannum.
        HR calculate aagaadhu. TL ku alert pogum (PH ku illa).
        """
        if not snapshots:
            return {"filtered": False}

        latest = snapshots[0]  # Most recent snapshot
        listing_status = (latest.get("listing_status") or "ACTIVE").upper()

        if listing_status != "ACTIVE":
            routing = get_or_default(self.cfg, "suppression_alert_routing", "TL_immediate")
            logger.warning("ASIN %s — LISTING_SUPPRESSED (status: %s)", asin, listing_status)
            return {
                "filtered": True,
                "status": "LISTING_SUPPRESSED",
                "summary": "Listing status: {} — not organic decay. TL investigate via Seller Central.".format(listing_status),
                "routing": routing,
            }

        return {"filtered": False}

    def _check_stock_out(self, asin, snapshots):
        """
        Filter 2: Stock < threshold na, STOCK_SUPPRESSED classify pannum.
        Amazon visibility suppress pannum when stock is low.
        HR calculate aagaadhu. OM ku alert pogum.
        """
        if not snapshots:
            return {"filtered": False}

        latest = snapshots[0]
        days_of_stock = latest.get("days_of_stock")
        current_stock = latest.get("current_stock_units")
        threshold = get_or_default(self.cfg, "stock_suppress_threshold_days", 7)

        if days_of_stock is not None and days_of_stock < threshold:
            logger.warning("ASIN %s — STOCK_SUPPRESSED (days: %d, threshold: %d)", asin, days_of_stock, threshold)
            return {
                "filtered": True,
                "status": "STOCK_SUPPRESSED",
                "summary": "Stock: {} days remaining (threshold: {}). Amazon suppressing visibility. OM action needed.".format(days_of_stock, threshold),
                "routing": "OM",
            }

        if current_stock is not None and current_stock == 0:
            logger.warning("ASIN %s — STOCK_SUPPRESSED (zero stock)", asin)
            return {
                "filtered": True,
                "status": "STOCK_SUPPRESSED",
                "summary": "Zero stock. Amazon suppressing visibility. OM action needed.",
                "routing": "OM",
            }

        return {"filtered": False}

    def _apply_organic_split(self, asin, snapshots):
        """
        Filter 3: PPC clicks subtract pannum to get organic sessions.
        Modifies snapshot data in place — HR calculator organic sessions use pannum.
        """
        threshold = get_or_default(self.cfg, "ppc_session_threshold", 0.20)

        for snap in snapshots:
            total = snap.get("sessions") or 0
            ppc_clicks = snap.get("ppc_clicks") or 0

            if total > 0 and ppc_clicks > 0:
                organic = max(total - ppc_clicks, 0)
                organic_pct = organic / total if total > 0 else 1.0
                snap["organic_sessions"] = organic
                snap["organic_session_pct"] = organic_pct
            else:
                snap["organic_sessions"] = total
                snap["organic_session_pct"] = 1.0
