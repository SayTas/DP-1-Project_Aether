
"""Tests for structure-aware document chunking."""

from pathlib import Path
from dataclasses import replace

import pytest

from aether.modules.retrieval.models import FileRecord
from aether.modules.retrieval.extraction.models import (
    ExtractionResult,
    ExtractionStatus,
    LocationKind,
    SourceLocation,
    ExtractionError,
    ExtractionErrorKind,
    TextBlock,
)
from aether.modules.retrieval.chunking import chunker, grouping
from aether.modules.retrieval.chunking.config import ChunkingConfig
from aether.modules.retrieval.chunking.chunker import chunk_document
from aether.modules.retrieval.chunking.models import (
    ChunkingErrorKind,
    ChunkingStatus,
    SourceSpan,
)


def _block(
    text: str,
    number: int,
    kind: LocationKind = LocationKind.LINE,
    table_number: int | None = None,
) -> TextBlock:
    """Create a synthetic extracted text block."""
    return TextBlock(
        text=text,
        location=SourceLocation(
            kind=kind,
            number=number,
            table_number=table_number,
        ),
    )


def _extraction(
    *blocks: TextBlock,
    extension: str = ".txt",
) -> ExtractionResult:
    """Create an extraction result without filesystem access."""
    source = FileRecord(
        path=Path(f"synthetic{extension}"),
        extension=extension,
        size_bytes=0,
        modified_ns=0,
    )

    return ExtractionResult.from_native_blocks(
        source=source,
        extractor_version="synthetic-v1",
        blocks=blocks,
    )


def _config(
    maximum: int,
    overlap: int = 0,
) -> ChunkingConfig:
    return ChunkingConfig(
        max_characters=maximum,
        overlap_characters=overlap,
    )


def test_single_block():
    extraction = _extraction(_block("Aether", 1))

    result = chunk_document(extraction)

    assert result.status == ChunkingStatus.SUCCESS
    assert len(result.chunks) == 1
    assert result.chunks[0].text == "Aether"
    assert result.chunks[0].ordinal == 0


def test_compatible_lines_are_grouped():
    extraction = _extraction(
        _block("Aether", 1),
        _block("Local search", 2),
    )

    result = chunk_document(extraction)

    assert len(result.chunks) == 1
    assert result.chunks[0].text == "Aether\nLocal search"
    assert len(result.chunks[0].spans) == 2


def test_compatible_paragraphs_are_grouped():
    extraction = _extraction(
        _block("Introduction", 1, LocationKind.PARAGRAPH),
        _block("Objectives", 2, LocationKind.PARAGRAPH),
        extension=".docx",
    )

    result = chunk_document(extraction)

    assert len(result.chunks) == 1
    assert result.chunks[0].text == "Introduction\nObjectives"


def test_grouped_candidate_survives_pending_list_reuse():
    first = _block("Before", 1)
    second = _block("After", 2)
    third = _block("Next", 3)
    candidates = grouping.iter_chunk_candidates((first, second, third), _config(12))

    prepared = next(candidates)
    # Resuming clears the original pending list and adds the next group's block.
    final, = candidates

    assert prepared.blocks == (first, second)
    assert final.blocks == (third,)
    assert prepared.length == 12
    assert prepared.location == first.location
    chunk = prepared.materialize(0)
    assert chunk.text == "Before\nAfter"
    assert chunk.spans == (
        SourceSpan(first.location, 0, len(first.text)),
        SourceSpan(second.location, 0, len(second.text)),
    )


def test_grouping_respects_character_budget():
    extraction = _extraction(
        _block("Aether", 1),
        _block("Local search", 2),
        _block("Find documents", 3),
    )

    result = chunk_document(extraction, _config(20))

    assert [chunk.text for chunk in result.chunks] == [
        "Aether\nLocal search",
        "Find documents",
    ]


@pytest.mark.parametrize(
    "maximum, expected_count",
    [
        (10, 2),
        (11, 1),
        (12, 1),
    ],
)
def test_separator_counts_toward_budget(
    maximum, expected_count
):
    extraction = _extraction(
        _block("12345", 1),
        _block("67890", 2),
    )

    result = chunk_document(
        extraction,
        _config(maximum),
    )

    assert len(result.chunks) == expected_count

    assert all(
        len(chunk.text) <= maximum
        for chunk in result.chunks
    )


