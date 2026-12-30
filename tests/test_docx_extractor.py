"""Tests for native DOCX document extraction."""

from pathlib import Path
from zipfile import ZipExtFile, ZipFile, ZipInfo

import pytest
from docx import Document
from docx.exceptions import InvalidXmlError
from docx.oxml.ns import qn

from aether.modules.retrieval.extraction import docx as docx_module
from aether.modules.retrieval.extraction.composition import create_default_service
from aether.modules.retrieval.extraction.limits import ExtractionLimits
from aether.modules.retrieval.extraction.registry import ExtractorRegistry
from aether.modules.retrieval.extraction.service import ExtractionService
from aether.modules.retrieval.extraction.docx import DocxExtractor
from aether.modules.retrieval.extraction.models import (
    ExtractionErrorKind,
    ExtractionStatus,
    LocationKind,
    SourceLocation,
)


def test_extracts_paragraphs(tmp_path: Path, discover_source):
    path = tmp_path / "report.docx"

    document = Document()
    document.add_paragraph("Hello Aether")
    document.add_paragraph("Search and Retrieval")
    document.save(path)

    source = discover_source(path)
    with path.open("rb") as stream:
        result = DocxExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.SUCCESS
    assert [block.text for block in result.blocks] == [
        "Hello Aether",
        "Search and Retrieval",
    ]
    assert result.errors == ()


def test_preserves_paragraph_numbers(tmp_path: Path, discover_source):
    path = tmp_path / "report.docx"

    document = Document()
    document.add_paragraph("First paragraph")
    document.add_paragraph("")
    document.add_paragraph("Third paragraph")
    document.save(path)

    source = discover_source(path)
    with path.open("rb") as stream:
        result = DocxExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.SUCCESS
    assert [
        block.location.number
        for block in result.blocks
    ] == [1, 3]

    assert all(
        block.location.kind == LocationKind.PARAGRAPH
        for block in result.blocks
    )


def test_extracts_table_rows(tmp_path: Path, discover_source):
    path = tmp_path / "report.docx"

    document = Document()
    table = document.add_table(rows=2, cols=2)

    table.cell(0, 0).text = "Student ID"
    table.cell(0, 1).text = "Department"
    table.cell(1, 0).text = "00127"
    table.cell(1, 1).text = "SWE"

    document.save(path)

    source = discover_source(path)
    with path.open("rb") as stream:
        result = DocxExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.SUCCESS
    assert len(result.blocks) == 2

    assert result.blocks[0].cells == (
        "Student ID", "Department"
    )
    assert result.blocks[1].cells == (
        "00127", "SWE"
    )
    assert result.blocks[1].text == "00127 | SWE"

    assert result.blocks[1].location.kind == (
        LocationKind.TABLE_ROW
    )
    assert result.blocks[1].location.number == 2
    assert result.blocks[1].location.table_number == 1


def test_preserves_document_order(tmp_path: Path, discover_source):
    path = tmp_path / "report.docx"

    document = Document()
    document.add_paragraph("Introduction")

    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Aether"
    table.cell(0, 1).text = "Retrieval"

    document.add_paragraph("Conclusion")
    document.save(path)

    source = discover_source(path)
    with path.open("rb") as stream:
        result = DocxExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.SUCCESS

    assert [block.text for block in result.blocks] == [
        "Introduction",
        "Aether | Retrieval",
        "Conclusion",
    ]

    assert [
        block.location.kind
        for block in result.blocks
    ] == [
        LocationKind.PARAGRAPH,
        LocationKind.TABLE_ROW,
        LocationKind.PARAGRAPH,
    ]

    assert result.blocks[2].location.number == 2


def test_preserves_table_numbers(tmp_path: Path, discover_source):
    path = tmp_path / "report.docx"

    document = Document()

    first = document.add_table(rows=1, cols=1)
    first.cell(0, 0).text = "First table"

    document.add_paragraph("Between tables")

    second = document.add_table(rows=1, cols=1)
    second.cell(0, 0).text = "Second table"

    document.save(path)

    source = discover_source(path)
    with path.open("rb") as stream:
        result = DocxExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.SUCCESS

    table_blocks = [
        block
        for block in result.blocks
        if block.location.kind == LocationKind.TABLE_ROW
    ]

    assert [
        block.location.table_number
        for block in table_blocks
    ] == [1, 2]

    assert [
        block.location.number
        for block in table_blocks
    ] == [1, 1]


