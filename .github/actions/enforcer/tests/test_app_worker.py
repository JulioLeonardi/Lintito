import hashlib
import hmac

import pytest

import app_worker


def _sign(secret, body):
    return "sha256=" + hmac.new(secret, body, hashlib.sha256).hexdigest()


def test_verify_signature():
    secret, body = b"s3cret", b'{"a":1}'
    assert app_worker.verify_signature(secret, body, _sign(secret, body))
    assert not app_worker.verify_signature(secret, body, _sign(b"wrong", body))
    assert not app_worker.verify_signature(secret, body, "")          # missing header
    assert not app_worker.verify_signature(secret, body, "md5=abc")   # wrong scheme


@pytest.mark.parametrize("event,action,ok", [
    ("pull_request", "opened", True),
    ("pull_request", "synchronize", True),
    ("pull_request", "ready_for_review", True),
    ("pull_request", "labeled", False),   # not a code change
    ("issues", "opened", False),
    ("push", None, False),
])
def test_is_reviewable_event(event, action, ok):
    assert app_worker.is_reviewable_event(event, {"action": action}) is ok


@pytest.mark.parametrize("block_on,verdict,expected", [
    ("critical", "block", "failure"),
    ("critical", "warn", "neutral"),
    ("critical", "pass", "success"),
    ("warn", "warn", "failure"),
    ("warn", "block", "failure"),
    ("warn", "pass", "success"),
    ("never", "block", "neutral"),   # surfaced but never blocks
    ("never", "pass", "success"),
])
def test_verdict_to_conclusion(block_on, verdict, expected):
    assert app_worker.verdict_to_conclusion(verdict, block_on) == expected


def _payload():
    return {
        "repository": {"full_name": "org/repo"},
        "pull_request": {"number": 7, "head": {"sha": "hsha"}, "base": {"sha": "bsha"}},
        "installation": {"id": 42},
    }


def _stub_github(monkeypatch):
    """Bypass every network boundary; return the check-run capture dict."""
    monkeypatch.setattr(app_worker, "mint_installation_token", lambda iid: "tok")
    monkeypatch.setattr(app_worker, "_get_repo", lambda token, name: object())
    captured = {}
    monkeypatch.setattr(app_worker, "create_check_run",
                        lambda repo, head, concl, title, summ: captured.update(
                            conclusion=concl, head_sha=head, title=title))
    return captured


def test_process_reports_verdict_as_check_run(monkeypatch):
    captured = _stub_github(monkeypatch)
    monkeypatch.setattr(app_worker, "fetch_config", lambda repo, base: {"org": {"block_merge_on": "critical"}})
    monkeypatch.setattr(app_worker, "run_enforcer", lambda *a, **k: {"verdict": "block", "summary": "s"})

    app_worker.process_pull_request(_payload())

    assert captured["conclusion"] == "failure"
    assert captured["head_sha"] == "hsha"


def test_process_reads_config_from_base_sha(monkeypatch):
    """Config must be pinned to the PR base, so a PR can't relax its own rules."""
    _stub_github(monkeypatch)
    seen = {}

    def _fetch(repo, base):
        seen["ref"] = base
        return {"org": {"block_merge_on": "never"}}

    monkeypatch.setattr(app_worker, "fetch_config", _fetch)
    monkeypatch.setattr(app_worker, "run_enforcer", lambda *a, **k: {"verdict": "pass"})
    app_worker.process_pull_request(_payload())
    assert seen["ref"] == "bsha"


def test_process_skips_unonboarded_repo(monkeypatch):
    _stub_github(monkeypatch)
    monkeypatch.setattr(app_worker, "fetch_config", lambda repo, base: None)

    def _boom(*a, **k):
        raise AssertionError("run_enforcer must not run when there is no enforcer.yml")

    monkeypatch.setattr(app_worker, "run_enforcer", _boom)
    calls = {"n": 0}
    monkeypatch.setattr(app_worker, "create_check_run",
                        lambda *a, **k: calls.__setitem__("n", calls["n"] + 1))

    app_worker.process_pull_request(_payload())
    assert calls["n"] == 0   # stays completely silent


def test_process_flags_invalid_config(monkeypatch):
    captured = _stub_github(monkeypatch)

    def _bad(repo, base):
        raise ValueError("enforcer.yml missing required org keys")

    monkeypatch.setattr(app_worker, "fetch_config", _bad)
    app_worker.process_pull_request(_payload())

    assert captured["conclusion"] == "action_required"
    assert "Invalid" in captured["title"]
