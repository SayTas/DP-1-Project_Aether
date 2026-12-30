import stat
from pathlib import Path

from .models import FileRecord, NativeDocumentFormat, ScanError, ScanResult
from .path_safety import (
    is_redirected,
    resolved_path_error,
    revalidate_directory,
    validate_root,
)


SUPPORTED_EXTENSIONS = frozenset(document_format.value for document_format in NativeDocumentFormat)


def scan_directory(directory: Path) -> ScanResult:
    """Discover supported files within a supplied directory.

    The caller must establish authorization before scanning.
    Discovery records do not grant permission to access files.
    """

    root = validate_root(directory)
    result = ScanResult()
    pending = [root]
    visited: set[Path] = set()

    while pending:
        current = pending.pop()

        try:
            resolved_current = revalidate_directory(current, root)
        except (OSError, RuntimeError, ValueError) as error:
            _record_error(result, current, error)
            continue

        if resolved_current in visited:
            continue

        visited.add(resolved_current)

        try:
            for entry in current.iterdir():
                try:
                    _scan_entry(entry, root, pending, result)
                except OSError as error:
                    _record_error(result, entry, error)
        except OSError as error:
            _record_error(result, current, error)

    return result


def _scan_entry(
    entry: Path,
    root: Path,
    pending: list[Path],
    result: ScanResult,
) -> None:
    """Queue an eligible directory or collect metadata for a supported file."""

    if is_redirected(entry.lstat()):
        return

    try:
        resolved = entry.resolve(strict=True)
    except RuntimeError as error:
        _record_error(result, entry, error)
        return

    error = resolved_path_error(entry, resolved, root, kind="Entry")
    if error is not None:
        _record_error(result, entry, error)
        return

    metadata = resolved.lstat()
    if is_redirected(metadata):
        return

    if stat.S_ISDIR(metadata.st_mode):
        pending.append(resolved)
    elif stat.S_ISREG(metadata.st_mode):
        extension = resolved.suffix.lower()
        if extension in SUPPORTED_EXTENSIONS:
            result.files.append(
                FileRecord(
                    path=resolved,
                    extension=extension,
                    size_bytes=metadata.st_size,
                    modified_ns=metadata.st_mtime_ns,
                )
            )


def _record_error(result: ScanResult, path: Path, error: Exception) -> None:
    """Record a scanning failure for later inspection."""

    result.errors.append(
        ScanError(
            path=path,
            error_type=type(error).__name__,
            message=str(error),
        )
    )
