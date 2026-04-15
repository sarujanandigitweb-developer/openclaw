"""
OpenClaw — Dying Champions Detector
Path: /opt/openclaw/agents/asin_decay/dying_champions.py

CVR above benchmark + sessions dropping = product is good, visibility is the problem.
RESCUE these ASINs — they have strong product-market fit.
"""

import logging
from config_loader import get, get_or_default

logger = logging.getLogger("asin_decay.dying_champions")


class DyingChampionDetector:

    def __init__(self, cfg, db):
        self.cfg = cfg
        self.db = db

    def check(self, asin, category, snapshots, hr_result):
        """
        Dying Champion conditions check pannum.
        ALL 3 conditions TRUE aaganum:
        1. CVR above category benchmark
        2. Sessions dropped > threshold from peak
        3. Health Ratio below dc_max_hr
        """
        health_ratio = hr_result.get("health_ratio")
        peak = hr_result.get("peak_sessions")
        current = hr_result.get("current_sessions")

        if health_ratio is None or peak is None:
            return False

        # Condition 1: CVR above benchmark
        cvr_benchmark = get_or_default(self.cfg, "dc_cvr_benchmark", 0.05, category=category)
        recent_cvrs = [s.get("cvr") for s in snapshots[:28] if s.get("cvr") is not None]
        if not recent_cvrs:
            return False
        avg_cvr = sum(recent_cvrs) / len(recent_cvrs)

        if avg_cvr < cvr_benchmark:
            return False

        # Condition 2: Sessions dropped > threshold
        sessions_drop = get_or_default(self.cfg, "dc_sessions_drop", 0.10, category=category)
        if peak > 0:
            drop_pct = 1 - (current / peak)
            if drop_pct < sessions_drop:
                return False
        else:
            return False

        # Condition 3: HR below max threshold
        max_hr = get_or_default(self.cfg, "dc_max_hr", 0.70)
        if health_ratio >= max_hr:
            return False

        logger.info(
            "DYING CHAMPION: %s — CVR %.3f (benchmark %.3f), drop %.0f%%, HR %.2f",
            asin, avg_cvr, cvr_benchmark, drop_pct * 100, health_ratio,
        )
        return True
