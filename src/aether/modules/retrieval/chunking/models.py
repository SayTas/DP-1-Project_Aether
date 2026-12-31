"""Internal data models for document chunking."""

from dataclasses import dataclass
from enum import StrEnum

from ..extraction.models import (
    ExtractionError,
    ExtractionStatus,
    SourceLocation,
)
from ..models import FileRecord
from .config import ChunkingConfig


class ChunkingStatus(StrEnum):
    """Overall outcome of native document chunking."""

    SUCCESS = "success"
    EMPTY = "empty"
    SKIPPED = "skipped"
    FAILED = "failed"


class ChunkingErrorKind(StrEnum):
    """Stable reasons for chunking failures."""

    RESOURCE_LIMIT = "resource_limit"


@dataclass(frozen=True)
class SourceSpan:
    """Half-open range of Unicode code points in extracted block text.

    Offsets are independent of file byte positions and grapheme boundaries.
    """

    location: SourceLocation
    start_offset: int
    end_offset: int

    def __post_init__(self) -> None:
        if self.start_offset < 0:
            raise ValueError("Start offset must be nonnegative.")

        if self.end_offset <= self.start_offset:
            raise ValueError("End offset must exceed start offset.")


@dataclass(frozen=True)
class Chunk:
    """A bounded retrieval unit with source provenance."""

    ordinal: int
    text: str
    spans: tuple[SourceSpan, ...]

    def __post_init__(self) -> None:
        if self.ordinal < 0:
            raise ValueError("Chunk ordinal must be nonnegative.")

        if not self.text:
            raise ValueError("Chunk text must not be empty.")

        if not self.spans:
            raise ValueError("Chunk must contain at least one source span.")


@dataclass(frozen=True)
class ChunkingError:
    """A classified chunking failure with optional source context."""

    kind: ChunkingErrorKind
    message: str
    location: SourceLocation | None = None


@dataclass(frozen=True)
class ChunkingResult:
    """Native chunks and the extraction context that produced them."""

    source: FileRecord
    extraction_status: ExtractionStatus
    extractor_version: str | None
    chunker_version: str
    config: ChunkingConfig
    status: ChunkingStatus

    chunks: tuple[Chunk, ...] = ()
    ocr_locations: tuple[SourceLocation, ...] = ()
    extraction_errors: tuple[ExtractionError, ...] = ()
    error: ChunkingError | None = None

    def __post_init__(self) -> None:
        if self.status == ChunkingStatus.SUCCESS:
            if not self.chunks:
                raise ValueError("Successful chunking requires chunks.")

        elif self.chunks:
            raise ValueError(
                "Only successful chunking may retain chunks."
            )

        if self.status == ChunkingStatus.FAILED:
            if self.error is None:
                raise ValueError("Failed chunking requires an error.")

        elif self.error is not None:
            raise ValueError(
                "Only failed chunking may contain a chunking error."
            )