def test_csv_rows_remain_independent():
    extraction = _extraction(
        _block("00127 | Nadia", 1, LocationKind.ROW),
        _block("00128 | Karim", 2, LocationKind.ROW),
        extension=".csv",
    )

    result = chunk_document(extraction)

    assert [chunk.text for chunk in result.chunks] == [
        "00127 | Nadia",
        "00128 | Karim",
    ]


def test_docx_table_rows_remain_independent():
    extraction = _extraction(
        _block("Name | Score", 1, LocationKind.TABLE_ROW, 1),
        _block("Nadia | 95", 2, LocationKind.TABLE_ROW, 1),
        extension=".docx",
    )

    result = chunk_document(extraction)

    assert len(result.chunks) == 2
    assert result.chunks[0].text == "Name | Score"
    assert result.chunks[1].text == "Nadia | 95"


def test_pdf_pages_remain_independent():
    extraction = _extraction(
        _block("Page one", 1, LocationKind.PAGE),
        _block("Page two", 2, LocationKind.PAGE),
        extension=".pdf",
    )

    result = chunk_document(extraction)

    assert len(result.chunks) == 2
    assert result.chunks[0].text == "Page one"
    assert result.chunks[1].text == "Page two"


def test_docx_mixed_structure_preserves_order():
    extraction = _extraction(
        _block("Introduction", 1, LocationKind.PARAGRAPH),
        _block("Objectives", 2, LocationKind.PARAGRAPH),
        _block("Name | Score", 1, LocationKind.TABLE_ROW, 1),
        _block("Nadia | 95", 2, LocationKind.TABLE_ROW, 1),
        _block("Conclusion", 3, LocationKind.PARAGRAPH),
        extension=".docx",
    )

    result = chunk_document(extraction)

    assert [chunk.text for chunk in result.chunks] == [
        "Introduction\nObjectives",
        "Name | Score",
        "Nadia | 95",
        "Conclusion",
    ]

    assert [
        chunk.ordinal for chunk in result.chunks
    ] == [0, 1, 2, 3]


def test_exact_size_block_remains_intact():
    extraction = _extraction(
        _block("1234567890", 1)
    )

    result = chunk_document(extraction, _config(10))

    assert len(result.chunks) == 1
    assert result.chunks[0].text == "1234567890"


def test_empty_blocks_are_ignored():
    extraction = _extraction(
        _block("", 1),
        _block("Aether", 2),
        _block("", 3),
    )

    result = chunk_document(extraction)

    assert len(result.chunks) == 1
    assert result.chunks[0].text == "Aether"
    assert result.chunks[0].spans[0].location.number == 2


def test_final_pending_block_is_not_lost():
    extraction = _extraction(
        _block("12345", 1),
        _block("67890", 2),
        _block("ABCDE", 3),
    )

    result = chunk_document(extraction, _config(5))

    assert [chunk.text for chunk in result.chunks] == [
        "12345",
        "67890",
        "ABCDE",
    ]



# Batch B: Splitting, overlap and provenance


def test_oversized_block_fixed_boundary():
    extraction = _extraction(
        _block("ABCDEFGHIJKLMNOPQRSTUVWXYZ", 1)
    )

    result = chunk_document(
        extraction,
        _config(10, 2),
    )

    assert result.status == ChunkingStatus.SUCCESS

    assert [chunk.text for chunk in result.chunks] == [
        "ABCDEFGHIJ",
        "IJKLMNOPQR",
        "QRSTUVWXYZ",
    ]


def test_whitespace_boundary_is_preferred():
    extraction = _extraction(
        _block(
            "Aether supports local document search.",
            1,
        )
    )

    result = chunk_document(
        extraction,
        _config(20, 3),
    )

    first_chunk = result.chunks[0]

    assert first_chunk.text == "Aether supports "
    assert first_chunk.spans[0].end_offset == 16


def test_split_block_offsets():
    extraction = _extraction(
        _block("ABCDEFGHIJKLMNOPQRSTUVWXYZ", 1)
    )

    result = chunk_document(
        extraction,
        _config(10, 2),
    )

    assert [
        (
            chunk.spans[0].start_offset,
            chunk.spans[0].end_offset,
        )
        for chunk in result.chunks
    ] == [
        (0, 10),
        (8, 18),
        (16, 26),
    ]


