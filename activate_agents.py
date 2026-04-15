"""
OpenClaw — Activate Agents
Path: /opt/openclaw/activate_agents.py

Run AFTER test_full_system.py passes.
Activates agents one by one in registered_agents table.

Usage:
  python3 activate_agents.py              (show status)
  python3 activate_agents.py decay_monitor  (activate Agent 2)
  python3 activate_agents.py all            (activate all)
"""

import sys
import psycopg2
import psycopg2.extras

CONN = {"host": "localhost", "dbname": "openclaw", "user": "postgres"}


def show_status():
    conn = psycopg2.connect(**CONN)
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    cur.execute("SELECT agent_name, agent_key, execution_order, active, last_successful_run FROM registered_agents ORDER BY execution_order")
    rows = cur.fetchall()
    conn.close()

    print("")
    print("REGISTERED AGENTS STATUS:")
    print("-" * 70)
    for r in rows:
        status = "ACTIVE" if r["active"] else "INACTIVE"
        last_run = str(r["last_successful_run"])[:19] if r["last_successful_run"] else "Never"
        print("  {} | {} | Order {} | {} | Last: {}".format(
            r["agent_name"].ljust(20), r["agent_key"].ljust(20),
            r["execution_order"], status.ljust(8), last_run))
    print("")


def activate(agent_key):
    conn = psycopg2.connect(**CONN)
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute("UPDATE registered_agents SET active = true WHERE agent_key = %s", (agent_key,))
    if cur.rowcount == 1:
        print("ACTIVATED: {}".format(agent_key))
    else:
        print("ERROR: agent_key '{}' not found".format(agent_key))
    conn.close()


def activate_all():
    keys = ["decay_monitor", "margin_guard", "ppc_monitor",
            "sku_auditor", "dev_acceleration", "shopify_seo_rescue"]
    for k in keys:
        activate(k)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        show_status()
        print("Usage:")
        print("  python3 activate_agents.py decay_monitor    (activate one)")
        print("  python3 activate_agents.py all               (activate all)")
    elif sys.argv[1] == "all":
        activate_all()
        show_status()
    else:
        activate(sys.argv[1])
        show_status()
