"""Tests for native CSV document extraction."""

import csv
from pathlib import Path

import pytest

from aether.modules.retrieval.extraction.limits import ExtractionLimits
from aether.modules.retrieval.extraction.csv import CsvExtractor
from aether.modules.retrieval.extraction.models import (
    ExtractionErrorKind,
    ExtractionStatus,
    LocationKind,
    SourceLocation,
)


def test_extracts_csv_with_headers(tmp_path: Path, discover_source):
    document = tmp_path / "students.csv"
    document.write_text(
        "ID,Name,Department\n"
        "00127,Ayman,SWE\n",
        encoding="utf-8",
    )

    source = discover_source(document)
    with document.open("rb") as stream:
        result = CsvExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.SUCCESS
    assert len(result.blocks) == 2
    assert result.blocks[0].cells == (
        "ID", "Name", "Department"
    )
    assert result.blocks[1].cells == (
        "00127", "Ayman", "SWE"
    )
    assert result.blocks[1].text == "00127 | Ayman | SWE"
    assert result.errors == ()


def test_preserves_numeric_strings(tmp_path: Path, discover_source):
    document = tmp_path / "students.csv"
    document.write_text(
        "00127,3.75,00042\n",
        encoding="utf-8",
    )

    source = discover_source(document)
    with document.open("rb") as stream:
        result = CsvExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.SUCCESS
    assert result.blocks[0].cells == (
        "00127", "3.75", "00042"
    )


def test_handles_quoted_commas(tmp_path: Path, discover_source):
    document = tmp_path / "students.csv"
    document.write_text(
        '00127,Ayman,"Dhaka, Bangladesh"\n',
        encoding="utf-8",
    )

    source = discover_source(document)
    with document.open("rb") as stream:
        result = CsvExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.SUCCESS
    assert result.blocks[0].cells == (
        "00127", "Ayman", "Dhaka, Bangladesh"
    )


def test_handles_multiline_cells(tmp_path: Path, discover_source):
    document = tmp_path / "students.csv"
    document.write_bytes(
        b'ID,Description\n'
        b'00127,"First line\nSecond line"\n'
        b'00128,Normal description\n'
    )

    source = discover_source(document)
    with document.open("rb") as stream:
        result = CsvExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.SUCCESS
    assert len(result.blocks) == 3
    assert result.blocks[1].cells == (
        "00127", "First line\nSecond line"
    )
    assert [
        block.location.number
        for block in result.blocks
    ] == [1, 2, 3]


def test_handles_escaped_quotes(tmp_path: Path, discover_source):
    document = tmp_path / "students.csv"
    document.write_text(
        '00127,"He said ""Hello"""\n',
        encoding="utf-8",
    )

    source = discover_source(document)
    with document.open("rb") as stream:
        result = CsvExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.SUCCESS
    assert result.blocks[0].cells == (
        "00127", 'He said "Hello"'
    )


def test_preserves_record_numbers(tmp_path: Path, discover_source):
    document = tmp_path / "students.csv"
    document.write_text(
        "ID,Name\n"
        "\n"
        "00127,Ayman\n"
        ",\n"
        "00128,Ahmed\n",
        encoding="utf-8",
    )

    source = discover_source(document)
    with document.open("rb") as stream:
        result = CsvExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.SUCCESS
    assert [
        block.location.number
        for block in result.blocks
    ] == [1, 3, 5]

    assert all(
        block.location.kind == LocationKind.ROW
        for block in result.blocks
    )


def test_preserves_empty_cells_and_whitespace(tmp_path: Path, discover_source):
    document = tmp_path / "students.csv"
    document.write_text(
        "00127,,  Ayman  ,\n",
        encoding="utf-8",
    )

    source = discover_source(document)
    with document.open("rb") as stream:
        result = CsvExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.SUCCESS
    assert result.blocks[0].cells == (
        "00127", "", "  Ayman  ", ""
    )


def test_preserves_unicode(tmp_path: Path, discover_source):
    document = tmp_path / "students.csv"
    document.write_text(
        "00127,বাংলা ভাষা,Aether\n",
        encoding="utf-8",
    )

    source = discover_source(document)
    with document.open("rb") as stream:
        result = CsvExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.SUCCESS
    assert result.blocks[0].cells == (
        "00127", "বাংলা ভাষা", "Aether"
    )


def test_removes_utf8_bom(tmp_path: Path, discover_source):
    document = tmp_path / "students.csv"
    document.write_text(
        "ID,Name\n00127,Ayman\n",
        encoding="utf-8-sig",
    )

    source = discover_source(document)
    with document.open("rb") as stream:
        result = CsvExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.SUCCESS
    assert result.blocks[0].cells == ("ID", "Name")


def test_handles_windows_line_endings(tmp_path: Path, discover_source):
    document = tmp_path / "students.csv"
    document.write_bytes(
        b"ID,Name\r\n"
        b"00127,Ayman\r\n"
    )

    source = discover_source(document)
    with document.open("rb") as stream:
        result = CsvExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.SUCCESS
    assert len(result.blocks) == 2
    assert result.blocks[1].cells == ("00127", "Ayman")


@pytest.mark.parametrize(
    "content",
    ["", "\n , \n,\n"],
    ids=["empty", "whitespace-only"],
)
def test_reports_empty_content(
    tmp_path: Path,
    content: str,
    discover_source,
):
    document = tmp_path / "students.csv"
    document.write_text(content, encoding="utf-8")

    source = discover_source(document)
    with document.open("rb") as stream:
        result = CsvExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.EMPTY
    assert result.blocks == ()
    assert result.errors == ()


