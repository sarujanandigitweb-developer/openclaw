"""
OpenClaw — Scout (Agent 1) — Main Entry Point
Path: /opt/openclaw/agents/scout/scout.py

Scout is the orchestrator. It:
1. Runs the HEARTBEAT cycle nightly (01:00 - 04:05 UK)
2. Triggers all other agents in sequence
3. Reads all agent alert tables
4. Ranks issues by priority
5. Sends WhatsApp briefings to domain owners
6. Writes TV dashboard data

Run: python3 /opt/openclaw/agents/scout/scout.py
"""

import sys
import os
import logging
import signal
from datetime import datetime, date

# Project path add pannu
sys.path.insert(0, "/opt/openclaw/agents")

from config_loader import load_config, get, get_or_default
from scout.heartbeat import HeartbeatCycle
from scout.priority_ranker import PriorityRanker
from scout.briefing_builder import BriefingBuilder
from scout.whatsapp_sender import WhatsAppSender
from scout.db import ScoutDB

# ============================================================
# Logging setup
# ============================================================
LOG_DIR = "/opt/openclaw/logs/scout"
os.makedirs(LOG_DIR, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.FileHandler(
            os.path.join(LOG_DIR, "scout_{}.log".format(date.today().isoformat()))
        ),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger("scout")


# ============================================================
# Graceful shutdown handler
# ============================================================
shutdown_requested = False


def handle_shutdown(signum, frame):
    global shutdown_requested
    logger.warning("Shutdown signal received (signal %d). Finishing current step...", signum)
    shutdown_requested = True


signal.signal(signal.SIGTERM, handle_shutdown)
signal.signal(signal.SIGINT, handle_shutdown)


# ============================================================
# Main Scout Function
# ============================================================
def run_scout():
    """
    Scout oda main function. HEARTBEAT cycle full ah run pannum.
    """
    logger.info("=" * 60)
    logger.info("SCOUT STARTING — OpenClaw HEARTBEAT Cycle")
    logger.info("Date: %s", date.today().isoformat())
    logger.info("Time: %s", datetime.now().strftime("%H:%M:%S"))
    logger.info("=" * 60)

    # ----------------------------------------------------------
    # STEP 1: Config load pannu
    # ----------------------------------------------------------
    try:
        cfg = load_config("scout")
        logger.info("Config loaded: %d keys", len(cfg))
    except RuntimeError as e:
        logger.critical("Config load failed: %s", e)
        logger.critical("SCOUT CANNOT RUN WITHOUT CONFIG. ABORTING.")
        return False

    # ----------------------------------------------------------
    # STEP 2: Database connect pannu
    # ----------------------------------------------------------
    try:
        db = ScoutDB()
        logger.info("Database connected")
    except Exception as e:
        logger.critical("Database connection failed: %s", e)
        return False

    # ----------------------------------------------------------
    # STEP 3: Today run pannanum ah check pannu
    # ----------------------------------------------------------
    today = date.today()
    today_day = today.strftime("%a").upper()[:3]  # MON, TUE, etc.
    run_days = get(cfg, "heartbeat_run_days") or "MON,TUE,WED,THU,FRI"
    skip_dates = get(cfg, "heartbeat_skip_dates") or ""

    # Weekend check
    if today_day not in run_days.split(","):
        logger.info(
            "Today is %s — not in run_days (%s). Checking for weekend urgent alerts only.",
            today_day, run_days,
        )
        handle_weekend_monitoring(cfg, db)
        db.close()
        return True

    # Bank holiday check
    if today.strftime("%d/%m/%Y") in skip_dates.split(","):
        logger.info("Today is a bank holiday (skip date). HEARTBEAT suppressed.")
        db.close()
        return True

    # ----------------------------------------------------------
    # STEP 4: HEARTBEAT cycle start pannu
    # ----------------------------------------------------------
    run_id = db.start_heartbeat_run(today)
    logger.info("HEARTBEAT run started — run_id: %d", run_id)

    heartbeat = HeartbeatCycle(cfg, db)
    ranker = PriorityRanker(cfg)
    builder = BriefingBuilder(cfg, db)
    sender = WhatsAppSender(cfg, db)

    agent_statuses = {}
    all_alerts = []

    # ----------------------------------------------------------
    # STEP 5: Registered agents read pannu, active ones run pannu
    # ----------------------------------------------------------
    agents = db.get_active_agents()
    logger.info("Active agents: %d", len(agents))

    for agent in agents:
        if shutdown_requested:
            logger.warning("Shutdown requested — stopping agent execution")
            break

        agent_key = agent["agent_key"]
        if agent_key == "scout":
            continue  # Scout doesn't run itself

        logger.info("-" * 40)
        logger.info("Running agent: %s (order: %d)", agent["agent_name"], agent["execution_order"])

        # Agent run pannu with timeout
        timeout_key = agent.get("timeout_config_key")
        timeout_mins = get_or_default(cfg, timeout_key, 60) if timeout_key else 60

        status = heartbeat.run_agent(agent, timeout_mins)
        agent_statuses[agent_key] = status

        if status == "OK":
            logger.info("Agent %s completed OK", agent_key)
            db.update_agent_last_run(agent_key)
        elif status == "TIMEOUT":
            logger.warning("Agent %s TIMED OUT after %d minutes", agent_key, timeout_mins)
        elif status == "FAILED":
            logger.error("Agent %s FAILED", agent_key)
        elif status == "SKIPPED":
            logger.info("Agent %s SKIPPED (not active)", agent_key)

    # ----------------------------------------------------------
    # STEP 6: Ella agent alert tables read pannu
    # ----------------------------------------------------------
    logger.info("=" * 40)
    logger.info("Reading all agent alert tables...")

    for agent in agents:
        if agent["agent_key"] == "scout":
            continue
        output_table = agent.get("output_table")
        if output_table and agent_statuses.get(agent["agent_key"]) != "SKIPPED":
            try:
                alerts = db.read_agent_alerts(
                    table_name=output_table,
                    severity_field=agent.get("alert_severity_field", "severity"),
                    summary_field=agent.get("alert_summary_field", "alert_summary"),
                    action_field=agent.get("suggested_action_field", "suggested_action"),
                    agent_key=agent["agent_key"],
                )
                all_alerts.extend(alerts)
                logger.info(
                    "Agent %s: %d alerts read from %s",
                    agent["agent_key"], len(alerts), output_table,
                )
            except Exception as e:
                logger.error("Failed to read %s: %s", output_table, e)

    # ----------------------------------------------------------
    # STEP 7: Priority ranking pannu
    # ----------------------------------------------------------
    logger.info("Ranking %d total alerts...", len(all_alerts))
    ranked_alerts = ranker.rank_alerts(all_alerts)
    logger.info("Ranking complete. Top issue: %s", ranked_alerts[0]["alert_summary"] if ranked_alerts else "None")

    # Deduplication
    dedup_enabled = get_or_default(cfg, "deduplication_enabled", True)
    if dedup_enabled:
        ranked_alerts = ranker.deduplicate(ranked_alerts)
        logger.info("After deduplication: %d alerts", len(ranked_alerts))

    # Write to priority queue
    db.clear_priority_queue(run_id)
    for alert in ranked_alerts:
        db.write_priority_queue(run_id, alert)

    # ----------------------------------------------------------
    # STEP 8: Immediate escalations check pannu
    # ----------------------------------------------------------
    escalations = [a for a in ranked_alerts if a.get("severity") in ("CRITICAL", "RED")]
    if escalations:
        logger.warning("IMMEDIATE ESCALATIONS: %d", len(escalations))
        for esc in escalations:
            expiry_mins = get_or_default(cfg, "escalation_banner_expiry_minutes", 120)
            db.write_escalation_display(esc, expiry_mins)
            logger.warning("TV BANNER: %s — %s", esc.get("asin", "N/A"), esc.get("alert_summary", ""))

    # ----------------------------------------------------------
    # STEP 9: Dashboard snapshot write pannu
    # ----------------------------------------------------------
    snapshot = builder.build_dashboard_snapshot(ranked_alerts, agent_statuses)
    db.write_dashboard_snapshot(today, snapshot)
    logger.info("Dashboard snapshot written for %s", today)

    # ----------------------------------------------------------
    # STEP 10: WhatsApp briefings build + send pannu
    # ----------------------------------------------------------
    domain_owners = db.get_domain_owners(daily_briefing=True)
    logger.info("Building briefings for %d domain owners...", len(domain_owners))

    # Monday weekend summary check
    is_monday = today_day == "MON"
    include_weekend = is_monday and get_or_default(cfg, "monday_include_weekend_summary", True)

    weekend_summary = None
    if include_weekend:
        weekend_summary = builder.build_weekend_summary(db)
        logger.info("Monday — weekend summary included in briefings")

    for owner in domain_owners:
        briefing_text = builder.build_domain_briefing(
            owner=owner,
            ranked_alerts=ranked_alerts,
            agent_statuses=agent_statuses,
            weekend_summary=weekend_summary,
        )

        # Briefing content FIRST log pannu — send fail aanalum content safe
        briefing_id = db.log_briefing(
            run_id=run_id,
            briefing_type="DOMAIN",
            recipient=owner["name"],
            recipient_role=owner["role"],
            message_text=briefing_text,
        )

        # WhatsApp send pannu
        if owner.get("whatsapp_number"):
            success = sender.send(
                phone_number=owner["whatsapp_number"],
                message=briefing_text,
            )
            status = "DELIVERED" if success else "FAILED"
        else:
            status = "PENDING_CONFIG"
            logger.warning("No WhatsApp number for %s — briefing logged but not sent", owner["name"])

        db.update_briefing_status(briefing_id, status)
        logger.info("Briefing to %s (%s): %s", owner["name"], owner["role"], status)

    # ----------------------------------------------------------
    # STEP 11: HEARTBEAT complete
    # ----------------------------------------------------------
    total_alerts = len(ranked_alerts)
    db.complete_heartbeat_run(run_id, agent_statuses, total_alerts)

    logger.info("=" * 60)
    logger.info("HEARTBEAT COMPLETE")
    logger.info("Agents run: %d", len(agent_statuses))
    logger.info("Total alerts: %d", total_alerts)
    logger.info("Escalations: %d", len(escalations))
    logger.info("Briefings sent: %d", len(domain_owners))
    logger.info("=" * 60)

    db.close()
    return True


# ============================================================
# Weekend monitoring — RED alerts only
# ============================================================
def handle_weekend_monitoring(cfg, db):
    """
    Weekend la HEARTBEAT run aagaadhu. But RED-severity alerts
    iruntha Admin Manager + OM ku WhatsApp send pannum.
    """
    logger.info("Weekend monitoring mode — checking for RED alerts...")

    threshold = get_or_default(cfg, "weekend_urgent_threshold", "RED")
    recipients_str = get_or_default(cfg, "weekend_alert_recipients", "admin_manager,ops_manager")
    recipient_roles = [r.strip() for r in recipients_str.split(",")]

    # Check all agent alert tables for RED/CRITICAL
    agents = db.get_active_agents()
    urgent_alerts = []

    for agent in agents:
        output_table = agent.get("output_table")
        if not output_table:
            continue
        try:
            alerts = db.read_agent_alerts(
                table_name=output_table,
                severity_field=agent.get("alert_severity_field", "severity"),
                summary_field=agent.get("alert_summary_field", "alert_summary"),
                action_field=agent.get("suggested_action_field", "suggested_action"),
                agent_key=agent["agent_key"],
            )
            for alert in alerts:
                sev = alert.get("severity", "").upper()
                if sev in ("RED", "CRITICAL", "SEVERE"):
                    urgent_alerts.append(alert)
        except Exception as e:
            logger.error("Weekend check — failed to read %s: %s", output_table, e)

    if urgent_alerts:
        logger.warning("WEEKEND URGENT: %d alerts found!", len(urgent_alerts))
        sender = WhatsAppSender(cfg, db)
        weekend_owners = db.get_domain_owners(weekend_alerts=True)

        for owner in weekend_owners:
            if owner.get("role") in recipient_roles and owner.get("whatsapp_number"):
                message = "WEEKEND URGENT ALERT\n\n"
                for alert in urgent_alerts:
                    message += "- [{}] {}: {}\n".format(
                        alert.get("severity", "RED"),
                        alert.get("asin", "N/A"),
                        alert.get("alert_summary", ""),
                    )
                sender.send(owner["whatsapp_number"], message)
                logger.warning("Weekend alert sent to %s", owner["name"])
    else:
        logger.info("No weekend urgent alerts found. All clear.")


# ============================================================
# Entry point
# ============================================================
if __name__ == "__main__":
    success = run_scout()
    if success:
        logger.info("Scout exited normally.")
    else:
        logger.critical("Scout exited with errors.")
        sys.exit(1)
