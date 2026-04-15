# ============================================================
# OpenClaw — Shared Config Loader
# Path: /opt/openclaw/agents/config_loader.py
#
# Ella 7 agents um itha import pannum.
# Oru thadava ezhuthu — maathura avasiyam illa.
#
# Usage (every agent la same pattern):
#   from config_loader import load_config, get
#   cfg = load_config('margin_guard')
#   value = get(cfg, 'erosion_threshold_pp', category='lighting')
# ============================================================

import json
import os
import time
import logging

# Config file path — Vithursali oda Configurator UI ithai write pannum
# Ella agents um ithai READ mattum pannum
CONFIG_PATH = "/opt/openclaw/runtime/config_cache.json"

# Logger setup
logger = logging.getLogger("config_loader")


def load_config(agent_key: str) -> dict:
    """
    config_cache.json read pannum, antha agent oda section return pannum.
    Global section merge pannum (agent values override global values).

    Parameters:
        agent_key: 'scout', 'asin_decay', 'margin_guard',
                   'ppc_monitor', 'sku_auditor', 'dev_acceleration', 'shopify_seo'

    Returns:
        dict — global + agent section merged

    Raises:
        RuntimeError — config file illa na, agent ABORT aagum
    """

    # ----------------------------------------------------------
    # CHECK 1: File irukka nu paaru
    # File illa na agent run aagaKOODATHU — dangerous
    # ----------------------------------------------------------
    if not os.path.exists(CONFIG_PATH):
        error_msg = (
            f"❌ ABORT: Config file not found at {CONFIG_PATH}. "
            f"Agent '{agent_key}' cannot run without config. "
            f"Vithursali oda Configurator save pannanum OR "
            f"seed config_cache.json file place pannanum."
        )
        logger.critical(error_msg)
        raise RuntimeError(error_msg)

    # ----------------------------------------------------------
    # CHECK 2: File readability check
    # ----------------------------------------------------------
    try:
        with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
            raw = json.load(f)
    except json.JSONDecodeError as e:
        error_msg = (
            f"❌ ABORT: config_cache.json is corrupted or invalid JSON. "
            f"Error: {e}. Agent '{agent_key}' cannot run."
        )
        logger.critical(error_msg)
        raise RuntimeError(error_msg)
    except PermissionError:
        error_msg = (
            f"❌ ABORT: No read permission on {CONFIG_PATH}. "
            f"Check file permissions. Agent '{agent_key}' cannot run."
        )
        logger.critical(error_msg)
        raise RuntimeError(error_msg)

    # ----------------------------------------------------------
    # CHECK 3: Stale config warning (>24 hours old)
    # Agent run aagum, but WARNING log pannum
    # ----------------------------------------------------------
    try:
        file_age_hours = (time.time() - os.path.getmtime(CONFIG_PATH)) / 3600
        if file_age_hours > 24:
            logger.warning(
                f"⚠️ Config file is {file_age_hours:.1f} hours old. "
                f"Team Leader may not have saved recently. "
                f"Vithursali oda UI la last saved timestamp check pannanum."
            )
    except OSError:
        logger.warning("Could not check config file age.")

    # ----------------------------------------------------------
    # CHECK 4: 'config' key irukka nu paaru
    # ----------------------------------------------------------
    if 'config' not in raw:
        error_msg = (
            f"❌ ABORT: config_cache.json has no 'config' key. "
            f"File structure is wrong. Expected format: "
            f'{{"version": "...", "config": {{"global": {{...}}, "{agent_key}": {{...}}}}}}. '
            f"Agent '{agent_key}' cannot run."
        )
        logger.critical(error_msg)
        raise RuntimeError(error_msg)

    # ----------------------------------------------------------
    # CHECK 5: Agent section irukka nu paaru
    # ----------------------------------------------------------
    config_data = raw.get('config', {})

    if agent_key not in config_data:
        error_msg = (
            f"❌ ABORT: config_cache.json has no '{agent_key}' section. "
            f"Available sections: {list(config_data.keys())}. "
            f"Vithursali oda Configurator la '{agent_key}' module add pannanum."
        )
        logger.critical(error_msg)
        raise RuntimeError(error_msg)

    # ----------------------------------------------------------
    # MERGE: Global values + Agent values
    # Agent values override global values (same key iruntha)
    # ----------------------------------------------------------
    global_cfg = config_data.get('global', {})
    agent_cfg = config_data.get(agent_key, {})

    merged = {**global_cfg, **agent_cfg}

    # Log success
    logger.info(
        f"✅ Config loaded for '{agent_key}': "
        f"{len(agent_cfg)} agent keys + {len(global_cfg)} global keys = "
        f"{len(merged)} total keys. "
        f"File version: {raw.get('version', 'unknown')}. "
        f"Last saved: {raw.get('saved_at', 'unknown')}."
    )

    return merged


def get(cfg: dict, key: str, category: str = None):
    """
    Config dictionary la irunthu oru value fetch pannum.
    Category koduttha, category-specific value first try pannum,
    illa na global value return pannum.

    Parameters:
        cfg: load_config() return panna dict
        key: config key name (e.g. 'erosion_threshold_pp')
        category: optional — 'lighting', 'mirrors', 'textiles', 'home_decor'

    Returns:
        Value from config, or None if key not found

    Examples:
        # Category-specific value (lighting ku 2.5 iruku):
        get(cfg, 'erosion_threshold_pp', category='lighting')  → 2.5

        # Global value (category illa):
        get(cfg, 'vat_pct')  → 0.20

        # Category koduthu, but category-specific value illa:
        get(cfg, 'vat_pct', category='lighting')  → 0.20 (global fallback)
    """

    # Category iruntha, first category-specific key try pannu
    # Format: key__category (double underscore)
    if category:
        cat_key = f"{key}__{category.lower().replace(' ', '_')}"
        if cat_key in cfg:
            return cfg[cat_key]

    # Category-specific illa na, global value return pannu
    value = cfg.get(key)

    if value is None:
        logger.warning(
            f"⚠️ Config key '{key}' not found"
            f"{f' (category: {category})' if category else ''}. "
            f"Returning None. Check config_cache.json."
        )

    return value


# ============================================================
# Helper: Get config with default fallback
# Key illa na default value use pannum — but WARNING log pannum
# ============================================================
def get_or_default(cfg: dict, key: str, default, category: str = None):
    """
    get() maathiri thaan, but key illa na default value return pannum.
    WARNING log pannum — developer ku theriyum key missing nu.

    Usage:
        timeout = get_or_default(cfg, 'agent_timeout_decay', 60)
    """
    value = get(cfg, key, category)
    if value is None:
        logger.warning(
            f"⚠️ Key '{key}' missing — using default: {default}"
        )
        return default
    return value


# ============================================================
# Helper: Get config metadata
# Version, last saved time, etc. return pannum
# ============================================================
def get_config_metadata() -> dict:
    """
    Config file oda metadata return pannum — version, saved_at, saved_by.
    Dashboard la display panna use pannum.
    """
    if not os.path.exists(CONFIG_PATH):
        return {"error": "Config file not found"}

    try:
        with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
            raw = json.load(f)

        file_age_hours = (time.time() - os.path.getmtime(CONFIG_PATH)) / 3600

        return {
            "version": raw.get("version", "unknown"),
            "saved_at": raw.get("saved_at", "unknown"),
            "saved_by": raw.get("saved_by", "unknown"),
            "file_age_hours": round(file_age_hours, 1),
            "is_stale": file_age_hours > 24,
            "agent_sections": list(raw.get("config", {}).keys()),
        }
    except Exception as e:
        return {"error": str(e)}
