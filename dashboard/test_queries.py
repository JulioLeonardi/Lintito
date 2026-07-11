import sqlite3

import queries

# Mirrors the columns of telemetry.enforcement_runs. Kept minimal — only what
# the read queries touch — so the test seeds rows without importing the enforcer.
_SCHEMA = """
CREATE TABLE enforcement_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    repo TEXT, pr_number INTEGER, head_sha TEXT, reviewed_at TEXT, verdict TEXT,
    issue_count INTEGER, critical_count INTEGER, warning_count INTEGER,
    suggestion_count INTEGER, model TEXT, tests_ran INTEGER, enforcer_version TEXT
)
"""

# repo,    pr, sha,  reviewed_at,                 verdict, issue, crit, warn, sugg
_ROWS = [
    ("org/a", 1, "s1", "2026-07-01T10:00:00+00:00", "block", 2, 1, 1, 0),
    ("org/a", 1, "s2", "2026-07-02T10:00:00+00:00", "pass",  0, 0, 0, 0),  # pr1 fixed
    ("org/a", 2, "s1", "2026-07-02T11:00:00+00:00", "warn",  1, 0, 1, 0),
    ("org/b", 1, "s1", "2026-07-01T09:00:00+00:00", "block", 3, 2, 1, 0),
]


def _seed(tmp_path):
    db = tmp_path / "t.db"
    conn = sqlite3.connect(str(db))
    conn.execute(_SCHEMA)
    conn.executemany(
        "INSERT INTO enforcement_runs "
        "(repo, pr_number, head_sha, reviewed_at, verdict, issue_count, "
        " critical_count, warning_count, suggestion_count) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        _ROWS,
    )
    conn.commit()
    conn.close()
    return queries.connect(str(db))


def test_summary_uses_latest_verdict_per_pr(tmp_path):
    s = queries.summary(_seed(tmp_path))

    assert s["prs"] == 3            # 3 distinct PRs...
    assert s["runs"] == 4           # ...across 4 runs (org/a pr1 reviewed twice)
    assert s["repos"] == 2
    # org/a pr1's latest is pass, not its earlier block — trajectory counts as healthy.
    assert s["verdict_counts"] == {"pass": 1, "warn": 1, "block": 1}
    assert s["block_rate"] == round(1 / 3, 3)
    assert s["issues_by_severity"] == {"critical": 3, "warning": 3, "suggestion": 0}


def test_repos_by_block_rate_ranks_friction(tmp_path):
    rows = queries.repos_by_block_rate(_seed(tmp_path))
    by_repo = {r["repo"]: r for r in rows}

    assert by_repo["org/b"]["block_rate"] == 1.0   # only PR still blocked
    assert by_repo["org/a"]["block_rate"] == 0.0   # pass + warn, none blocked
    assert rows[0]["repo"] == "org/b"              # highest block rate first


def test_verdict_trend_by_day_counts_runs(tmp_path):
    trend = {r["day"]: r for r in queries.verdict_trend_by_day(_seed(tmp_path))}

    assert trend["2026-07-01"]["block"] == 2       # org/a pr1 s1 + org/b pr1
    assert trend["2026-07-02"]["pass"] == 1
    assert trend["2026-07-02"]["warn"] == 1
