"""Aggregate read layer for the enforcement-health dashboard.

Pure, read-only queries over the `enforcement_runs` table that the enforcer's
telemetry.py writes. Every metric is repo/org-level: there is deliberately no
author column to GROUP BY, so this layer cannot become a per-developer
leaderboard (see the no-contributor-surveillance decision). Functions return
plain JSON-serializable dicts/lists, so any serving layer — FastAPI, a CLI, a
notebook — can expose them unchanged.

This is a *separate deployable* from the one-shot enforcer action; it only
needs read access to the same telemetry store (SQLite locally, Postgres in a
deployment — see store.py). SQL is kept portable across both: substr() date
buckets, CASE-sum counts, and rates computed in Python (so no numeric/Decimal
JSON surprises from Postgres ROUND).
"""
from store import connect  # re-exported so callers can do `from queries import connect`

# One row per PR = its most recent verdict, so a PR that opened "block" and
# ended "pass" counts as healthy. Backs every current-health metric below.
_LATEST_PER_PR = """
WITH latest AS (
    SELECT *, ROW_NUMBER() OVER (
        PARTITION BY repo, pr_number ORDER BY reviewed_at DESC, id DESC
    ) AS rn
    FROM enforcement_runs
    WHERE (:repo IS NULL OR repo = :repo)
      AND (:since IS NULL OR reviewed_at >= :since)
)
"""

_BLOCK = "SUM(CASE WHEN verdict = 'block' THEN 1 ELSE 0 END)"


def summary(store, repo=None, since=None) -> dict:
    """Headline tiles: PR/run/repo counts, verdict mix (latest-per-PR), issues."""
    params = {"repo": repo, "since": since}

    by_verdict = {"pass": 0, "warn": 0, "block": 0}
    for row in store.execute(
        _LATEST_PER_PR + "SELECT verdict, COUNT(*) AS n FROM latest WHERE rn = 1 GROUP BY verdict",
        params,
    ).fetchall():
        by_verdict[row["verdict"]] = row["n"]
    prs = sum(by_verdict.values())

    totals = store.execute("""
        SELECT COUNT(*)                    AS runs,
               COUNT(DISTINCT repo)        AS repos,
               AVG(issue_count)            AS avg_issues,
               COALESCE(SUM(critical_count), 0)   AS critical,
               COALESCE(SUM(warning_count), 0)    AS warning,
               COALESCE(SUM(suggestion_count), 0) AS suggestion
        FROM enforcement_runs
        WHERE (:repo IS NULL OR repo = :repo)
          AND (:since IS NULL OR reviewed_at >= :since)
    """, params).fetchone()

    return {
        "prs": prs,
        "runs": totals["runs"],
        "repos": totals["repos"],
        "verdict_counts": by_verdict,
        "block_rate": round(by_verdict["block"] / prs, 3) if prs else 0.0,
        "pass_rate": round(by_verdict["pass"] / prs, 3) if prs else 0.0,
        "avg_issues_per_run": round(float(totals["avg_issues"] or 0.0), 2),
        "issues_by_severity": {
            "critical": totals["critical"],
            "warning": totals["warning"],
            "suggestion": totals["suggestion"],
        },
    }


def verdict_trend_by_day(store, repo=None) -> list:
    """Time series for the trend chart: per-day pass/warn/block run counts."""
    rows = store.execute("""
        SELECT substr(reviewed_at, 1, 10) AS day,
               SUM(CASE WHEN verdict = 'pass'  THEN 1 ELSE 0 END) AS pass,
               SUM(CASE WHEN verdict = 'warn'  THEN 1 ELSE 0 END) AS warn,
               SUM(CASE WHEN verdict = 'block' THEN 1 ELSE 0 END) AS block,
               COUNT(*)                                           AS total
        FROM enforcement_runs
        WHERE (:repo IS NULL OR repo = :repo)
        GROUP BY day
        ORDER BY day
    """, {"repo": repo}).fetchall()
    return [dict(r) for r in rows]


def repos_by_block_rate(store, since=None) -> list:
    """Per-repo block rate (latest-per-PR): where teams hit the most friction."""
    rows = store.execute(_LATEST_PER_PR + f"""
        SELECT repo, COUNT(*) AS prs, {_BLOCK} AS blocked
        FROM latest WHERE rn = 1
        GROUP BY repo
    """, {"repo": None, "since": since}).fetchall()

    out = [
        {
            "repo": r["repo"],
            "prs": r["prs"],
            "blocked": r["blocked"],
            "block_rate": round(r["blocked"] / r["prs"], 3) if r["prs"] else 0.0,
        }
        for r in rows
    ]
    out.sort(key=lambda r: (-r["block_rate"], -r["prs"]))
    return out
