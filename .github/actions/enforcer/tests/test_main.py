import json

import pytest

import main


def _setup_pipeline(monkeypatch, tmp_path, verdict, block_on, run_tests=False):
    """Wire up env + mock every pipeline stage, driving verdict/block_on."""
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"pull_request": {"number": 7}}))

    monkeypatch.setenv("GITHUB_TOKEN", "t")
    monkeypatch.setenv("GITHUB_REPOSITORY", "org/repo")
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(event))
    monkeypatch.setenv("RUN_TESTS", "true" if run_tests else "false")

    config = {"org": {"block_merge_on": block_on}, "test_runner": {"enabled": run_tests}}
    monkeypatch.setattr(main, "load_config", lambda path: config)
    monkeypatch.setattr(main, "fetch_and_preprocess_diff", lambda *a, **k: {"sections": []})
    monkeypatch.setattr(main, "build_prompt", lambda *a, **k: ("sys", "usr"))
    monkeypatch.setattr(main, "call_llm", lambda *a, **k: {"verdict": verdict})
    posted = {}
    monkeypatch.setattr(main, "post_comment", lambda *a, **k: posted.setdefault("called", True))
    monkeypatch.setattr(main, "run_tests", lambda *a, **k: {"passed": 1, "failed": 0})
    monkeypatch.setattr(main, "emit", lambda *a, **k: None)
    return posted


@pytest.mark.parametrize("block_on,verdict,should_block", [
    ("critical", "block", True),
    ("critical", "warn", False),
    ("critical", "pass", False),
    ("warn", "warn", True),
    ("warn", "block", True),
    ("warn", "pass", False),
    ("never", "block", False),
    ("never", "warn", False),
])
def test_merge_block_exit_code(monkeypatch, tmp_path, block_on, verdict, should_block):
    _setup_pipeline(monkeypatch, tmp_path, verdict, block_on)

    if should_block:
        with pytest.raises(SystemExit) as exc:
            main.main()
        assert exc.value.code == 1
    else:
        main.main()  # returns normally (exit 0)


def test_comment_is_always_posted(monkeypatch, tmp_path):
    posted = _setup_pipeline(monkeypatch, tmp_path, verdict="block", block_on="never")
    main.main()
    assert posted.get("called") is True


def test_run_tests_invoked_only_when_enabled(monkeypatch, tmp_path):
    called = {"count": 0}
    _setup_pipeline(monkeypatch, tmp_path, verdict="pass", block_on="never", run_tests=True)
    monkeypatch.setattr(main, "run_tests", lambda *a, **k: called.__setitem__("count", called["count"] + 1) or {})
    main.main()
    assert called["count"] == 1
