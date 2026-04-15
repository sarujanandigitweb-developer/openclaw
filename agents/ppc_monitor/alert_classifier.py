"""
OpenClaw — PPC Alert Classifier (12 types)
Path: /opt/openclaw/agents/ppc_monitor/alert_classifier.py
"""

import logging
from config_loader import get, get_or_default

logger = logging.getLogger("ppc_monitor.classifier")


class PPCAlertClassifier:

    def __init__(self, cfg, db):
        self.cfg = cfg
        self.db = db

    def check_all(self, campaign, acos, effective_acos, acos_target, roas,
                  spend, revenue, orders, impressions, clicks, budget,
                  budget_util, ctr, cvr, cpc, return_rate, category, campaign_type):
        """Run all 12 alert checks. Returns list of triggered alerts."""
        alerts = []

        # Min activity gates
        min_clicks = get_or_default(self.cfg, "min_clicks_for_alert", 100)
        min_spend = get_or_default(self.cfg, "min_spend_for_alert_gbp", 10)

        # 1. BUDGET_EXHAUSTION
        threshold = get_or_default(self.cfg, "budget_exhaustion_threshold_pct", 90)
        critical_spend = get_or_default(self.cfg, "campaign_critical_spend_gbp", 50)
        if budget_util > float(threshold) and spend > float(critical_spend):
            alerts.append({
                "alert_type": "BUDGET_EXHAUSTION",
                "severity": "CRITICAL",
                "summary": "Budget {:.0f}% used. Daily spend: {:.2f}".format(budget_util, spend),
                "suggested_action": "Review daily budget cap. Consider dayparting or bid reduction.",
            })

        # 2. ACOS_SPIKE
        multiplier = get_or_default(self.cfg, "acos_spike_multiplier", 1.5)
        if clicks >= float(min_clicks) and spend >= float(min_spend):
            if acos > acos_target * float(multiplier) and acos_target > 0:
                alerts.append({
                    "alert_type": "ACOS_SPIKE",
                    "severity": "HIGH",
                    "summary": "ACOS {:.1f}% vs target {:.1f}%".format(acos, acos_target),
                    "suggested_action": "Review keyword match types, negative keywords, and bid strategy.",
                })

        # 3. ZERO_CONVERSION_SPEND
        zero_days = get_or_default(self.cfg, "zero_conv_days", 14)
        zero_min = get_or_default(self.cfg, "zero_conv_min_spend_gbp", 20)
        if orders == 0 and spend >= float(zero_min) and clicks >= float(min_clicks):
            alerts.append({
                "alert_type": "ZERO_CONVERSION_SPEND",
                "severity": "HIGH",
                "summary": "{:.2f} spent with 0 orders".format(spend),
                "suggested_action": "Pause keyword or move to broad-to-exact harvesting.",
            })

        # 4. KEYWORD_BLEED
        bleed_mult = get_or_default(self.cfg, "keyword_bleed_multiplier", 2.0)
        bleed_min = get_or_default(self.cfg, "keyword_bleed_min_spend_gbp", 10)
        if acos > acos_target * float(bleed_mult) and spend >= float(bleed_min) and acos_target > 0:
            alerts.append({
                "alert_type": "KEYWORD_BLEED",
                "severity": "MEDIUM",
                "summary": "Keyword ACOS {:.1f}% ({:.1f}x target)".format(acos, acos / acos_target if acos_target else 0),
                "suggested_action": "Review bid, match type, and landing page relevance.",
            })

        # 5. IMPRESSION_COLLAPSE
        collapse_threshold = get_or_default(self.cfg, "impression_collapse_threshold_pct", 50)
        min_impr = get_or_default(self.cfg, "min_impressions_for_collapse", 1000)
        prev_impressions = campaign.get("prev_week_impressions", 0) or 0
        if prev_impressions >= float(min_impr) and impressions > 0:
            drop_pct = ((prev_impressions - impressions) / prev_impressions) * 100
            if drop_pct > float(collapse_threshold):
                alerts.append({
                    "alert_type": "IMPRESSION_COLLAPSE",
                    "severity": "MEDIUM",
                    "summary": "Impressions dropped {:.0f}% WoW".format(drop_pct),
                    "suggested_action": "Check budget status, keyword bids vs page 1 CPC.",
                })

        # 6. BID_OPPORTUNITY
        opp_threshold = get_or_default(self.cfg, "bid_opp_threshold", 0.5)
        opp_min_orders = get_or_default(self.cfg, "bid_opp_min_orders", 10)
        if acos < acos_target * float(opp_threshold) and orders >= int(opp_min_orders) and acos_target > 0:
            alerts.append({
                "alert_type": "BID_OPPORTUNITY",
                "severity": "LOW",
                "summary": "ACOS {:.1f}% well below target — scaling opportunity".format(acos),
                "suggested_action": "Increase keyword bid or daily budget.",
            })

        # 7. CAMPAIGN_SUSPENDED
        state = (campaign.get("state") or "ENABLED").upper()
        if state != "ENABLED" and state != "":
            alerts.append({
                "alert_type": "CAMPAIGN_SUSPENDED",
                "severity": "CRITICAL",
                "summary": "Campaign state: {} — not ENABLED".format(state),
                "suggested_action": "Check Seller Central account health immediately.",
            })

        # 8. SEARCH_TERM_WASTE
        st_mult = get_or_default(self.cfg, "search_term_waste_multiplier", 2.5)
        st_min = get_or_default(self.cfg, "search_term_waste_min_spend_gbp", 5)
        # Simplified — in full version reads ppc_search_terms table

        # 9. UNDER_UTILISATION
        under_threshold = get_or_default(self.cfg, "under_util_threshold_pct", 50)
        if budget_util < float(under_threshold) and budget > 0:
            alerts.append({
                "alert_type": "UNDER_UTILISATION",
                "severity": "LOW",
                "summary": "Budget only {:.0f}% used".format(budget_util),
                "suggested_action": "Review keyword bids. Consider broadening match types.",
            })

        # 10. STOCK_CRITICAL (v1.1)
        if get_or_default(self.cfg, "stock_check_enabled", True):
            stock = campaign.get("stock_units_available")
            critical_threshold = get_or_default(self.cfg, "stock_critical_threshold", 10)
            warning_threshold = get_or_default(self.cfg, "stock_warning_threshold", 25)
            if stock is not None and spend > 0:
                if stock <= int(critical_threshold):
                    reactivation_day = get_or_default(self.cfg, "ppc_reactivation_day", "Wednesday")
                    alerts.append({
                        "alert_type": "STOCK_CRITICAL",
                        "severity": "CRITICAL",
                        "summary": "Stock: {} units with active PPC spend".format(stock),
                        "suggested_action": "Pause ALL campaigns. Reactivate when stock >= {} on {}.".format(
                            get_or_default(self.cfg, "stock_reactivation_threshold", 25), reactivation_day),
                    })
                elif stock <= int(warning_threshold):
                    alerts.append({
                        "alert_type": "STOCK_CRITICAL",
                        "severity": "WATCH",
                        "summary": "Stock: {} units — approaching critical".format(stock),
                        "suggested_action": "Monitor stock levels. Prepare to pause PPC.",
                    })

        # 11. BUY_BOX_LOST (v1.1)
        if get_or_default(self.cfg, "buy_box_check_enabled", True):
            buy_box = campaign.get("buy_box_won")
            exempt = get_or_default(self.cfg, "buy_box_sb_sd_exempt", True)
            if buy_box is False and spend > 0:
                if campaign_type == "SP" or not exempt:
                    alerts.append({
                        "alert_type": "BUY_BOX_LOST",
                        "severity": "CRITICAL",
                        "summary": "Buy Box NOT held — PPC spend benefits competitor",
                        "suggested_action": "Pause SP campaigns. Investigate pricing vs competitors.",
                    })

        # 12. HIGH_RETURN_RATE (v1.1)
        if get_or_default(self.cfg, "return_rate_check_enabled", True):
            rr_pct = return_rate * 100
            min_orders_rr = get_or_default(self.cfg, "return_rate_min_orders", 5)
            warning = get_or_default(self.cfg, "return_rate_warning_pct", 5, category=category)
            critical = get_or_default(self.cfg, "return_rate_critical_pct", 10, category=category)
            severe = get_or_default(self.cfg, "return_rate_severe_pct", 20)

            if rr_pct > float(severe) and orders >= int(min_orders_rr):
                alerts.append({
                    "alert_type": "HIGH_RETURN_RATE",
                    "severity": "CRITICAL",
                    "summary": "Return rate {:.1f}% — SEVERE. Effective ACOS: {:.1f}%".format(rr_pct, effective_acos),
                    "suggested_action": "Pause ALL PPC immediately. Investigate product quality.",
                })
            elif rr_pct > float(critical) and orders >= int(min_orders_rr):
                alerts.append({
                    "alert_type": "HIGH_RETURN_RATE",
                    "severity": "CRITICAL",
                    "summary": "Return rate {:.1f}% — critical. Effective ACOS: {:.1f}%".format(rr_pct, effective_acos),
                    "suggested_action": "Pause PPC. Review listing quality and recent reviews.",
                })
            elif rr_pct > float(warning) and orders >= int(min_orders_rr):
                alerts.append({
                    "alert_type": "HIGH_RETURN_RATE",
                    "severity": "HIGH",
                    "summary": "Return rate {:.1f}% — warning. Effective ACOS: {:.1f}%".format(rr_pct, effective_acos),
                    "suggested_action": "Review listing quality. Monitor return trend.",
                })

        return alerts
