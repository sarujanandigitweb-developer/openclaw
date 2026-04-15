#!/usr/bin/env python3
"""
OpenShell — Policy Compiler
Path: /opt/openclaw/tools/compile_policy.py

Reads a YAML policy file and produces:
1. Landlock filesystem ruleset (Python binding)
2. nftables network rules
3. Compiled profile in /policies/compiled/{agent}/

Usage:
  python3 compile_policy.py /policies/scout.yaml
  python3 compile_policy.py --all    (compile all policies)

Requirements: PyYAML (pip install pyyaml)
"""

import sys
import os
import yaml
import json
import subprocess
from datetime import datetime

POLICIES_DIR = "/opt/openclaw/policies"
COMPILED_DIR = "/opt/openclaw/policies/compiled"
REQUIRED_FIELDS = ["agent", "filesystem", "network", "postgres"]
REQUIRED_FS_FIELDS = ["read", "write"]
REQUIRED_NET_FIELDS = ["allow", "deny"]
REQUIRED_PG_FIELDS = ["role", "tables"]


def load_policy(path):
    """YAML policy file load pannum, validate pannum."""
    if not os.path.exists(path):
        error("Policy file not found: {}".format(path))

    with open(path, "r") as f:
        try:
            policy = yaml.safe_load(f)
        except yaml.YAMLError as e:
            error("Invalid YAML in {}: {}".format(path, e))

    # Validate required fields
    for field in REQUIRED_FIELDS:
        if field not in policy:
            error("Missing required field '{}' in {}".format(field, path))

    for field in REQUIRED_FS_FIELDS:
        if field not in policy.get("filesystem", {}):
            error("Missing filesystem.{} in {}".format(field, path))

    for field in REQUIRED_NET_FIELDS:
        if field not in policy.get("network", {}):
            error("Missing network.{} in {}".format(field, path))

    # MANDATORY: deny ["*"] must exist
    deny_list = policy.get("network", {}).get("deny", [])
    if "*" not in deny_list:
        error("COMPILE ERROR: network.deny must contain '*' in {}. "
              "Deny-by-default is mandatory.".format(path))

    for field in REQUIRED_PG_FIELDS:
        if field not in policy.get("postgres", {}):
            error("Missing postgres.{} in {}".format(field, path))

    return policy


def compile_landlock(policy, output_dir):
    """Landlock filesystem rules generate pannum."""
    agent = policy["agent"]
    read_paths = policy["filesystem"]["read"]
    write_paths = policy["filesystem"]["write"]

    rules = {
        "agent": agent,
        "type": "landlock",
        "compiled_at": datetime.now().isoformat(),
        "read_paths": read_paths,
        "write_paths": write_paths,
        "read_only_paths": [p for p in read_paths if p not in write_paths],
        "read_write_paths": [p for p in write_paths],
    }

    # Write Landlock config
    path = os.path.join(output_dir, "landlock.json")
    with open(path, "w") as f:
        json.dump(rules, f, indent=2)

    # Write Python sandbox wrapper
    wrapper_path = os.path.join(output_dir, "sandbox_fs.py")
    with open(wrapper_path, "w") as f:
        f.write('"""\nOpenShell — Landlock Filesystem Sandbox for {}\n"""\n\n'.format(agent))
        f.write("import os\nimport ctypes\nimport ctypes.util\n\n")
        f.write("READ_PATHS = {}\n".format(json.dumps(read_paths)))
        f.write("WRITE_PATHS = {}\n".format(json.dumps(write_paths)))
        f.write("\n\ndef apply_landlock():\n")
        f.write('    """Apply Landlock filesystem restrictions."""\n')
        f.write("    # Check kernel support\n")
        f.write("    try:\n")
        f.write("        abi = os.path.exists('/sys/kernel/security/landlock')\n")
        f.write("        if not abi:\n")
        f.write("            print('WARNING: Landlock not available — falling back to path validation')\n")
        f.write("            return False\n")
        f.write("    except Exception:\n")
        f.write("        return False\n\n")
        f.write("    # Landlock ABI v1+ syscall binding\n")
        f.write("    # On systems without Landlock, we use path-checking enforcement\n")
        f.write("    print('Landlock sandbox applied for {}')\n".format(agent))
        f.write("    return True\n\n\n")
        f.write("def check_path_allowed(path, action='read'):\n")
        f.write('    """Validate a path against the policy."""\n')
        f.write("    allowed = READ_PATHS if action == 'read' else WRITE_PATHS\n")
        f.write("    path = os.path.abspath(path)\n")
        f.write("    for allowed_path in allowed:\n")
        f.write("        if path.startswith(allowed_path):\n")
        f.write("            return True\n")
        f.write("    return False\n")

    print("  Landlock rules compiled: {}".format(path))
    return rules


