
from pathlib import Path

import pytest

from aether.modules.retrieval.scanner import scan_directory


def test_discovers_supported_files(tmp_path: Path):
    # Arrange
    (tmp_path / "report.txt").touch()
    (tmp_path / "students.csv").touch()
    (tmp_path / "notes.docx").touch()
    (tmp_path / "assignment.pdf").touch()

    # Act
    result = scan_directory(tmp_path)

    # Assert
    names = {record.path.name for record in result.files}

    assert names == {
        "report.txt",
        "students.csv",
        "notes.docx",
        "assignment.pdf",
    }
    assert result.errors == []


def test_excludes_unsupported_files(tmp_path: Path):
    (tmp_path / "report.txt").touch()
    (tmp_path / "installer.exe").touch()
    (tmp_path / "music.mp3").touch()

    result = scan_directory(tmp_path)

    names = {record.path.name for record in result.files}

    assert names == {"report.txt"}
    assert result.errors == []


def test_handles_uppercase_extensions(tmp_path: Path):
    (tmp_path / "REPORT.TXT").touch()
    (tmp_path / "students.CSV").touch()

    result = scan_directory(tmp_path)

    extensions = {
        record.extension for record in result.files
    }

    assert extensions == {".txt", ".csv"}
    assert len(result.files) == 2
    assert result.errors == []


def test_discovers_nested_files(tmp_path: Path):
    nested = tmp_path / "University" / "Semester-7"
    nested.mkdir(parents=True)

    (tmp_path / "report.txt").touch()
    (nested / "notes.pdf").touch()

    result = scan_directory(tmp_path)

    paths = {
        record.path.relative_to(tmp_path.resolve())
        for record in result.files
    }

    assert paths == {
        Path("report.txt"),
        Path("University/Semester-7/notes.pdf"),
    }
    assert result.errors == []


def test_empty_directory(tmp_path: Path):
    result = scan_directory(tmp_path)

    assert result.files == []
    assert result.errors == []



def test_collects_file_metadata(tmp_path: Path):
    file = tmp_path / "report.TXT"
    content = b"Aether retrieval test"
    file.write_bytes(content)

    metadata = file.stat()

    result = scan_directory(tmp_path)

    assert len(result.files) == 1
    assert result.errors == []

    record = result.files[0]

    assert record.path == file.resolve()
    assert record.extension == ".txt"
    assert record.size_bytes == len(content)
    assert record.modified_ns == metadata.st_mtime_ns


def test_rejects_missing_directory(tmp_path: Path):
    missing = tmp_path / "nonexistent"

    with pytest.raises(FileNotFoundError):
        scan_directory(missing)


def test_rejects_file_as_directory(tmp_path: Path):
    file = tmp_path / "report.txt"
    file.touch()

    with pytest.raises(NotADirectoryError):
        scan_directory(file)



def test_skips_external_symbolic_links(tmp_path: Path):
    approved = tmp_path / "approved"
    private = tmp_path / "private"

    approved.mkdir()
    private.mkdir()

    (approved / "report.txt").touch()

    private_file = private / "secret.txt"
    private_file.touch()

    try:
        (approved / "external_folder").symlink_to(
            private,
            target_is_directory=True,
        )

        (approved / "external_file.txt").symlink_to(
            private_file,
        )
    except OSError as error:
        pytest.skip(f"Cannot create symbolic links: {error}")

    result = scan_directory(approved)

    assert len(result.files) == 1
    assert result.files[0].path.name == "report.txt"
    assert result.errors == []


def test_rejects_symbolic_link_root(tmp_path: Path):
    private = tmp_path / "private"
    private.mkdir()

    link = tmp_path / "linked_root"

    try:
        link.symlink_to(
            private,
            target_is_directory=True,
        )
    except OSError as error:
        pytest.skip(f"Cannot create symbolic link: {error}")

    with pytest.raises(
        ValueError,
        match="The scan root must not be a filesystem link",
    ):
        scan_directory(link)



def test_handles_permission_error_and_recovery(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    root = tmp_path.resolve()

    restricted = root / "restricted"
    restricted.mkdir()

    (restricted / "hidden.txt").touch()
    (root / "report.txt").touch()

    original_iterdir = Path.iterdir

    def fake_iterdir(self):
        if self == restricted:
            raise PermissionError("Simulated access denial")

        return original_iterdir(self)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "iterdir", fake_iterdir)

        result = scan_directory(root)

        names = {
            record.path.name for record in result.files
        }

        assert names == {"report.txt"}
        assert len(result.errors) == 1

        error = result.errors[0]

        assert error.path == restricted
        assert error.error_type == "PermissionError"
        assert "Simulated access denial" in error.message

    recovered_result = scan_directory(root)

    recovered_names = {
        record.path.name
        for record in recovered_result.files
    }

    assert recovered_names == {
        "report.txt",
        "hidden.txt",
    }
    assert recovered_result.errors == []



