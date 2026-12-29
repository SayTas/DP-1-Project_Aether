import stat
from pathlib import Path
from types import SimpleNamespace

import pytest

from aether.modules.retrieval.path_safety import is_redirected, resolved_path_error


def test_is_redirected_ignores_regular_file(tmp_path: Path):
    file = tmp_path / "report.txt"
    file.touch()

    assert is_redirected(file.lstat()) is False


def test_is_redirected_without_windows_attributes():
    metadata = SimpleNamespace(st_mode=stat.S_IFDIR)

    assert is_redirected(metadata) is False


def test_is_redirected_detects_symbolic_link(tmp_path: Path):
    target = tmp_path / "report.txt"
    target.touch()
    link = tmp_path / "link.txt"
    try:
        link.symlink_to(target)
    except OSError as error:
        pytest.skip(f"Cannot create symbolic link: {error}")

    assert is_redirected(link.lstat()) is True


@pytest.mark.parametrize(
    ("attributes", "expected"),
    [
        pytest.param(
            stat.FILE_ATTRIBUTE_DIRECTORY | stat.FILE_ATTRIBUTE_REPARSE_POINT,
            True,
            id="reparse-point-plus-directory",
        ),
        pytest.param(
            stat.FILE_ATTRIBUTE_DIRECTORY | stat.FILE_ATTRIBUTE_HIDDEN,
            False,
            id="unrelated-bits",
        ),
    ],
)
def test_is_redirected_with_simulated_windows_attributes(
    attributes: int,
    expected: bool,
):
    metadata = SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=attributes)

    assert is_redirected(metadata) is expected


def test_resolved_path_error_accepts_unchanged_path(tmp_path: Path):
    path = tmp_path / "approved" / "report.txt"

    assert resolved_path_error(path, path, path.parent, kind="Entry") is None


@pytest.mark.parametrize(
    ("destination", "message"),
    [
        ("approved-other/report.txt", "Entry escaped the scan boundary."),
        ("approved/renamed.txt", "Entry location changed during scanning."),
    ],
)
def test_resolved_path_error_rejects_changed_path(
    tmp_path: Path,
    destination: str,
    message: str,
):
    root = tmp_path / "approved"
    path = root / "report.txt"

    error = resolved_path_error(path, tmp_path / destination, root, kind="Entry")

    assert isinstance(error, ValueError)
    assert str(error) == message
