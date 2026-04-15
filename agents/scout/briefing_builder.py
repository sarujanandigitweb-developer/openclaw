"""
OpenClaw — Scout Briefing Builder
Path: /opt/openclaw/agents/scout/briefing_builder.py

TV dashboard snapshot + WhatsApp domain briefings format pannum.
"""

import logging
from datetime import date
from config_loader import get, get_or_default

logger = logging.getLogger("scout.briefing_builder")


class BriefingBuilder:
    """Briefings format pannum — TV dashboard + WhatsApp messages."""

    def __init__(self, cfg, db):
        self.cfg = cfg
        self.db = db

    # ==========================================================
    # DASHBOARD SNAPSHOT (TV reads this)
    # ==========================================================
    def build_dashboard_snapshot(self, ranked_alerts, agent_statuses):
        """Daily TV summary — counts by severity and agent."""
        snapshot = {
            "total_issues": len(ranked_alerts),
            "red_count": 0,
            "amber_count": 0,
            "yellow_count": 0,
            "decay_red": 0,
            "decay_amber": 0,
            "margin_red": 0,
            "margin_amber": 0,
            "ppc_alerts": 0,
            "dying_champions": 0,
            "high_volume_eroders": 0,
            "agents_ok": 0,
            "agents_failed": 0,
            "agents_skipped": 0,
        }

        for alert in ranked_alerts:
            sev = alert.get("severity", "").upper()
            source = alert.get("agent_source", "")

            if sev in ("RED", "CRITICAL", "SEVERE"):
                snapshot["red_count"] += 1
            elif sev in ("AMBER", "HIGH", "MODERATE"):
                snapshot["amber_count"] += 1
            elif sev in ("YELLOW", "MEDIUM", "MILD"):
                snapshot["yellow_count"] += 1

            if source == "decay_monitor":
                if sev in ("RED", "CRITICAL", "SEVERE"):
                    snapshot["decay_red"] += 1
                elif sev in ("AMBER", "HIGH", "MODERATE"):
                    snapshot["decay_amber"] += 1

            if source == "margin_guard":
                if sev in ("RED", "CRITICAL", "SEVERE"):
                    snapshot["margin_red"] += 1
                elif sev in ("AMBER", "HIGH", "MODERATE"):
                    snapshot["margin_amber"] += 1

            if source == "ppc_monitor":
                snapshot["ppc_alerts"] += 1

            if alert.get("is_dying_champion"):
                snapshot["dying_champions"] += 1
            if alert.get("is_high_volume_eroder") or alert.get("is_bleeding_giant"):
                snapshot["high_volume_eroders"] += 1

        for key, status in agent_statuses.items():
            if status == "OK":
                snapshot["agents_ok"] += 1
            elif status in ("FAILED", "TIMEOUT"):
                snapshot["agents_failed"] += 1
            elif status == "SKIPPED":
                snapshot["agents_skipped"] += 1

        return snapshot

    # ==========================================================
    # DOMAIN BRIEFING (WhatsApp — per domain owner)
    # ==========================================================
    def build_domain_briefing(self, owner, ranked_alerts, agent_statuses,
                               weekend_summary=None):
        """
        Oru domain owner ku specific briefing build pannum.
        Owner oda categories + agents_in_scope filter pannum.
        """
        max_issues = get_or_default(self.cfg, "briefing_max_issues_domain", 5)
        owner_name = owner.get("name", "Team")
        owner_categories = [c.lower() for c in (owner.get("categories") or [])]
        owner_agents = [a.lower() for a in (owner.get("agents_in_scope") or [])]

        # Filter alerts for this owner
        filtered = []
        for alert in ranked_alerts:
            alert_cat = (alert.get("category") or "").lower()
            alert_agent = (alert.get("agent_source") or "").lower()

            # Category match OR agent match
            category_match = not owner_categories or alert_cat in owner_categories
            agent_match = not owner_agents or alert_agent in owner_agents

            if category_match or agent_match:
                filtered.append(alert)

        # Build message
        lines = []
        lines.append("OPENCLAW BRIEFING — {}".format(date.today().strftime("%d %b %Y")))
        lines.append("For: {} ({})".format(owner_name, owner.get("role", "")))
        lines.append("")

        # Weekend summary (Monday only)
        if weekend_summary:
            lines.append("--- WEEKEND SUMMARY ---")
            lines.append(weekend_summary)
            lines.append("")

        # System status
        lines.append("SYSTEM STATUS:")
        for agent_key, status in agent_statuses.items():
            lines.append("  {} — {}".format(agent_key, status))
        lines.append("")

        # Dying Champions section (always first if any)
        champions = [a for a in filtered if a.get("is_dying_champion")]
        if champions:
            lines.append("DYING CHAMPIONS (rescue priority):")
            for ch in champions[:3]:
                lines.append("  {} — HR: {} — {}".format(
                    ch.get("asin", "N/A"),
                    ch.get("health_ratio", "N/A"),
                    ch.get("alert_summary", ""),
                ))
            lines.append("")

        # High-Volume Eroders / Bleeding Giants
        hve = [a for a in filtered
               if a.get("is_high_volume_eroder") or a.get("is_bleeding_giant")]
        if hve:
            lines.append("HIGH PRIORITY ERODERS:")
            for h in hve[:3]:
                lines.append("  {} — {}".format(
                    h.get("asin", h.get("campaign_name", "N/A")),
                    h.get("alert_summary", ""),
                ))
            lines.append("")

        # Top issues (capped at max_issues)
        remaining = [a for a in filtered
                     if not a.get("is_dying_champion")
                     and not a.get("is_high_volume_eroder")
                     and not a.get("is_bleeding_giant")]
        if remaining:
            lines.append("TOP ISSUES:")
            for i, alert in enumerate(remaining[:max_issues]):
                lines.append("  {}. [{}] {} — {}".format(
                    i + 1,
                    alert.get("severity", "?"),
                    alert.get("asin", alert.get("campaign_name", "N/A")),
                    alert.get("alert_summary", ""),
                ))
                if alert.get("suggested_action"):
                    lines.append("     Action: {}".format(alert["suggested_action"]))
            lines.append("")

        # Summary counts
        lines.append("SUMMARY: {} total issues for your scope".format(len(filtered)))
        red_count = sum(1 for a in filtered if a.get("severity", "").upper() in ("RED", "CRITICAL", "SEVERE"))
        amber_count = sum(1 for a in filtered if a.get("severity", "").upper() in ("AMBER", "HIGH", "MODERATE"))
        lines.append("  RED/CRITICAL: {} | AMBER/HIGH: {}".format(red_count, amber_count))

        if not filtered:
            lines.append("No active issues in your scope. All clear.")

        return "\n".join(lines)

    # ==========================================================
    # WEEKEND SUMMARY (Monday briefing ku)
    # ==========================================================
    def build_weekend_summary(self, db):
        """Saturday + Sunday alerts combine pannum for Monday briefing."""
        weekend_alerts = db.get_weekend_alerts()

        if not weekend_alerts:
            return "No issues detected Saturday or Sunday."

        lines = []
        lines.append("{} issues detected over the weekend:".format(len(weekend_alerts)))
        for alert in weekend_alerts[:10]:
            lines.append("  [{}] {} — {}".format(
                alert.get("severity", alert.get("decay_severity", "?")),
                alert.get("asin", "N/A"),
                alert.get("alert_summary", str(alert.get("description", ""))),
            ))
        return "\n".join(lines)
