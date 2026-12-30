"""Internal records produced by source discovery."""

from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path


class NativeDocumentFormat(StrEnum):
    """File suffixes for the built-in document formats."""

    TXT = ".txt"
    CSV = ".csv"
    DOCX = ".docx"
    PDF = ".pdf"


@dataclass(frozen=True)
class FileRecord:
    """Metadata describing a discovered source file."""

    path: Path
    extension: str
    size_bytes: int
    modified_ns: int


@dataclass(frozen=True)
class ScanError:
    """A filesystem failure encountered during discovery."""

    path: Path
    error_type: str
    message: str


@dataclass
class ScanResult:
    """Discovered files and errors from a scanning operation."""

    files: list[FileRecord] = field(default_factory=list)
    errors: list[ScanError] = field(default_factory=list)
