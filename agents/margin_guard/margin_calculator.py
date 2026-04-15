"""
OpenClaw — Margin Calculator
Path: /opt/openclaw/agents/margin_guard/margin_calculator.py

Net Margin = (Selling Price - COGS - VAT - Amazon Fees - Postage - PPC - Returns - Replacements) / Selling Price
"""

import logging
from config_loader import get, get_or_default

logger = logging.getLogger("margin_guard.calculator")


class MarginCalculator:

    def __init__(self, cfg, db):
        self.cfg = cfg
        self.db = db

    def calculate(self, asin, category):
        """
        Full margin formula run pannum for one ASIN.
        Returns dict with all cost components + net margin.
        """
        result = {
            "selling_price": 0, "cogs": 0, "vat": 0,
            "amazon_fees": 0, "postage_cost": 0, "ppc_cost": 0,
            "return_cost": 0, "replacement_cost": 0,
            "net_margin_pct": 0, "net_margin_gbp": 0,
            "severity_band": "UNKNOWN", "orders_in_window": 0,
            "revenue_30d_gbp": 0, "return_rate_pct": 0,
            "error": None,
        }

        # Get selling price
        price_data = self.db.get_selling_price(asin)
        if not price_data or price_data.get("selling_price") is None:
            result["error"] = "No selling price data"
            return result

        selling_price = float(price_data["selling_price"])
        if selling_price <= 0:
            result["error"] = "Selling price is zero or negative"
            return result

        result["selling_price"] = selling_price

        # COGS
        cogs_pct = get_or_default(self.cfg, "cogs_pct", 0.20, category=category)
        cogs_data = self.db.get_cogs(asin)
        if cogs_data and cogs_data.get("supplier_cost_gbp") is not None:
            result["cogs"] = float(cogs_data["supplier_cost_gbp"])
        else:
            result["cogs"] = selling_price * float(cogs_pct)

        # VAT
        vat_pct = get_or_default(self.cfg, "vat_pct", 0.20)
        result["vat"] = selling_price * float(vat_pct)

        # Amazon fees
        fees_data = self.db.get_amazon_fees(asin)
        if fees_data and fees_data.get("total_fees") is not None:
            result["amazon_fees"] = float(fees_data["total_fees"])

        # Postage
        postage_data = self.db.get_postage_cost(asin)
        if postage_data and postage_data.get("postage_cost_gbp") is not None:
            result["postage_cost"] = float(postage_data["postage_cost_gbp"])

        # PPC cost (7-day rolling average)
        ppc_data = self.db.get_ppc_cost(asin)
        if ppc_data and ppc_data.get("avg_ppc_cost") is not None:
            result["ppc_cost"] = float(ppc_data["avg_ppc_cost"])

        # Return cost
        return_data = self.db.get_return_data(asin)
        if return_data and return_data.get("return_rate") is not None:
            return_rate = float(return_data["return_rate"])
            processing_rate = get_or_default(self.cfg, "return_processing_rate", 0.15, category=category)
            result["return_cost"] = selling_price * return_rate * float(processing_rate)
            result["return_rate_pct"] = return_rate

        # Replacement cost
        replacement_data = self.db.get_replacement_cost(asin)
        if replacement_data and replacement_data.get("avg_replacement_cost") is not None:
            result["replacement_cost"] = float(replacement_data["avg_replacement_cost"])

        # Revenue + orders
        sales_data = self.db.get_sales_data(asin)
        if sales_data:
            result["orders_in_window"] = int(sales_data.get("orders_30d") or 0)
            result["revenue_30d_gbp"] = float(sales_data.get("revenue_30d") or 0)

        # NET MARGIN
        total_costs = (
            result["cogs"] + result["vat"] + result["amazon_fees"] +
            result["postage_cost"] + result["ppc_cost"] +
            result["return_cost"] + result["replacement_cost"]
        )
        net_margin_gbp = selling_price - total_costs
        net_margin_pct = net_margin_gbp / selling_price

        result["net_margin_gbp"] = round(net_margin_gbp, 2)
        result["net_margin_pct"] = round(net_margin_pct, 4)

        # SEVERITY BAND
        result["severity_band"] = self._get_band(net_margin_pct)

        return result

    def _get_band(self, margin_pct):
        purple = get_or_default(self.cfg, "band_purple_floor", 0.40)
        dark_green = get_or_default(self.cfg, "band_darkgreen_floor", 0.25)
        yellow = get_or_default(self.cfg, "band_yellow_floor", 0.15)
        amber = get_or_default(self.cfg, "band_amber_floor", 0.00)

        if margin_pct >= float(purple):
            return "PURPLE"
        elif margin_pct >= float(dark_green):
            return "DARK_GREEN"
        elif margin_pct >= float(yellow):
            return "YELLOW"
        elif margin_pct >= float(amber):
            return "AMBER"
        else:
            return "RED"
