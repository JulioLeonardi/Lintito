"""Local live-integration harness for the enforcer.

Runs the real pipeline (real GitHub diff -> real LiteLLM -> formatted comment)
against an existing PR. Prints the comment by default; posts it only with --post.

Usage:
    python run_local.py --pr owner/repo#123
    python run_local.py --pr owner/repo#123 --post
    python run_local.py --pr owner/repo#123 --config path/to/enforcer.yml

Credentials are read from ../../../.env (repo root):
    LITELLM_BASE_URL, LITELLM_API_KEY, LITELLM_MODEL   (required for the LLM call)
    GITHUB_TOKEN                                        (required; add it to .env)
"""
import argparse
import os
import re
import sys
from pathlib import Path

from config import load_config
from diff import fetch_and_preprocess_diff
from prompt import build_prompt
from llm import call_llm
from comment import post_comment, _format_comment

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CONFIG = Path(__file__).resolve().parent / "enforcer.example.yml"

# The formatted comment contains emoji; the Windows console defaults to cp1252
# and cannot encode them. Force UTF-8 for local printing (the Docker Action is
# already UTF-8).
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def load_dotenv(path: Path) -> None:
    """Minimal .env loader (KEY=VALUE lines), so we avoid a python-dotenv dep."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ[key.strip()] = value.strip().strip("'\"")


def parse_pr(spec: str) -> tuple[str, int]:
    m = re.fullmatch(r"([^/]+/[^#]+)#(\d+)", spec)
    if not m:
        sys.exit(f"--pr must look like owner/repo#123 (got: {spec!r})")
    return m.group(1), int(m.group(2))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pr", required=True, help="Target PR as owner/repo#123")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG), help="Path to enforcer.yml")
    parser.add_argument("--post", action="store_true", help="Actually post the comment (LIVE write)")
    args = parser.parse_args()

    load_dotenv(REPO_ROOT / ".env")

    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        sys.exit("GITHUB_TOKEN not set. Add it to .env (needs repo read + PR write scope).")
    if not os.environ.get("LITELLM_BASE_URL"):
        sys.exit("LITELLM_BASE_URL not set. Check your .env.")

    repo_name, pr_number = parse_pr(args.pr)
    config = load_config(args.config)

    print(f"[1/4] Fetching diff for {repo_name}#{pr_number} (LIVE GitHub read)...")
    diff = fetch_and_preprocess_diff(token, repo_name, pr_number, config)
    print(f"      {len(diff['touched_paths'])} changed files, "
          f"{len(diff['sections'])} with diff content, "
          f"{len(diff['test_files'])} test files in repo.")

    print(f"[2/4] Calling LiteLLM model {os.environ.get('LITELLM_MODEL')} (LIVE)...")
    system_prompt, user_prompt = build_prompt(config, diff, None)
    result = call_llm(system_prompt, user_prompt)
    print(f"      verdict={result.get('verdict')!r}, {len(result.get('issues', []))} issue(s).")

    print("[3/4] Formatted comment:\n")
    print(_format_comment(result, None))
    print()

    if args.post:
        print(f"[4/4] Posting comment to {repo_name}#{pr_number} (LIVE write)...")
        post_comment(token, repo_name, pr_number, result, config, None)
        print("      Posted.")
    else:
        print("[4/4] Dry run — not posted. Re-run with --post to post it.")


if __name__ == "__main__":
    main()
