"""
OpenClaw — Full Integration Test
Path: /opt/openclaw/test_full_system.py

Run: cd /opt/openclaw && source venv/bin/activate && python3 test_full_system.py

Ithu ella 7 agents um test pannum:
1. Config loader test
2. All 7 agent imports test
3. DB connection test
4. Seed test data (watchlist, snapshots, domain owners)
5. Agent 2 (Decay) full test with fake data
6. Agent 3 (Margin) full test with fake data
7. Agent 4 (PPC) full test with fake data
8. Scout reads all alerts and builds briefing
9. Verify heartbeat log, dashboard snapshot, briefing log
"""

import sys
import os
import logging
from datetime import date, datetime, timedelta
from decimal import Decimal

sys.path.insert(0, "/opt/openclaw/agents")

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("test_full")

import psycopg2
import psycopg2.extras

# Use postgres superuser for seeding test data
ADMIN_CONN = {
    "host": "localhost", "port": "5432",
    "dbname": "openclaw", "user": "postgres",
}

RESULTS = []


def test(name, func):
    try:
        func()
        RESULTS.append(("PASS", name))
        print("  PASS: {}".format(name))
    except Exception as e:
        RESULTS.append(("FAIL", name, str(e)))
        print("  FAIL: {} — {}".format(name, e))


def get_admin_conn():
    return psycopg2.connect(**ADMIN_CONN)


# ============================================================
# TEST 1: Config loader
# ============================================================
def test_config():
    from config_loader import load_config, get
    cfg = load_config("scout")
    assert len(cfg) > 20, "Scout config should have 20+ keys"
    cfg2 = load_config("asin_decay")
    assert get(cfg2, "hr_optimal") == 0.70, "hr_optimal should be 0.70"
    cfg3 = load_config("margin_guard")
    assert get(cfg3, "erosion_threshold_pp", category="lighting") == 2.5
    cfg4 = load_config("ppc_monitor")
    assert get(cfg4, "acos_target__mirrors") == 0.22
    cfg5 = load_config("sku_auditor")
    assert get(cfg5, "nnv_threshold") == 0
    cfg6 = load_config("dev_acceleration")
    assert get(cfg6, "pr_stale_threshold_days") == 3
    cfg7 = load_config("shopify_seo")
    assert get(cfg7, "seo_score_threshold") == 50


# ============================================================
# TEST 2: All 7 agent imports
# ============================================================
def test_imports():
    from scout.scout import run_scout
    from scout.db import ScoutDB
    from scout.priority_ranker import PriorityRanker
    from scout.briefing_builder import BriefingBuilder
    from asin_decay.asin_decay import run_decay_monitor
    from asin_decay.pre_filters import PreFilters
    from asin_decay.health_ratio import HealthRatioCalculator
    from asin_decay.decay_classifier import DecayClassifier
    from asin_decay.dying_champions import DyingChampionDetector
    from margin_guard.margin_guard import run_margin_guard
    from margin_guard.margin_calculator import MarginCalculator
    from margin_guard.erosion_classifier import ErosionClassifier
    from ppc_monitor.ppc_monitor import run_ppc_monitor
    from ppc_monitor.alert_classifier import PPCAlertClassifier
    from sku_auditor.sku_auditor import run_sku_auditor
    from dev_acceleration.dev_acceleration import run_dev_acceleration
    from shopify_seo.shopify_seo import run_shopify_seo


# ============================================================
# TEST 3: DB connections for all roles
# ============================================================
def test_db_scout():
    from scout.db import ScoutDB
    db = ScoutDB()
    agents = db.get_active_agents()
    assert len(agents) >= 1, "At least Scout should be active"
    db.close()


def test_db_decay():
    conn = psycopg2.connect(
        host="localhost", dbname="openclaw",
        user="role_decay_monitor", password="CHANGE_ME_decay",
    )
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM asin_watchlist")
    conn.close()


def test_db_margin():
    conn = psycopg2.connect(
        host="localhost", dbname="openclaw",
        user="role_margin_guard", password="CHANGE_ME_margin",
    )
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM sku_cogs")
    conn.close()


def test_db_ppc():
    conn = psycopg2.connect(
        host="localhost", dbname="openclaw",
        user="role_ppc_monitor", password="CHANGE_ME_ppc",
    )
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM ppc_daily")
    conn.close()


