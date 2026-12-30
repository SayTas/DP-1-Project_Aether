"""Revalidate discovered sources before document extraction."""

import stat
from os import stat_result
from os.path import samestat
from pathlib import Path

from ..models import FileRecord
from ..path_safety import (
    is_redirected,
    resolved_path_error,
    validate_root,
)


class StaleSourceError(ValueError):
    """The source changed or could no longer be validated."""


def validate_source(
    source: FileRecord,
    approved_root: Path,
) -> stat_result:
    """Check source boundaries and discovery metadata, then return the observed stat."""

    root = validate_root(approved_root)
    path = source.path

    if not path.is_absolute() or ".." in path.parts:
        raise ValueError("Invalid source path.")

    if not path.is_relative_to(root):
        raise ValueError("Source is outside the approved root.")

    for component in reversed([path, *path.parents]):
        if is_redirected(component.lstat()):
            raise ValueError(
                "Source path contains a filesystem link."
            )

    resolved = path.resolve(strict=True)

    error = resolved_path_error(
        path,
        resolved,
        root,
        kind="Source",
    )

    if error is not None:
        raise error

    metadata = resolved.lstat()

    if is_redirected(metadata):
        raise ValueError("Source became a filesystem link.")

    if not stat.S_ISREG(metadata.st_mode):
        raise ValueError("Source is not a regular file.")

    if resolved.suffix.lower() != source.extension:
        raise ValueError("Source extension does not match its record.")

    if (
        metadata.st_size != source.size_bytes
        or metadata.st_mtime_ns != source.modified_ns
    ):
        raise StaleSourceError(
            "Source changed after discovery."
        )

    return metadata


def require_same_source(observed: stat_result, expected: stat_result) -> None:
    """Compare file type, freshness metadata and available file identity."""
    if (
        not stat.S_ISREG(observed.st_mode)
        or is_redirected(observed)
        or observed.st_size != expected.st_size
        or observed.st_mtime_ns != expected.st_mtime_ns
        or (
            observed.st_ino
            and expected.st_ino
            and not samestat(observed, expected)
        )
    ):
        raise StaleSourceError("Source metadata changed during extraction.")


def revalidate_source(
    source: FileRecord,
    approved_root: Path,
    validated: stat_result,
    opened: stat_result,
) -> None:
    """Check that the pathname still refers to the validated, opened source."""
    try:
        current = validate_source(source, approved_root)
    except (OSError, RuntimeError, ValueError) as error:
        raise StaleSourceError(
            "Source could no longer be validated during extraction."
        ) from error

    # Compare both observations so a missing handle ID does not mask a change
    # between two pathname observations with usable IDs.
    require_same_source(current, validated)
    require_same_source(current, opened)
