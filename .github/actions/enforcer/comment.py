from github import Github

_VERDICT_LABELS = {
    "pass": "✅ Pass",
    "warn": "⚠️ Warn",
    "block": "🚫 Block",
}

_SEVERITY_LABELS = {
    "critical": "🔴 Critical",
    "warning": "🟡 Warning",
    "suggestion": "🔵 Suggestion",
}


def post_comment(
    token: str,
    repo_name: str,
    pr_number: int,
    result: dict,
    config: dict,
    test_context: dict | None,
) -> None:
    g = Github(token)
    pr = g.get_repo(repo_name).get_pull(pr_number)
    pr.create_issue_comment(_format_comment(result, test_context))


def _format_comment(result: dict, test_context: dict | None) -> str:
    verdict = result.get("verdict", "pass")
    summary = result.get("summary", "")
    issues = result.get("issues", [])

    lines = [
        "## Code Review Enforcer",
        "",
        f"**Verdict:** {_VERDICT_LABELS.get(verdict, verdict)}",
        "",
        f"**Summary:** {summary}",
        "",
        "---",
    ]

    if issues:
        lines += [
            "",
            "### Issues",
            "",
            "| Severity | File | Line | Finding |",
            "|---|---|---|---|",
        ]
        for issue in issues:
            sev = _SEVERITY_LABELS.get(issue.get("severity", ""), issue.get("severity", ""))
            file_ = f"`{issue.get('file', '')}`"
            line = issue.get("line", "")
            msg = issue.get("message", "")
            lines.append(f"| {sev} | {file_} | {line} | {msg} |")

    if test_context:
        passed = test_context.get("passed", 0)
        failed = test_context.get("failed", 0)
        failing = test_context.get("failing_tests", [])
        test_to_files = test_context.get("test_to_files", {})

        lines += [
            "",
            "---",
            "<details>",
            "<summary>Tier 2: Test results</summary>",
            "",
            f"**{passed} passed / {failed} failed**",
        ]
        if failing:
            lines.append("\nFailing tests touching diff-modified files:")
            for test in failing:
                files = test_to_files.get(test, [])
                if files:
                    lines.append(f"- `{test}` → touches {', '.join(f'`{f}`' for f in files)}")
        lines.append("</details>")

    return "\n".join(lines)
