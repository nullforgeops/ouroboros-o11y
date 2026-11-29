# Optional ShadowOps LGTM integration

No separate Prometheus, Grafana or Loki instance. The override adds only the exporter on the existing Compose network; it does not publish a host port. Do not run the standalone Compose simultaneously.

1. Configure the Ouroboros checkout's gitignored config.json and .env using the main README. Set publish_commit_events to true ONLY if you want private commit subjects stored in Loki. Default is false. Subjects can contain sensitive data; inspect access and retention first. Loki labels are fixed; repository, SHA and subject are JSON fields, not indexed labels.
2. In the ShadowOps Monitoring checkout, set OUROBOROS_SOURCE to the absolute Ouroboros checkout path. Run docker compose -f docker-compose.yml -f "$OUROBOROS_SOURCE/integration/shadowops/compose.override.yaml" config and inspect it locally (it can include secrets; do not paste output). Then run the same command with up -d --build ouroboros instead of config.
3. Append scrape.alloy to config/alloy/config.alloy once and restart only Alloy. Verify up{job="ouroboros"} in Mimir. Check snapshot ages before trusting the ranking.
4. Import repository-care.json selecting Mimir. If events are enabled, import commit-snapshots.json, using the existing Loki UID loki. The logs panel shows recent poll snapshots, not a unique-per-repository table; the JSON endpoint and HTML report retain the latest per repository.
5. To roll back, remove the scrape block, restart Alloy, and stop/remove only ouroboros using the override. Preserve its volume unless you explicitly want to remove cached data. No other monitoring services need recreation.

No change is applied automatically to the existing monitoring repository or running mini-PC. Test before activation.