def test_skips_empty_table_rows(tmp_path: Path, discover_source):
    path = tmp_path / "report.docx"

    document = Document()
    table = document.add_table(rows=3, cols=2)

    table.cell(0, 0).text = "First"
    table.cell(2, 0).text = "Third"

    document.save(path)

    source = discover_source(path)
    with path.open("rb") as stream:
        result = DocxExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.SUCCESS
    assert len(result.blocks) == 2

    assert [
        block.location.number
        for block in result.blocks
    ] == [1, 3]


def test_preserves_empty_cells_and_whitespace(
    tmp_path: Path,
    discover_source,
):
    path = tmp_path / "report.docx"

    document = Document()
    table = document.add_table(rows=1, cols=3)

    table.cell(0, 0).text = "00127"
    table.cell(0, 1).text = ""
    table.cell(0, 2).text = "  Ayman  "

    document.save(path)

    source = discover_source(path)
    with path.open("rb") as stream:
        result = DocxExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.SUCCESS
    assert result.blocks[0].cells == (
        "00127", "", "  Ayman  "
    )


def test_preserves_unicode(tmp_path: Path, discover_source):
    path = tmp_path / "report.docx"

    document = Document()
    document.add_paragraph("Hello Aether")
    document.add_paragraph("বাংলা ভাষা")
    document.save(path)

    source = discover_source(path)
    with path.open("rb") as stream:
        result = DocxExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.SUCCESS
    assert result.blocks[1].text == "বাংলা ভাষা"


@pytest.mark.parametrize(
    "content",
    [None, " \t "],
    ids=["empty", "whitespace-only"],
)
def test_reports_empty_content(
    tmp_path: Path,
    content: str | None,
    discover_source,
):
    path = tmp_path / "report.docx"

    document = Document()

    if content is not None:
        document.add_paragraph(content)

    document.save(path)

    source = discover_source(path)
    with path.open("rb") as stream:
        result = DocxExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.EMPTY
    assert result.blocks == ()
    assert result.errors == ()


def test_handles_corrupt_docx(tmp_path: Path, discover_source):
    path = tmp_path / "report.docx"
    path.write_bytes(b"This is not a DOCX archive.")

    source = discover_source(path)
    with path.open("rb") as stream:
        result = DocxExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.FAILED
    assert result.blocks == ()
    assert len(result.errors) == 1
    assert result.errors[0].kind == ExtractionErrorKind.MALFORMED_DOCUMENT
    assert result.errors[0].error_type == "BadZipFile"


def test_handles_invalid_docx_package(tmp_path: Path, discover_source):
    path = tmp_path / "report.docx"

    with ZipFile(path, "w") as archive:
        archive.writestr(
            "example.txt",
            "Valid ZIP, but not a valid DOCX package.",
        )

    source = discover_source(path)
    with path.open("rb") as stream:
        result = DocxExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.FAILED
    assert result.blocks == ()
    assert len(result.errors) == 1
    assert result.errors[0].kind == ExtractionErrorKind.MALFORMED_DOCUMENT
    assert result.errors[0].error_type == "KeyError"