@pytest.mark.parametrize("overlap", [0, 1, 3, 9])
def test_configured_overlap(overlap):
    extraction = _extraction(
        _block("ABCDEFGHIJKLMNOPQRSTUVWXYZ", 1)
    )

    result = chunk_document(
        extraction,
        _config(10, overlap),
    )

    for previous, current in zip(
        result.chunks,
        result.chunks[1:],
    ):
        previous_span = previous.spans[0]
        current_span = current.spans[0]

        assert (
            previous_span.end_offset
            - current_span.start_offset
        ) == overlap

        assert (
            current_span.start_offset
            > previous_span.start_offset
        )


def test_minimum_chunk_size():
    extraction = _extraction(
        _block("ABC", 1)
    )

    result = chunk_document(
        extraction,
        _config(1),
    )

    assert [chunk.text for chunk in result.chunks] == [
        "A",
        "B",
        "C",
    ]


def test_maximum_overlap_still_makes_progress():
    extraction = _extraction(
        _block("ABCDEFG", 1)
    )

    result = chunk_document(
        extraction,
        _config(4, 3),
    )

    assert [chunk.text for chunk in result.chunks] == [
        "ABCD",
        "BCDE",
        "CDEF",
        "DEFG",
    ]


def test_mixed_normal_and_oversized_blocks():
    extraction = _extraction(
        _block("Aether", 1),
        _block("Search", 2),
        _block("ABCDEFGHIJKLMNOPQRSTUVWXYZ", 3),
        _block("Local", 4),
        _block("Files", 5),
    )

    result = chunk_document(
        extraction,
        _config(15, 3),
    )

    assert [chunk.text for chunk in result.chunks] == [
        "Aether\nSearch",
        "ABCDEFGHIJKLMNO",
        "MNOPQRSTUVWXYZ",
        "Local\nFiles",
    ]

    assert [
        chunk.ordinal for chunk in result.chunks
    ] == [0, 1, 2, 3]


@pytest.mark.parametrize(
    "kind, extension",
    [
        (LocationKind.ROW, ".csv"),
        (LocationKind.TABLE_ROW, ".docx"),
        (LocationKind.PAGE, ".pdf"),
    ],
)
def test_overlap_does_not_cross_independent_blocks(
    kind, extension
):
    table_number = (
        1 if kind == LocationKind.TABLE_ROW else None
    )

    extraction = _extraction(
        _block("ABCDEFGHIJKLM", 1, kind, table_number),
        _block("XYZ", 2, kind, table_number),
        extension=extension,
    )

    result = chunk_document(
        extraction,
        _config(10, 2),
    )

    assert len(result.chunks) == 3

    final_chunk = result.chunks[-1]

    assert final_chunk.text == "XYZ"
    assert len(final_chunk.spans) == 1
    assert final_chunk.spans[0].location.number == 2
    assert final_chunk.spans[0].start_offset == 0


@pytest.mark.parametrize(
    "text",
    [
        "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
        "Aether supports local document search.",
        "বাংলা ভাষায় তথ্য অনুসন্ধান",
        "English বাংলা 中文 😀🚀",
        "Cafe\u0301 and naïve text",
        "First line\nSecond line\tThird line",
    ],
)
def test_split_chunks_preserve_complete_source_coverage(
    text
):
    extraction = _extraction(_block(text, 1))

    config = _config(8, 2)
    result = chunk_document(extraction, config)

    assert result.status == ChunkingStatus.SUCCESS

    covered = set()

    for chunk in result.chunks:
        assert 0 < len(chunk.text) <= config.max_characters
        assert len(chunk.spans) == 1

        span = chunk.spans[0]

        assert (
            0 <= span.start_offset
            < span.end_offset
            <= len(text)
        )

        assert chunk.text == text[
            span.start_offset:span.end_offset
        ]

        covered.update(
            range(span.start_offset, span.end_offset)
        )

    assert covered == set(range(len(text)))