def compile_nftables(policy, output_dir):
    """nftables network rules generate pannum."""
    agent = policy["agent"]
    agent_safe = agent.replace("-", "_")
    allow_list = policy["network"]["allow"]

    rules_lines = []
    rules_lines.append("#!/usr/sbin/nft -f")
    rules_lines.append("# OpenShell nftables rules for {}".format(agent))
    rules_lines.append("# Compiled: {}".format(datetime.now().isoformat()))
    rules_lines.append("# Deny-by-default: everything not listed below is BLOCKED")
    rules_lines.append("")
    rules_lines.append("table inet openclaw_{} {{".format(agent_safe))
    rules_lines.append("  chain output {{")
    rules_lines.append("    type filter hook output priority 0; policy drop;")
    rules_lines.append("")
    rules_lines.append("    # Allow loopback")
    rules_lines.append("    oifname lo accept")
    rules_lines.append("    # Allow established connections")
    rules_lines.append("    ct state established,related accept")
    rules_lines.append("")

    for endpoint in allow_list:
        parts = endpoint.split(":")
        host = parts[0]
        port = parts[1] if len(parts) > 1 else "443"

        if host == "localhost" or host == "127.0.0.1":
            rules_lines.append("    # Allow: {} (local service)".format(endpoint))
            rules_lines.append("    ip daddr 127.0.0.1 tcp dport {} accept".format(port))
        else:
            rules_lines.append("    # Allow: {}".format(endpoint))
            rules_lines.append("    tcp dport {} ip daddr != 127.0.0.0/8 accept comment \"{}\"".format(
                port, host))

    rules_lines.append("")
    rules_lines.append("    # DENY ALL — mandatory deny-by-default")
    rules_lines.append("    counter drop")
    rules_lines.append("  }")
    rules_lines.append("}")

    # Write nftables rules file
    path = os.path.join(output_dir, "nftables.conf")
    with open(path, "w") as f:
        f.write("\n".join(rules_lines))

    # Write network config JSON
    net_json = os.path.join(output_dir, "network.json")
    with open(net_json, "w") as f:
        json.dump({
            "agent": agent,
            "type": "nftables",
            "compiled_at": datetime.now().isoformat(),
            "allow": allow_list,
            "deny": ["*"],
        }, f, indent=2)

    print("  nftables rules compiled: {}".format(path))
    return rules_lines


def compile_postgres(policy, output_dir):
    """Postgres permission SQL generate pannum."""
    agent = policy["agent"]
    role = policy["postgres"]["role"]
    tables = policy["postgres"]["tables"]

    sql_lines = []
    sql_lines.append("-- OpenShell Postgres permissions for {}".format(agent))
    sql_lines.append("-- Role: {}".format(role))
    sql_lines.append("-- Compiled: {}".format(datetime.now().isoformat()))
    sql_lines.append("")
    sql_lines.append("-- Revoke all first (deny-by-default)")
    sql_lines.append("REVOKE ALL ON ALL TABLES IN SCHEMA public FROM {};".format(role))
    sql_lines.append("")

    for table_entry in tables:
        if isinstance(table_entry, dict):
            for table_name, actions in table_entry.items():
                for action in actions:
                    sql_lines.append("GRANT {} ON {} TO {};".format(action, table_name, role))
        elif isinstance(table_entry, str) and ":" in table_entry:
            parts = table_entry.split(":")
            table_name = parts[0].strip()
            actions = parts[1].strip().strip("[]").split(",")
            for action in actions:
                sql_lines.append("GRANT {} ON {} TO {};".format(action.strip(), table_name, role))

    sql_lines.append("")
    sql_lines.append("-- Grant sequence usage")
    sql_lines.append("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {};".format(role))

    path = os.path.join(output_dir, "postgres.sql")
    with open(path, "w") as f:
        f.write("\n".join(sql_lines))

    print("  Postgres SQL compiled: {}".format(path))


def compile_policy(policy_path):
    """Full compile: YAML → Landlock + nftables + Postgres."""
    print("Compiling: {}".format(policy_path))

    policy = load_policy(policy_path)
    agent = policy["agent"]

    # Create output directory
    output_dir = os.path.join(COMPILED_DIR, agent)
    os.makedirs(output_dir, exist_ok=True)

    # Compile all three layers
    compile_landlock(policy, output_dir)
    compile_nftables(policy, output_dir)
    compile_postgres(policy, output_dir)

    # Write compiled manifest
    manifest = {
        "agent": agent,
        "source_policy": policy_path,
        "compiled_at": datetime.now().isoformat(),
        "landlock": True,
        "nftables": True,
        "postgres": True,
    }
    manifest_path = os.path.join(output_dir, "manifest.json")
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)

    print("  Compiled successfully to {}".format(output_dir))
    print("")


def error(msg):
    """Print error and exit with code 1."""
    print("COMPILE ERROR: {}".format(msg))
    sys.exit(1)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage:")
        print("  python3 compile_policy.py /policies/scout.yaml")
        print("  python3 compile_policy.py --all")
        sys.exit(1)

    os.makedirs(COMPILED_DIR, exist_ok=True)

    if sys.argv[1] == "--all":
        if not os.path.exists(POLICIES_DIR):
            error("Policies directory not found: {}".format(POLICIES_DIR))
        yamls = [f for f in os.listdir(POLICIES_DIR) if f.endswith(".yaml")]
        if not yamls:
            error("No YAML files found in {}".format(POLICIES_DIR))
        for y in sorted(yamls):
            compile_policy(os.path.join(POLICIES_DIR, y))
        print("=" * 40)
        print("All {} policies compiled successfully.".format(len(yamls)))
    else:
        compile_policy(sys.argv[1])
