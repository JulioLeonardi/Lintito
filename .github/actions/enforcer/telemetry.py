"""Best-effort enforcement-health telemetry.

Emits one record per review for the aggregate org/repo health dashboard. A
record describes the *code change and the tool's verdict* — pass/warn/block
rate, issue counts by severity — never the author. Author identity (login,
email, committer, reviewer) is deliberately never collected: the store must
not be turnable into a per-developer leaderboard. See CLAUDE.md and the
project decision on no contributor surveillance.

Emit is best-effort: a telemetry failure must never abort a review, mirroring
the degrade-to-empty behaviour of the repo tree fetch in diff.py.

Sink selection: set DATABASE_URL to a postgres:// DSN to write to Postgres (the
deployment store; needs psycopg). Otherwise it falls back to a local SQLite
file at ENFORCER_TELEMETRY_DB — fine for tests and local runs. Writing to
Postgres from the per-repo action means distributing DB creds to every repo, so
prefer emitting from the central worker; the lazy psycopg import keeps the
SQLite/local path dependency-free.

Phase-2 TODOs (intentionally NOT captured yet):
  - rule attribution ("most-tripped rules"): needs a stable rule id in
    enforcer.yml + a "rule" field in the LLM output schema (llm.py/prompt.py).
    The issues currently carry only severity/file/line/message.
  - override / false-positive rate: needs a merged/closed webhook to detect
    "verdict=block but merged anyway" — the highest-value trust signal.
"""
import os
import re
import sqlite3
from datetime import datetime, timezone

_DEFAULT_DB = "enforcer_telemetry.db"

_CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS enforcement_runs (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    repo             TEXT    NOT NULL,
    pr_number        INTEGER NOT NULL,
    head_sha         TEXT    NOT NULL,
    reviewed_at      TEXT    NOT NULL,
    verdict          TEXT    NOT NULL,
    issue_count      INTEGER NOT NULL,
    critical_count   INTEGER NOT NULL,
    warning_count    INTEGER NOT NULL,
    suggestion_count INTEGER NOT NULL,
    model            TEXT,
    tests_ran        INTEGER NOT NULL DEFAULT 0,
    enforcer_version TEXT,
    UNIQUE (repo, pr_number, head_sha)
)
"""

_UPSERT = """
INSERT INTO enforcement_runs
    (repo, pr_number, head_sha, reviewed_at, verdict, issue_count,
     critical_count, warning_count, suggestion_count, model, tests_ran,
     enforcer_version)
VALUES
    (:repo, :pr_number, :head_sha, :reviewed_at, :verdict, :issue_count,
     :critical_count, :warning_count, :suggestion_count, :model, :tests_ran,
     :enforcer_version)
ON CONFLICT (repo, pr_number, head_sha) DO UPDATE SET
    reviewed_at      = excluded.reviewed_at,
    verdict          = excluded.verdict,
    issue_count      = excluded.issue_count,
    critical_count   = excluded.critical_count,
    warning_count    = excluded.warning_count,
    suggestion_count = excluded.suggestion_count,
    model            = excluded.model,
    tests_ran        = excluded.tests_ran,
    enforcer_version = excluded.enforcer_version
"""

# Postgres variants. The upsert is portable (ON CONFLICT ... excluded works in
# both); only the SERIAL id and the :name -> %(name)s placeholders differ.
_CREATE_TABLE_PG = _CREATE_TABLE.replace(
    "id               INTEGER PRIMARY KEY AUTOINCREMENT",
    "id               BIGSERIAL PRIMARY KEY",
)
_UPSERT_PG = re.sub(r":(\w+)", r"%(\1)s", _UPSERT)

_SEVERITIES = ("critical", "warning", "suggestion")


def build_record(repo_name: str, pr_number: int, head_sha: str, result: dict, tests_ran: bool) -> dict:
    """Shape a verdict into a telemetry row. Deliberately carries no author."""
    issues = result.get("issues", [])
    counts = _severity_counts(issues)
    return {
        "repo": repo_name,
        "pr_number": pr_number,
        "head_sha": head_sha,
        "reviewed_at": datetime.now(timezone.utc).isoformat(),
        "verdict": result.get("verdict", "pass"),
        "issue_count": len(issues),
        "critical_count": counts["critical"],
        "warning_count": counts["warning"],
        "suggestion_count": counts["suggestion"],
        "model": os.environ.get("LITELLM_MODEL"),
        "tests_ran": tests_ran,
        "enforcer_version": os.environ.get("ENFORCER_VERSION"),
    }


def emit(record: dict) -> None:
    try:
        _write(record)
    except Exception as e:
        print(f"Warning: telemetry emit failed ({e}); continuing.")


def _severity_counts(issues: list[dict]) -> dict:
    counts = {s: 0 for s in _SEVERITIES}
    for issue in issues:
        sev = issue.get("severity")
        if sev in counts:
            counts[sev] += 1
    return counts


def _write(record: dict) -> None:
    params = {**record, "tests_ran": int(bool(record["tests_ran"]))}
    dsn = os.environ.get("DATABASE_URL")
    if dsn and dsn.startswith(("postgres://", "postgresql://")):
        _write_postgres(dsn, params)
    else:
        _write_sqlite(params)


def _write_sqlite(params: dict) -> None:
    conn = sqlite3.connect(os.environ.get("ENFORCER_TELEMETRY_DB", _DEFAULT_DB))
    try:
        conn.execute(_CREATE_TABLE)
        conn.execute(_UPSERT, params)
        conn.commit()
    finally:
        conn.close()


def _write_postgres(dsn: str, params: dict) -> None:
    # Lazy import: the SQLite/local path and the action image need no psycopg.
    import psycopg

    with psycopg.connect(dsn) as conn:      # commits on clean context exit
        conn.execute(_CREATE_TABLE_PG)
        conn.execute(_UPSERT_PG, params)