@pytest.mark.parametrize(
    "text",
    [" \t\n\u2003" * 5, "Start" + " \t\u2003" * 5 + "End"],
    ids=["whitespace-only", "embedded-whitespace"],
)
@pytest.mark.parametrize("overlap", [0, 2, 7])
def test_oversized_whitespace_preserves_exact_text(text, overlap):
    block = _block(text, 1)
    config = ChunkingConfig(
        max_characters=8,
        overlap_characters=overlap,
        max_chunks=len(text),
    )
    result = chunk_document(_extraction(block), config)

    assert result.status == ChunkingStatus.SUCCESS
    assert len(result.chunks) > 1
    assert any(chunk.text.isspace() for chunk in result.chunks)
    reconstructed = []
    covered_until = 0
    for chunk in result.chunks:
        span, = chunk.spans
        assert span.location == block.location
        assert span.start_offset == max(0, covered_until - overlap)
        assert covered_until < span.end_offset <= len(text)
        assert 0 < len(chunk.text) <= config.max_characters
        assert chunk.text == text[span.start_offset:span.end_offset]
        reconstructed.append(chunk.text[covered_until - span.start_offset:])
        covered_until = span.end_offset

    assert covered_until == len(text)
    assert "".join(reconstructed) == text


def test_grouped_chunk_can_be_reconstructed():
    blocks = (
        _block("Aether", 1),
        _block("Local search", 2),
        _block("Find documents", 3),
    )

    extraction = _extraction(*blocks)
    result = chunk_document(extraction)

    by_location = {
        block.location: block.text
        for block in blocks
    }

    for chunk in result.chunks:
        reconstructed = "\n".join(
            by_location[span.location][
                span.start_offset:span.end_offset
            ]
            for span in chunk.spans
        )

        assert reconstructed == chunk.text


def test_split_chunks_preserve_source_location():
    location = SourceLocation(
        kind=LocationKind.TABLE_ROW,
        number=3,
        table_number=2,
    )

    extraction = _extraction(
        TextBlock("ABCDEFGHIJKLMNOPQRSTUVWXYZ", location),
        extension=".docx",
    )

    result = chunk_document(
        extraction,
        _config(10, 2),
    )

    assert len(result.chunks) == 3

    for chunk in result.chunks:
        assert chunk.spans[0].location == location


def test_ordinary_grouping_does_not_add_overlap():
    extraction = _extraction(
        _block("12345", 1),
        _block("67890", 2),
    )

    result = chunk_document(
        extraction,
        _config(10, 3),
    )

    assert [chunk.text for chunk in result.chunks] == [
        "12345",
        "67890",
    ]



# Batch C: Extraction outcomes and resource safeguards


@pytest.mark.parametrize(
    "extraction_status, expected_status",
    [
        (ExtractionStatus.EMPTY, ChunkingStatus.EMPTY),
        (ExtractionStatus.NEEDS_OCR, ChunkingStatus.SKIPPED),
        (ExtractionStatus.UNSUPPORTED, ChunkingStatus.SKIPPED),
        (ExtractionStatus.FAILED, ChunkingStatus.SKIPPED),
    ],
)
def test_extraction_status_mapping(
    extraction_status, expected_status
):
    extraction = replace(
        _extraction(),
        status=extraction_status,
    )

    result = chunk_document(extraction)

    assert result.status == expected_status
    assert result.extraction_status == extraction_status
    assert result.chunks == ()
    assert result.error is None


def test_metadata_is_preserved():
    extraction = _extraction(
        _block("Aether", 1)
    )

    config = _config(100, 10)

    result = chunk_document(extraction, config)

    assert result.source == extraction.source
    assert result.extraction_status == extraction.status

    assert (
        result.extractor_version
        == extraction.extractor_version
    )

    assert result.chunker_version == "chunker-v1"
    assert result.config == config


def test_partial_extraction_produces_native_chunks():
    extraction = replace(
        _extraction(
            _block("Native text", 1, LocationKind.PAGE),
            extension=".pdf",
        ),
        status=ExtractionStatus.PARTIAL,
        ocr_locations=(
            SourceLocation(LocationKind.PAGE, 2),
        ),
    )

    result = chunk_document(extraction)

    assert result.status == ChunkingStatus.SUCCESS
    assert result.extraction_status == ExtractionStatus.PARTIAL
    assert result.chunks[0].text == "Native text"
    assert result.ocr_locations == extraction.ocr_locations


