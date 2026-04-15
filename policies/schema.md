agent: example-agent

filesystem:
  read:
    # Required: agent reads its own config
    - /opt/openclaw/configs/example/
  write:
    # Required: agent writes its own logs
    - /opt/openclaw/logs/example/

network:
  allow:
    # Required: Postgres database connection
    - localhost:5432
  deny:
    # Mandatory: block everything not listed above
    - "*"

postgres:
  role: openclaw_example
  tables:
    - example_table: [SELECT]
    - example_alerts: [INSERT]
