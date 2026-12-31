
"""Tests for document chunking data models."""

from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from aether.modules.retrieval.models import FileRecord
from aether.modules.retrieval.extraction.models import (
    ExtractionStatus,
    LocationKind,
    SourceLocation,
)
from aether.modules.retrieval.chunking.config import DEFAULT_CONFIG
from aether.modules.retrieval.chunking.models import (
    Chunk,
    ChunkingError,
    ChunkingErrorKind,
    ChunkingResult,
    ChunkingStatus,
    SourceSpan,
)


@pytest.fixture
def location():
    return SourceLocation(LocationKind.LINE, 1)


@pytest.fixture
def span(location):
    return SourceSpan(location, 0, 6)


@pytest.fixture
def chunk(span):
    return Chunk(
        ordinal=0,
        text="Aether",
        spans=(span,),
    )


@pytest.fixture
def metadata():
    return {
        "source": FileRecord(
            path=Path("synthetic.txt"),
            extension=".txt",
            size_bytes=6,
            modified_ns=0,
        ),
        "extraction_status": ExtractionStatus.SUCCESS,
        "extractor_version": "txt-v1",
        "chunker_version": "chunker-v1",
        "config": DEFAULT_CONFIG,
    }


@pytest.fixture
def resource_error():
    return ChunkingError(
        kind=ChunkingErrorKind.RESOURCE_LIMIT,
        message="Maximum chunk count exceeded.",
    )


# SourceSpan tests


def test_valid_source_span(location):
    span = SourceSpan(location, 2, 8)

    assert span.location == location
    assert span.start_offset == 2
    assert span.end_offset == 8


@pytest.mark.parametrize(
    "start, end",
    [
        (-1, 5),
        (0, 0),
        (5, 5),
        (10, 5),
        (0, -1),
    ],
)
def test_invalid_source_span(location, start, end):
    with pytest.raises(ValueError):
        SourceSpan(location, start, end)


def test_source_span_is_immutable(span):
    with pytest.raises(FrozenInstanceError):
        span.start_offset = 1


# Chunk tests


def test_valid_chunk(chunk, span):
    assert chunk.ordinal == 0
    assert chunk.text == "Aether"
    assert chunk.spans == (span,)


def test_negative_chunk_ordinal(span):
    with pytest.raises(ValueError):
        Chunk(-1, "Aether", (span,))


def test_empty_chunk_text(span):
    with pytest.raises(ValueError):
        Chunk(0, "", (span,))


def test_chunk_without_spans():
    with pytest.raises(ValueError):
        Chunk(0, "Aether", ())


def test_chunk_is_immutable(chunk):
    with pytest.raises(FrozenInstanceError):
        chunk.text = "Modified"


# ChunkingError tests


def test_chunking_error(resource_error):
    assert resource_error.kind == ChunkingErrorKind.RESOURCE_LIMIT
    assert resource_error.message == "Maximum chunk count exceeded."
    assert resource_error.location is None


def test_chunking_error_with_location(location):
    error = ChunkingError(
        kind=ChunkingErrorKind.RESOURCE_LIMIT,
        message="Budget exceeded.",
        location=location,
    )

    assert error.location == location


def test_chunking_error_is_immutable(resource_error):
    with pytest.raises(FrozenInstanceError):
        resource_error.message = "Modified"


# ChunkingResult tests


def test_successful_chunking_result(metadata, chunk):
    result = ChunkingResult(
        **metadata,
        status=ChunkingStatus.SUCCESS,
        chunks=(chunk,),
    )

    assert result.status == ChunkingStatus.SUCCESS
    assert result.chunks == (chunk,)
    assert result.error is None


def test_success_without_chunks(metadata):
    with pytest.raises(ValueError):
        ChunkingResult(
            **metadata,
            status=ChunkingStatus.SUCCESS,
        )


@pytest.mark.parametrize(
    "status",
    [
        ChunkingStatus.EMPTY,
        ChunkingStatus.SKIPPED,
    ],
)
def test_valid_result_without_chunks(metadata, status):
    result = ChunkingResult(
        **metadata,
        status=status,
    )

    assert result.status == status
    assert result.chunks == ()
    assert result.error is None


@pytest.mark.parametrize(
    "status",
    [
        ChunkingStatus.EMPTY,
        ChunkingStatus.SKIPPED,
        ChunkingStatus.FAILED,
    ],
)
def test_non_success_cannot_retain_chunks(
    metadata, chunk, resource_error, status
):
    with pytest.raises(ValueError):
        ChunkingResult(
            **metadata,
            status=status,
            chunks=(chunk,),
            error=(
                resource_error
                if status == ChunkingStatus.FAILED
                else None
            ),
        )


def test_failed_result(metadata, resource_error):
    result = ChunkingResult(
        **metadata,
        status=ChunkingStatus.FAILED,
        error=resource_error,
    )

    assert result.chunks == ()
    assert result.error == resource_error


def test_failed_result_requires_error(metadata):
    with pytest.raises(ValueError):
        ChunkingResult(
            **metadata,
            status=ChunkingStatus.FAILED,
        )


@pytest.mark.parametrize(
    "status",
    [
        ChunkingStatus.SUCCESS,
        ChunkingStatus.EMPTY,
        ChunkingStatus.SKIPPED,
    ],
)
def test_non_failed_result_cannot_contain_error(
    metadata, chunk, resource_error, status
):
    with pytest.raises(ValueError):
        ChunkingResult(
            **metadata,
            status=status,
            chunks=(
                (chunk,)
                if status == ChunkingStatus.SUCCESS
                else ()
            ),
            error=resource_error,
        )


def test_chunking_result_is_immutable(metadata, chunk):
    result = ChunkingResult(
        **metadata,
        status=ChunkingStatus.SUCCESS,
        chunks=(chunk,),
    )

    with pytest.raises(FrozenInstanceError):
        result.status = ChunkingStatus.FAILED
