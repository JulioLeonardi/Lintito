from prompt import build_prompt, _SYSTEM_PROMPT


def _diff(sections=None, test_files=None):
    return {
        "sections": sections or [],
        "test_files": test_files or [],
        "touched_paths": [],
    }


def test_system_prompt_is_returned_unchanged():
    system, _ = build_prompt({}, _diff(), None)
    assert system == _SYSTEM_PROMPT


def test_conventions_rendered_as_bullets():
    config = {"conventions": {"enforce": ["Rule A", "Rule B"]}}
    _, user = build_prompt(config, _diff(), None)
    assert "- Rule A" in user
    assert "- Rule B" in user


def test_empty_sections_and_conventions_use_placeholders():
    _, user = build_prompt({}, _diff(), None)
    assert "(none specified)" in user
    assert "(no changed files)" in user
    assert "(none found)" in user


def test_test_context_section_omitted_when_none():
    _, user = build_prompt({}, _diff(), None)
    assert "## Test results" not in user


def test_test_context_section_included_when_present():
    test_context = {
        "total": 10,
        "passed": 8,
        "failed": 2,
        "failing_tests": ["SuiteA.testX"],
        "test_to_files": {"SuiteA.testX": ["Foo.kt"]},
    }
    _, user = build_prompt({}, _diff(), test_context)
    assert "## Test results" in user
    assert "Total: 10, Passed: 8, Failed: 2" in user
    assert "SuiteA.testX → touches Foo.kt" in user


def test_diff_sections_are_joined():
    sections = [{"content": "### a.py\n+1"}, {"content": "### b.py\n+2"}]
    _, user = build_prompt({}, _diff(sections=sections), None)
    assert "### a.py" in user
    assert "### b.py" in user
