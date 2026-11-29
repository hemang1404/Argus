"""Regression tests for issue #54: localizer path handling.

Covers repositories nested inside a directory whose name is in EXCLUDED_DIRS
(e.g. ``.../tests/my_repo``) and tracebacks whose innermost frame is an
existing file outside ``repo_dir`` (stdlib / site-packages).
"""

from __future__ import annotations

from pathlib import Path

from argus.localization.localizer import DeterministicLocalizer


def _make_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "tests" / "my_repo"
    (repo / "pkg").mkdir(parents=True)
    (repo / "pkg" / "core.py").write_text("x = 1\n")
    return repo


def test_explicit_paths_found_when_repo_nested_under_excluded_dir(tmp_path):
    repo = _make_repo(tmp_path)
    localizer = DeterministicLocalizer(repo)
    found = localizer.extract_explicit_file_paths("the bug is in pkg/core.py")
    assert found == [repo / "pkg" / "core.py"]


def test_traceback_frame_found_when_repo_nested_under_excluded_dir(tmp_path):
    repo = _make_repo(tmp_path)
    localizer = DeterministicLocalizer(repo)
    tb = f'  File "{repo / "pkg" / "core.py"}", line 1, in <module>'
    candidate = localizer.locate_traceback_frame(tb)
    assert candidate is not None
    assert candidate.relative_path == "pkg/core.py"
    assert candidate.line_number == 1


def test_external_innermost_frame_is_skipped_not_crashing(tmp_path):
    repo = _make_repo(tmp_path)
    external = tmp_path / "elsewhere.py"
    external.write_text("y = 2\n")
    localizer = DeterministicLocalizer(repo)
    tb = (
        f'  File "{repo / "pkg" / "core.py"}", line 1, in run\n'
        f'  File "{external}", line 1, in <module>'
    )
    candidate = localizer.locate_traceback_frame(tb)
    assert candidate is not None
    assert candidate.relative_path == "pkg/core.py"


def test_only_external_frames_returns_none(tmp_path):
    repo = _make_repo(tmp_path)
    external = tmp_path / "elsewhere.py"
    external.write_text("y = 2\n")
    localizer = DeterministicLocalizer(repo)
    tb = f'  File "{external}", line 1, in <module>'
    assert localizer.locate_traceback_frame(tb) is None
