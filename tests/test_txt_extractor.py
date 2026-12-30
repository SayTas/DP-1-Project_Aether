"""Tests for native TXT document extraction."""

from pathlib import Path

import pytest

from aether.modules.retrieval.extraction.limits import ExtractionLimits
from aether.modules.retrieval.extraction.models import (
    ExtractionErrorKind,
    ExtractionStatus,
    LocationKind,
    SourceLocation,
)
from aether.modules.retrieval.extraction.txt import TxtExtractor


def test_extracts_normal_text(tmp_path: Path, discover_source):
    document = tmp_path / "report.txt"
    document.write_text(
        "Hello Aether\nSearch and Retrieval",
        encoding="utf-8",
    )

    source = discover_source(document)
    with document.open("rb") as stream:
        result = TxtExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.SUCCESS
    assert [block.text for block in result.blocks] == [
        "Hello Aether",
        "Search and Retrieval",
    ]
    assert result.errors == ()


def test_preserves_original_line_numbers(tmp_path: Path, discover_source):
    document = tmp_path / "report.txt"
    document.write_text(
        "First line\n\nThird line",
        encoding="utf-8",
    )

    source = discover_source(document)
    with document.open("rb") as stream:
        result = TxtExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.SUCCESS
    assert [
        block.location.number
        for block in result.blocks
    ] == [1, 3]

    assert all(
        block.location.kind == LocationKind.LINE
        for block in result.blocks
    )


def test_preserves_whitespace(tmp_path: Path, discover_source):
    document = tmp_path / "report.txt"
    document.write_text(
        "  Hello Aether  \n",
        encoding="utf-8",
    )

    source = discover_source(document)
    with document.open("rb") as stream:
        result = TxtExtractor().extract(source, stream)

    assert result.blocks[0].text == "  Hello Aether  "


def test_preserves_unicode(tmp_path: Path, discover_source):
    document = tmp_path / "report.txt"
    document.write_text(
        "Hello Aether\nবাংলা ভাষা",
        encoding="utf-8",
    )

    source = discover_source(document)
    with document.open("rb") as stream:
        result = TxtExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.SUCCESS
    assert result.blocks[1].text == "বাংলা ভাষা"


def test_removes_utf8_bom(tmp_path: Path, discover_source):
    document = tmp_path / "report.txt"
    document.write_text(
        "Hello Aether",
        encoding="utf-8-sig",
    )

    source = discover_source(document)
    with document.open("rb") as stream:
        result = TxtExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.SUCCESS
    assert result.blocks[0].text == "Hello Aether"


@pytest.mark.parametrize(
    "content",
    ["", " \n\t\n  "],
    ids=["empty", "whitespace-only"],
)
def test_reports_empty_content(
    tmp_path: Path,
    content: str,
    discover_source,
):
    document = tmp_path / "report.txt"
    document.write_text(content, encoding="utf-8")

    source = discover_source(document)
    with document.open("rb") as stream:
        result = TxtExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.EMPTY
    assert result.blocks == ()
    assert result.errors == ()


def test_handles_invalid_utf8(tmp_path: Path, discover_source):
    document = tmp_path / "report.txt"
    document.write_bytes(b"\xff\xfe\xfa")

    source = discover_source(document)
    with document.open("rb") as stream:
        result = TxtExtractor().extract(source, stream)
        assert not stream.closed

    assert result.status == ExtractionStatus.FAILED
    assert result.blocks == ()
    assert len(result.errors) == 1
    assert result.errors[0].kind == ExtractionErrorKind.INVALID_ENCODING
    assert result.errors[0].error_type == "UnicodeDecodeError"


def test_handles_deleted_source(tmp_path: Path, extract_with_service, discover_source):
    document = tmp_path / "report.txt"
    document.touch()

    source = discover_source(document)
    document.unlink()

    result = extract_with_service(TxtExtractor(), source, tmp_path)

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
    document = tmp_path / "report.txt"
    document.touch()

    source = discover_source(document)

    def denied_open(*args, **kwargs):
        raise PermissionError("Simulated access denial")

    monkeypatch.setattr(Path, "open", denied_open)

    result = extract_with_service(TxtExtractor(), source, tmp_path)

    assert result.status == ExtractionStatus.FAILED
    assert result.extractor_version is None
    assert result.blocks == ()
    assert len(result.errors) == 1
    assert result.errors[0].kind == ExtractionErrorKind.FILESYSTEM
    assert result.errors[0].error_type == "PermissionError"


def test_preserves_source_and_version(tmp_path: Path, discover_source):
    document = tmp_path / "report.txt"
    document.write_text("Aether", encoding="utf-8")

    source = discover_source(document)
    extractor = TxtExtractor()

    with document.open("rb") as stream:
        result = extractor.extract(source, stream)
        assert not stream.closed

    assert result.source == source
    assert result.extractor_version == extractor.version
    assert result.ocr_locations == ()


@pytest.mark.parametrize(
    ("budget_name", "maximum", "accepted"),
    [
        ("max_output_characters", 5, True),
        ("max_output_characters", 4, True),
        ("max_output_characters", 3, False),
        ("max_blocks", 3, True),
        ("max_blocks", 2, True),
        ("max_blocks", 1, False),
    ],
)
def test_applies_txt_output_budgets(
    tmp_path: Path,
    budget_name: str,
    maximum: int,
    accepted: bool,
    discover_source,
):
    document = tmp_path / "report.txt"
    document.write_bytes("éx\n\n字二\n".encode("utf-8"))
    source = discover_source(document)
    extractor = TxtExtractor(ExtractionLimits(**{budget_name: maximum}))
    with document.open("rb") as stream:
        result = extractor.extract(source, stream)
        assert not stream.closed

    assert result.extractor_version == extractor.version
    if accepted:
        assert result.status == ExtractionStatus.SUCCESS
        assert [block.text for block in result.blocks] == ["éx", "字二"]
        assert [block.location.number for block in result.blocks] == [1, 3]
        assert result.errors == ()
    else:
        assert result.status == ExtractionStatus.FAILED
        assert result.blocks == result.ocr_locations == ()
        error, = result.errors
        assert error.kind == ExtractionErrorKind.RESOURCE_LIMIT
        assert error.location == SourceLocation(LocationKind.LINE, 3)
        label = "Retained characters" if budget_name == "max_output_characters" else "Retained text blocks"
        assert error.message.startswith(label)