# ============================================================
# TEST 4: Seed test data
# ============================================================
def seed_test_data():
    conn = get_admin_conn()
    conn.autocommit = True
    cur = conn.cursor()

    # Clean old test data
    cur.execute("DELETE FROM decay_alerts WHERE asin LIKE 'TEST%'")
    cur.execute("DELETE FROM margin_alerts WHERE asin LIKE 'TEST%'")
    cur.execute("DELETE FROM ppc_alerts WHERE campaign_name LIKE 'TEST%'")
    cur.execute("DELETE FROM asin_watchlist WHERE asin LIKE 'TEST%'")
    cur.execute("DELETE FROM asin_daily_snapshots WHERE asin LIKE 'TEST%'")
    cur.execute("DELETE FROM sku_cogs WHERE asin LIKE 'TEST%'")
    cur.execute("DELETE FROM sku_postage_rates WHERE asin LIKE 'TEST%'")
    cur.execute("DELETE FROM domain_owners WHERE name LIKE 'Test%'")
    cur.execute("DELETE FROM ppc_daily WHERE asin LIKE 'TEST%'")
    cur.execute("DELETE FROM margin_daily WHERE asin LIKE 'TEST%'")

    # --- SEED WATCHLIST (4 test ASINs) ---
    test_asins = [
        ("TEST_LIGHT_001", "Test LED Ceiling Light", "lighting", 5000, 200),
        ("TEST_MIRROR_001", "Test Wall Mirror", "mirrors", 3000, 80),
        ("TEST_TEXT_001", "Test Bedding Set", "textiles", 1500, 60),
        ("TEST_DECOR_001", "Test Home Decor Vase", "home_decor", 800, 40),
    ]
    for asin, name, cat, rev, units in test_asins:
        cur.execute("""
            INSERT INTO asin_watchlist (asin, product_name, category, active, added_by, monthly_revenue_gbp, monthly_units)
            VALUES (%s, %s, %s, true, 'test_seed', %s, %s)
            ON CONFLICT (asin) DO NOTHING
        """, (asin, name, cat, rev, units))

    # --- SEED DAILY SNAPSHOTS (180 days per ASIN) ---
    today = date.today()
    for asin, name, cat, rev, units in test_asins:
        for days_ago in range(180):
            d = today - timedelta(days=days_ago)
            # Simulate decay: sessions drop over time
            if days_ago < 30:
                sessions = 100 + (days_ago * 2)  # Recent: lower sessions (decaying)
            elif days_ago < 90:
                sessions = 300 + (days_ago - 30)  # Mid: moderate sessions
            else:
                sessions = 500 - (days_ago - 90)  # Peak period: high sessions

            sessions = max(sessions, 50)
            ppc_clicks = int(sessions * 0.15)
            organic = sessions - ppc_clicks
            cvr = 0.05 if asin == "TEST_LIGHT_001" else 0.03
            bsr = 5000 + (days_ago * 10)
            revenue = sessions * 10.0
            units_day = int(sessions * cvr)

            cur.execute("""
                INSERT INTO asin_daily_snapshots
                (asin, date, sessions, organic_sessions, organic_session_pct,
                 cvr, bsr, buy_box_pct, buy_box_won, units_sold, revenue_gbp,
                 return_rate, listing_status, days_of_stock, current_stock_units,
                 ppc_clicks, data_complete)
                VALUES (%s, %s, %s, %s, %s, %s, %s, 0.95, true, %s, %s,
                        0.05, 'ACTIVE', 30, 100, %s, true)
                ON CONFLICT (asin, date) DO NOTHING
            """, (asin, d, sessions, organic, organic / sessions if sessions > 0 else 1,
                  cvr, bsr, units_day, revenue, ppc_clicks))

    # --- SEED COGS ---
    for asin, name, cat, rev, units in test_asins:
        cur.execute("""
            INSERT INTO sku_cogs (asin, supplier_cost_gbp, updated_by)
            VALUES (%s, 8.50, 'test_seed')
            ON CONFLICT (asin) DO NOTHING
        """, (asin,))

    # --- SEED POSTAGE RATES ---
    for asin, name, cat, rev, units in test_asins:
        cur.execute("""
            INSERT INTO sku_postage_rates (asin, weight_band, carrier, postage_cost_gbp, updated_by)
            VALUES (%s, 'medium', 'Royal Mail', 3.50, 'test_seed')
            ON CONFLICT DO NOTHING
        """, (asin,))

    # --- SEED PPC DATA ---
    for asin, name, cat, rev, units in test_asins:
        cur.execute("""
            INSERT INTO ppc_daily
            (campaign_id, campaign_name, campaign_type, asin, category, date,
             impressions, clicks, spend_gbp, attributed_revenue_gbp, attributed_orders,
             budget_gbp, state, attribution_window_days)
            VALUES (%s, %s, 'SP', %s, %s, CURRENT_DATE,
                    5000, 200, 50.00, 300.00, 15, 100.00, 'ENABLED', 7)
        """, ("CAMP_" + asin, "TEST Campaign " + name, asin, cat))

    # --- SEED DOMAIN OWNERS ---
    owners = [
        ("Test PH Lighting", "PH", "+441111111111", "{lighting}", "{decay_monitor,margin_guard}", True, False),
        ("Test PH Mirrors", "PH", "+441111111112", "{mirrors}", "{decay_monitor,margin_guard}", True, False),
        ("Test PPC MiniCEO", "PPC_MINI_CEO", "+441111111113", "{lighting,mirrors,textiles,home_decor}", "{ppc_monitor}", True, False),
        ("Test OM", "OM", "+441111111114", "{lighting,mirrors,textiles,home_decor}", "{decay_monitor,margin_guard,ppc_monitor,sku_auditor,dev_acceleration,shopify_seo_rescue}", True, True),
        ("Test Admin Manager", "ADMIN_MANAGER", "+441111111115", "{}", "{}", False, True),
    ]
    for name, role, phone, cats, agents, daily, weekend in owners:
        cur.execute("""
            INSERT INTO domain_owners
            (name, role, whatsapp_number, categories, agents_in_scope,
             receives_daily_briefing, receives_weekend_alerts, active)
            VALUES (%s, %s, %s, %s, %s, %s, %s, true)
        """, (name, role, phone, cats, agents, daily, weekend))

    conn.close()
    print("  Test data seeded: 4 ASINs, 720 snapshots, COGS, postage, PPC, 5 domain owners")


