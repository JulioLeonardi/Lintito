_SYSTEM_PROMPT = """\
You are a code review enforcement tool. You analyze pull request diffs against
a set of repository conventions and output a structured JSON report.

Rules:
- Reference specific file paths and line numbers for every issue
- Do not explain concepts or suggest alternative implementations
- Do not comment on style unless it violates a stated convention
- If you cannot determine whether a convention is violated, do not flag it
- Only flag deviations from the conventions explicitly provided

Severity definitions:
- critical: new code path with no test coverage, or clear convention violation
- warning: test likely insufficient, or probable convention violation
- suggestion: minor deviation, informational only

Output schema (JSON only, no prose, no markdown fences):
{
  "summary": "<one sentence>",
  "verdict": "pass" | "warn" | "block",
  "issues": [
    {
      "severity": "critical" | "warning" | "suggestion",
      "file": "<path>",
      "line": <number>,
      "message": "<specific finding>"
    }
  ]
}\
"""


def build_prompt(config: dict, diff: dict, test_context: dict | None) -> tuple[str, str]:
    conventions = config.get("conventions", {}).get("enforce", [])
    conv_block = "\n".join(f"- {c}" for c in conventions) or "(none specified)"

    diff_block = "\n\n".join(s["content"] for s in diff["sections"]) or "(no changed files)"

    test_files = diff.get("test_files", [])
    test_files_block = "\n".join(test_files) if test_files else "(none found)"

    parts = [
        f"## Conventions\n{conv_block}",
        f"## Changed files\n{diff_block}",
        f"## Test files in this repo\n{test_files_block}",
    ]

    if test_context:
        parts.append(f"## Test results\n{_format_test_context(test_context)}")

    return _SYSTEM_PROMPT, "\n\n".join(parts)


def _format_test_context(test_context: dict) -> str:
    total = test_context.get("total", 0)
    passed = test_context.get("passed", 0)
    failed = test_context.get("failed", 0)
    failing_tests = test_context.get("failing_tests", [])
    test_to_files = test_context.get("test_to_files", {})

    lines = [f"Total: {total}, Passed: {passed}, Failed: {failed}"]
    if failing_tests:
        lines.append("\nFailing tests touching diff-modified files:")
        for test in failing_tests:
            files = test_to_files.get(test, [])
            if files:
                lines.append(f"- {test} → touches {', '.join(files)}")
    return "\n".join(lines)
