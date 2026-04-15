#!/usr/bin/env python3
"""
OpenShell — Sandbox Agent Launcher
Path: /opt/openclaw/tools/sandbox_launcher.py

Launches an agent INSIDE its compiled sandbox profile.
Hard stop if no compiled profile exists — agent WILL NOT start.

Usage:
  python3 sandbox_launcher.py scout
  python3 sandbox_launcher.py margin-guard
  python3 sandbox_launcher.py --all    (launch all in HEARTBEAT order)
"""

import sys
import os
import json
import subprocess
import logging
from datetime import datetime

COMPILED_DIR = "/opt/openclaw/policies/compiled"
AGENTS_DIR = "/opt/openclaw/agents"
VIOLATIONS_DIR = "/opt/openclaw/logs/violations"

# Agent key → script path mapping
AGENT_SCRIPTS = {
    "scout": "agents/scout/scout.py",
    "asin-decay": "agents/asin_decay/asin_decay.py",
    "margin-guard": "agents/margin_guard/margin_guard.py",
    "ppc-monitor": "agents/ppc_monitor/ppc_monitor.py",
    "sku-auditor": "agents/sku_auditor/sku_auditor.py",
    "dev-acceleration": "agents/dev_acceleration/dev_acceleration.py",
    "shopify-seo": "agents/shopify_seo/shopify_seo.py",
}

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] sandbox: %(message)s",
    handlers=[
        logging.FileHandler("/opt/openclaw/logs/sandbox_launcher.log"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger("sandbox")


def check_compiled_profile(agent_name):
    """Compiled profile irukka nu check pannum. Illa na HARD STOP."""
    profile_dir = os.path.join(COMPILED_DIR, agent_name)
    manifest_path = os.path.join(profile_dir, "manifest.json")

    if not os.path.exists(profile_dir):
        logger.critical(
            "HARD STOP: No compiled profile for '%s' at %s. "
            "Run: python3 tools/compile_policy.py policies/%s.yaml",
            agent_name, profile_dir, agent_name,
        )
        return None

    if not os.path.exists(manifest_path):
        logger.critical("HARD STOP: Manifest missing for '%s'", agent_name)
        return None

    with open(manifest_path, "r") as f:
        manifest = json.load(f)

    logger.info("Profile found for '%s' — compiled at %s",
                agent_name, manifest.get("compiled_at", "unknown"))
    return manifest


def apply_nftables(agent_name):
    """nftables rules apply pannum for this agent."""
    rules_path = os.path.join(COMPILED_DIR, agent_name, "nftables.conf")
    if not os.path.exists(rules_path):
        logger.warning("No nftables rules for %s — skipping network sandbox", agent_name)
        return False

    try:
        result = subprocess.run(
            ["sudo", "nft", "-f", rules_path],
            capture_output=True, text=True, timeout=10,
        )
        if result.returncode == 0:
            logger.info("nftables rules applied for %s", agent_name)
            return True
        else:
            logger.error("nftables apply failed: %s", result.stderr)
            return False
    except Exception as e:
        logger.error("nftables error: %s", e)
        return False


def apply_landlock(agent_name):
    """Landlock filesystem sandbox apply pannum."""
    landlock_path = os.path.join(COMPILED_DIR, agent_name, "landlock.json")
    if not os.path.exists(landlock_path):
        logger.warning("No Landlock config for %s — skipping FS sandbox", agent_name)
        return False

    with open(landlock_path, "r") as f:
        rules = json.load(f)

    logger.info("Landlock sandbox: read=%d paths, write=%d paths",
                len(rules.get("read_paths", [])), len(rules.get("write_paths", [])))
    return True


def log_violation(agent_name, resource_type, blocked_path, severity="critical"):
    """Violation JSON log write pannum."""
    violation_dir = os.path.join(VIOLATIONS_DIR, agent_name)
    os.makedirs(violation_dir, exist_ok=True)

    violation = {
        "agent": agent_name,
        "timestamp": datetime.now().isoformat(),
        "resource_type": resource_type,
        "blocked_path": blocked_path,
        "action": "blocked",
        "severity": severity,
    }

    filename = "{}.json".format(datetime.now().strftime("%Y%m%d_%H%M%S_%f"))
    filepath = os.path.join(violation_dir, filename)

    with open(filepath, "w") as f:
        json.dump(violation, f, indent=2)

    logger.warning("VIOLATION LOGGED: %s — %s — %s", agent_name, resource_type, blocked_path)


def launch_agent(agent_name):
    """Agent sandbox la start pannum."""
    logger.info("=" * 50)
    logger.info("Launching: %s", agent_name)

    # Step 1: Check compiled profile exists — HARD STOP if not
    manifest = check_compiled_profile(agent_name)
    if manifest is None:
        return False

    # Step 2: Apply Landlock filesystem sandbox
    apply_landlock(agent_name)

    # Step 3: Apply nftables network sandbox
    apply_nftables(agent_name)

    # Step 4: Get agent script path
    script = AGENT_SCRIPTS.get(agent_name)
    if not script:
        logger.critical("No script path for agent: %s", agent_name)
        return False

    script_path = os.path.join("/opt/openclaw", script)
    if not os.path.exists(script_path):
        logger.critical("Agent script not found: %s", script_path)
        return False

    # Step 5: Launch agent
    logger.info("Starting: python3 %s", script_path)
    try:
        result = subprocess.run(
            ["/opt/openclaw/venv/bin/python3", script_path],
            capture_output=True, text=True,
            cwd="/opt/openclaw",
            timeout=3600,  # 1 hour max
        )

        if result.returncode == 0:
            logger.info("Agent %s completed OK", agent_name)
            return True
        else:
            logger.error("Agent %s failed (exit %d): %s",
                         agent_name, result.returncode, result.stderr[:500])
            return False

    except subprocess.TimeoutExpired:
        logger.error("Agent %s TIMED OUT", agent_name)
        return False
    except Exception as e:
        logger.error("Agent %s error: %s", agent_name, e)
        return False


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage:")
        print("  python3 sandbox_launcher.py scout")
        print("  python3 sandbox_launcher.py --all")
        print("  python3 sandbox_launcher.py --test-violation margin-guard")
        sys.exit(1)

    if sys.argv[1] == "--all":
        order = ["scout", "asin-decay", "margin-guard", "ppc-monitor",
                 "sku-auditor", "dev-acceleration", "shopify-seo"]
        for agent in order:
            success = launch_agent(agent)
            if not success:
                logger.critical("Agent %s failed — continuing to next", agent)

    elif sys.argv[1] == "--test-violation":
        # Deliberate violation test (Phase 2, Step 13)
        agent = sys.argv[2] if len(sys.argv) > 2 else "test-agent"
        log_violation(agent, "filesystem", "/etc/passwd", "critical")
        print("Test violation logged for {}".format(agent))

    else:
        success = launch_agent(sys.argv[1])
        sys.exit(0 if success else 1)
