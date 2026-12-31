"""Public facade for structure-aware document chunking."""

from ..extraction.models import ExtractionResult, ExtractionStatus
from .config import DEFAULT_CONFIG, ChunkingConfig
from .grouping import iter_chunk_candidates
from .models import (
    Chunk,
    ChunkingError,
    ChunkingErrorKind,
    ChunkingResult,
    ChunkingStatus,
)


# Identifies the grouping and splitting algorithm. Resource policy is in config.
CHUNKER_VERSION = "chunker-v1"


def chunk_document(
    extraction: ExtractionResult,
    config: ChunkingConfig = DEFAULT_CONFIG,
) -> ChunkingResult:
    """Transform native extraction results into bounded retrieval units.

    The chunker expects the extraction status to agree with the block
    collection and source locations to uniquely identify retained blocks
    within that result. Built-in extractors satisfy these contracts. Future
    custom extractors or deserialized inputs should be validated at their
    input boundary.
    """
    if extraction.status == ExtractionStatus.EMPTY:
        return _build_result(extraction, config, ChunkingStatus.EMPTY)

    if extraction.status not in (ExtractionStatus.SUCCESS, ExtractionStatus.PARTIAL):
        return _build_result(extraction, config, ChunkingStatus.SKIPPED)

    chunks: list[Chunk] = []
    output_characters = 0

    for ordinal, candidate in enumerate(iter_chunk_candidates(extraction.blocks, config)):
        output_characters += candidate.length
        if ordinal >= config.max_chunks:
            message = "Maximum chunk count exceeded."
        elif output_characters > config.max_output_characters:
            message = (
                "Maximum output character count exceeded "
                f"({output_characters} > {config.max_output_characters})."
            )
        else:
            chunks.append(candidate.materialize(ordinal))
            continue

        return _build_result(
            extraction,
            config,
            ChunkingStatus.FAILED,
            error=ChunkingError(
                kind=ChunkingErrorKind.RESOURCE_LIMIT,
                message=message,
                location=candidate.location,
            ),
        )

    return _build_result(
        extraction,
        config,
        ChunkingStatus.SUCCESS if chunks else ChunkingStatus.EMPTY,
        chunks=tuple(chunks),
    )


def _build_result(
    extraction: ExtractionResult,
    config: ChunkingConfig,
    status: ChunkingStatus,
    *,
    chunks: tuple[Chunk, ...] = (),
    error: ChunkingError | None = None,
) -> ChunkingResult:
    """Build an outcome with the context from the original extraction."""
    return ChunkingResult(
        source=extraction.source,
        extraction_status=extraction.status,
        extractor_version=extraction.extractor_version,
        chunker_version=CHUNKER_VERSION,
        config=config,
        status=status,
        chunks=chunks,
        ocr_locations=extraction.ocr_locations,
        extraction_errors=extraction.errors,
        error=error,
    )
