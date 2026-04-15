#!/bin/bash
# ============================================================
# OpenShell — CI Policy Check
# Path: /opt/openclaw/tools/check_policy.sh
#
# Blocks any PR/push if an agent directory has no policy file.
# Add to GitHub Actions as a required check.
#
# Usage: bash /opt/openclaw/tools/check_policy.sh
# Exit 0 = all agents have policies
# Exit 1 = agent missing policy file — BLOCK THE PR
# ============================================================

AGENTS_DIR="/opt/openclaw/agents"
POLICIES_DIR="/opt/openclaw/policies"
FAILED=0

echo "OpenShell CI Policy Check"
echo "========================="
echo ""

# Skip non-agent directories
SKIP_DIRS="__pycache__"

for agent_dir in "$AGENTS_DIR"/*/; do
    agent_name=$(basename "$agent_dir")

    # Skip __pycache__ and similar
    if echo "$SKIP_DIRS" | grep -q "$agent_name"; then
        continue
    fi

    # Check for corresponding YAML policy file
    policy_file="$POLICIES_DIR/${agent_name}.yaml"
    alt_policy=$(echo "$POLICIES_DIR"/*"${agent_name}"* 2>/dev/null | head -1)

    # Also check with hyphens (agent dirs use underscore, policies use hyphen)
    hyphen_name=$(echo "$agent_name" | tr '_' '-')
    hyphen_policy="$POLICIES_DIR/${hyphen_name}.yaml"

    if [ -f "$policy_file" ]; then
        echo "  PASS: $agent_name -> $policy_file"
    elif [ -f "$hyphen_policy" ]; then
        echo "  PASS: $agent_name -> $hyphen_policy"
    elif [ -n "$alt_policy" ] && [ -f "$alt_policy" ]; then
        echo "  PASS: $agent_name -> $alt_policy"
    else
        echo "  FAIL: Agent '$agent_name' has NO policy file!"
        echo "        Expected: $policy_file or $hyphen_policy"
        echo "        Create a policy file before deploying this agent."
        FAILED=1
    fi
done

echo ""
if [ $FAILED -eq 0 ]; then
    echo "All agents have policy files. CI check PASSED."
else
    echo "ERROR: One or more agents missing policy files. CI check FAILED."
    echo "No merge permitted until all agents have policy files."
fi

exit $FAILED
