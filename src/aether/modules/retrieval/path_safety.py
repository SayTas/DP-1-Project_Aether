"""Filesystem checks used during source discovery."""

import stat
from errno import ENOTDIR
from os import stat_result
from pathlib import Path


def is_redirected(metadata: stat_result) -> bool:
    """Detect symbolic links and any reparse-point flag present in the metadata."""

    attributes = getattr(metadata, "st_file_attributes", 0)
    return stat.S_ISLNK(metadata.st_mode) or bool(
        attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def validate_root(directory: Path) -> Path:
    """Check the supplied root and its ancestors, then resolve the root."""

    absolute = directory.absolute()

    if ".." in absolute.parts:
        raise ValueError("The scan root must not contain parent traversal.")

    for component in reversed([absolute, *absolute.parents]):
        if is_redirected(component.lstat()):
            raise ValueError("The scan root must not be a filesystem link.")

    root = absolute.resolve(strict=True)

    if not stat.S_ISDIR(root.stat().st_mode):
        raise NotADirectoryError(str(root))

    return root


def resolved_path_error(
    path: Path,
    resolved: Path,
    root: Path,
    *,
    kind: str,
) -> ValueError | None:
    """Report boundary escapes before other changes in the resolved path."""

    if not resolved.is_relative_to(root):
        return ValueError(f"{kind} escaped the scan boundary.")

    if resolved != path:
        return ValueError(f"{kind} location changed during scanning.")

    return None


def revalidate_directory(directory: Path, root: Path) -> Path:
    """Check a queued directory again before enumerating it."""

    metadata = directory.lstat()
    if is_redirected(metadata):
        raise ValueError("Directory became a filesystem link.")
    if not stat.S_ISDIR(metadata.st_mode):
        raise NotADirectoryError(ENOTDIR, "Queued path is not a directory", directory)

    resolved = directory.resolve(strict=True)
    error = resolved_path_error(directory, resolved, root, kind="Directory")
    if error is not None:
        raise error

    return resolved
