
"""Integration tests for discovery, extraction and chunking."""

from pathlib import Path

import pytest
from docx import Document
from pypdf import PdfWriter

from aether.modules.retrieval.scanner import scan_directory
from aether.modules.retrieval.extraction.composition import (
    create_default_service,
)
from aether.modules.retrieval.extraction.models import (
    ExtractionStatus,
    LocationKind,
    SourceLocation,
)
from aether.modules.retrieval.chunking.chunker import chunk_document
from aether.modules.retrieval.chunking.config import ChunkingConfig
from aether.modules.retrieval.chunking.models import (
    ChunkingErrorKind,
    ChunkingStatus,
    SourceSpan,
)


@pytest.fixture
def run_pipeline(discover_source):
    """Execute the production retrieval preparation pipeline."""

    def run(path: Path, config=None):
        original_bytes = path.read_bytes()
        original_stat = path.stat()

        source = discover_source(path)

        extraction = create_default_service().extract(
            source,
            path.parent,
        )

        result = (
            chunk_document(extraction)
            if config is None
            else chunk_document(extraction, config)
        )

        assert path.read_bytes() == original_bytes
        assert path.stat().st_mtime_ns == original_stat.st_mtime_ns
        assert result.source == source

        assert result.extraction_status == extraction.status
        assert result.extractor_version == extraction.extractor_version
        assert result.extraction_errors == extraction.errors
        assert result.ocr_locations == extraction.ocr_locations

        return extraction, result

    return run


def test_txt_pipeline(tmp_path, run_pipeline):
    path = tmp_path / "notes.txt"

    path.write_text(
        "Aether\n\nLocal search\n",
        encoding="utf-8",
    )

    extraction, result = run_pipeline(path)

    assert extraction.status == ExtractionStatus.SUCCESS
    assert result.status == ChunkingStatus.SUCCESS

    assert len(result.chunks) == 1
    assert result.chunks[0].text == "Aether\nLocal search"

    assert [
        span.location.number
        for span in result.chunks[0].spans
    ] == [1, 3]


def test_csv_pipeline(tmp_path, run_pipeline):
    path = tmp_path / "students.csv"

    path.write_text(
        "ID,Name,Score\n"
        "00127,Nadia,95\n"
        "00128,Karim,87\n",
        encoding="utf-8",
    )

    extraction, result = run_pipeline(path)

    assert extraction.status == ExtractionStatus.SUCCESS
    assert result.status == ChunkingStatus.SUCCESS

    assert [
        chunk.text for chunk in result.chunks
    ] == [
        "ID | Name | Score",
        "00127 | Nadia | 95",
        "00128 | Karim | 87",
    ]

    assert extraction.blocks[1].cells == (
        "00127", "Nadia", "95"
    )

    assert [
        chunk.spans[0].location.number
        for chunk in result.chunks
    ] == [1, 2, 3]


def test_docx_pipeline(tmp_path, run_pipeline):
    path = tmp_path / "report.docx"

    document = Document()

    document.add_paragraph("Introduction")
    document.add_paragraph("Objectives")

    table = document.add_table(rows=2, cols=2)

    table.cell(0, 0).text = "Name"
    table.cell(0, 1).text = "Score"
    table.cell(1, 0).text = "Nadia"
    table.cell(1, 1).text = "95"

    document.add_paragraph("Conclusion")
    document.save(path)

    extraction, result = run_pipeline(path)

    assert extraction.status == ExtractionStatus.SUCCESS
    assert result.status == ChunkingStatus.SUCCESS

    assert [
        chunk.text for chunk in result.chunks
    ] == [
        "Introduction\nObjectives",
        "Name | Score",
        "Nadia | 95",
        "Conclusion",
    ]

    assert result.chunks[1].spans[0].location == (
        SourceLocation(LocationKind.TABLE_ROW, 1, 1)
    )

    assert result.chunks[2].spans[0].location == (
        SourceLocation(LocationKind.TABLE_ROW, 2, 1)
    )


