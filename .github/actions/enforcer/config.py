import yaml

_REQUIRED_ORG_KEYS = {"require_test_for_new_functions", "require_test_for_modified_public_api", "block_merge_on"}
_VALID_BLOCK_ON = {"critical", "warn", "never"}


def load_config(path: str) -> dict:
    with open(path) as f:
        return parse_config(f.read())


def parse_config(text: str) -> dict:
    """Validate a config from raw YAML text — used by the webhook worker, which
    reads enforcer.yml from the GitHub API rather than the filesystem."""
    config = yaml.safe_load(text)
    _validate(config)
    return config


def _validate(config: dict) -> None:
    org = config.get("org", {})
    missing = _REQUIRED_ORG_KEYS - org.keys()
    if missing:
        raise ValueError(f"enforcer.yml missing required org keys: {missing}")

    block_on = org.get("block_merge_on")
    if block_on not in _VALID_BLOCK_ON:
        raise ValueError(f"block_merge_on must be one of {_VALID_BLOCK_ON} — got: {block_on!r}")