@pytest.mark.parametrize(
    ("span_value", "error_type"),
    [(None, "InvalidXmlError"), ("synthetic-private-marker", "ValueError")],
)
def test_handles_malformed_docx_table_and_continues_with_another_document(
    tmp_path: Path,
    span_value: str | None,
    error_type: str,
    discover_source,
):
    damaged = tmp_path / "damaged.docx"
    document = Document()
    document.add_paragraph("Content before the damaged table")
    table = document.add_table(rows=1, cols=2)
    merged = table.cell(0, 0).merge(table.cell(0, 1))
    merged.text = "Merged"
    grid_span = merged._tc.find(".//" + qn("w:gridSpan"))
    assert grid_span is not None
    if span_value is None:
        del grid_span.attrib[qn("w:val")]
    else:
        grid_span.set(qn("w:val"), span_value)
    document.save(damaged)

    valid = tmp_path / "valid.docx"
    document = Document()
    document.add_paragraph("Independent document")
    document.save(valid)

    extractor = DocxExtractor()
    registry = ExtractorRegistry()
    registry.register(".docx", extractor)
    service = ExtractionService(registry)

    rejected = service.extract(discover_source(damaged), tmp_path)
    assert rejected.status == ExtractionStatus.FAILED
    assert rejected.extractor_version == extractor.version
    assert rejected.blocks == ()
    error, = rejected.errors
    assert error.kind == ExtractionErrorKind.MALFORMED_DOCUMENT
    assert error.error_type == error_type
    assert error.location == SourceLocation(LocationKind.TABLE_ROW, 1, table_number=1)
    assert error.message == "Invalid XML structure in a DOCX table row."

    accepted = service.extract(discover_source(valid), tmp_path)
    assert accepted.status == ExtractionStatus.SUCCESS
    assert accepted.extractor_version == extractor.version
    assert [block.text for block in accepted.blocks] == ["Independent document"]


def test_reports_invalid_xml_syntax_without_copying_xml(tmp_path: Path, discover_source):
    path = tmp_path / "syntax.docx"
    with ZipFile(path, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types>\n<synthetic-private-marker></Types>")

    extractor = DocxExtractor()
    source = discover_source(path)
    with path.open("rb") as stream:
        result = extractor.extract(source, stream)

    assert result.status == ExtractionStatus.FAILED
    assert result.extractor_version == extractor.version
    error, = result.errors
    assert error.kind == ExtractionErrorKind.MALFORMED_DOCUMENT
    assert error.error_type == "XMLSyntaxError"
    assert error.location is None
    assert "line 2, column" in error.message
    assert "synthetic-private-marker" not in error.message


def test_default_service_rejects_missing_docx_body_and_continues(tmp_path: Path, discover_source):
    missing_body = tmp_path / "missing_body.docx"
    document = Document()
    body = document.element.find(qn("w:body"))
    assert body is not None
    document.element.remove(body)
    document.save(missing_body)

    valid = tmp_path / "valid.docx"
    document = Document()
    document.add_paragraph("Independent valid document")
    document.save(valid)

    service = create_default_service()
    rejected = service.extract(discover_source(missing_body), tmp_path)
    assert rejected.status == ExtractionStatus.FAILED
    assert rejected.extractor_version == "docx-v1"
    assert rejected.blocks == rejected.ocr_locations == ()
    error, = rejected.errors
    assert error.kind == ExtractionErrorKind.MALFORMED_DOCUMENT
    assert "w:body" in error.message
    assert error.location is None

    accepted = service.extract(discover_source(valid), tmp_path)
    assert accepted.status == ExtractionStatus.SUCCESS
    assert accepted.extractor_version == "docx-v1"
    assert [block.text for block in accepted.blocks] == ["Independent valid document"]
    assert accepted.errors == ()


@pytest.mark.parametrize(
    ("failure", "kind"),
    [
        (
            InvalidXmlError("synthetic-private-marker"),
            ExtractionErrorKind.MALFORMED_DOCUMENT,
        ),
        (
            RuntimeError(
                "File 'synthetic-private-marker' is encrypted, password required for extraction"
            ),
            ExtractionErrorKind.ENCRYPTION,
        ),
    ],
    ids=["docx-simple-type", "encrypted-zip-member"],
)
def test_classifies_docx_package_errors(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    failure: Exception,
    kind: ExtractionErrorKind,
    discover_source,
):
    path = tmp_path / "report.docx"
    Document().save(path)

    def failed_load(stream):
        raise failure

    monkeypatch.setattr(docx_module, "Document", failed_load)
    source = discover_source(path)
    with path.open("rb") as stream:
        result = DocxExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.FAILED
    assert result.extractor_version == "docx-v1"
    error, = result.errors
    assert error.kind == kind
    assert error.error_type == type(failure).__name__
    assert "synthetic-private-marker" not in error.message


def test_unexpected_docx_extraction_error_propagates(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    extract_with_service,
    discover_source,
):
    path = tmp_path / "report.docx"
    document = Document()
    document.add_table(rows=1, cols=1)
    document.save(path)

    def broken_table(self, table, number, output):
        raise KeyError("Unexpected extractor bug")

    monkeypatch.setattr(DocxExtractor, "_extract_table", broken_table)
    with pytest.raises(KeyError, match="Unexpected extractor bug"):
        extract_with_service(DocxExtractor(), discover_source(path), tmp_path)


def test_handles_deleted_source(tmp_path: Path, extract_with_service, discover_source):
    path = tmp_path / "report.docx"

    Document().save(path)

    source = discover_source(path)
    path.unlink()

    result = extract_with_service(DocxExtractor(), source, tmp_path)

    assert result.status == ExtractionStatus.FAILED
    assert result.extractor_version is None
    assert result.blocks == ()
    assert len(result.errors) == 1
    assert result.errors[0].kind == ExtractionErrorKind.FILESYSTEM
    assert result.errors[0].error_type == (
        "FileNotFoundError"
    )


def test_handles_permission_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    extract_with_service,
    discover_source,
):
    path = tmp_path / "report.docx"

    Document().save(path)

    source = discover_source(path)

    def denied_open(*args, **kwargs):
        raise PermissionError("Simulated access denial")

    monkeypatch.setattr(Path, "open", denied_open)

    result = extract_with_service(DocxExtractor(), source, tmp_path)

    assert result.status == ExtractionStatus.FAILED
    assert result.extractor_version is None
    assert result.blocks == ()
    assert len(result.errors) == 1
    assert result.errors[0].kind == ExtractionErrorKind.FILESYSTEM
    assert result.errors[0].error_type == "PermissionError"


