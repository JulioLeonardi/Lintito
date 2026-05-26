import fnmatch

from github import Github


def fetch_and_preprocess_diff(token: str, repo_name: str, pr_number: int, config: dict) -> dict:
    g = Github(token)
    repo = g.get_repo(repo_name)
    pr = repo.get_pull(pr_number)

    ignore_patterns = config.get("conventions", {}).get("ignore_paths", [])
    test_pattern = config.get("conventions", {}).get("test_file_pattern", "")

    tree = repo.get_git_tree(pr.base.sha, recursive=True)
    test_files = [
        item.path for item in tree.tree
        if item.type == "blob" and test_pattern and fnmatch.fnmatch(item.path, test_pattern)
    ]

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


def _preprocess_patch(patch: str) -> str:
    kept = []
    for line in patch.splitlines():
        if line.startswith("-") or line == "\\ No newline at end of file":
            continue
        kept.append(line)
    return "\n".join(kept)