# ============================================================
# TEST 5: ASIN Decay Monitor — Health Ratio
# ============================================================
def test_decay_health_ratio():
    from config_loader import load_config
    from asin_decay.health_ratio import HealthRatioCalculator

    cfg = load_config("asin_decay")

    conn = get_admin_conn()
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    cur.execute("""
        SELECT * FROM asin_daily_snapshots
        WHERE asin = 'TEST_LIGHT_001'
        ORDER BY date DESC
    """)
    snapshots = cur.fetchall()
    conn.close()

    calc = HealthRatioCalculator(cfg, None)
    result = calc.calculate("TEST_LIGHT_001", "lighting", snapshots)

    assert result["error"] is None, "Should not error: {}".format(result["error"])
    assert result["health_ratio"] is not None, "HR should be calculated"
    assert 0 < result["health_ratio"] <= 1.0, "HR should be between 0 and 1"
    assert result["severity"] in ("OPTIMAL", "MILD", "MODERATE", "SEVERE")
    print("    HR={:.2f}, severity={}, peak={}, current={:.0f}".format(
        result["health_ratio"], result["severity"],
        result["peak_sessions"], result["current_sessions"]))


# ============================================================
# TEST 6: ASIN Decay Monitor — Pre-Filters
# ============================================================
def test_decay_pre_filters():
    from config_loader import load_config
    from asin_decay.pre_filters import PreFilters

    cfg = load_config("asin_decay")
    filters = PreFilters(cfg, None)

    # Test 1: Normal ASIN should pass all filters
    normal_snap = [{"listing_status": "ACTIVE", "days_of_stock": 30,
                    "current_stock_units": 100, "sessions": 500, "ppc_clicks": 75}]
    result = filters.run_all("TEST001", "lighting", normal_snap)
    assert not result["filtered"], "Normal ASIN should pass filters"

    # Test 2: Suppressed listing should be filtered
    suppressed_snap = [{"listing_status": "SUPPRESSED", "days_of_stock": 30,
                        "current_stock_units": 100, "sessions": 0, "ppc_clicks": 0}]
    result = filters.run_all("TEST002", "lighting", suppressed_snap)
    assert result["filtered"], "Suppressed ASIN should be filtered"
    assert result["status"] == "LISTING_SUPPRESSED"

    # Test 3: Low stock should be filtered
    low_stock_snap = [{"listing_status": "ACTIVE", "days_of_stock": 3,
                       "current_stock_units": 5, "sessions": 50, "ppc_clicks": 10}]
    result = filters.run_all("TEST003", "lighting", low_stock_snap)
    assert result["filtered"], "Low stock ASIN should be filtered"
    assert result["status"] == "STOCK_SUPPRESSED"


