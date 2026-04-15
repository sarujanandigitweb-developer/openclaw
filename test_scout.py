import sys
sys.path.insert(0, "/opt/openclaw/agents")

from config_loader import load_config, get
from scout.db import ScoutDB
from scout.priority_ranker import PriorityRanker
from scout.briefing_builder import BriefingBuilder
from datetime import date
import psycopg2.extras

print("=== SCOUT FULL TEST ===")
print()

# 1. Config test
cfg = load_config("scout")
print("1. Config: OK -", len(cfg), "keys")
print("   heartbeat_start_time:", get(cfg, "heartbeat_start_time"))
print("   briefing_domain_time:", get(cfg, "briefing_domain_time"))
print()

# 2. DB test
db = ScoutDB()
print("2. DB connected: OK")

# 3. Active agents
agents = db.get_active_agents()
print("3. Active agents:", len(agents))
for a in agents:
    print("   -", a["agent_name"], "(order:", str(a["execution_order"]) + ")")
print()

# 4. Heartbeat run test
run_id = db.start_heartbeat_run(date.today())
print("4. Heartbeat started: run_id =", run_id)

# 5. Priority ranker test
ranker = PriorityRanker(cfg)
test_alerts = [
    {
        "asin": "TEST001",
        "severity": "RED",
        "agent_source": "margin_guard",
        "alert_summary": "Test RED alert - margin dropped to -2%",
        "revenue_30d_gbp": 5000,
    },
    {
        "asin": "TEST002",
        "severity": "AMBER",
        "agent_source": "decay_monitor",
        "alert_summary": "Test AMBER alert - sessions declining",
        "revenue_30d_gbp": 1000,
        "is_dying_champion": True,
    },
    {
        "asin": "TEST003",
        "severity": "YELLOW",
        "agent_source": "ppc_monitor",
        "alert_summary": "Test YELLOW alert - ACOS drifting",
        "revenue_30d_gbp": 200,
    },
]
ranked = ranker.rank_alerts(test_alerts)
print("5. Priority ranking:")
for r in ranked:
    print(
        "   Score:",
        round(r["priority_score"], 2),
        "- [" + r["severity"] + "]",
        r["asin"],
        "-",
        r["alert_summary"],
    )
print()

# 6. Dashboard snapshot test
builder = BriefingBuilder(cfg, db)
snapshot = builder.build_dashboard_snapshot(ranked, {"scout": "OK"})
print("6. Dashboard snapshot:")
print("   Total issues:", snapshot["total_issues"])
print("   RED:", snapshot["red_count"], "| AMBER:", snapshot["amber_count"], "| YELLOW:", snapshot["yellow_count"])
print("   Dying champions:", snapshot["dying_champions"])
print()

# 7. Briefing format test
test_owner = {
    "name": "Test PH",
    "role": "PH",
    "categories": [],
    "agents_in_scope": [],
}
briefing = builder.build_domain_briefing(test_owner, ranked, {"scout": "OK"})
print("7. Sample briefing:")
print("---")
print(briefing)
print("---")
print()

# 8. Complete heartbeat
db.complete_heartbeat_run(run_id, {"scout": "OK"}, len(ranked))
print("8. Heartbeat completed: OK")

# 9. Verify heartbeat log
with db.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
    cur.execute(
        "SELECT run_id, run_date, status, total_alerts FROM heartbeat_log WHERE run_id = %s",
        (run_id,),
    )
    row = cur.fetchone()
    print("9. Heartbeat log:", dict(row))

db.close()
print()
print("=== ALL 9 TESTS PASSED! Scout is ready! ===")
