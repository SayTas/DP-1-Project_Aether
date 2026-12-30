"""Tests for the document extractor registry."""

import pytest

from aether.modules.retrieval.extraction.registry import (
    ExtractorRegistry,
)
from aether.modules.retrieval.extraction.txt import TxtExtractor
from aether.modules.retrieval.extraction.csv import CsvExtractor
from aether.modules.retrieval.extraction.docx import DocxExtractor
from aether.modules.retrieval.extraction.pdf import PdfExtractor


def test_registers_extractor():
    registry = ExtractorRegistry()
    extractor = TxtExtractor()

    registry.register(".txt", extractor)

    assert registry.get(".txt") is extractor


def test_selects_correct_extractor():
    registry = ExtractorRegistry()

    extractors = {
        ".txt": TxtExtractor(),
        ".csv": CsvExtractor(),
        ".docx": DocxExtractor(),
        ".pdf": PdfExtractor(),
    }

    for extension, extractor in extractors.items():
        registry.register(extension, extractor)

    for extension, extractor in extractors.items():
        assert registry.get(extension) is extractor


def test_normalizes_registration():
    registry = ExtractorRegistry()
    extractor = TxtExtractor()

    registry.register(".TXT", extractor)

    assert registry.get(".txt") is extractor


def test_normalizes_lookup():
    registry = ExtractorRegistry()
    extractor = PdfExtractor()

    registry.register(".pdf", extractor)

    assert registry.get(".PDF") is extractor
    assert registry.get(".Pdf") is extractor


def test_returns_none_for_unknown_extension():
    registry = ExtractorRegistry()

    registry.register(".txt", TxtExtractor())

    assert registry.get(".mp3") is None


def test_rejects_duplicate_registration():
    registry = ExtractorRegistry()
    original = TxtExtractor()

    registry.register(".txt", original)

    with pytest.raises(
        ValueError,
        match="already registered",
    ):
        registry.register(".txt", TxtExtractor())

    assert registry.get(".txt") is original


def test_rejects_case_insensitive_duplicate():
    registry = ExtractorRegistry()

    registry.register(".txt", TxtExtractor())

    with pytest.raises(
        ValueError,
        match="already registered",
    ):
        registry.register(".TXT", TxtExtractor())


@pytest.mark.parametrize(
    "extension",
    ["", ".", "txt"],
    ids=["empty", "dot-only", "missing-dot"],
)
def test_rejects_invalid_extension(extension: str):
    registry = ExtractorRegistry()

    with pytest.raises(
        ValueError,
        match="Invalid file extension",
    ):
        registry.register(extension, TxtExtractor())