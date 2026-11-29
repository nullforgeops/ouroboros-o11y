"""Read-only GitHub fleet collector; Python standard library only."""
import datetime as dt
import html
import json
import os
import sqlite3
import threading
import time
import urllib.request
import urllib.parse
from commit_events import publish_commit
from care_policy import care_details
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DAY = 86400

def stamp(value):
    return dt.datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()

def meaningful(commit):
    author = (commit.get("author") or {}).get("login", "").lower()
    msg = commit["commit"]["message"].lower()
    return not (author.endswith("[bot]") or author in {"dependabot", "renovate"} or msg.startswith(("chore(deps", "build(deps")))

def score(age, issues, stale_prs, state="active"):
    details = care_details(age, issues, stale_prs, state)
    return details["score"] if details else None

class GitHub:
    def __init__(self, token):
        self.token = token

    def get(self, path, **params):
        url = "https://api.github.com" + path + ("?" + urllib.parse.urlencode(params) if params else "")
        req = urllib.request.Request(url, headers={"Authorization": "Bearer " + self.token, "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "ouroboros-o11y"})
        with urllib.request.urlopen(req, timeout=20) as response:
            return json.load(response), response.headers.get("Link", "")

    def pages(self, path, **params):
        for page in range(1, 101):
            data, links = self.get(path, per_page=100, page=page, **params)
            yield from data
            if 'rel="next"' not in links:
                return
        raise RuntimeError("pagination limit reached; snapshot incomplete")

    def repos(self, owner):
        return [r for r in self.pages("/user/repos", affiliation="owner", visibility="all") if r["owner"]["login"].lower() == owner.lower()]

def collect_repo(api, repo, policy, now):
    name = repo["full_name"]
    path = "/repos/" + name
    configured = policy.get(name, "active")
    settings = configured if isinstance(configured, dict) else {"state": configured}
    state = "archived" if repo["archived"] else settings.get("state", "active")
    base = {"repo": name, "url": repo["html_url"], "state": state, "collected_at": now}
    if state == "archived":
        return base
    # Empty repositories have no commit history; do not invent a last commit.
    if repo.get("size", 0) == 0:
        try:
            commits, _ = api.get(path + "/commits", sha=repo["default_branch"], per_page=30)
        except urllib.error.HTTPError as exc:
            if exc.code != 409:
                raise
            commits = []
    else:
        commits, _ = api.get(path + "/commits", sha=repo["default_branch"], per_page=30)
    latest = commits[0] if commits else None
    significant = next((c for c in commits if meaningful(c)), None)
    issues = list(api.pages(path + "/issues", state="open")) if repo.get("has_issues", True) else []
    prs = list(api.pages(path + "/pulls", state="open"))
    backlog = [i for i in issues if "pull_request" not in i]
    age = lambda c: max(0, (now - stamp(c["commit"]["committer"]["date"]))/DAY) if c else None
    stale = sum(now - stamp(pr["updated_at"]) >= 7*DAY for pr in prs)
    details = care_details(age(significant), len(backlog), stale, state, settings.get("target_days", 30))
    return dict(base, last_commit=(latest["commit"]["message"].splitlines() or [""])[0] if latest else None,
                commit_url=latest["html_url"] if latest else None, sha=latest["sha"] if latest else None,
                commit_age_days=age(latest), meaningful_age_days=age(significant),
                issues=len(backlog), oldest_issue_days=max((max(0, (now-stamp(i["created_at"]))/DAY) for i in backlog), default=0),
                prs=len(prs), stale_prs=stale, care=details["score"] if details else None, care_details=details)

class Store:
    def __init__(self, path):
        self.path = path
        with sqlite3.connect(path) as db:
            db.execute("CREATE TABLE IF NOT EXISTS snapshot (repo TEXT PRIMARY KEY, payload TEXT NOT NULL)")
    def save(self, row):
        with sqlite3.connect(self.path) as db:
            db.execute("INSERT OR REPLACE INTO snapshot VALUES (?, ?)", (row["repo"], json.dumps(row)))
    def rows(self):
        with sqlite3.connect(self.path) as db:
            return [json.loads(r[0]) for r in db.execute("SELECT payload FROM snapshot ORDER BY repo")]
    def prune(self, owner, live):
        with sqlite3.connect(self.path) as db:
            for (repo,) in db.execute("SELECT repo FROM snapshot").fetchall():
                if repo.split("/")[0].lower() == owner.lower() and repo not in live:
                    db.execute("DELETE FROM snapshot WHERE repo=?", (repo,))

def refresh(config, store):
    now = time.time()
    for owner, env in config["accounts"].items():
        token = os.environ.get(env)
        if not token:
            print("missing credential for", owner, flush=True)
            continue
        api = GitHub(token)
        try:
            repos = api.repos(owner)
        except Exception as exc:
            print("discovery failed", owner, type(exc).__name__, flush=True)
            continue
        for repo in repos:
            try:
                row = collect_repo(api, repo, config.get("policy", {}), now)
                store.save(row)
                if config.get("publish_commit_events", False):
                    try:
                        publish_commit(row)
                    except Exception as exc:
                        print("commit event failed", type(exc).__name__, flush=True)
            except Exception as exc:
                print("collection failed", repo["full_name"], type(exc).__name__, flush=True)
        store.prune(owner, {r["full_name"] for r in repos})

def metrics(rows, now, max_age=3600):
    lines = []
    def emit(key, labels, value):
        if value is not None:
            lines.append("ouroboros_" + key + labels + " " + str(value))
    for r in rows:
        label = '{repo=' + json.dumps(r["repo"], ensure_ascii=False) + '}'
        elapsed = max(0, now-r["collected_at"])
        emit("snapshot_age_seconds", label, elapsed)
        emit("snapshot_fresh", label, int(elapsed <= max_age))
        # Old snapshots must not drive the current care ranking.
        if elapsed > max_age or r["state"] == "archived":
            continue
        for source, target in {"care":"care_deficit","commit_age_days":"commit_age_days","meaningful_age_days":"meaningful_age_days","issues":"open_issues","oldest_issue_days":"oldest_issue_days","prs":"open_prs","stale_prs":"stale_prs"}.items():
            emit(target, label, r.get(source))
        for factor, value in (r.get("care_details") or {}).get("factors", {}).items():
            emit("care_factor", label[:-1] + ",factor=" + json.dumps(factor) + "}", value)
    return "\n".join(lines) + "\n"

def html_report(rows, now, max_age):
    esc = lambda value: html.escape(str(value if value is not None else "—"), quote=True)
    rows = sorted(rows, key=lambda r: -(r.get("care") or 0))
    body = []
    for r in rows:
        fresh = now-r["collected_at"] <= max_age
        url = esc(r.get("commit_url") or r["url"])
        vals = [r["repo"], r["state"], "fresh" if fresh else "STALE", r.get("care") if fresh else None, (r.get("care_details") or {}).get("reason") if fresh else None, r.get("issues"), r.get("prs"), r.get("commit_age_days")]
        body.append("<tr>" + "".join("<td>"+esc(v)+"</td>" for v in vals) + '<td><a href="'+url+'">'+esc(r.get("last_commit"))+'</a></td></tr>')
    return '<!doctype html><meta charset="utf-8"><title>Ouroboros-o11y</title><style>body{font:16px system-ui;background:#16191f;color:#eee;padding:24px}table{border-collapse:collapse;width:100%}td,th{padding:10px;border-bottom:1px solid #444;text-align:left}a{color:#9ad}</style><h1>Repository care</h1><table><tr>'+''.join('<th>'+h+'</th>' for h in ["Repository","State","Data","Care","Main reason","Issues","PRs","Commit age (d)","Last commit"])+'</tr>'+''.join(body)+'</table>'

def main():
    with open(os.getenv("OUROBOROS_CONFIG", "config.json")) as f:
        config = json.load(f)
    interval = max(300, int(config.get("interval_seconds", 1800)))
    max_age = interval*2
    store = Store(os.getenv("OUROBOROS_DB", "ouroboros.sqlite3"))
    def loop():
        while True:
            try:
                refresh(config, store)
            except Exception as exc:
                print("refresh failed", type(exc).__name__, flush=True)
            time.sleep(interval)
    threading.Thread(target=loop, daemon=True).start()
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            rows = store.rows()
            now = time.time()
            if self.path == "/metrics":
                data, mime = metrics(rows, now, max_age), "text/plain; version=0.0.4"
            elif self.path == "/repos.json":
                data, mime = json.dumps(rows), "application/json"
            elif self.path == "/":
                data, mime = html_report(rows, now, max_age), "text/html; charset=utf-8"
            else:
                self.send_error(404)
                return
            payload = data.encode()
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(payload)
    ThreadingHTTPServer((os.getenv("OUROBOROS_BIND", "127.0.0.1"), 9109), Handler).serve_forever()

if __name__ == "__main__":
    main()