def test_partial_extraction_preserves_errors():
    extraction_error = ExtractionError(
        error_type="SyntheticPageError",
        message="Could not extract page two.",
        location=SourceLocation(LocationKind.PAGE, 2),
        kind=ExtractionErrorKind.MALFORMED_DOCUMENT,
    )

    extraction = replace(
        _extraction(
            _block("Native text", 1, LocationKind.PAGE),
            extension=".pdf",
        ),
        status=ExtractionStatus.PARTIAL,
        errors=(extraction_error,),
    )

    result = chunk_document(extraction)

    assert result.status == ChunkingStatus.SUCCESS
    assert result.extraction_errors == (extraction_error,)
    assert result.error is None


def test_ocr_only_extraction_preserves_candidates():
    locations = (
        SourceLocation(LocationKind.PAGE, 1),
        SourceLocation(LocationKind.PAGE, 2),
    )

    extraction = replace(
        _extraction(extension=".pdf"),
        status=ExtractionStatus.NEEDS_OCR,
        ocr_locations=locations,
    )

    result = chunk_document(extraction)

    assert result.status == ChunkingStatus.SKIPPED
    assert result.ocr_locations == locations
    assert result.chunks == ()


def test_failed_extraction_preserves_errors_and_ocr():
    extraction_error = ExtractionError(
        error_type="SyntheticPageError",
        message="Native extraction failed.",
        location=SourceLocation(LocationKind.PAGE, 1),
        kind=ExtractionErrorKind.MALFORMED_DOCUMENT,
    )

    locations = (
        SourceLocation(LocationKind.PAGE, 2),
    )

    extraction = replace(
        _extraction(extension=".pdf"),
        status=ExtractionStatus.FAILED,
        errors=(extraction_error,),
        ocr_locations=locations,
    )

    result = chunk_document(extraction)

    assert result.status == ChunkingStatus.SKIPPED
    assert result.extraction_errors == (extraction_error,)
    assert result.ocr_locations == locations
    assert result.chunks == ()
    assert result.error is None


def test_missing_extractor_version_is_preserved():
    extraction = replace(
        _extraction(),
        status=ExtractionStatus.FAILED,
        extractor_version=None,
    )

    result = chunk_document(extraction)

    assert result.extractor_version is None


@pytest.mark.parametrize(
    "max_chunks, expected_status, expected_count",
    [
        (2, ChunkingStatus.FAILED, 0),
        (3, ChunkingStatus.SUCCESS, 3),
        (4, ChunkingStatus.SUCCESS, 3),
    ],
)
def test_chunk_count_budget(
    max_chunks, expected_status, expected_count
):
    extraction = _extraction(
        _block("ABCDEFGHIJKLMNOPQRSTUVWXYZ", 1)
    )

    config = ChunkingConfig(
        max_characters=10,
        overlap_characters=2,
        max_chunks=max_chunks,
    )

    result = chunk_document(extraction, config)

    assert result.status == expected_status
    assert len(result.chunks) == expected_count

    if expected_status == ChunkingStatus.FAILED:
        assert result.error is not None
        assert result.error.kind == ChunkingErrorKind.RESOURCE_LIMIT
    else:
        assert result.error is None


def test_grouping_also_enforces_chunk_count_budget():
    extraction = _extraction(
        _block("12345", 1),
        _block("67890", 2),
        _block("ABCDE", 3),
    )

    config = ChunkingConfig(
        max_characters=5,
        overlap_characters=0,
        max_chunks=2,
    )

    result = chunk_document(extraction, config)

    assert result.status == ChunkingStatus.FAILED
    assert result.chunks == ()
    assert result.error.kind == ChunkingErrorKind.RESOURCE_LIMIT

    assert result.error.location == SourceLocation(
        LocationKind.LINE, 3
    )


def test_mixed_chunk_count_budget_stops_splitting_at_first_excess_chunk(monkeypatch):
    oversized = _block("ABCDEFGHIJKLMNOPQRSTUVWXYZ", 3)
    extraction = _extraction(_block("one", 1), _block("two", 2), oversized)
    config = ChunkingConfig(max_characters=10, overlap_characters=2, max_chunks=2)
    split_spans = grouping.iter_block_spans

    def limited_split(*args, **kwargs):
        for index, span in enumerate(split_spans(*args, **kwargs)):
            if index == 2:
                pytest.fail("Splitting continued after the first excess chunk.")
            yield span

    monkeypatch.setattr(grouping, "iter_block_spans", limited_split)

    result = chunk_document(extraction, config)

    assert result.status == ChunkingStatus.FAILED
    assert result.chunks == ()
    assert result.error is not None
    assert result.error.kind == ChunkingErrorKind.RESOURCE_LIMIT
    assert result.error.location == oversized.location


