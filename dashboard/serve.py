"""Read-only HTTP surface for the enforcement-health dashboard.

    # local, against a SQLite smoke DB:
    ENFORCER_TELEMETRY_DB=smoke.db uvicorn serve:app --reload
    # deployment, against Postgres:
    DATABASE_URL=postgresql://... uvicorn serve:app

Endpoints return the queries.py aggregates as JSON; `/` serves a minimal page
(tiles + tables — no chart lib, no external assets). A polished charted version
is a follow-up. A fresh connection per request is fine at this volume; add a
pool when the store is busy. Everything here is org-internal — put it behind
SSO / basic-auth before exposing it, even for a test.
"""
from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from queries import connect, repos_by_block_rate, summary, verdict_trend_by_day

app = FastAPI(title="Lintito enforcement-health dashboard")


@app.get("/api/summary")
def api_summary(repo: str | None = None):
    store = connect()
    try:
        return summary(store, repo=repo)
    finally:
        store.close()


@app.get("/api/trend")
def api_trend(repo: str | None = None):
    store = connect()
    try:
        return verdict_trend_by_day(store, repo=repo)
    finally:
        store.close()


@app.get("/api/repos")
def api_repos():
    store = connect()
    try:
        return repos_by_block_rate(store)
    finally:
        store.close()


@app.get("/", response_class=HTMLResponse)
def index():
    return _PAGE


_PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Enforcement health</title>
<style>
  :root { color-scheme: light dark; }
  body { font: 15px/1.5 system-ui, sans-serif; margin: 2rem; max-width: 900px; }
  h1 { font-size: 1.3rem; }
  .tiles { display: flex; flex-wrap: wrap; gap: 1rem; margin: 1rem 0 2rem; }
  .tile { flex: 1 1 8rem; padding: 1rem; border: 1px solid gray; border-radius: 8px; }
  .tile .n { font-size: 1.8rem; font-weight: 700; }
  .tile .l { opacity: .7; font-size: .85rem; }
  table { border-collapse: collapse; width: 100%; margin-bottom: 2rem; }
  th, td { text-align: left; padding: .4rem .6rem; border-bottom: 1px solid gray; }
  td.num { text-align: right; font-variant-numeric: tabular-nums; }
  .muted { opacity: .6; }
</style>
</head>
<body>
<h1>Enforcement health <span class="muted" id="scope"></span></h1>
<div class="tiles" id="tiles"></div>
<h2>Repos by block rate</h2>
<table id="repos"><thead><tr><th>Repo</th><th class="num">PRs</th>
  <th class="num">Blocked</th><th class="num">Block rate</th></tr></thead><tbody></tbody></table>
<h2>Daily verdicts</h2>
<table id="trend"><thead><tr><th>Day</th><th class="num">Pass</th>
  <th class="num">Warn</th><th class="num">Block</th></tr></thead><tbody></tbody></table>
<script>
const pct = x => (x * 100).toFixed(1) + '%';
async function j(u){ const r = await fetch(u); return r.json(); }
function rows(sel, data, cells){
  document.querySelector(sel + ' tbody').innerHTML =
    data.map(d => '<tr>' + cells(d).map(c => `<td class="${c[1]||''}">${c[0]}</td>`).join('') + '</tr>').join('');
}
(async () => {
  const s = await j('./api/summary');
  document.getElementById('tiles').innerHTML = [
    ['Pass rate', pct(s.pass_rate)], ['Block rate', pct(s.block_rate)],
    ['PRs', s.prs], ['Repos', s.repos], ['Avg issues/run', s.avg_issues_per_run],
  ].map(([l, n]) => `<div class="tile"><div class="n">${n}</div><div class="l">${l}</div></div>`).join('');

  rows('#repos', await j('./api/repos'), d => [[d.repo], [d.prs, 'num'], [d.blocked, 'num'], [pct(d.block_rate), 'num']]);
  rows('#trend', await j('./api/trend'), d => [[d.day], [d.pass, 'num'], [d.warn, 'num'], [d.block, 'num']]);
})();
</script>
</body>
</html>"""
