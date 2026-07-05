import types

import llm
from llm import _parse_response, call_llm, _FALLBACK


def test_parse_plain_json():
    result = _parse_response('{"verdict": "pass", "issues": []}')
    assert result["verdict"] == "pass"


def test_parse_strips_fenced_json():
    text = '```json\n{"verdict": "block"}\n```'
    assert _parse_response(text)["verdict"] == "block"


def test_parse_strips_fence_without_closing_line():
    text = '```\n{"verdict": "warn"}'
    assert _parse_response(text)["verdict"] == "warn"


def test_parse_malformed_returns_fallback():
    assert _parse_response("not json at all") == _FALLBACK


def _fake_completion_returning(content):
    def _completion(**kwargs):
        message = types.SimpleNamespace(content=content)
        choice = types.SimpleNamespace(message=message)
        return types.SimpleNamespace(choices=[choice])
    return _completion


def test_call_llm_parses_model_output(monkeypatch):
    monkeypatch.setenv("LITELLM_BASE_URL", "http://localhost:1234")
    fake_litellm = types.SimpleNamespace(
        completion=_fake_completion_returning('  {"verdict": "warn"}  ')
    )
    monkeypatch.setattr(llm, "litellm", fake_litellm)

    result = call_llm("system", "user")

    assert result["verdict"] == "warn"


def test_call_llm_passes_model_and_base_url(monkeypatch):
    monkeypatch.setenv("LITELLM_BASE_URL", "http://host:9999")
    monkeypatch.setenv("LITELLM_MODEL", "openai/custom")
    captured = {}

    def _completion(**kwargs):
        captured.update(kwargs)
        message = types.SimpleNamespace(content='{"verdict": "pass"}')
        return types.SimpleNamespace(choices=[types.SimpleNamespace(message=message)])

    monkeypatch.setattr(llm, "litellm", types.SimpleNamespace(completion=_completion))

    call_llm("sys", "usr")

    assert captured["model"] == "openai/custom"
    assert captured["api_base"] == "http://host:9999"
    assert captured["messages"][0]["role"] == "system"