def test_resource_failure_preserves_extraction_context():
    extraction = replace(
        _extraction(
            _block(
                "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
                1,
                LocationKind.PAGE,
            ),
            extension=".pdf",
        ),
        status=ExtractionStatus.PARTIAL,
        ocr_locations=(
            SourceLocation(LocationKind.PAGE, 2),
        ),
    )

    config = ChunkingConfig(
        max_characters=10,
        overlap_characters=2,
        max_chunks=1,
    )

    result = chunk_document(extraction, config)

    assert result.status == ChunkingStatus.FAILED
    assert result.extraction_status == ExtractionStatus.PARTIAL
    assert result.source == extraction.source
    assert result.ocr_locations == extraction.ocr_locations
    assert result.config == config
    assert result.chunks == ()


@pytest.mark.parametrize("limit", [2, 3])
def test_grouped_output_budget_counts_unicode_code_points_and_separator(limit):
    extraction = _extraction(_block("é", 1), _block("🚀", 2))
    config = ChunkingConfig(max_output_characters=limit)

    result = chunk_document(extraction, config)

    if limit == 3:
        assert result.status == ChunkingStatus.SUCCESS
        assert [chunk.text for chunk in result.chunks] == ["é\n🚀"]
        assert result.error is None
    else:
        assert result.status == ChunkingStatus.FAILED
        assert result.chunks == ()
        assert result.error.kind == ChunkingErrorKind.RESOURCE_LIMIT
        assert result.error.message == "Maximum output character count exceeded (3 > 2)."
        assert result.error.location == extraction.blocks[0].location


@pytest.mark.parametrize("limit", [6, 7])
def test_split_output_budget_counts_overlap_and_short_final_span(limit):
    extraction = _extraction(_block("ABCDEF", 1))
    config = ChunkingConfig(max_characters=4, overlap_characters=1, max_output_characters=limit)

    result = chunk_document(extraction, config)

    if limit == 7:
        assert result.status == ChunkingStatus.SUCCESS
        assert [chunk.text for chunk in result.chunks] == ["ABCD", "DEF"]
        assert result.error is None
    else:
        assert result.status == ChunkingStatus.FAILED
        assert result.chunks == ()
        assert result.error.kind == ChunkingErrorKind.RESOURCE_LIMIT
        assert result.error.message == "Maximum output character count exceeded (7 > 6)."
        assert result.error.location == extraction.blocks[0].location


def test_output_budget_failure_preserves_extraction_context():
    first = _block("ABC", 1, LocationKind.PAGE)
    rejected = _block("DEF", 3, LocationKind.PAGE)
    ocr_location = SourceLocation(LocationKind.PAGE, 2)
    page_error = ExtractionError(
        error_type="SyntheticPageError",
        message="Could not extract page four.",
        location=SourceLocation(LocationKind.PAGE, 4),
        kind=ExtractionErrorKind.MALFORMED_DOCUMENT,
    )
    extraction = replace(
        _extraction(first, rejected, extension=".pdf"),
        status=ExtractionStatus.PARTIAL,
        ocr_locations=(ocr_location,),
        errors=(page_error,),
    )
    config = ChunkingConfig(max_output_characters=5)

    result = chunk_document(extraction, config)

    assert result.status == ChunkingStatus.FAILED
    assert result.chunks == ()
    assert result.error.kind == ChunkingErrorKind.RESOURCE_LIMIT
    assert result.error.location == rejected.location
    assert result.source == extraction.source
    assert result.extraction_status == ExtractionStatus.PARTIAL
    assert result.extraction_errors == (page_error,)
    assert result.ocr_locations == (ocr_location,)
    assert result.extractor_version == extraction.extractor_version
    assert result.chunker_version == "chunker-v1"
    assert result.config == config


