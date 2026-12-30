"""Shared fixtures for document extraction tests."""

from pathlib import Path

import pytest

from aether.modules.retrieval.extraction.base import Extractor
from aether.modules.retrieval.extraction.models import ExtractionResult
from aether.modules.retrieval.extraction.registry import ExtractorRegistry
from aether.modules.retrieval.extraction.service import ExtractionService
from aether.modules.retrieval.models import FileRecord
from aether.modules.retrieval.scanner import scan_directory


@pytest.fixture
def discover_source():
    """Find a synthetic source through the production scanner."""

    def discover(path: Path, root: Path | None = None) -> FileRecord:
        result = scan_directory(path.parent if root is None else root)
        assert result.errors == []
        return next(record for record in result.files if record.path == path.resolve())

    return discover


@pytest.fixture
def add_text_page():
    """Add a page with native ASCII text to a synthetic PDF."""
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    def add(writer: PdfWriter, text: str) -> None:
        page = writer.add_blank_page(width=595, height=842)
        font = DictionaryObject({
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        })
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({NameObject("/F1"): font}),
        })
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode("ascii"))
        page[NameObject("/Contents")] = stream

    return add


@pytest.fixture
def extract_with_service():
    """Run a format's filesystem failure cases through the source owner."""

    def extract(
        extractor: Extractor,
        source: FileRecord,
        approved_root: Path,
    ) -> ExtractionResult:
        registry = ExtractorRegistry()
        registry.register(source.extension, extractor)
        return ExtractionService(registry).extract(source, approved_root)

    return extract