def test_handles_malformed_csv(tmp_path: Path, discover_source):
    document = tmp_path / "students.csv"
    document.write_text(
        'ID,Name\n00127,"Unclosed quotation',
        encoding="utf-8",
    )

    source = discover_source(document)
    with document.open("rb") as stream:
        result = CsvExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.FAILED
    assert result.blocks == ()
    assert len(result.errors) == 1
    assert result.errors[0].kind == ExtractionErrorKind.MALFORMED_DOCUMENT
    assert result.errors[0].error_type == "Error"


def test_handles_invalid_utf8(tmp_path: Path, discover_source):
    document = tmp_path / "students.csv"
    document.write_bytes(b"\xff\xfe\xfa")

    source = discover_source(document)
    with document.open("rb") as stream:
        result = CsvExtractor().extract(source, stream)
        assert not stream.closed

    assert result.status == ExtractionStatus.FAILED
    assert result.blocks == ()
    assert len(result.errors) == 1
    assert result.errors[0].kind == ExtractionErrorKind.INVALID_ENCODING
    assert result.errors[0].error_type == "UnicodeDecodeError"


def test_classifies_builtin_csv_parser_field_limit(tmp_path: Path, discover_source):
    path = tmp_path / "limit.csv"
    path.write_bytes(b"elevenchars,short\n")
    source = discover_source(path)
    previous = csv.field_size_limit(8)
    try:
        with path.open("rb") as stream:
            result = CsvExtractor().extract(source, stream)
    finally:
        csv.field_size_limit(previous)

    assert result.status == ExtractionStatus.FAILED
    assert result.extractor_version == "csv-v1"
    assert result.blocks == ()
    error, = result.errors
    assert error.kind == ExtractionErrorKind.RESOURCE_LIMIT
    assert error.error_type == "Error"
    assert "field limit" in error.message


def test_handles_deleted_source(tmp_path: Path, extract_with_service, discover_source):
    document = tmp_path / "students.csv"
    document.touch()

    source = discover_source(document)
    document.unlink()

    result = extract_with_service(CsvExtractor(), source, tmp_path)

    assert result.status == ExtractionStatus.FAILED
    assert result.extractor_version is None
    assert result.blocks == ()
    assert len(result.errors) == 1
    assert result.errors[0].kind == ExtractionErrorKind.FILESYSTEM
    assert result.errors[0].error_type == "FileNotFoundError"


def test_handles_permission_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    extract_with_service,
    discover_source,
):
    document = tmp_path / "students.csv"
    document.touch()

    source = discover_source(document)

    def denied_open(*args, **kwargs):
        raise PermissionError("Simulated access denial")

    monkeypatch.setattr(Path, "open", denied_open)

    result = extract_with_service(CsvExtractor(), source, tmp_path)

    assert result.status == ExtractionStatus.FAILED
    assert result.extractor_version is None
    assert result.blocks == ()
    assert len(result.errors) == 1
    assert result.errors[0].kind == ExtractionErrorKind.FILESYSTEM
    assert result.errors[0].error_type == "PermissionError"


def test_preserves_source_and_version(tmp_path: Path, discover_source):
    document = tmp_path / "students.csv"
    document.write_text(
        "00127,Ayman",
        encoding="utf-8",
    )

    source = discover_source(document)
    extractor = CsvExtractor()

    with document.open("rb") as stream:
        result = extractor.extract(source, stream)
        assert not stream.closed

    assert result.source == source
    assert result.extractor_version == extractor.version
    assert result.ocr_locations == ()


@pytest.mark.parametrize(
    ("budget", "accepted"),
    [(16, True), (15, True), (14, False)],
    ids=["below", "at", "above"],
)
def test_csv_counts_joined_text_separators_and_cell_values(
    tmp_path: Path,
    budget: int,
    accepted: bool,
    discover_source,
):
    path = tmp_path / "students.csv"
    path.write_bytes(b"a,b\nc,,\n")
    source = discover_source(path)
    extractor = CsvExtractor(ExtractionLimits(max_output_characters=budget))
    with path.open("rb") as stream:
        result = extractor.extract(source, stream)
        assert not stream.closed

    assert result.extractor_version == extractor.version
    if accepted:
        assert result.status == ExtractionStatus.SUCCESS
        assert [block.text for block in result.blocks] == ["a | b", "c |  | "]
        assert [block.cells for block in result.blocks] == [("a", "b"), ("c", "", "")]
        assert result.errors == ()
    else:
        assert result.status == ExtractionStatus.FAILED
        assert result.blocks == result.ocr_locations == ()
        error, = result.errors
        assert error.kind == ExtractionErrorKind.RESOURCE_LIMIT
        assert error.location == SourceLocation(LocationKind.ROW, 2)
        assert error.message == "Retained characters (15) exceeds the limit (14)."


def test_semicolon_is_retained_as_text_in_the_comma_dialect(tmp_path: Path, discover_source):
    path = tmp_path / "items.csv"
    path.write_bytes(b"id;name\r\n007;Paper\r\n")
    source = discover_source(path)
    with path.open("rb") as stream:
        result = CsvExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.SUCCESS
    assert [block.text for block in result.blocks] == ["id;name", "007;Paper"]
    assert [block.cells for block in result.blocks] == [("id;name",), ("007;Paper",)]
    assert [block.location.number for block in result.blocks] == [1, 2]
