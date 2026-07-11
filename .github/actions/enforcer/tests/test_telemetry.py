import sqlite3

import telemetry


def _result(verdict="block", issues=None):
    return {"verdict": verdict, "summary": "s", "issues": issues or []}


def _rows(db):
    conn = sqlite3.connect(str(db))
    try:
        return conn.execute("SELECT verdict FROM enforcement_runs").fetchall()
    finally:
        conn.close()


def test_build_record_counts_severities_and_omits_author():
    result = _result(issues=[
        {"severity": "critical"},
        {"severity": "warning"},
        {"severity": "warning"},
        {"severity": "suggestion"},
        {"severity": "bogus"},        # unknown severity: counted in total, not per-bucket
    ])
    rec = telemetry.build_record("org/repo", 7, "abc", result, tests_ran=False)

    assert rec["issue_count"] == 5
    assert (rec["critical_count"], rec["warning_count"], rec["suggestion_count"]) == (1, 2, 1)
    assert rec["verdict"] == "block"
    assert rec["repo"] == "org/repo"
    # The whole point: nothing that identifies who wrote the code.
    assert not any(k in rec for k in ("author", "login", "email", "committer", "reviewer"))


def test_new_commit_adds_row_same_commit_upserts(monkeypatch, tmp_path):
    db = tmp_path / "t.db"
    monkeypatch.setenv("ENFORCER_TELEMETRY_DB", str(db))

    telemetry.emit(telemetry.build_record("org/repo", 7, "sha1", _result("block"), tests_ran=False))
    telemetry.emit(telemetry.build_record("org/repo", 7, "sha1", _result("warn"), tests_ran=False))

    rows = _rows(db)
    assert len(rows) == 1            # same (repo, pr, sha) upserts, not double-counted
    assert rows[0][0] == "warn"      # ...and reflects the latest run for that commit

    telemetry.emit(telemetry.build_record("org/repo", 7, "sha2", _result("pass"), tests_ran=False))
    assert len(_rows(db)) == 2       # a new commit is a new row (block -> warn -> pass trajectory)


def test_emit_is_best_effort(monkeypatch, capsys):
    def boom(record):
        raise RuntimeError("db down")

    monkeypatch.setattr(telemetry, "_write", boom)
    telemetry.emit({"repo": "x"})    # must not raise even though the write fails

    assert "telemetry emit failed" in capsys.readouterr().out
