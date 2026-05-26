import json
import os
import sys

from config import load_config
from diff import fetch_and_preprocess_diff
from prompt import build_prompt
from llm import call_llm
from comment import post_comment
from tests import run_tests


def main():
    token = os.environ["GITHUB_TOKEN"]
    repo_name = os.environ["GITHUB_REPOSITORY"]
    event_path = os.environ["GITHUB_EVENT_PATH"]
    run_tests_flag = os.environ.get("RUN_TESTS", "false").lower() == "true"

    with open(event_path) as f:
        event = json.load(f)

    pr_number = event["pull_request"]["number"]

    config = load_config("enforcer.yml")
    diff = fetch_and_preprocess_diff(token, repo_name, pr_number, config)

    test_context = None
    if run_tests_flag and config.get("test_runner", {}).get("enabled"):
        test_context = run_tests(config["test_runner"], diff)

    system_prompt, user_prompt = build_prompt(config, diff, test_context)
    result = call_llm(system_prompt, user_prompt)
    post_comment(token, repo_name, pr_number, result, config, test_context)

    verdict = result.get("verdict", "pass")
    block_on = config.get("org", {}).get("block_merge_on", "critical")

    if (block_on == "critical" and verdict == "block") or \
       (block_on == "warn" and verdict in ("warn", "block")):
        print(f"Enforcer verdict: {verdict} — failing check.")
        sys.exit(1)

    print(f"Enforcer verdict: {verdict} — check passed.")


if __name__ == "__main__":
    main()
