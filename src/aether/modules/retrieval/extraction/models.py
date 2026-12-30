"""Internal data models for native document extraction."""

from collections.abc import Sequence
from dataclasses import dataclass, field
from enum import StrEnum

from ..models import FileRecord


class ExtractionStatus(StrEnum):
    """Overall outcome within the extractor's supported native scope.

    SUCCESS means native blocks were extracted within that scope without
    reported errors or OCR candidates.
    """

    SUCCESS = "success"
    EMPTY = "empty"
    PARTIAL = "partial"
    NEEDS_OCR = "needs_ocr"
    UNSUPPORTED = "unsupported"
    FAILED = "failed"


class ExtractionErrorKind(StrEnum):
    """Stable reason for a failed extraction or page."""

    MALFORMED_DOCUMENT = "malformed_document"
    ENCRYPTION = "encryption"
    UNSUPPORTED_ENCRYPTION = "unsupported_encryption"
    UNSUPPORTED_ARCHIVE = "unsupported_archive"
    RESOURCE_LIMIT = "resource_limit"
    FILESYSTEM = "filesystem"
    INVALID_ENCODING = "invalid_encoding"
    SOURCE_VALIDATION = "source_validation"
    STALE_SOURCE = "stale_source"
    UNSUPPORTED_FORMAT = "unsupported_format"


class LocationKind(StrEnum):
    """Types of locations within supported documents."""

    LINE = "line"
    ROW = "row"
    PARAGRAPH = "paragraph"
    TABLE_ROW = "table_row"
    PAGE = "page"


@dataclass(frozen=True)
class SourceLocation:
    """Location of extracted content within a document."""

    kind: LocationKind
    number: int
    table_number: int | None = None


@dataclass(frozen=True)
class TextBlock:
    """Extracted text associated with its source location."""

    text: str
    location: SourceLocation
    cells: tuple[str, ...] | None = None


@dataclass(frozen=True)
class ExtractionError:
    """A stable kind with a diagnostic type name, message and optional location."""

    error_type: str
    message: str
    location: SourceLocation | None = None
    kind: ExtractionErrorKind = field(kw_only=True)

    @classmethod
    def from_exception(
        cls,
        kind: ExtractionErrorKind,
        error: Exception,
        *,
        message: str | None = None,
        location: SourceLocation | None = None,
    ) -> "ExtractionError":
        return cls(
            error_type=type(error).__name__,
            message=str(error) if message is None else message,
            location=location,
            kind=kind,
        )


@dataclass(frozen=True)
class ExtractionResult:
    """Content and processing information for a discovered source.

    OCR locations identify candidates for later recognition. They remain
    actionable on NEEDS_OCR, PARTIAL, and FAILED. Stale-source and document-wide
    budget failures discard both extracted blocks and OCR candidates.

    extractor_version identifies the strategy that ran, including on failure.
    It is absent when extraction stops before strategy dispatch.
    """

    source: FileRecord
    status: ExtractionStatus
    extractor_version: str | None = None
    blocks: tuple[TextBlock, ...] = ()
    ocr_locations: tuple[SourceLocation, ...] = ()
    errors: tuple[ExtractionError, ...] = ()

    @classmethod
    def from_native_blocks(
        cls,
        source: FileRecord,
        extractor_version: str,
        blocks: Sequence[TextBlock],
    ) -> "ExtractionResult":
        """Complete a native extraction with no errors or OCR candidates."""
        return cls(
            source=source,
            status=ExtractionStatus.SUCCESS if blocks else ExtractionStatus.EMPTY,
            extractor_version=extractor_version,
            blocks=tuple(blocks),
        )

    @classmethod
    def failed(
        cls,
        source: FileRecord,
        error: ExtractionError,
        extractor_version: str | None = None,
    ) -> "ExtractionResult":
        """Report a document-level failure without retained output."""
        return cls(
            source=source,
            status=ExtractionStatus.FAILED,
            extractor_version=extractor_version,
            errors=(error,),
        )