def test_preserves_source_and_version(tmp_path: Path, discover_source):
    path = tmp_path / "report.docx"

    document = Document()
    document.add_paragraph("Aether")
    document.save(path)

    source = discover_source(path)
    extractor = DocxExtractor()

    with path.open("rb") as stream:
        result = extractor.extract(source, stream)
        assert not stream.closed

    assert result.source == source
    assert result.extractor_version == extractor.version
    assert result.ocr_locations == ()


@pytest.mark.parametrize(
    ("budget", "label"),
    [
        ("max_docx_members", "archive members"),
        ("max_docx_member_bytes", "declared uncompressed bytes"),
        ("max_docx_total_bytes", "total declared uncompressed bytes"),
    ],
)
@pytest.mark.parametrize("offset", [1, 0, -1], ids=["below", "at", "above"])
def test_preflights_docx_archive_on_the_same_stream(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    budget: str,
    label: str,
    offset: int,
    discover_source,
):
    path = tmp_path / "report.docx"
    document = Document()
    document.add_paragraph("Synthetic")
    document.save(path)
    with ZipFile(path) as archive:
        sizes = [entry.file_size for entry in archive.infolist()]
    observed = {
        "max_docx_members": len(sizes),
        "max_docx_member_bytes": max(sizes),
        "max_docx_total_bytes": sum(sizes),
    }[budget]
    extractor = DocxExtractor(ExtractionLimits(**{budget: observed + offset}))
    source = discover_source(path)
    parser_calls = []
    read = ZipExtFile.read

    def read_member(member, *args, **kwargs):
        assert parser_calls, "Preflight must not read member payloads"
        return read(member, *args, **kwargs)

    def parse(stream):
        parser_calls.append(stream)
        assert stream is opened
        assert stream.tell() == 0
        return Document(stream)

    monkeypatch.setattr(ZipExtFile, "read", read_member)
    monkeypatch.setattr(docx_module, "Document", parse)
    with path.open("rb") as opened:
        result = extractor.extract(source, opened)
        assert not opened.closed

    assert result.extractor_version == extractor.version
    if offset >= 0:
        assert parser_calls == [opened]
        assert result.status == ExtractionStatus.SUCCESS
        assert [block.text for block in result.blocks] == ["Synthetic"]
    else:
        assert parser_calls == []
        assert result.status == ExtractionStatus.FAILED
        assert result.blocks == result.ocr_locations == ()
        error, = result.errors
        assert error.kind == ExtractionErrorKind.RESOURCE_LIMIT
        assert error.location is None
        assert label in error.message
        assert f"limit ({observed - 1})" in error.message


