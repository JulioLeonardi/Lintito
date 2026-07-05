import fnmatch

from github import Github


def fetch_and_preprocess_diff(token: str, repo_name: str, pr_number: int, config: dict) -> dict:
    g = Github(token, timeout=30)
    repo = g.get_repo(repo_name)
    pr = repo.get_pull(pr_number)

    ignore_patterns = config.get("conventions", {}).get("ignore_paths", [])
    test_pattern = config.get("conventions", {}).get("test_file_pattern", "")

    test_files = _list_test_files(repo, pr.base.sha, test_pattern)

    sections = []
    touched_paths = []

    for f in pr.get_files():
        path = f.filename

        if any(fnmatch.fnmatch(path, pat) for pat in ignore_patterns):
            continue

        touched_paths.append(path)

        if not f.patch:
            continue

        lines = _preprocess_patch(f.patch).splitlines()
        truncated = len(lines) > 300
        if truncated:
            lines = lines[:300]

        section_text = f"### {path}\n" + "\n".join(lines)
        if truncated:
            section_text += f"\n[... truncated — showing first 300 lines of {path}]"

        sections.append({"path": path, "content": section_text, "truncated": truncated})

    return {"sections": sections, "test_files": test_files, "touched_paths": touched_paths}


def _list_test_files(repo, base_sha: str, test_pattern: str) -> list[str]:
    """List repo test files matching the pattern, for LLM context.

    Best-effort: the recursive tree fetch can be slow or time out on large
    repos, but it only supplies supplementary context — a failure here must not
    abort the review, so any error degrades to an empty list. The broad except
    is intentional (covers GithubException and network timeouts alike).
    """
    if not test_pattern:
        return []
    try:
        tree = repo.get_git_tree(base_sha, recursive=True)
    except Exception as e:
        print(f"Warning: could not list repo test files ({e}); continuing without them.")
        return []
    return [
        item.path for item in tree.tree
        if item.type == "blob" and fnmatch.fnmatch(item.path, test_pattern)
    ]


def _preprocess_patch(patch: str) -> str:
    kept = []
    for line in patch.splitlines():
        if line.startswith("-") or line == "\\ No newline at end of file":
            continue
        kept.append(line)
    return "\n".join(kept)