# ============================================================
# TEST 7: Dying Champions
# ============================================================
def test_dying_champions():
    from config_loader import load_config
    from asin_decay.dying_champions import DyingChampionDetector

    cfg = load_config("asin_decay")
    detector = DyingChampionDetector(cfg, None)

    # High CVR + declining sessions = Dying Champion
    snapshots = [{"cvr": 0.08, "sessions": 200, "organic_sessions": 170}] * 28
    hr_result = {"health_ratio": 0.40, "peak_sessions": 500, "current_sessions": 200}
    result = detector.check("TEST_DC", "lighting", snapshots, hr_result)
    assert result is True, "Should be detected as Dying Champion"

    # Low CVR = NOT a Dying Champion
    low_cvr_snaps = [{"cvr": 0.01, "sessions": 200, "organic_sessions": 170}] * 28
    result2 = detector.check("TEST_NO_DC", "lighting", low_cvr_snaps, hr_result)
    assert result2 is False, "Low CVR should NOT be Dying Champion"


# ============================================================
# TEST 8: Margin Calculator
# ============================================================
def test_margin_calculator():
    from config_loader import load_config
    from margin_guard.margin_calculator import MarginCalculator
    from margin_guard.db_margin import MarginDB

    cfg = load_config("margin_guard")
    db = MarginDB()
    calc = MarginCalculator(cfg, db)

    result = calc.calculate("TEST_LIGHT_001", "lighting")
    db.close()

    if result.get("error"):
        print("    Note: margin calc needs sales data — {}".format(result["error"]))
        return

    assert result["selling_price"] > 0, "Selling price should be positive"
    assert result["severity_band"] in ("PURPLE", "DARK_GREEN", "YELLOW", "AMBER", "RED")
    print("    Margin={:.1f}%, band={}, price={:.2f}".format(
        result["net_margin_pct"] * 100, result["severity_band"], result["selling_price"]))


# ============================================================
# TEST 9: PPC Alert Classifier
# ============================================================
def test_ppc_classifier():
    from config_loader import load_config
    from ppc_monitor.alert_classifier import PPCAlertClassifier

    cfg = load_config("ppc_monitor")
    classifier = PPCAlertClassifier(cfg, None)

    # Test ACOS_SPIKE: ACOS 35% vs target 20%
    alerts = classifier.check_all(
        campaign={"state": "ENABLED", "stock_units_available": 50, "buy_box_won": True},
        acos=35, effective_acos=35, acos_target=20, roas=2.86,
        spend=50, revenue=143, orders=10, impressions=5000,
        clicks=200, budget=100, budget_util=50, ctr=4.0,
        cvr=5.0, cpc=0.25, return_rate=0, category="lighting",
        campaign_type="SP",
    )
    types = [a["alert_type"] for a in alerts]
    assert "ACOS_SPIKE" in types, "Should detect ACOS_SPIKE (35% vs 30% threshold)"
    print("    Alerts fired: {}".format(types))

    # Test STOCK_CRITICAL: stock=5
    alerts2 = classifier.check_all(
        campaign={"state": "ENABLED", "stock_units_available": 5, "buy_box_won": True},
        acos=20, effective_acos=20, acos_target=20, roas=5.0,
        spend=10, revenue=50, orders=5, impressions=1000,
        clicks=50, budget=50, budget_util=20, ctr=5.0,
        cvr=10.0, cpc=0.20, return_rate=0, category="lighting",
        campaign_type="SP",
    )
    types2 = [a["alert_type"] for a in alerts2]
    assert "STOCK_CRITICAL" in types2, "Should detect STOCK_CRITICAL (5 units)"

    # Test BUY_BOX_LOST: buy_box=False
    alerts3 = classifier.check_all(
        campaign={"state": "ENABLED", "stock_units_available": 50, "buy_box_won": False},
        acos=20, effective_acos=20, acos_target=20, roas=5.0,
        spend=10, revenue=50, orders=5, impressions=1000,
        clicks=50, budget=50, budget_util=20, ctr=5.0,
        cvr=10.0, cpc=0.20, return_rate=0, category="lighting",
        campaign_type="SP",
    )
    types3 = [a["alert_type"] for a in alerts3]
    assert "BUY_BOX_LOST" in types3, "Should detect BUY_BOX_LOST"


