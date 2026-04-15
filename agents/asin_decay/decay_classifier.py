"""
OpenClaw — Decay Type Classifier
Path: /opt/openclaw/agents/asin_decay/decay_classifier.py

TRAFFIC_DECAY, CONVERSION_DECAY, COMPETITION_DECAY, MIXED, UNKNOWN classify pannum.
"""

import logging
from config_loader import get, get_or_default

logger = logging.getLogger("asin_decay.classifier")

SUGGESTED_ACTIONS = {
    "TRAFFIC_DECAY": "SEO audit needed. Check keyword rankings, increase PPC Top-of-Search bids. Check for keyword deindexation.",
    "CTR_DECAY": "Update main image and title. Check price vs competitors in search results. Review star count.",
    "CONVERSION_DECAY": "Update listing images, review pricing vs competitors, improve A+ content.",
    "COMPETITION_DECAY": "Price adjustment needed. Check for new entrants. Defend Buy Box position.",
    "REVIEW_DECAY": "Respond to negative reviews. Investigate product quality. Check for listing hijack.",
    "MIXED": "Multiple decay signals active. OM review all gates — escalate if RED.",
    "UNKNOWN": "Sessions declining but no clear cause. Verify data pipeline integrity.",
    "NONE": "",
}


class DecayClassifier:

    def __init__(self, cfg):
        self.cfg = cfg

    def classify(self, asin, snapshots, hr_result):
        """
        Decay type classify pannum based on WoW signal changes.
        Returns: {"decay_type": str, "gate_to_check": str}
        """
        if len(snapshots) < 14:
            return {"decay_type": "UNKNOWN", "gate_to_check": ""}

        # Calculate WoW changes (4-week avg vs prior 4-week avg)
        recent = snapshots[:28]
        prior = snapshots[28:56] if len(snapshots) >= 56 else snapshots[28:]

        if not prior:
            return {"decay_type": "UNKNOWN", "gate_to_check": ""}

        sessions_wow = self._calc_wow(recent, prior, "organic_sessions", "sessions")
        cvr_wow = self._calc_wow(recent, prior, "cvr", "cvr")
        bsr_change = self._calc_bsr_change(recent, prior)

        # Classification thresholds from config
        sess_threshold = get_or_default(self.cfg, "sess_moderate", 0.20)
        cvr_threshold = get_or_default(self.cfg, "cvr_moderate", 0.20)
        bsr_threshold = get_or_default(self.cfg, "bsr_moderate", 150)

        signals = []

        # TRAFFIC_DECAY: sessions down, CVR stable
        if sessions_wow is not None and sessions_wow < -sess_threshold:
            if cvr_wow is None or abs(cvr_wow) < cvr_threshold:
                signals.append("TRAFFIC_DECAY")

        # CONVERSION_DECAY: sessions stable, CVR down
        if cvr_wow is not None and cvr_wow < -cvr_threshold:
            if sessions_wow is None or abs(sessions_wow) < sess_threshold:
                signals.append("CONVERSION_DECAY")

        # COMPETITION_DECAY: BSR worsening
        if bsr_change is not None and bsr_change > bsr_threshold:
            signals.append("COMPETITION_DECAY")

        # Classify
        if len(signals) == 0:
            return {"decay_type": "UNKNOWN", "gate_to_check": ""}
        elif len(signals) == 1:
            dtype = signals[0]
            gate = self._get_gate(dtype)
            return {"decay_type": dtype, "gate_to_check": gate}
        else:
            gates = ",".join([self._get_gate(s) for s in signals])
            return {"decay_type": "MIXED", "gate_to_check": gates}

    def _calc_wow(self, recent, prior, primary_key, fallback_key):
        """Week-on-Week percentage change calculate pannum."""
        def avg(data, key, fb_key):
            vals = [d.get(key) if d.get(key) is not None else d.get(fb_key) for d in data]
            vals = [v for v in vals if v is not None]
            return sum(vals) / len(vals) if vals else None

        recent_avg = avg(recent, primary_key, fallback_key)
        prior_avg = avg(prior, primary_key, fallback_key)

        if recent_avg is None or prior_avg is None or prior_avg == 0:
            return None

        return (recent_avg - prior_avg) / prior_avg

    def _calc_bsr_change(self, recent, prior):
        """BSR change (higher number = worse rank)."""
        def avg_bsr(data):
            vals = [d.get("bsr") for d in data if d.get("bsr") is not None]
            return sum(vals) / len(vals) if vals else None

        recent_bsr = avg_bsr(recent)
        prior_bsr = avg_bsr(prior)

        if recent_bsr is None or prior_bsr is None:
            return None

        return recent_bsr - prior_bsr  # Positive = BSR got worse

    def _get_gate(self, decay_type):
        gates = {
            "TRAFFIC_DECAY": "G1,G2",
            "CTR_DECAY": "G3",
            "CONVERSION_DECAY": "G4",
            "COMPETITION_DECAY": "G3,G5",
            "REVIEW_DECAY": "G6",
        }
        return gates.get(decay_type, "")

    def get_suggested_action(self, decay_type, gate_to_check):
        action = SUGGESTED_ACTIONS.get(decay_type, "")
        if gate_to_check:
            action += " Gates: {}".format(gate_to_check)
        return action