def test_docx_paragraphs_group_across_blank_table(tmp_path, run_pipeline):
    path = tmp_path / "blank_table.docx"
    document = Document()
    document.add_paragraph("Before")
    document.add_table(rows=1, cols=2)
    document.add_paragraph("After")
    document.save(path)

    extraction, result = run_pipeline(path)

    assert extraction.status == ExtractionStatus.SUCCESS
    assert result.status == ChunkingStatus.SUCCESS
    assert [(block.text, block.location) for block in extraction.blocks] == [
        ("Before", SourceLocation(LocationKind.PARAGRAPH, 1)),
        ("After", SourceLocation(LocationKind.PARAGRAPH, 2)),
    ]
    chunk, = result.chunks
    assert chunk.ordinal == 0
    assert chunk.text == "Before\nAfter"
    assert chunk.spans == (
        SourceSpan(extraction.blocks[0].location, 0, len("Before")),
        SourceSpan(extraction.blocks[1].location, 0, len("After")),
    )


def test_pdf_pipeline(
    tmp_path, run_pipeline, add_text_page
):
    path = tmp_path / "report.pdf"

    writer = PdfWriter()

    add_text_page(writer, "First page")
    writer.add_blank_page(width=595, height=842)
    add_text_page(writer, "Third page")

    writer.write(path)

    extraction, result = run_pipeline(path)

    assert extraction.status == ExtractionStatus.SUCCESS
    assert result.status == ChunkingStatus.SUCCESS

    assert [
        chunk.text.strip()
        for chunk in result.chunks
    ] == [
        "First page",
        "Third page",
    ]

    assert [
        chunk.spans[0].location.number
        for chunk in result.chunks
    ] == [1, 3]

    assert all(
        chunk.spans[0].location.kind == LocationKind.PAGE
        for chunk in result.chunks
    )


def test_mixed_directory_pipeline(
    tmp_path, run_pipeline, add_text_page
):
    (tmp_path / "notes.txt").write_text(
        "Aether notes",
        encoding="utf-8",
    )

    (tmp_path / "students.csv").write_text(
        "ID,Name\n00127,Nadia\n",
        encoding="utf-8",
    )

    document = Document()
    document.add_paragraph("Aether report")
    document.save(tmp_path / "report.docx")

    writer = PdfWriter()
    add_text_page(writer, "Aether PDF")
    writer.write(tmp_path / "report.pdf")

    (tmp_path / "ignored.bin").write_bytes(b"ignored")

    scan = scan_directory(tmp_path)

    assert scan.errors == []

    assert {
        record.extension for record in scan.files
    } == {
        ".txt", ".csv", ".docx", ".pdf"
    }

    assert len(scan.files) == 4

    for record in scan.files:
        extraction, result = run_pipeline(record.path)

        assert extraction.status == ExtractionStatus.SUCCESS
        assert result.status == ChunkingStatus.SUCCESS
        assert result.chunks


def test_empty_document_pipeline(tmp_path, run_pipeline):
    path = tmp_path / "empty.txt"
    path.write_text("", encoding="utf-8")

    extraction, result = run_pipeline(path)

    assert extraction.status == ExtractionStatus.EMPTY
    assert result.status == ChunkingStatus.EMPTY
    assert result.chunks == ()
    assert result.error is None


def test_malformed_document_pipeline(tmp_path, run_pipeline):
    path = tmp_path / "broken.docx"
    path.write_bytes(b"Not a valid DOCX document.")

    extraction, result = run_pipeline(path)

    assert extraction.status == ExtractionStatus.FAILED
    assert extraction.errors

    assert result.status == ChunkingStatus.SKIPPED
    assert result.extraction_errors == extraction.errors
    assert result.chunks == ()
    assert result.error is None


