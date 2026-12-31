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
def set_contents():
    """Replace the content stream of a synthetic PDF page."""
    from pypdf import PageObject
    from pypdf.generic import DecodedStreamObject, NameObject

    def replace(page: PageObject, data: bytes) -> None:
        stream = DecodedStreamObject()
        stream.set_data(data)
        page[NameObject("/Contents")] = stream

    return replace


@pytest.fixture
def add_text_page(set_contents):
    """Add a page with native ASCII text to a synthetic PDF."""
    from pypdf import PdfWriter
    from pypdf.generic import DictionaryObject, NameObject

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
        set_contents(page, f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode("ascii"))

    return add


@pytest.fixture
def make_image():
    """Create a small grayscale image stream for a synthetic PDF."""
    from pypdf.generic import DecodedStreamObject, NameObject, NumberObject

    def create() -> DecodedStreamObject:
        image = DecodedStreamObject()
        image.update({
            NameObject("/Type"): NameObject("/XObject"),
            NameObject("/Subtype"): NameObject("/Image"),
            NameObject("/Width"): NumberObject(2),
            NameObject("/Height"): NumberObject(2),
            NameObject("/ColorSpace"): NameObject("/DeviceGray"),
            NameObject("/BitsPerComponent"): NumberObject(8),
        })
        image.set_data(b"\x00\xff\xff\x00")
        return image

    return create


@pytest.fixture
def set_xobjects():
    """Set the named XObject resources of a synthetic PDF page or form."""
    from pypdf.generic import DictionaryObject, NameObject, PdfObject

    def set_resources(owner: DictionaryObject, **objects: PdfObject) -> None:
        owner[NameObject("/Resources")] = DictionaryObject({
            NameObject("/XObject"): DictionaryObject({
                NameObject("/" + name): obj for name, obj in objects.items()
            }),
        })

    return set_resources


@pytest.fixture
def add_image_page(make_image, set_contents, set_xobjects):
    """Add a page containing an image but no native text."""
    from pypdf import PageObject, PdfWriter

    def add(writer: PdfWriter) -> PageObject:
        page = writer.add_blank_page(width=595, height=842)
        set_xobjects(page, Im1=make_image())
        set_contents(page, b"q 100 0 0 100 72 600 cm /Im1 Do Q")
        return page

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