@pytest.mark.parametrize(
    ("unsupported", "kind", "error_type"),
    [
        (False, ExtractionErrorKind.MALFORMED_DOCUMENT, "BadZipFile"),
        (True, ExtractionErrorKind.UNSUPPORTED_ARCHIVE, "NotImplementedError"),
    ],
)
def test_rejects_invalid_archive_before_document_parser(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    unsupported: bool,
    kind: ExtractionErrorKind,
    error_type: str,
    discover_source,
):
    path = tmp_path / "report.docx"
    if unsupported:
        member = ZipInfo("synthetic.txt")
        member.extract_version = 99
        with ZipFile(path, "w") as archive:
            archive.writestr(member, b"synthetic")
    else:
        path.write_bytes(b"Not an archive")

    def should_not_parse(stream):
        pytest.fail("Document called before preflight passed")

    monkeypatch.setattr(docx_module, "Document", should_not_parse)
    source = discover_source(path)
    with path.open("rb") as stream:
        result = DocxExtractor().extract(source, stream)
        assert not stream.closed

    assert result.status == ExtractionStatus.FAILED
    assert result.extractor_version == "docx-v1"
    error, = result.errors
    assert error.kind == kind
    assert error.error_type == error_type


@pytest.mark.parametrize("maximum", [13, 12, 11], ids=["below", "at", "above"])
def test_docx_output_budget_is_shared_by_paragraphs_and_table_rows(
    tmp_path: Path,
    maximum: int,
    discover_source,
):
    path = tmp_path / "report.docx"
    document = Document()
    document.add_paragraph("First")
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "a"
    table.cell(0, 1).text = "b"
    document.save(path)

    source = discover_source(path)
    with path.open("rb") as stream:
        result = DocxExtractor(ExtractionLimits(max_output_characters=maximum)).extract(source, stream)

    assert result.extractor_version == "docx-v1"
    if maximum >= 12:
        assert result.status == ExtractionStatus.SUCCESS
        assert [block.text for block in result.blocks] == ["First", "a | b"]
        assert result.blocks[1].cells == ("a", "b")
    else:
        assert result.status == ExtractionStatus.FAILED
        assert result.blocks == result.ocr_locations == ()
        error, = result.errors
        assert error.kind == ExtractionErrorKind.RESOURCE_LIMIT
        assert error.location == SourceLocation(LocationKind.TABLE_ROW, 1, 1)
        assert error.message == "Retained characters (12) exceeds the limit (11)."


def test_docx_merged_cells_follow_layout_grid(tmp_path: Path, discover_source):
    path = tmp_path / "merged.docx"
    document = Document()
    table = document.add_table(rows=2, cols=3)
    table.cell(0, 0).merge(table.cell(1, 1)).text = "Span"
    table.cell(0, 2).text = "Top"
    table.cell(1, 2).text = "Bottom"
    document.save(path)

    source = discover_source(path)
    with path.open("rb") as stream:
        result = DocxExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.SUCCESS
    assert [block.cells for block in result.blocks] == [
        ("Span", "Span", "Top"),
        ("Span", "Span", "Bottom"),
    ]
    assert [block.text for block in result.blocks] == ["Span | Span | Top", "Span | Span | Bottom"]
    assert [block.location for block in result.blocks] == [
        SourceLocation(LocationKind.TABLE_ROW, 1, 1),
        SourceLocation(LocationKind.TABLE_ROW, 2, 1),
    ]


def test_docx_scope_is_top_level_body_content(tmp_path: Path, discover_source):
    path = tmp_path / "scope.docx"
    document = Document()
    document.sections[0].header.paragraphs[0].text = "Header"
    document.sections[0].footer.paragraphs[0].text = "Footer"
    document.add_paragraph("Body")
    outer_cell = document.add_table(rows=1, cols=1).cell(0, 0)
    outer_cell.text = "Outer"
    outer_cell.add_table(rows=1, cols=1).cell(0, 0).text = "Nested"
    document.save(path)

    source = discover_source(path)
    with path.open("rb") as stream:
        result = DocxExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.SUCCESS
    assert [block.text for block in result.blocks] == ["Body", "Outer\n"]
    assert [block.location for block in result.blocks] == [
        SourceLocation(LocationKind.PARAGRAPH, 1),
        SourceLocation(LocationKind.TABLE_ROW, 1, 1),
    ]