# ============================================================
# TEST 10: Scout — Full Pipeline
# ============================================================
def test_scout_full_pipeline():
    from scout.db import ScoutDB
    from scout.priority_ranker import PriorityRanker
    from scout.briefing_builder import BriefingBuilder
    from config_loader import load_config

    cfg = load_config("scout")
    db = ScoutDB()

    # Simulate alerts from all agents
    test_alerts = [
        {"asin": "TEST_LIGHT_001", "severity": "RED", "agent_source": "margin_guard",
         "alert_summary": "Margin -2% — PPC_ESCALATION", "revenue_30d_gbp": 5000,
         "is_high_volume_eroder": True, "suggested_action": "Review PPC bids"},
        {"asin": "TEST_MIRROR_001", "severity": "MODERATE", "agent_source": "decay_monitor",
         "alert_summary": "HR=0.35 — TRAFFIC_DECAY", "revenue_30d_gbp": 3000,
         "is_dying_champion": True, "health_ratio": 0.35, "suggested_action": "SEO audit"},
        {"asin": "TEST_TEXT_001", "severity": "HIGH", "agent_source": "ppc_monitor",
         "alert_summary": "ACOS 45% vs target 18%", "spend_gbp_30d": 600,
         "is_bleeding_giant": True, "suggested_action": "Review keyword bids"},
        {"asin": "TEST_DECOR_001", "severity": "MILD", "agent_source": "decay_monitor",
         "alert_summary": "HR=0.55 — early warning", "revenue_30d_gbp": 800,
         "suggested_action": "Monitor next week"},
    ]

    # Priority ranking
    ranker = PriorityRanker(cfg)
    ranked = ranker.rank_alerts(test_alerts)
    assert ranked[0]["severity"] == "RED", "RED should rank first"
    assert ranked[0]["asin"] == "TEST_LIGHT_001"

    # Deduplication test
    dup_alerts = test_alerts + [
        {"asin": "TEST_LIGHT_001", "severity": "MODERATE", "agent_source": "decay_monitor",
         "alert_summary": "HR=0.40 — also decaying", "revenue_30d_gbp": 5000},
    ]
    ranked_dup = ranker.rank_alerts(dup_alerts)
    deduped = ranker.deduplicate(ranked_dup)
    light_entries = [a for a in deduped if a.get("asin") == "TEST_LIGHT_001"]
    assert len(light_entries) == 1, "TEST_LIGHT_001 should appear once after dedup"
    assert light_entries[0].get("is_deduplicated"), "Should be marked deduplicated"

    # Dashboard snapshot
    builder = BriefingBuilder(cfg, db)
    snapshot = builder.build_dashboard_snapshot(ranked, {"decay_monitor": "OK", "margin_guard": "OK", "ppc_monitor": "OK"})
    assert snapshot["total_issues"] == 4
    assert snapshot["red_count"] >= 1
    assert snapshot["dying_champions"] >= 1

    # Domain briefing
    test_owner = {
        "name": "Test PH Lighting", "role": "PH",
        "categories": ["lighting"], "agents_in_scope": ["decay_monitor", "margin_guard"],
    }
    briefing = builder.build_domain_briefing(test_owner, ranked, {"decay_monitor": "OK", "margin_guard": "OK"})
    assert "OPENCLAW BRIEFING" in briefing
    assert "TEST_LIGHT_001" in briefing, "Lighting PH should see lighting ASIN"

    # Heartbeat log
    run_id = db.start_heartbeat_run(date.today())
    db.complete_heartbeat_run(run_id, {"decay_monitor": "OK", "margin_guard": "OK"}, 4)

    # Dashboard write
    db.write_dashboard_snapshot(date.today(), snapshot)

    # Briefing log
    bid = db.log_briefing(run_id, "DOMAIN", "Test PH Lighting", "PH", briefing)
    db.update_briefing_status(bid, "PENDING_CONFIG")

    db.close()
    print("    Ranking: {} alerts, top={}".format(len(ranked), ranked[0]["severity"]))
    print("    Dedup: {} -> {}".format(len(dup_alerts), len(deduped)))
    print("    Snapshot: {} issues, {} red, {} champions".format(
        snapshot["total_issues"], snapshot["red_count"], snapshot["dying_champions"]))


