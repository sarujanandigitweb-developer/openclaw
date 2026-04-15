#!/usr/bin/env python3
"""
OpenShell — Violation Watcher Daemon
Path: /opt/openclaw/tools/violation_watcher.py

Polls /opt/openclaw/logs/violations/ every 30 seconds.
On new violation: sends WhatsApp alert to Mani, writes to Postgres.
Alert must arrive within 60 seconds.

Run as systemd service: openclaw-violation-watcher
"""

import os
import sys
import json
import time
import glob
import logging
from datetime import datetime

sys.path.insert(0, "/opt/openclaw/agents")

LOG_DIR = "/opt/openclaw/logs/violations"
PROCESSED_FILE = "/opt/openclaw/logs/violations/.processed"
POLL_INTERVAL = 30  # seconds

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] violation_watcher: %(message)s",
    handlers=[
        logging.FileHandler("/opt/openclaw/logs/violation_watcher.log"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger("violation_watcher")


def get_processed():
    """Previously processed file list load pannum."""
    if os.path.exists(PROCESSED_FILE):
        with open(PROCESSED_FILE, "r") as f:
            return set(f.read().strip().split("\n"))
    return set()


def mark_processed(filepath):
    """File as processed mark pannum."""
    with open(PROCESSED_FILE, "a") as f:
        f.write(filepath + "\n")


def send_whatsapp_alert(violation):
    """
    WhatsApp alert Mani ku send pannum.
    Uses existing OpenClaw WhatsApp integration.
    """
    message = (
        "[OPENCLAW ALERT]\n"
        "Agent:    {agent}\n"
        "Type:     {resource_type}\n"
        "Blocked:  {blocked_path}\n"
        "Severity: {severity}\n"
        "Time:     {timestamp}"
    ).format(**violation)

    # Use existing WhatsApp sender
    try:
        from scout.whatsapp_sender import WhatsAppSender
        from config_loader import load_config
        cfg = load_config("scout")

        class FakeDB:
            pass

        sender = WhatsAppSender(cfg, FakeDB())
        mani_phone = os.environ.get("MANI_WHATSAPP", "")
        if mani_phone:
            sender.send(mani_phone, message)
            logger.info("WhatsApp alert sent for %s violation on %s",
                        violation["resource_type"], violation["agent"])
        else:
            logger.warning("MANI_WHATSAPP not set — alert logged but not sent")
    except Exception as e:
        logger.error("WhatsApp send failed: %s", e)

    # Also log to console
    logger.warning("VIOLATION: %s", message.replace("\n", " | "))


def write_to_postgres(violation):
    """Violation Postgres la write pannum for history."""
    try:
        import psycopg2
        conn = psycopg2.connect(
            host="localhost", dbname="openclaw", user="postgres"
        )
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO violations (agent_name, resource_type, blocked_resource, severity, timestamp)
            VALUES (%s, %s, %s, %s, %s)
        """, (
            violation["agent"],
            violation["resource_type"],
            violation["blocked_path"],
            violation["severity"],
            violation.get("timestamp", datetime.now().isoformat()),
        ))
        conn.close()
        logger.info("Violation written to Postgres")
    except Exception as e:
        logger.error("Postgres write failed: %s", e)


def scan_violations():
    """New violation JSON files scan pannum."""
    processed = get_processed()
    new_files = []

    for agent_dir in glob.glob(os.path.join(LOG_DIR, "*/")):
        if not os.path.isdir(agent_dir):
            continue
        for json_file in glob.glob(os.path.join(agent_dir, "*.json")):
            if json_file not in processed:
                new_files.append(json_file)

    return sorted(new_files)


def process_violation(filepath):
    """Oru violation file process pannum — alert + DB write."""
    try:
        with open(filepath, "r") as f:
            violation = json.load(f)

        # Validate required fields
        required = ["agent", "timestamp", "resource_type", "blocked_path", "severity"]
        for field in required:
            if field not in violation:
                logger.error("Invalid violation file %s — missing '%s'", filepath, field)
                mark_processed(filepath)
                return

        # Send WhatsApp alert (must arrive within 60 seconds)
        send_whatsapp_alert(violation)

        # Write to Postgres
        write_to_postgres(violation)

        # Mark as processed
        mark_processed(filepath)
        logger.info("Processed: %s", filepath)

    except json.JSONDecodeError:
        logger.error("Invalid JSON in %s", filepath)
        mark_processed(filepath)
    except Exception as e:
        logger.error("Error processing %s: %s", filepath, e)


def run_daemon():
    """Main daemon loop — polls every 30 seconds."""
    logger.info("=" * 50)
    logger.info("Violation Watcher started")
    logger.info("Watching: %s", LOG_DIR)
    logger.info("Poll interval: %d seconds", POLL_INTERVAL)
    logger.info("=" * 50)

    os.makedirs(LOG_DIR, exist_ok=True)

    while True:
        try:
            new_files = scan_violations()
            if new_files:
                logger.info("Found %d new violation(s)", len(new_files))
                for f in new_files:
                    process_violation(f)
        except Exception as e:
            logger.error("Scan error: %s", e)

        time.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    run_daemon()