@pytest.mark.parametrize("candidate_kind", ["grouped", "split"])
@pytest.mark.parametrize(
    "max_chunks, max_output_characters, expected_message",
    [
        (1, 10, "Maximum chunk count exceeded."),
        (2, 5, "Maximum output character count exceeded (10 > 5)."),
        (1, 5, "Maximum chunk count exceeded."),
    ],
)
def test_resource_rejection_stops_before_materializing_candidate(
    monkeypatch, candidate_kind, max_chunks, max_output_characters, expected_message
):
    materialized_texts = []
    constructed_ordinals = []
    inspected_locations = []

    class ObservedText(str):
        def __getitem__(self, key):
            value = super().__getitem__(key)
            if isinstance(key, slice):
                materialized_texts.append(value)
            return value

    class ObservedSeparator(str):
        def join(self, parts):
            value = super().join(parts)
            materialized_texts.append(value)
            return value

    if candidate_kind == "grouped":
        texts = ("ab", "cd", "ef", "gh", "ij", "kl")
        blocks = [_block(text, index) for index, text in enumerate(texts, start=1)]
        rejected_location = blocks[2].location
        accepted_text = "ab\ncd"
    else:
        blocks = [_block(ObservedText("ABCDEFGHIJK"), 1)]
        rejected_location = blocks[0].location
        accepted_text = "ABCDE"

    original_chunk = grouping.Chunk
    original_candidates = chunker.iter_chunk_candidates

    def record_chunk(*, ordinal, text, spans):
        constructed_ordinals.append(ordinal)
        return original_chunk(ordinal=ordinal, text=text, spans=spans)

    def observe_candidates(blocks, config):
        for index, candidate in enumerate(original_candidates(blocks, config)):
            if index == 2:
                pytest.fail("Iteration continued after the first rejected candidate.")
            inspected_locations.append(candidate.location)
            yield candidate

    monkeypatch.setattr(grouping, "BLOCK_SEPARATOR", ObservedSeparator("\n"))
    monkeypatch.setattr(grouping, "Chunk", record_chunk)
    monkeypatch.setattr(chunker, "iter_chunk_candidates", observe_candidates)
    config = ChunkingConfig(
        max_characters=5,
        overlap_characters=1,
        max_chunks=max_chunks,
        max_output_characters=max_output_characters,
    )

    result = chunk_document(_extraction(*blocks), config)

    assert result.status == ChunkingStatus.FAILED
    assert result.chunks == ()
    assert result.error.kind == ChunkingErrorKind.RESOURCE_LIMIT
    assert result.error.message == expected_message
    assert result.error.location == rejected_location
    assert inspected_locations == [blocks[0].location, rejected_location]
    assert materialized_texts == [accepted_text]
    assert constructed_ordinals == [0]


def test_chunking_is_deterministic():
    extraction = _extraction(
        _block("Aether local search", 1),
        _block("ABCDEFGHIJKLMNOPQRSTUVWXYZ", 2),
        _block("Find files", 3),
    )

    config = _config(10, 2)

    first = chunk_document(extraction, config)
    second = chunk_document(extraction, config)

    assert first == second


def test_effective_configuration_is_recorded():
    extraction = _extraction(
        _block("ABCDEFGHIJKLMNOPQRSTUVWXYZ", 1)
    )

    first_config = _config(10, 2)
    second_config = _config(15, 3)

    first = chunk_document(extraction, first_config)
    second = chunk_document(extraction, second_config)

    assert first.config == first_config
    assert second.config == second_config
    assert first.chunks != second.chunks


def test_chunking_does_not_open_source(monkeypatch):
    extraction = _extraction(
        _block("Aether", 1)
    )

    def forbidden_open(*args, **kwargs):
        pytest.fail("Chunking must not open source files.")

    monkeypatch.setattr("builtins.open", forbidden_open)
    monkeypatch.setattr("io.open", forbidden_open)
    monkeypatch.setattr("os.open", forbidden_open)

    result = chunk_document(extraction)

    assert result.status == ChunkingStatus.SUCCESS
    assert result.chunks[0].text == "Aether"


def test_empty_extraction_produces_no_chunks():
    extraction = _extraction()

    result = chunk_document(extraction)

    assert result.status == ChunkingStatus.EMPTY
    assert result.chunks == ()
    assert result.error is None
