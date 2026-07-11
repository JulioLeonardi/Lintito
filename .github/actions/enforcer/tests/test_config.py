import pytest
import yaml

from config import load_config, parse_config


def _write_config(tmp_path, data):
    path = tmp_path / "enforcer.yml"
    path.write_text(yaml.safe_dump(data))
    return str(path)


def _valid_org():
    return {
        "require_test_for_new_functions": True,
        "require_test_for_modified_public_api": True,
        "block_merge_on": "critical",
    }


def test_load_valid_config(tmp_path):
    path = _write_config(tmp_path, {"version": 1, "org": _valid_org()})
    config = load_config(path)
    assert config["org"]["block_merge_on"] == "critical"


def test_missing_org_key_raises(tmp_path):
    org = _valid_org()
    del org["block_merge_on"]
    path = _write_config(tmp_path, {"org": org})
    with pytest.raises(ValueError, match="missing required org keys"):
        load_config(path)


def test_missing_org_block_entirely_raises(tmp_path):
    path = _write_config(tmp_path, {"version": 1})
    with pytest.raises(ValueError, match="missing required org keys"):
        load_config(path)


@pytest.mark.parametrize("block_on", ["critical", "warn", "never"])
def test_valid_block_on_values(tmp_path, block_on):
    org = _valid_org()
    org["block_merge_on"] = block_on
    path = _write_config(tmp_path, {"org": org})
    assert load_config(path)["org"]["block_merge_on"] == block_on


def test_invalid_block_on_raises(tmp_path):
    org = _valid_org()
    org["block_merge_on"] = "sometimes"
    path = _write_config(tmp_path, {"org": org})
    with pytest.raises(ValueError, match="block_merge_on must be one of"):
        load_config(path)


def test_parse_config_validates_from_string():
    # The webhook worker feeds enforcer.yml text straight from the GitHub API.
    config = parse_config(yaml.safe_dump({"org": _valid_org()}))
    assert config["org"]["block_merge_on"] == "critical"

    with pytest.raises(ValueError, match="missing required org keys"):
        parse_config(yaml.safe_dump({"version": 1}))
