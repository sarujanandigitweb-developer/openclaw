"""
OpenClaw — Health Ratio Calculator
Path: /opt/openclaw/agents/asin_decay/health_ratio.py

HR = Current Organic Sessions (4-week avg) / Peak Organic Sessions (180-day max)
"""

import logging
from config_loader import get, get_or_default

logger = logging.getLogger("asin_decay.health_ratio")


class HealthRatioCalculator:

    def __init__(self, cfg, db):
        self.cfg = cfg
        self.db = db

    def calculate(self, asin, category, snapshots):
        """
        Health Ratio calculate pannum.
        Returns dict with health_ratio, severity, peak, current, etc.
        """
        result = {
            "health_ratio": None,
            "severity": None,
            "peak_sessions": None,
            "current_sessions": None,
            "seasonality_adjusted": False,
            "error": None,
        }

        if not snapshots:
            result["error"] = "No snapshot data"
            return result

        # Use organic sessions if available, else total sessions
        use_organic = get_or_default(self.cfg, "hr_use_organic_sessions", True)
        session_key = "organic_sessions" if use_organic else "sessions"

        # Get all session values (exclude None/NULL)
        all_sessions = []
        for s in snapshots:
            val = s.get(session_key) if s.get(session_key) is not None else s.get("sessions")
            if val is not None:
                all_sessions.append(val)

        if not all_sessions:
            result["error"] = "No session data in snapshots"
            return result

        # Peak sessions (180-day max)
        peak = max(all_sessions)
        if peak == 0 or peak is None:
            result["error"] = "Peak sessions is 0 or NULL — DATA_QUALITY_FAILURE"
            return result

        # Current sessions (4-week average = last 28 days)
        recent_sessions = all_sessions[:28] if len(all_sessions) >= 28 else all_sessions
        current_avg = sum(recent_sessions) / len(recent_sessions) if recent_sessions else 0

        # Health Ratio
        health_ratio = current_avg / peak
        health_ratio = min(health_ratio, 1.0)  # Cap at 1.0

        result["health_ratio"] = round(health_ratio, 4)
        result["peak_sessions"] = peak
        result["current_sessions"] = round(current_avg, 2)

        # Severity classification (thresholds from config)
        hr_optimal = get_or_default(self.cfg, "hr_optimal", 0.70, category=category)
        hr_mild = get_or_default(self.cfg, "hr_mild", 0.50, category=category)
        hr_moderate = get_or_default(self.cfg, "hr_moderate", 0.30, category=category)

        if health_ratio >= hr_optimal:
            result["severity"] = "OPTIMAL"
        elif health_ratio >= hr_mild:
            result["severity"] = "MILD"
        elif health_ratio >= hr_moderate:
            result["severity"] = "MODERATE"
        else:
            result["severity"] = "SEVERE"

        return result