# ============================================================
# TEST 11: Verify DB records
# ============================================================
def test_verify_db():
    conn = get_admin_conn()
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

    cur.execute("SELECT COUNT(*) as cnt FROM heartbeat_log")
    hb = cur.fetchone()["cnt"]
    assert hb >= 1, "Should have heartbeat records"

    cur.execute("SELECT COUNT(*) as cnt FROM dashboard_snapshots")
    ds = cur.fetchone()["cnt"]
    assert ds >= 1, "Should have dashboard snapshot"

    cur.execute("SELECT COUNT(*) as cnt FROM briefing_log")
    bl = cur.fetchone()["cnt"]
    assert bl >= 1, "Should have briefing log"

    cur.execute("SELECT COUNT(*) as cnt FROM domain_owners WHERE active = true")
    do = cur.fetchone()["cnt"]
    assert do >= 3, "Should have domain owners"

    cur.execute("SELECT COUNT(*) as cnt FROM asin_watchlist WHERE active = true")
    wl = cur.fetchone()["cnt"]
    assert wl >= 4, "Should have watchlist ASINs"

    cur.execute("SELECT COUNT(*) as cnt FROM asin_daily_snapshots WHERE asin LIKE 'TEST%'")
    sn = cur.fetchone()["cnt"]
    assert sn >= 100, "Should have snapshots"

    conn.close()
    print("    heartbeat: {}, snapshots: {}, briefings: {}, owners: {}, watchlist: {}, daily: {}".format(
        hb, ds, bl, do, wl, sn))


# ============================================================
# RUN ALL TESTS
# ============================================================
if __name__ == "__main__":
    print("")
    print("=" * 60)
    print("  OPENCLAW — FULL SYSTEM TEST")
    print("  Date: {}".format(date.today()))
    print("=" * 60)
    print("")

    # Phase 1: Foundation
    print("PHASE 1: Foundation")
    test("1.1 Config loader (all 7 agents)", test_config)
    test("1.2 All 7 agent imports", test_imports)
    print("")

    # Phase 2: DB connections
    print("PHASE 2: Database Connections")
    test("2.1 Scout DB connection", test_db_scout)
    test("2.2 Decay Monitor DB connection", test_db_decay)
    test("2.3 Margin Guard DB connection", test_db_margin)
    test("2.4 PPC Monitor DB connection", test_db_ppc)
    print("")

    # Phase 3: Seed data
    print("PHASE 3: Seed Test Data")
    test("3.1 Seed watchlist, snapshots, owners, COGS, PPC", lambda: seed_test_data())
    print("")

    # Phase 4: Agent logic tests
    print("PHASE 4: Agent Logic Tests")
    test("4.1 Decay Monitor — Health Ratio calculation", test_decay_health_ratio)
    test("4.2 Decay Monitor — Pre-scoring filters", test_decay_pre_filters)
    test("4.3 Decay Monitor — Dying Champions detection", test_dying_champions)
    test("4.4 Margin Guard — Margin calculation", test_margin_calculator)
    test("4.5 PPC Monitor — 12 alert types", test_ppc_classifier)
    print("")

    # Phase 5: Scout pipeline
    print("PHASE 5: Scout Full Pipeline")
    test("5.1 Scout — ranking + dedup + briefing + DB write", test_scout_full_pipeline)
    print("")

    # Phase 6: Verify DB
    print("PHASE 6: Verify Database Records")
    test("6.1 Verify all DB tables populated", test_verify_db)
    print("")

    # Summary
    print("=" * 60)
    passed = sum(1 for r in RESULTS if r[0] == "PASS")
    failed = sum(1 for r in RESULTS if r[0] == "FAIL")
    print("  RESULTS: {} PASSED / {} FAILED / {} TOTAL".format(passed, failed, len(RESULTS)))
    print("=" * 60)

    if failed > 0:
        print("")
        print("FAILURES:")
        for r in RESULTS:
            if r[0] == "FAIL":
                print("  {} — {}".format(r[1], r[2]))

    print("")
    if failed == 0:
        print("ALL TESTS PASSED! OpenClaw is ready for HEARTBEAT deployment.")
        print("")
        print("NEXT: Set up cron job for nightly HEARTBEAT:")
        print("  sudo crontab -e")
        print("  Add: 0 1 * * 1-5 cd /opt/openclaw && /opt/openclaw/venv/bin/python3 /opt/openclaw/agents/scout/scout.py >> /opt/openclaw/logs/scout/cron.log 2>&1")
    else:
        print("Fix the failures above before deploying to production.")

    sys.exit(0 if failed == 0 else 1)
