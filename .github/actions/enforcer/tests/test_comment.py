import types

import comment
from comment import _format_comment, post_comment


def test_verdict_and_summary_rendered():
    result = {"verdict": "block", "summary": "Missing tests.", "issues": []}
    out = _format_comment(result, None)
    assert "🚫 Block" in out
    assert "Missing tests." in out


def test_issues_table_rendered():
    result = {
        "verdict": "warn",
        "summary": "s",
        "issues": [
            {"severity": "critical", "file": "a.kt", "line": 42, "message": "no test"},
        ],
    }
    out = _format_comment(result, None)
    assert "### Issues" in out
    assert "🔴 Critical" in out
    assert "`a.kt`" in out
    assert "42" in out
    assert "no test" in out


def test_no_issues_table_when_empty():
    out = _format_comment({"verdict": "pass", "summary": "s", "issues": []}, None)
    assert "### Issues" not in out


def test_tier2_block_rendered_with_test_context():
    test_context = {
        "passed": 47,
        "failed": 2,
        "failing_tests": ["UserRepoTest.fetchUser"],
        "test_to_files": {"UserRepoTest.fetchUser": ["UserRepo.kt"]},
    }
    out = _format_comment({"verdict": "pass", "summary": "s", "issues": []}, test_context)
    assert "Tier 2: Test results" in out
    assert "47 passed / 2 failed" in out
    assert "`UserRepoTest.fetchUser`" in out
    assert "`UserRepo.kt`" in out


def test_no_tier2_block_when_context_none():
    out = _format_comment({"verdict": "pass", "summary": "s", "issues": []}, None)
    assert "Tier 2" not in out


def test_post_comment_posts_formatted_body(monkeypatch):
    posted = {}

    class _FakePR:
        def create_issue_comment(self, body):
            posted["body"] = body

    class _FakeRepo:
        def get_pull(self, number):
            return _FakePR()

    fake_g = types.SimpleNamespace(get_repo=lambda name: _FakeRepo())
    monkeypatch.setattr(comment, "Github", lambda token: fake_g)

    result = {"verdict": "pass", "summary": "all good", "issues": []}
    post_comment("token", "org/repo", 5, result, {}, None)

    assert "all good" in posted["body"]
    assert "Code Review Enforcer" in posted["body"]
