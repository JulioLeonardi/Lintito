import types

import diff
from diff import _preprocess_patch, fetch_and_preprocess_diff


# --- _preprocess_patch --------------------------------------------------------

def test_preprocess_strips_removed_and_noneol_lines():
    patch = "@@ -1,2 +1,2 @@\n context\n-old line\n+new line\n\\ No newline at end of file"
    result = _preprocess_patch(patch)
    assert "old line" not in result
    assert "No newline" not in result
    assert "+new line" in result
    assert " context" in result


# --- fetch_and_preprocess_diff fakes -----------------------------------------

class _FakeFile:
    def __init__(self, filename, patch):
        self.filename = filename
        self.patch = patch


class _FakeTreeItem:
    def __init__(self, path, type_="blob"):
        self.path = path
        self.type = type_


class _FakePR:
    def __init__(self, files, base_sha="basesha"):
        self._files = files
        self.base = types.SimpleNamespace(sha=base_sha)

    def get_files(self):
        return self._files


class _FakeRepo:
    def __init__(self, pr, tree_items, tree_error=None):
        self._pr = pr
        self._tree_items = tree_items
        self._tree_error = tree_error

    def get_pull(self, number):
        return self._pr

    def get_git_tree(self, sha, recursive=False):
        if self._tree_error is not None:
            raise self._tree_error
        return types.SimpleNamespace(tree=self._tree_items)


def _install_fake_github(monkeypatch, pr, tree_items, tree_error=None):
    repo = _FakeRepo(pr, tree_items, tree_error)
    fake_g = types.SimpleNamespace(get_repo=lambda name: repo)
    monkeypatch.setattr(diff, "Github", lambda token, **kwargs: fake_g)


# --- fetch_and_preprocess_diff tests -----------------------------------------

def test_ignore_paths_are_skipped(monkeypatch):
    pr = _FakePR([
        _FakeFile("src/app.py", "@@\n+real change"),
        _FakeFile("build/gen.py", "@@\n+generated"),
    ])
    _install_fake_github(monkeypatch, pr, tree_items=[])
    config = {"conventions": {"ignore_paths": ["build/**"]}}

    result = fetch_and_preprocess_diff("t", "org/repo", 1, config)

    assert result["touched_paths"] == ["src/app.py"]
    assert len(result["sections"]) == 1
    assert result["sections"][0]["path"] == "src/app.py"


def test_file_with_no_patch_is_touched_but_not_sectioned(monkeypatch):
    pr = _FakePR([_FakeFile("assets/logo.png", None)])
    _install_fake_github(monkeypatch, pr, tree_items=[])
    config = {"conventions": {}}

    result = fetch_and_preprocess_diff("t", "org/repo", 1, config)

    assert result["touched_paths"] == ["assets/logo.png"]
    assert result["sections"] == []


def test_long_patch_is_truncated_at_300_lines(monkeypatch):
    patch = "\n".join(f"+line {i}" for i in range(400))
    pr = _FakePR([_FakeFile("big.py", patch)])
    _install_fake_github(monkeypatch, pr, tree_items=[])
    config = {"conventions": {}}

    section = fetch_and_preprocess_diff("t", "org/repo", 1, config)["sections"][0]

    assert section["truncated"] is True
    assert "truncated — showing first 300 lines" in section["content"]


def test_test_files_matched_by_pattern(monkeypatch):
    pr = _FakePR([_FakeFile("Main.kt", "@@\n+x")])
    tree = [
        _FakeTreeItem("app/MainTest.kt"),
        _FakeTreeItem("app/Main.kt"),
        _FakeTreeItem("app/testdir", type_="tree"),
    ]
    _install_fake_github(monkeypatch, pr, tree_items=tree)
    config = {"conventions": {"test_file_pattern": "**/*Test.kt"}}

    result = fetch_and_preprocess_diff("t", "org/repo", 1, config)

    assert result["test_files"] == ["app/MainTest.kt"]


def test_tree_fetch_failure_degrades_to_empty_test_files(monkeypatch):
    pr = _FakePR([_FakeFile("Main.kt", "@@\n+x")])
    _install_fake_github(
        monkeypatch, pr, tree_items=[], tree_error=RuntimeError("read timed out"),
    )
    config = {"conventions": {"test_file_pattern": "**/*Test.kt"}}

    result = fetch_and_preprocess_diff("t", "org/repo", 1, config)

    # The review still proceeds; only the supplementary test-file list is lost.
    assert result["test_files"] == []
    assert result["sections"][0]["path"] == "Main.kt"


def test_no_test_pattern_skips_tree_fetch(monkeypatch):
    pr = _FakePR([_FakeFile("Main.kt", "@@\n+x")])
    _install_fake_github(
        monkeypatch, pr, tree_items=[], tree_error=AssertionError("tree fetched despite no pattern"),
    )
    config = {"conventions": {}}

    result = fetch_and_preprocess_diff("t", "org/repo", 1, config)

    assert result["test_files"] == []
