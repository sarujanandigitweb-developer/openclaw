# OpenClaw — AI Monitoring Platform

## OpenShell Security Sandbox

### Adding a new agent
1. Create YAML policy file: `nano /opt/openclaw/policies/{agent-name}.yaml`
2. Follow format in `/policies/schema.md`
3. Add justification comment for every permission
4. Compile: `python3 tools/compile_policy.py policies/{agent-name}.yaml`
5. CI check: `bash tools/check_policy.sh`

### What happens without a policy file
- CI blocks the PR — agent cannot be deployed
- sandbox_launcher.py refuses to start the agent — hard stop

### What happens on policy violation
- Landlock/nftables blocks the access
- JSON violation logged to /opt/openclaw/logs/violations/
- WhatsApp alert sent to Mani within 60 seconds
- Violation recorded in Postgres violations table

### Agents
| Agent | Role | Type |
|-------|------|------|
| Scout | openclaw_scout | Orchestrator |
| ASIN Decay | openclaw_asin_decay | Read-only |
| Margin Guard | openclaw_margin_guard | Read-only |
| PPC Monitor | openclaw_ppc_monitor | Read-only |
| SKU Auditor | openclaw_sku_auditor | Read-only |
| Dev Acceleration | openclaw_dev_acceleration | Read-only |
| Shopify SEO | openclaw_shopify_seo | Write-capable (needs OpenShell) |
