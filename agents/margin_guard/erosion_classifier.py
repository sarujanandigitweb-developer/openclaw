"""
OpenClaw — Erosion Type Classifier
Path: /opt/openclaw/agents/margin_guard/erosion_classifier.py

PPC_ESCALATION, POSTAGE_INCREASE, RETURN_SPIKE, REPLACEMENT_COST,
MIXED, MARGIN_DROP_UNACTIONABLE, UNKNOWN
"""

import logging
from config_loader import get, get_or_default

logger = logging.getLogger("margin_guard.erosion_classifier")

ACTIONS = {
    "PPC_ESCALATION": "PPC Mini-CEO review campaign targeting and match types.",
    "POSTAGE_INCREASE": "OM review postage rate table. Update carrier rates or packaging spec.",
    "RETURN_SPIKE": "OM investigate return reason codes in Seller Central.",
    "REPLACEMENT_COST": "OM review replacement reason codes. Escalate to product team.",
    "MIXED": "OM review all four cost signals and prioritise. Escalate to Mani if RED.",
    "MARGIN_DROP_UNACTIONABLE": "Mani decision needed — COGS or Amazon fee change. Repricing or ranging.",
    "UNKNOWN": "Data gap — developer check pipeline integrity.",
}


class ErosionClassifier:

    def __init__(self, cfg, db):
        self.cfg = cfg
        self.db = db

    def classify(self, asin, category, margin_result, baseline_margin):
        """
        Erosion type classify pannum.
        Staff-controllable costs ONLY generate alerts:
        PPC, Postage, Returns, Replacements.
        """
        signals = []

        # PPC escalation check
        ppc_threshold = get_or_default(self.cfg, "ppc_escalation_threshold_pct", 20.0)
        ppc_baseline = self.db.get_cost_baseline(asin, "ppc_cost")
        ppc_current = margin_result.get("ppc_cost", 0)
        if ppc_baseline and ppc_baseline > 0:
            ppc_change = ((ppc_current - ppc_baseline) / ppc_baseline) * 100
            if ppc_change > float(ppc_threshold):
                signals.append("PPC_ESCALATION")

        # Postage increase check
        postage_threshold = get_or_default(self.cfg, "postage_increase_threshold_pct", 10.0)
        postage_baseline = self.db.get_cost_baseline(asin, "postage_cost")
        postage_current = margin_result.get("postage_cost", 0)
        if postage_baseline and postage_baseline > 0:
            postage_change = ((postage_current - postage_baseline) / postage_baseline) * 100
            if postage_change > float(postage_threshold):
                signals.append("POSTAGE_INCREASE")

        # Return spike check
        return_threshold = get_or_default(self.cfg, "return_spike_threshold_pct", 30.0)
        return_baseline = self.db.get_cost_baseline(asin, "return_cost")
        return_current = margin_result.get("return_cost", 0)
        if return_baseline and return_baseline > 0:
            return_change = ((return_current - return_baseline) / return_baseline) * 100
            if return_change > float(return_threshold):
                signals.append("RETURN_SPIKE")

        # Replacement cost check
        repl_threshold = get_or_default(self.cfg, "replacement_spike_threshold_pct", 30.0)
        repl_baseline = self.db.get_cost_baseline(asin, "replacement_cost")
        repl_current = margin_result.get("replacement_cost", 0)
        if repl_baseline and repl_baseline > 0:
            repl_change = ((repl_current - repl_baseline) / repl_baseline) * 100
            if repl_change > float(repl_threshold):
                signals.append("REPLACEMENT_COST")

        # Classify
        if len(signals) == 0:
            # No staff-controllable cause found — check if COGS/fees changed
            fee_threshold = get_or_default(self.cfg, "fee_increase_threshold_pct", 5.0)
            fee_baseline = self.db.get_cost_baseline(asin, "amazon_fees")
            fee_current = margin_result.get("amazon_fees", 0)
            cogs_changed = margin_result.get("cogs", 0) != self.db.get_cost_baseline(asin, "cogs")

            if (fee_baseline and fee_baseline > 0 and
                    ((fee_current - fee_baseline) / fee_baseline) * 100 > float(fee_threshold)):
                return "MARGIN_DROP_UNACTIONABLE"
            elif cogs_changed:
                return "MARGIN_DROP_UNACTIONABLE"
            else:
                return "UNKNOWN"
        elif len(signals) == 1:
            return signals[0]
        else:
            return "MIXED"

    def get_suggested_action(self, erosion_type):
        return ACTIONS.get(erosion_type, "Review margin components.")
