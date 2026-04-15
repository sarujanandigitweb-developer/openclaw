"""
OpenClaw — Scout Heartbeat Cycle
Path: /opt/openclaw/agents/scout/heartbeat.py

Agents ah sequence la run pannum with timeout handling.
"""

import subprocess
import logging
import time
import os
import signal

logger = logging.getLogger("scout.heartbeat")

# Agent script paths — each agent oda main file
AGENT_SCRIPTS = {
    "decay_monitor": "/opt/openclaw/agents/asin_decay/asin_decay.py",
    "margin_guard": "/opt/openclaw/agents/margin_guard/margin_guard.py",
    "ppc_monitor": "/opt/openclaw/agents/ppc_monitor/ppc_monitor.py",
    "sku_auditor": "/opt/openclaw/agents/sku_auditor/sku_auditor.py",
    "dev_acceleration": "/opt/openclaw/agents/dev_acceleration/dev_acceleration.py",
    "shopify_seo_rescue": "/opt/openclaw/agents/shopify_seo/shopify_seo.py",
}

# Agents 5, 6, 7 parallel ah run aagum
PARALLEL_AGENTS = {"sku_auditor", "dev_acceleration", "shopify_seo_rescue"}


class HeartbeatCycle:
    """HEARTBEAT cycle — agents ah run pannum with timeout."""

    def __init__(self, cfg, db):
        self.cfg = cfg
        self.db = db

    def run_agent(self, agent, timeout_mins):
        """
        Oru agent run pannum.
        Returns: 'OK', 'TIMEOUT', 'FAILED', 'SKIPPED'
        """
        agent_key = agent["agent_key"]
        script_path = AGENT_SCRIPTS.get(agent_key)

        if not script_path:
            logger.warning("No script path for agent: %s", agent_key)
            return "SKIPPED"

        if not os.path.exists(script_path):
            logger.warning(
                "Agent script not found: %s (agent not yet built — skipping)", script_path
            )
            return "SKIPPED"

        timeout_secs = timeout_mins * 60

        try:
            logger.info(
                "Starting %s (timeout: %d mins)...", agent_key, timeout_mins
            )
            start_time = time.time()

            # Agent ah subprocess la run pannu
            result = subprocess.run(
                ["python3", script_path],
                timeout=timeout_secs,
                capture_output=True,
                text=True,
                cwd="/opt/openclaw",
                env={**os.environ, "OPENCLAW_RUN_BY": "scout"},
            )

            elapsed = time.time() - start_time
            logger.info(
                "Agent %s finished in %.1f seconds (exit code: %d)",
                agent_key, elapsed, result.returncode,
            )

            if result.returncode == 0:
                return "OK"
            else:
                logger.error(
                    "Agent %s failed (exit code %d). stderr: %s",
                    agent_key, result.returncode, result.stderr[:500],
                )
                return "FAILED"

        except subprocess.TimeoutExpired:
            logger.warning(
                "Agent %s TIMED OUT after %d minutes. Killing process.",
                agent_key, timeout_mins,
            )
            return "TIMEOUT"

        except Exception as e:
            logger.error("Agent %s error: %s", agent_key, e)
            return "FAILED"

    def should_run_parallel(self, agent_key):
        """Agent 5, 6, 7 parallel ah run aaganum nu check pannum."""
        return agent_key in PARALLEL_AGENTS