def test_resource_limit_pipeline(tmp_path, run_pipeline):
    path = tmp_path / "long.txt"

    path.write_text(
        "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
        encoding="utf-8",
    )

    config = ChunkingConfig(
        max_characters=10,
        overlap_characters=2,
        max_chunks=2,
    )

    extraction, result = run_pipeline(path, config)

    assert extraction.status == ExtractionStatus.SUCCESS
    assert result.status == ChunkingStatus.FAILED

    assert result.error is not None
    assert result.error.kind == ChunkingErrorKind.RESOURCE_LIMIT
    assert result.chunks == ()


def test_high_overlap_pipeline_limits_amplified_output(tmp_path, run_pipeline):
    path = tmp_path / "high_overlap.txt"
    path.write_text("x" * 288, encoding="utf-8")

    def config(output_limit):
        return ChunkingConfig(
            max_characters=256,
            overlap_characters=255,
            max_chunks=40,
            max_output_characters=output_limit,
        )

    extraction, accepted = run_pipeline(path, config(8_448))
    _, rejected = run_pipeline(path, config(4_096))

    assert extraction.status == ExtractionStatus.SUCCESS
    assert len(extraction.blocks[0].text) == 288
    assert accepted.status == ChunkingStatus.SUCCESS
    assert len(accepted.chunks) == 33
    assert sum(len(chunk.text) for chunk in accepted.chunks) == 8_448
    assert rejected.status == ChunkingStatus.FAILED
    assert rejected.chunks == ()
    assert rejected.error.kind == ChunkingErrorKind.RESOURCE_LIMIT
    assert rejected.error.message == "Maximum output character count exceeded (4352 > 4096)."
    assert rejected.error.location == extraction.blocks[0].location


def test_ocr_only_pdf_pipeline(tmp_path, run_pipeline, add_image_page):
    path = tmp_path / "scanned.pdf"

    writer = PdfWriter()
    add_image_page(writer)
    writer.write(path)

    extraction, result = run_pipeline(path)

    assert extraction.status == ExtractionStatus.NEEDS_OCR
    assert result.status == ChunkingStatus.SKIPPED

    assert result.chunks == ()

    assert result.ocr_locations == (
        SourceLocation(LocationKind.PAGE, 1),
    )


def test_partial_pdf_pipeline(
    tmp_path, run_pipeline, add_text_page, add_image_page
):
    path = tmp_path / "mixed.pdf"

    writer = PdfWriter()

    add_text_page(writer, "First page")
    add_image_page(writer)
    add_text_page(writer, "Third page")

    writer.write(path)

    extraction, result = run_pipeline(path)

    assert extraction.status == ExtractionStatus.PARTIAL
    assert result.status == ChunkingStatus.SUCCESS

    assert [
        chunk.spans[0].location.number
        for chunk in result.chunks
    ] == [1, 3]

    assert result.ocr_locations == (
        SourceLocation(LocationKind.PAGE, 2),
    )


@pytest.mark.parametrize(
    "extension, kind",
    [
        (".txt", LocationKind.LINE),
        (".csv", LocationKind.ROW),
    ],
)
def test_pipeline_preserves_exact_provenance(
    tmp_path, run_pipeline, extension, kind
):
    path = tmp_path / f"long{extension}"

    path.write_text(
        "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
        encoding="utf-8",
    )

    config = ChunkingConfig(
        max_characters=10,
        overlap_characters=2,
    )

    extraction, result = run_pipeline(path, config)

    assert result.status == ChunkingStatus.SUCCESS

    original = extraction.blocks[0].text
    covered = set()

    for chunk in result.chunks:
        span = chunk.spans[0]

        assert span.location.kind == kind

        assert chunk.text == original[
            span.start_offset:span.end_offset
        ]

        assert len(chunk.text) <= config.max_characters

        covered.update(
            range(span.start_offset, span.end_offset)
        )

    assert covered == set(range(len(original)))
