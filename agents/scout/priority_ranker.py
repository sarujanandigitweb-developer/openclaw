"""
OpenClaw — Scout Priority Ranker
Path: /opt/openclaw/agents/scout/priority_ranker.py

Ella agent alerts um score pannum, rank pannum.
Deduplication: same ASIN multiple agents la iruntha, oru entry ah merge pannum.
"""

import logging
from config_loader import get, get_or_default

logger = logging.getLogger("scout.priority_ranker")

# Severity score mapping
SEVERITY_SCORES = {
    "CRITICAL": 10,
    "SEVERE": 10,
    "RED": 8,
    "HIGH": 7,
    "MODERATE": 6,
    "AMBER": 5,
    "MEDIUM": 4,
    "YELLOW": 2,
    "MILD": 2,
    "LOW": 1,
    "INFO": 1,
    "WATCH": 1,
    "OPTIMAL": 0,
}

# Agent priority multiplier keys
AGENT_PRIORITY_KEYS = {
    "decay_monitor": "agent_priority_decay",
    "margin_guard": "agent_priority_margin",
    "ppc_monitor": "agent_priority_ppc",
    "sku_auditor": "agent_priority_sku",
    "dev_acceleration": "agent_priority_dev",
    "shopify_seo_rescue": "agent_priority_seo",
}


class PriorityRanker:
    """Alerts ah priority score assign pannum, rank pannum."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.w_severity = get_or_default(cfg, "priority_weight_severity", 0.40)
        self.w_revenue = get_or_default(cfg, "priority_weight_revenue", 0.30)
        self.w_consecutive = get_or_default(cfg, "priority_weight_consecutive", 0.15)
        self.w_agent = get_or_default(cfg, "priority_weight_agent", 0.10)
        self.w_special = get_or_default(cfg, "priority_weight_special", 0.05)

    def rank_alerts(self, alerts):
        """
        Ella alerts ku priority score calculate pannum.
        Descending order la sort pannum (highest score first).
        """
        for alert in alerts:
            alert["priority_score"] = self._calculate_score(alert)

        # Sort by priority score descending
        ranked = sorted(alerts, key=lambda a: a.get("priority_score", 0), reverse=True)

        return ranked

    def _calculate_score(self, alert):
        """
        Priority score formula:
        score = (severity * w1) + (revenue * w2) + (consecutive * w3) +
                (agent_type * w4) + (special * w5)
        Ella weights um config la irunthu varum — hardcoded illa.
        """

        # Factor 1: Severity (0-10)
        severity = alert.get("severity", "UNKNOWN").upper()
        severity_score = SEVERITY_SCORES.get(severity, 0)

        # Factor 2: Revenue at risk (normalised 0-10)
        revenue = float(alert.get("revenue_30d_gbp", 0) or
                        alert.get("revenue_at_risk_gbp", 0) or
                        alert.get("spend_gbp_30d", 0) or 0)
        # Normalise: cap at £50,000 for max score 10
        revenue_score = min(revenue / 5000.0, 10.0)

        # Factor 3: Consecutive periods (cap at 10)
        consecutive = int(alert.get("consec_periods", 0) or
                         alert.get("consec_periods_at_level", 0) or 0)
        consecutive_score = min(consecutive, 10)

        # Factor 4: Agent type multiplier
        agent_key = alert.get("agent_source", "")
        agent_priority_key = AGENT_PRIORITY_KEYS.get(agent_key, "")
        agent_multiplier = get_or_default(self.cfg, agent_priority_key, 1.0) if agent_priority_key else 1.0
        agent_score = float(agent_multiplier) * 10

        # Factor 5: Special flags (Dying Champion, High-Volume Eroder)
        special_score = 0
        if alert.get("is_dying_champion"):
            special_score = 10
        elif alert.get("is_high_volume_eroder") or alert.get("is_bleeding_giant"):
            special_score = 10

        # Weighted total
        total = (
            (severity_score * self.w_severity) +
            (revenue_score * self.w_revenue) +
            (consecutive_score * self.w_consecutive) +
            (agent_score * self.w_agent) +
            (special_score * self.w_special)
        )

        return round(total, 4)

    def deduplicate(self, ranked_alerts):
        """
        Same ASIN multiple agents la iruntha, oru entry ah merge pannum.
        Highest priority score use pannum.
        Ella alert types note pannum.
        """
        seen_asins = {}
        deduped = []

        for alert in ranked_alerts:
            asin = alert.get("asin")

            if not asin:
                # ASIN illa na (dev alerts, etc.) — dedup skip pannu
                deduped.append(alert)
                continue

            if asin in seen_asins:
                # Already seen — merge info
                existing = seen_asins[asin]
                existing_sources = existing.get("merged_sources", [existing.get("agent_source")])
                existing_sources.append(alert.get("agent_source"))
                existing["merged_sources"] = existing_sources
                existing["is_deduplicated"] = True

                # Append other agent's summary
                other_summary = alert.get("alert_summary", "")
                existing["alert_summary"] = "{} | Also: {}".format(
                    existing.get("alert_summary", ""), other_summary
                )

                logger.info(
                    "Deduplicated ASIN %s — merged %s into existing entry",
                    asin, alert.get("agent_source"),
                )
            else:
                seen_asins[asin] = alert
                deduped.append(alert)

        return deduped