def test_handles_disappearing_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    root = tmp_path.resolve()

    stable = root / "report.txt"
    disappearing = root / "temporary.txt"

    stable.touch()
    disappearing.touch()

    original_resolve = Path.resolve

    def fake_resolve(self, *args, **kwargs):
        if self == disappearing:
            self.unlink(missing_ok=True)
            raise FileNotFoundError(
                "File disappeared during scanning"
            )

        return original_resolve(
            self,
            *args,
            **kwargs,
        )

    monkeypatch.setattr(
        Path,
        "resolve",
        fake_resolve,
    )

    result = scan_directory(root)

    names = {
        record.path.name for record in result.files
    }

    assert names == {"report.txt"}
    assert len(result.errors) == 1

    error = result.errors[0]

    assert error.path == disappearing
    assert error.error_type == "FileNotFoundError"
    assert not disappearing.exists()



def test_scan_results_are_independent(tmp_path: Path):
    first = tmp_path / "first"
    second = tmp_path / "second"

    first.mkdir()
    second.mkdir()

    (first / "report.txt").touch()

    first_result = scan_directory(first)
    second_result = scan_directory(second)

    assert len(first_result.files) == 1
    assert second_result.files == []

    assert first_result.files is not second_result.files
    assert first_result.errors is not second_result.errors



def test_rejects_linked_root_ancestor(tmp_path: Path):
    private = tmp_path / "private"
    nested = private / "reports"

    nested.mkdir(parents=True)

    link = tmp_path / "linked"

    try:
        link.symlink_to(
            private,
            target_is_directory=True,
        )
    except OSError as error:
        pytest.skip(f"Cannot create symbolic link: {error}")

    with pytest.raises(
        ValueError,
        match="The scan root must not be a filesystem link",
    ):
        scan_directory(link / "reports")


def test_rejects_parent_traversal_in_root(tmp_path: Path):
    approved = tmp_path / "approved"
    approved.mkdir()

    with pytest.raises(
        ValueError,
        match="parent traversal",
    ):
        scan_directory(approved / "..")


def test_skips_broken_symbolic_link(tmp_path: Path):
    (tmp_path / "report.txt").touch()

    broken = tmp_path / "broken.txt"

    try:
        broken.symlink_to(tmp_path / "missing.txt")
    except OSError as error:
        pytest.skip(f"Cannot create symbolic link: {error}")

    result = scan_directory(tmp_path)

    assert len(result.files) == 1
    assert result.files[0].path.name == "report.txt"
    assert result.errors == []


@pytest.mark.parametrize(
    ("replacement", "error_type", "message"),
    [
        pytest.param("missing", "FileNotFoundError", None, id="missing"),
        pytest.param("file", "NotADirectoryError", "not a directory", id="file"),
        pytest.param("symlink", "ValueError", "became a filesystem link", id="symlink"),
    ],
)
def test_revalidates_queued_directory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    replacement: str,
    error_type: str,
    message: str | None,
):
    root = tmp_path.resolve() / "approved"
    queued = root / "queued.txt"
    queued.mkdir(parents=True)
    stable = root / "stable.txt"
    stable.touch()
    outside = root.parent / "outside"
    outside.mkdir()
    (outside / "outside.txt").touch()
    original_iterdir = Path.iterdir

    def change_after_listing(path: Path):
        assert path != queued, "The changed directory reached enumeration"
        yield from original_iterdir(path)
        if path == root:
            # The scanner has processed and queued the child by this point.
            queued.rmdir()
            if replacement == "file":
                queued.touch()
            elif replacement == "symlink":
                try:
                    queued.symlink_to(outside, target_is_directory=True)
                except OSError as error:
                    pytest.skip(f"Cannot create directory symbolic link: {error}")

    monkeypatch.setattr(Path, "iterdir", change_after_listing)

    result = scan_directory(root)

    assert [record.path for record in result.files] == [stable]
    assert len(result.errors) == 1
    error = result.errors[0]
    assert error.path == queued
    assert error.error_type == error_type
    if message is not None:
        assert message in error.message


@pytest.mark.parametrize(
    ("destination", "message"),
    [
        pytest.param("outside", "Directory escaped the scan boundary.", id="outside"),
        pytest.param("inside", "Directory location changed during scanning.", id="inside"),
    ],
)
def test_rejects_queued_directory_resolving_to_a_different_path(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    destination: str,
    message: str,
):
    root = tmp_path.resolve() / "approved"
    queued = root / "queued"
    queued.mkdir(parents=True)
    stable = root / "stable.txt"
    stable.touch()
    (queued / "unexpected.txt").touch()
    resolved_destination = (
        root / "other" if destination == "inside" else root.parent / "other"
    )
    original_iterdir = Path.iterdir
    original_resolve = Path.resolve

    def changed_resolve(path: Path, strict: bool = False):
        if path == queued:
            return resolved_destination
        return original_resolve(path, strict=strict)

    def change_resolution_after_listing(path: Path):
        assert path != queued, "The redirected directory reached enumeration"
        yield from original_iterdir(path)
        if path == root:
            monkeypatch.setattr(Path, "resolve", changed_resolve)

    monkeypatch.setattr(Path, "iterdir", change_resolution_after_listing)

    result = scan_directory(root)

    assert [record.path for record in result.files] == [stable]
    assert len(result.errors) == 1
    error = result.errors[0]
    assert error.path == queued
    assert error.error_type == "ValueError"
    assert error.message == message


def test_traverses_directory_with_supported_extension(tmp_path: Path):
    directory = tmp_path / "reports.pdf"
    directory.mkdir()
    document = directory / "report.txt"
    document.touch()

    result = scan_directory(tmp_path)

    assert [record.path for record in result.files] == [document.resolve()]
    assert result.errors == []
