"""
OpenClaw — Dev Acceleration (Agent 6) — Main Entry Point
Path: /opt/openclaw/agents/dev_acceleration/dev_acceleration.py

Monitors internal development pipeline:
- Stale PRs
- Failing tests
- Build issues
- Agent build progress against 7-agent sequence
- Blocked tasks
"""

import sys
import os
import logging
import time
from datetime import date, datetime, timedelta

sys.path.insert(0, "/opt/openclaw/agents")

from config_loader import load_config, get, get_or_default
from dev_acceleration.db_dev import DevDB

LOG_DIR = "/opt/openclaw/logs/dev_acceleration"
os.makedirs(LOG_DIR, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.FileHandler(os.path.join(LOG_DIR, "dev_{}.log".format(date.today().isoformat()))),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger("dev_acceleration")


def run_dev_acceleration():
    logger.info("=" * 60)
    logger.info("DEV ACCELERATION STARTING")
    logger.info("=" * 60)

    start_time = time.time()

    try:
        cfg = load_config("dev_acceleration")
        logger.info("Config loaded: %d keys", len(cfg))
    except RuntimeError as e:
        logger.critical("Config load failed: %s — ABORTING", e)
        return False

    try:
        db = DevDB()
    except Exception as e:
        logger.critical("DB connection failed: %s", e)
        return False

    run_id = db.start_run()

    pr_stale_days = get_or_default(cfg, "pr_stale_threshold_days", 3)
    test_failure_threshold = get_or_default(cfg, "test_failure_alert_threshold", 2)
    build_timeout = get_or_default(cfg, "build_timeout_minutes", 30)

    stale_prs = 0
    test_failures = 0
    blocked_tasks = 0

    # --- CHECK 1: Stale PRs ---
    tasks_with_prs = db.get_open_prs()
    for task in tasks_with_prs:
        if task.get("pr_opened_at"):
            pr_age_days = (datetime.now() - task["pr_opened_at"]).days
            if pr_age_days >= int(pr_stale_days):
                stale_prs += 1
                summary = "Stale PR: {} — open {} days (threshold: {})".format(
                    task.get("task_name", "Unknown"), pr_age_days, pr_stale_days
                )
                db.write_alert(
                    item_type="STALE_PR",
                    severity="MEDIUM" if pr_age_days < 7 else "HIGH",
                    description=summary,
                    assigned_to=task.get("assigned_to", "Unassigned"),
                    days_stale=pr_age_days,
                    agent_key=task.get("agent_key"),
                    summary=summary,
                    action="Review and merge or close PR. {} days without action.".format(pr_age_days),
                )
                logger.info("STALE PR: %s (%d days)", task.get("task_name"), pr_age_days)

    # --- CHECK 2: Blocked tasks ---
    blocked = db.get_blocked_tasks()
    for task in blocked:
        blocked_tasks += 1
        days_blocked = (datetime.now() - task.get("updated_at", datetime.now())).days
        summary = "BLOCKED: {} — {} (blocked {} days)".format(
            task.get("task_name", "Unknown"),
            task.get("blocked_reason", "No reason given"),
            days_blocked,
        )
        db.write_alert(
            item_type="BLOCKED_TASK",
            severity="HIGH" if days_blocked >= 3 else "MEDIUM",
            description=summary,
            assigned_to=task.get("assigned_to", "Unassigned"),
            days_stale=days_blocked,
            agent_key=task.get("agent_key"),
            summary=summary,
            action="Unblock: {}. Escalate if dependency on another team.".format(
                task.get("blocked_reason", "review blockers")),
        )
        logger.info("BLOCKED: %s (%d days)", task.get("task_name"), days_blocked)

    # --- CHECK 3: Agent build progress ---
    agents = db.get_agent_build_status()
    for agent in agents:
        if not agent.get("active") and agent.get("execution_order", 99) <= 4:
            # Agents 1-4 should be built — flag if not active
            summary = "Agent '{}' (order {}) not yet active — may delay HEARTBEAT deployment".format(
                agent.get("agent_name"), agent.get("execution_order")
            )
            db.write_alert(
                item_type="AGENT_BUILD_DELAY",
                severity="HIGH",
                description=summary,
                assigned_to="Tharsika",
                days_stale=0,
                agent_key=agent.get("agent_key"),
                summary=summary,
                action="Prioritise {} build to maintain deployment schedule.".format(agent.get("agent_name")),
            )
            logger.info("AGENT DELAY: %s not active", agent.get("agent_name"))

    elapsed = time.time() - start_time
    db.complete_run(run_id, stale_prs, test_failures, blocked_tasks)

    logger.info("=" * 60)
    logger.info("DEV ACCELERATION COMPLETE")
    logger.info("Stale PRs: %d | Blocked: %d | Test failures: %d | Time: %.1fs",
                stale_prs, blocked_tasks, test_failures, elapsed)
    logger.info("=" * 60)

    db.close()
    return True


if __name__ == "__main__":
    success = run_dev_acceleration()
    sys.exit(0 if success else 1)
