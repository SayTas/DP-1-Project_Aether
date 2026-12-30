"""Integration tests for the built-in scanner and extraction composition."""

from pathlib import Path

import pytest
from docx import Document
from pypdf import PdfWriter

from aether.modules.retrieval.extraction.composition import (
    create_default_registry,
    create_default_service,
)
from aether.modules.retrieval.extraction.limits import ExtractionLimits
from aether.modules.retrieval.extraction.models import (
    ExtractionErrorKind,
    ExtractionStatus,
    LocationKind,
    SourceLocation,
    TextBlock,
)
from aether.modules.retrieval.extraction.registry import ExtractorRegistry
from aether.modules.retrieval.extraction.service import ExtractionService
from aether.modules.retrieval.extraction.txt import TxtExtractor
from aether.modules.retrieval.scanner import SUPPORTED_EXTENSIONS, scan_directory


@pytest.fixture
def approved_collection(tmp_path: Path, add_text_page) -> Path:
    root = tmp_path.resolve() / "approved"
    root.mkdir()
    (root / "notes.TXT").write_text("First\n\nThird", encoding="utf-8-sig")
    (root / "items.csv").write_bytes(b"ID,Item\r\n\r\n007,Paper\r\n")

    document = Document()
    document.add_paragraph("Opening")
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Code"
    table.cell(0, 1).text = "007"
    document.add_paragraph("Closing")
    document.save(root / "memo.docx")

    writer = PdfWriter()
    writer.add_blank_page(width=595, height=842)
    add_text_page(writer, "Native PDF")
    writer.write(root / "report.pdf")
    return root


def test_scans_and_extracts_every_builtin_format(approved_collection: Path):
    scan = scan_directory(approved_collection)
    assert scan.errors == []
    service = create_default_service()
    expected = {
        "notes.TXT": (
            ".txt",
            "txt-v1",
            (
                TextBlock("First", SourceLocation(LocationKind.LINE, 1)),
                TextBlock("Third", SourceLocation(LocationKind.LINE, 3)),
            ),
        ),
        "items.csv": (
            ".csv",
            "csv-v1",
            (
                TextBlock("ID | Item", SourceLocation(LocationKind.ROW, 1), ("ID", "Item")),
                TextBlock("007 | Paper", SourceLocation(LocationKind.ROW, 3), ("007", "Paper")),
            ),
        ),
        "memo.docx": (
            ".docx",
            "docx-v1",
            (
                TextBlock("Opening", SourceLocation(LocationKind.PARAGRAPH, 1)),
                TextBlock("Code | 007", SourceLocation(LocationKind.TABLE_ROW, 1, 1), ("Code", "007")),
                TextBlock("Closing", SourceLocation(LocationKind.PARAGRAPH, 2)),
            ),
        ),
        "report.pdf": (
            ".pdf",
            "pdf-v2",
            (TextBlock("Native PDF", SourceLocation(LocationKind.PAGE, 2)),),
        ),
    }
    assert sorted(record.path.name for record in scan.files) == sorted(expected)

    for source in scan.files:
        extension, version, blocks = expected[source.path.name]
        assert source.extension == extension
        result = service.extract(source, approved_collection)
        assert result.source == source
        assert result.status == ExtractionStatus.SUCCESS
        assert result.extractor_version == version
        assert result.blocks == blocks
        assert result.errors == result.ocr_locations == ()


def test_default_registries_match_scanner_support_and_are_independent():
    first = create_default_registry()
    second = create_default_registry()

    assert first is not second
    assert first.extensions == second.extensions == SUPPORTED_EXTENSIONS
    for extension in SUPPORTED_EXTENSIONS:
        assert first.get(extension) is not second.get(extension)

    first.register(".custom", TxtExtractor())
    assert first.get(".custom") is not None
    assert second.get(".custom") is None
    assert second.extensions == SUPPORTED_EXTENSIONS


def test_default_service_shares_custom_limits_with_all_strategies(approved_collection: Path):
    scan = scan_directory(approved_collection)
    assert scan.errors == []
    assert {source.extension for source in scan.files} == SUPPORTED_EXTENSIONS
    block_limits = ExtractionLimits(max_blocks=0)
    block_limited = create_default_service(block_limits)
    input_limited = create_default_service(ExtractionLimits(max_input_bytes=0))

    assert block_limited._limits is block_limits
    for source in scan.files:
        strategy = block_limited._registry.get(source.extension)
        assert strategy is not None
        assert getattr(strategy, "_limits") is block_limits

        output_failure = block_limited.extract(source, approved_collection)
        assert output_failure.status == ExtractionStatus.FAILED
        assert output_failure.extractor_version == strategy.version
        assert output_failure.blocks == output_failure.ocr_locations == ()
        error, = output_failure.errors
        assert error.kind == ExtractionErrorKind.RESOURCE_LIMIT
        assert error.message.startswith("Retained text blocks")

        input_failure = input_limited.extract(source, approved_collection)
        assert input_failure.status == ExtractionStatus.FAILED
        assert input_failure.extractor_version is None
        error, = input_failure.errors
        assert error.kind == ExtractionErrorKind.RESOURCE_LIMIT
        assert error.message.startswith("Input bytes")


def test_injected_registry_keeps_its_custom_configuration(approved_collection: Path):
    scan = scan_directory(approved_collection)
    assert scan.errors == []
    sources = {record.extension: record for record in scan.files}
    registry = ExtractorRegistry()
    registry.register(".txt", TxtExtractor(ExtractionLimits(max_blocks=0)))
    service = ExtractionService(registry)

    default_text = create_default_service().extract(sources[".txt"], approved_collection)
    assert default_text.status == ExtractionStatus.SUCCESS
    text = service.extract(sources[".txt"], approved_collection)
    assert text.status == ExtractionStatus.FAILED
    assert text.errors[0].kind == ExtractionErrorKind.RESOURCE_LIMIT

    csv = service.extract(sources[".csv"], approved_collection)
    assert csv.status == ExtractionStatus.UNSUPPORTED
    assert csv.errors[0].kind == ExtractionErrorKind.UNSUPPORTED_FORMAT
