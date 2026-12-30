"""Tests for source revalidation before extraction."""

import os
from dataclasses import replace
from pathlib import Path

import pytest

from aether.modules.retrieval.extraction.source_validation import (
    StaleSourceError,
    validate_source,
)


def create_symlink(
    link: Path,
    target: Path,
    *,
    is_directory: bool = False,
) -> None:
    """Create a test symlink or skip if unsupported."""

    try:
        link.symlink_to(
            target,
            target_is_directory=is_directory,
        )

    except NotImplementedError as error:
        pytest.skip(str(error))

    except OSError as error:
        if getattr(error, "winerror", None) == 1314:
            pytest.skip(
                "Windows symlink privilege unavailable."
            )

        raise


def test_accepts_valid_source(tmp_path: Path, discover_source):
    root = tmp_path.resolve()
    path = root / "report.txt"
    path.write_text("Aether", encoding="utf-8")

    source = discover_source(path, root)

    assert validate_source(source, root) == path.lstat()


def test_accepts_nested_source(tmp_path: Path, discover_source):
    root = tmp_path.resolve()

    folder = root / "documents" / "reports"
    folder.mkdir(parents=True)

    path = folder / "report.txt"
    path.write_text("Aether", encoding="utf-8")

    source = discover_source(path, root)

    assert validate_source(source, root) == path.lstat()


def test_rejects_source_outside_root(tmp_path: Path, discover_source):
    approved = tmp_path / "approved"
    approved.mkdir()

    outside = tmp_path / "outside"
    outside.mkdir()

    path = outside / "report.txt"
    path.write_text("Synthetic content", encoding="utf-8")

    source = discover_source(path, outside)

    with pytest.raises(
        ValueError,
        match="outside the approved root",
    ):
        validate_source(source, approved)


def test_rejects_relative_source_path(tmp_path: Path, discover_source):
    root = tmp_path.resolve()
    path = root / "report.txt"
    path.touch()

    source = discover_source(path, root)

    invalid_source = replace(
        source,
        path=Path("report.txt"),
    )

    with pytest.raises(
        ValueError,
        match="Invalid source path",
    ):
        validate_source(invalid_source, root)


def test_rejects_parent_traversal(tmp_path: Path, discover_source):
    root = tmp_path.resolve()

    folder = root / "documents"
    folder.mkdir()

    path = root / "report.txt"
    path.touch()

    source = discover_source(path, root)

    invalid_source = replace(
        source,
        path=folder / ".." / "report.txt",
    )

    with pytest.raises(
        ValueError,
        match="Invalid source path",
    ):
        validate_source(invalid_source, root)


def test_rejects_deleted_source(tmp_path: Path, discover_source):
    root = tmp_path.resolve()
    path = root / "report.txt"
    path.touch()

    source = discover_source(path, root)
    path.unlink()

    with pytest.raises(FileNotFoundError):
        validate_source(source, root)


def test_rejects_changed_file_size(tmp_path: Path, discover_source):
    root = tmp_path.resolve()
    path = root / "report.txt"

    path.write_text("Aether", encoding="utf-8")

    source = discover_source(path, root)

    path.write_text(
        "Aether updated document",
        encoding="utf-8",
    )

    # Preserve the original timestamp to isolate size.
    metadata = path.stat()

    os.utime(
        path,
        ns=(
            metadata.st_atime_ns,
            source.modified_ns,
        ),
    )

    assert path.stat().st_size != source.size_bytes
    assert path.stat().st_mtime_ns == source.modified_ns

    with pytest.raises(StaleSourceError):
        validate_source(source, root)


def test_rejects_changed_timestamp(tmp_path: Path, discover_source):
    root = tmp_path.resolve()
    path = root / "report.txt"

    path.write_text("Aether", encoding="utf-8")

    source = discover_source(path, root)

    metadata = path.stat()

    os.utime(
        path,
        ns=(
            metadata.st_atime_ns,
            source.modified_ns + 10_000_000_000,
        ),
    )

    assert path.stat().st_size == source.size_bytes
    assert path.stat().st_mtime_ns != source.modified_ns

    with pytest.raises(StaleSourceError):
        validate_source(source, root)


def test_rejects_directory_substitution(tmp_path: Path, discover_source):
    root = tmp_path.resolve()
    path = root / "report.txt"
    path.touch()

    source = discover_source(path, root)

    path.unlink()
    path.mkdir()

    with pytest.raises(
        ValueError,
        match="not a regular file",
    ):
        validate_source(source, root)


def test_rejects_extension_mismatch(tmp_path: Path, discover_source):
    root = tmp_path.resolve()
    path = root / "report.txt"
    path.touch()

    source = discover_source(path, root)

    invalid_source = replace(
        source,
        extension=".pdf",
    )

    with pytest.raises(
        ValueError,
        match="extension does not match",
    ):
        validate_source(invalid_source, root)


def test_rejects_source_symlink(tmp_path: Path, discover_source):
    root = tmp_path.resolve() / "approved"
    root.mkdir()

    path = root / "report.txt"
    path.write_text("Aether", encoding="utf-8")

    source = discover_source(path, root)

    target = tmp_path / "outside.txt"
    target.write_text("Synthetic content", encoding="utf-8")

    path.unlink()
    create_symlink(path, target)

    with pytest.raises(
        ValueError,
        match="filesystem link",
    ):
        validate_source(source, root)


def test_rejects_linked_ancestor(tmp_path: Path, discover_source):
    root = tmp_path.resolve() / "approved"
    root.mkdir()

    folder = root / "documents"
    folder.mkdir()

    path = folder / "report.txt"
    path.write_text("Aether", encoding="utf-8")

    source = discover_source(path, root)

    outside = tmp_path / "outside"
    folder.rename(outside)

    create_symlink(
        folder,
        outside,
        is_directory=True,
    )

    with pytest.raises(
        ValueError,
        match="filesystem link",
    ):
        validate_source(source, root)


def test_rejects_missing_root(tmp_path: Path, discover_source):
    root = tmp_path.resolve() / "approved"
    root.mkdir()

    path = root / "report.txt"
    path.touch()

    source = discover_source(path, root)

    path.unlink()
    root.rmdir()

    with pytest.raises(FileNotFoundError):
        validate_source(source, root)


def test_rejects_non_directory_root(tmp_path: Path, discover_source):
    root = tmp_path.resolve()
    path = root / "report.txt"
    path.touch()

    source = discover_source(path, root)

    with pytest.raises(NotADirectoryError):
        validate_source(source, path)


def test_rejects_linked_root(tmp_path: Path, discover_source):
    root = tmp_path.resolve() / "approved"
    root.mkdir()

    path = root / "report.txt"
    path.touch()

    source = discover_source(path, root)

    outside = tmp_path / "outside"
    root.rename(outside)

    create_symlink(
        root,
        outside,
        is_directory=True,
    )

    with pytest.raises(
        ValueError,
        match="filesystem link",
    ):
        validate_source(source, root)
