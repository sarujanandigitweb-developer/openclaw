#!/usr/bin/env python3
"""
OpenShell — Populate agent_permissions table from YAML policy files
Path: /opt/openclaw/tools/populate_permissions.py

Reads all 7 YAML policies → writes to agent_permissions table.
Run after any policy change.
"""

import os
import sys
import yaml
import psycopg2

POLICIES_DIR = "/opt/openclaw/policies"
CONN = {"host": "localhost", "dbname": "openclaw", "user": "postgres"}


def main():
    conn = psycopg2.connect(**CONN)
    conn.autocommit = True
    cur = conn.cursor()

    # Clear existing
    cur.execute("DELETE FROM agent_permissions")
    print("Cleared agent_permissions table")

    total = 0
    yamls = [f for f in os.listdir(POLICIES_DIR) if f.endswith(".yaml")]

    for yfile in sorted(yamls):
        path = os.path.join(POLICIES_DIR, yfile)
        with open(path, "r") as f:
            policy = yaml.safe_load(f)

        role = policy.get("postgres", {}).get("role", "")
        tables = policy.get("postgres", {}).get("tables", [])

        for entry in tables:
            if isinstance(entry, dict):
                for table_name, actions in entry.items():
                    for action in actions:
                        cur.execute("""
                            INSERT INTO agent_permissions (agent_name, allowed_action, allowed_table)
                            VALUES (%s, %s, %s)
                            ON CONFLICT DO NOTHING
                        """, (role, action.strip(), table_name.strip()))
                        total += 1
            elif isinstance(entry, str) and ":" in entry:
                parts = entry.split(":")
                table_name = parts[0].strip().rstrip()
                actions_str = parts[1].strip().strip("[]")
                for action in actions_str.split(","):
                    cur.execute("""
                        INSERT INTO agent_permissions (agent_name, allowed_action, allowed_table)
                        VALUES (%s, %s, %s)
                        ON CONFLICT DO NOTHING
                    """, (role, action.strip(), table_name))
                    total += 1

        print("  {} — role: {} — {} table permissions".format(yfile, role, len(tables)))

    conn.close()
    print("\nTotal: {} permissions inserted from {} policy files".format(total, len(yamls)))


if __name__ == "__main__":
    main()
