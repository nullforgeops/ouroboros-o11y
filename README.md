# Ouroboros-o11y

Read-only repository care observability for multiple GitHub accounts. The first MVP uses Python stdlib, SQLite, Prometheus and a provisionable Grafana dashboard. No hosted Actions, cloud service or Grafana plugin required.

## Start locally

Copy config.example.json to config.json. Set accounts to owner -> environment variable name for each account. Add one read-only GitHub token per owner in .env (metadata, contents, issues and pull requests read access; select the repositories to observe). Keep config and secrets out of Git.

Run docker compose up -d --build. The exporter binds to localhost port 9109 on the host. /metrics is Prometheus exposition, /repos.json is a local data endpoint and / is a readable fleet table with latest commit summaries and links. Do not expose these endpoints publicly: private repository names and commit subjects may be present. For Prometheus in Docker, join the exporter to the existing trusted monitoring network and use the internal DNS service name; otherwise scrape localhost:9109 from the host. Import grafana/dashboards/repository-care.json and select the existing Prometheus datasource. Open the local report alongside Grafana for commit text (native Prometheus labels deliberately exclude commit subjects).

## Care policy v0

60% age of most recent meaningful default-branch commit (saturates at 30d), 25% open issues (25), 15% PRs without updates for seven days (5). The newest 30 commits are scanned; if no meaningful commit is found, the score is unknown, not zero. Bots and conventional dependency-only subjects are excluded heuristically. Stable/paused/archived projects do not get a score. Failed repo refresh keeps its previous snapshot; after two polling intervals its score is no longer exported. The snapshot age is always visible. GitHub Issues counts exclude PRs; external backlog files are not yet parsed. Tokens are read-only and used only for GitHub API calls. Polling defaults to 30 minutes. No automatic PR creation.

## Tests

python -m unittest discover -s tests

## Next

Grafana text integration using an approved JSON datasource, CI/deployment health, merged PR activity, issue age scoring, explicit backlog adapters and rate-limit backoff. Integrate with existing monitoring only after validating the local exporter.

## Existing ShadowOps LGTM stack

See [optional integration](integration/shadowops/README.md) for Alloy → Mimir and opt-in commit snapshots via Loki. Commit events are disabled by default.

## Care explanations and individual cadence

The default score retains the 60/25/15 weights. The HTML report shows the largest contributor, and `ouroboros_care_factor` exposes the three bounded numeric contributions. Configure a repository policy as an object such as `{ "state": "active", "target_days": 60 }` to allow longer maintenance cycles; old string policies remain supported. The age contribution saturates at the target days. A score is a recommendation, not an alert or a mandate to change stable software.
