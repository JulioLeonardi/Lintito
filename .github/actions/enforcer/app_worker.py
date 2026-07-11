"""Path B: GitHub App webhook worker.

Runs the same enforcer core as the Actions entrypoint (main.run_enforcer), but
triggered by `pull_request` webhooks instead of a workflow. For each reviewable
PR it mints an installation token, reads enforcer.yml from the target repo
(pinned to the BASE sha, so a PR cannot weaken its own rules), runs the review,
and reports the verdict as a Check Run (replacing the action's sys.exit signal).

run_enforcer still posts the PR comment and emits telemetry, so pointing
DATABASE_URL at Postgres closes the loop into the health dashboard.

PyGithub app-auth imports are lazy so this module imports under the test stubs
and the pure helpers stay unit-testable without fastapi or live GitHub.
"""
import hashlib
import hmac
import os

from config import parse_config
from main import run_enforcer

_REVIEWABLE_ACTIONS = {"opened", "synchronize", "reopened", "ready_for_review"}
_CHECK_NAME = os.environ.get("CHECK_RUN_NAME", "Code Review Enforcer")


def verify_signature(secret: bytes, body: bytes, header: str) -> bool:
    """Constant-time check of GitHub's X-Hub-Signature-256 header."""
    if not header or not header.startswith("sha256="):
        return False
    expected = "sha256=" + hmac.new(secret, body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header)


def is_reviewable_event(event: str, payload: dict) -> bool:
    return event == "pull_request" and payload.get("action") in _REVIEWABLE_ACTIONS


def verdict_to_conclusion(verdict: str, block_on: str) -> str:
    """Mirror of main()'s block logic, expressed as a Check Run conclusion:
    blocking -> failure; non-blocking warn/block -> neutral; pass -> success."""
    blocking = (block_on == "critical" and verdict == "block") or \
               (block_on == "warn" and verdict in ("warn", "block"))
    if blocking:
        return "failure"
    if verdict in ("warn", "block"):
        return "neutral"
    return "success"


def mint_installation_token(installation_id: int) -> str:
    from github import Auth, GithubIntegration
    integration = GithubIntegration(auth=Auth.AppAuth(int(os.environ["GITHUB_APP_ID"]), _private_key()))
    return integration.get_access_token(installation_id).token


def _private_key() -> str:
    path = os.environ.get("GITHUB_APP_PRIVATE_KEY_PATH")
    if path:
        with open(path) as f:
            return f.read()
    # Env-stored PEM: tolerate the common \n-escaped single-line form.
    return os.environ["GITHUB_APP_PRIVATE_KEY"].replace("\\n", "\n")


def _get_repo(token: str, repo_name: str):
    from github import Github
    return Github(token).get_repo(repo_name)


def fetch_config(gh_repo, base_sha: str):
    """Read enforcer.yml at the PR base ref. Returns None if the repo hasn't
    onboarded (no such file)."""
    from github import GithubException
    try:
        contents = gh_repo.get_contents("enforcer.yml", ref=base_sha)
    except GithubException as e:
        if getattr(e, "status", None) == 404:
            return None
        raise
    return parse_config(contents.decoded_content.decode())


def create_check_run(gh_repo, head_sha: str, conclusion: str, title: str, summary: str) -> None:
    gh_repo.create_check_run(
        name=_CHECK_NAME,
        head_sha=head_sha,
        status="completed",
        conclusion=conclusion,
        output={"title": title, "summary": summary or ""},
    )


def process_pull_request(payload: dict) -> None:
    """Full per-PR pipeline. Runs in a background task after the webhook 200s."""
    repo_name = payload["repository"]["full_name"]
    pr = payload["pull_request"]
    pr_number = pr["number"]
    head_sha = pr["head"]["sha"]
    base_sha = pr["base"]["sha"]
    installation_id = payload["installation"]["id"]
    run_tests_flag = os.environ.get("RUN_TESTS", "false").lower() == "true"

    token = mint_installation_token(installation_id)
    gh_repo = _get_repo(token, repo_name)

    try:
        config = fetch_config(gh_repo, base_sha)
    except ValueError as e:
        create_check_run(gh_repo, head_sha, "action_required", "Invalid enforcer.yml", str(e))
        return

    if config is None:
        return  # repo not onboarded — stay silent, no check run

    result = run_enforcer(token, repo_name, pr_number, head_sha, config, run_tests_flag)
    verdict = result.get("verdict", "pass")
    block_on = config.get("org", {}).get("block_merge_on", "critical")
    create_check_run(
        gh_repo,
        head_sha,
        verdict_to_conclusion(verdict, block_on),
        f"Enforcer verdict: {verdict}",
        result.get("summary", ""),
    )
