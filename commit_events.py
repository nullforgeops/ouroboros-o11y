"""Optional bounded commit event stream to the existing local Loki."""
import json
import time
import urllib.request

def payload(row, now_ns):
    if not row.get("sha") or not row.get("last_commit"):
        return None
    event = {k: row.get(k) for k in ("repo", "sha", "commit_url", "commit_age_days", "collected_at")}
    event["last_commit"] = row["last_commit"][:512]
    return {"streams": [{"stream": {"job": "ouroboros", "event": "commit_snapshot"},
                         "values": [[str(now_ns), json.dumps(event, ensure_ascii=False)]]}]}

def publish_commit(row):
    body = payload(row, time.time_ns())
    if body is None:
        return
    req = urllib.request.Request("http://loki:3100/loki/api/v1/push",
        data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=5) as response:
        if response.status != 204:
            raise RuntimeError("unexpected Loki status")
