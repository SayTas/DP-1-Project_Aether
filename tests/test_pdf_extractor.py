"""Tests for native PDF document extraction."""

from pathlib import Path

import pytest
from pypdf import PageObject, PdfWriter
from pypdf import filters as pdf_filters
from pypdf.errors import (
    DependencyError,
    FileNotDecryptedError,
    LimitReachedError,
    ParseError,
    PdfReadError,
)
from pypdf.generic import (
    ArrayObject,
    DecodedStreamObject,
    DictionaryObject,
    EncodedStreamObject,
    NameObject,
    NullObject,
    NumberObject,
    StreamObject,
)

from aether.modules.retrieval.extraction import pdf as pdf_module
from aether.modules.retrieval.extraction.composition import create_default_service
from aether.modules.retrieval.extraction.limits import ExtractionLimits
from aether.modules.retrieval.extraction.pdf import PdfExtractor
from aether.modules.retrieval.extraction.models import (
    ExtractionErrorKind,
    ExtractionStatus,
    LocationKind,
    SourceLocation,
)


def make_image() -> StreamObject:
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


def set_contents(page: PageObject, data: bytes) -> None:
    stream = DecodedStreamObject()
    stream.set_data(data)
    page[NameObject("/Contents")] = stream


def set_xobjects(owner: DictionaryObject, **objects) -> None:
    owner[NameObject("/Resources")] = DictionaryObject({
        NameObject("/XObject"): DictionaryObject({
            NameObject("/" + name): obj for name, obj in objects.items()
        }),
    })


def make_form(data: bytes) -> StreamObject:
    form = DecodedStreamObject()
    form.update({
        NameObject("/Type"): NameObject("/XObject"),
        NameObject("/Subtype"): NameObject("/Form"),
        NameObject("/BBox"): ArrayObject([NumberObject(n) for n in (0, 0, 20, 20)]),
    })
    form.set_data(data)
    return form


def add_image_page(writer: PdfWriter) -> PageObject:
    """Add a page containing an image but no native text."""
    page = writer.add_blank_page(width=595, height=842)
    set_xobjects(page, Im1=make_image())
    set_contents(page, b"q 100 0 0 100 72 600 cm /Im1 Do Q")
    return page


def test_extracts_native_text(tmp_path: Path, discover_source, add_text_page):
    path = tmp_path / "report.pdf"

    writer = PdfWriter()
    add_text_page(writer, "Aether Project")
    writer.write(path)

    source = discover_source(path)
    with path.open("rb") as stream:
        result = PdfExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.SUCCESS
    assert len(result.blocks) == 1
    assert result.blocks[0].text.strip() == "Aether Project"
    assert result.errors == ()
    assert result.ocr_locations == ()


def test_preserves_page_numbers(tmp_path: Path, discover_source, add_text_page):
    path = tmp_path / "report.pdf"

    writer = PdfWriter()

    add_text_page(writer, "First page")
    writer.add_blank_page(width=595, height=842)
    add_text_page(writer, "Third page")

    writer.write(path)

    source = discover_source(path)
    with path.open("rb") as stream:
        result = PdfExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.SUCCESS

    assert [
        block.location.number
        for block in result.blocks
    ] == [1, 3]

    assert all(
        block.location.kind == LocationKind.PAGE
        for block in result.blocks
    )


def test_reports_blank_document(tmp_path: Path, discover_source):
    path = tmp_path / "report.pdf"

    writer = PdfWriter()
    writer.add_blank_page(width=595, height=842)
    writer.write(path)

    source = discover_source(path)
    with path.open("rb") as stream:
        result = PdfExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.EMPTY
    assert result.blocks == ()
    assert result.ocr_locations == ()
    assert result.errors == ()


def test_identifies_image_only_page(tmp_path: Path, discover_source):
    path = tmp_path / "report.pdf"

    writer = PdfWriter()
    add_image_page(writer)
    writer.write(path)

    source = discover_source(path)
    with path.open("rb") as stream:
        result = PdfExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.NEEDS_OCR
    assert result.blocks == ()
    assert len(result.ocr_locations) == 1
    assert result.ocr_locations[0].number == 1
    assert result.ocr_locations[0].kind == LocationKind.PAGE
    assert result.errors == ()


def test_handles_mixed_document(tmp_path: Path, discover_source, add_text_page):
    path = tmp_path / "report.pdf"

    writer = PdfWriter()

    add_text_page(writer, "First page")
    add_image_page(writer)
    add_text_page(writer, "Third page")

    writer.write(path)

    source = discover_source(path)
    with path.open("rb") as stream:
        result = PdfExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.PARTIAL

    assert [
        block.location.number
        for block in result.blocks
    ] == [1, 3]

    assert [
        location.number
        for location in result.ocr_locations
    ] == [2]

    assert result.errors == ()


def test_rejects_encrypted_document(tmp_path: Path, discover_source, add_text_page):
    path = tmp_path / "report.pdf"

    writer = PdfWriter()
    add_text_page(writer, "Protected content")
    writer.encrypt("aether-test-password")
    writer.write(path)

    source = discover_source(path)
    with path.open("rb") as stream:
        result = PdfExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.FAILED
    assert result.blocks == ()
    assert result.ocr_locations == ()
    assert len(result.errors) == 1

    assert result.errors[0].kind == ExtractionErrorKind.ENCRYPTION
    assert result.errors[0].error_type == (
        "EncryptedPdfError"
    )


@pytest.mark.parametrize(
    "content",
    [b"", b"This is not a valid PDF."],
    ids=["empty-file", "invalid-pdf"],
)
def test_handles_corrupt_document(
    tmp_path: Path,
    content: bytes,
    discover_source,
):
    path = tmp_path / "report.pdf"
    path.write_bytes(content)

    source = discover_source(path)
    with path.open("rb") as stream:
        result = PdfExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.FAILED
    assert result.blocks == ()
    assert len(result.errors) >= 1
    assert result.extractor_version == "pdf-v2"
    assert result.errors[0].kind == ExtractionErrorKind.MALFORMED_DOCUMENT
    assert result.errors[0].location is None


@pytest.mark.parametrize(
    ("failure", "kind", "message"),
    [
        (
            LimitReachedError("Synthetic reader recovery limit"),
            ExtractionErrorKind.RESOURCE_LIMIT,
            "The PDF parser reached a resource limit.",
        ),
        (
            ParseError("synthetic-private-marker"),
            ExtractionErrorKind.MALFORMED_DOCUMENT,
            "Could not read the PDF document structure.",
        ),
        (
            FileNotDecryptedError("Synthetic encrypted input"),
            ExtractionErrorKind.ENCRYPTION,
            "The PDF requires decryption.",
        ),
        (
            DependencyError("cryptography>=3.1 is required for AES algorithm"),
            ExtractionErrorKind.ENCRYPTION,
            "The dependency for PDF AES encryption is unavailable.",
        ),
    ],
    ids=["limit", "parse", "not-decrypted", "aes-dependency"],
)
def test_classifies_reader_initialization_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    extract_with_service,
    failure: Exception,
    kind: ExtractionErrorKind,
    message: str,
    discover_source,
    add_text_page,
):
    path = tmp_path / "report.pdf"
    writer = PdfWriter()
    add_text_page(writer, "Synthetic")
    writer.write(path)

    def failed_reader(stream):
        raise failure

    monkeypatch.setattr(pdf_module, "PdfReader", failed_reader)
    extractor = PdfExtractor()
    source = discover_source(path)
    result = extract_with_service(extractor, source, tmp_path)

    assert result.source == source
    assert result.status == ExtractionStatus.FAILED
    assert result.extractor_version == extractor.version
    assert result.blocks == ()
    assert result.ocr_locations == ()
    error, = result.errors
    assert error.kind == kind
    assert error.error_type == type(failure).__name__
    assert error.location is None
    assert error.message == message


def test_rejects_unsupported_encryption_mechanism(tmp_path: Path, discover_source, add_text_page):
    path = tmp_path / "unsupported.pdf"
    writer = PdfWriter()
    add_text_page(writer, "Synthetic")
    writer.encrypt("synthetic-password")
    assert writer._encrypt_entry is not None
    writer._encrypt_entry[NameObject("/Filter")] = NameObject("/SyntheticHandler")
    writer.write(path)

    extractor = PdfExtractor()
    source = discover_source(path)
    with path.open("rb") as stream:
        result = extractor.extract(source, stream)

    assert result.status == ExtractionStatus.FAILED
    assert result.extractor_version == extractor.version
    assert result.blocks == ()
    error, = result.errors
    assert error.kind == ExtractionErrorKind.UNSUPPORTED_ENCRYPTION
    assert error.error_type == "NotImplementedError"
    assert error.location is None
    assert error.message == "The PDF uses an unsupported encryption mechanism."


def test_handles_deleted_source(tmp_path: Path, extract_with_service, discover_source):
    path = tmp_path / "report.pdf"

    writer = PdfWriter()
    writer.add_blank_page(width=595, height=842)
    writer.write(path)

    source = discover_source(path)
    path.unlink()

    result = extract_with_service(PdfExtractor(), source, tmp_path)

    assert result.status == ExtractionStatus.FAILED
    assert result.extractor_version is None
    assert result.blocks == ()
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
    path = tmp_path / "report.pdf"

    writer = PdfWriter()
    writer.add_blank_page(width=595, height=842)
    writer.write(path)

    source = discover_source(path)

    def denied_open(*args, **kwargs):
        raise PermissionError("Simulated access denial")

    monkeypatch.setattr(Path, "open", denied_open)

    result = extract_with_service(PdfExtractor(), source, tmp_path)

    assert result.status == ExtractionStatus.FAILED
    assert result.extractor_version is None
    assert result.blocks == ()
    assert result.errors[0].kind == ExtractionErrorKind.FILESYSTEM
    assert result.errors[0].error_type == "PermissionError"


@pytest.mark.parametrize(
    ("failure_type", "kind"),
    [
        (PdfReadError, ExtractionErrorKind.MALFORMED_DOCUMENT),
        (LimitReachedError, ExtractionErrorKind.RESOURCE_LIMIT),
    ],
)
def test_preserves_successful_pages_after_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    failure_type: type[Exception],
    kind: ExtractionErrorKind,
    discover_source,
    add_text_page,
):
    path = tmp_path / "report.pdf"

    writer = PdfWriter()

    add_text_page(writer, "First page")
    add_text_page(writer, "Second page")
    add_text_page(writer, "Third page")

    writer.write(path)

    original_extract_text = PageObject.extract_text
    calls = 0

    def simulated_extract_text(self, *args, **kwargs):
        nonlocal calls

        calls += 1

        if calls == 2:
            raise failure_type(
                "Simulated page extraction failure"
            )

        return original_extract_text(
            self, *args, **kwargs
        )

    monkeypatch.setattr(
        PageObject,
        "extract_text",
        simulated_extract_text,
    )

    source = discover_source(path)
    with path.open("rb") as stream:
        result = PdfExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.PARTIAL
    assert result.extractor_version == "pdf-v2"

    assert [
        block.location.number
        for block in result.blocks
    ] == [1, 3]

    assert len(result.errors) == 1
    assert result.errors[0].location is not None
    assert result.errors[0].location.number == 2
    assert result.errors[0].kind == kind
    assert result.errors[0].error_type == failure_type.__name__
    assert result.errors[0].location == SourceLocation(LocationKind.PAGE, 2)


def test_reports_failure_when_all_pages_fail(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    discover_source,
    add_text_page,
):
    path = tmp_path / "report.pdf"

    writer = PdfWriter()
    add_text_page(writer, "Aether")
    writer.write(path)

    def failed_extract_text(self, *args, **kwargs):
        raise PdfReadError("Simulated extraction failure")

    monkeypatch.setattr(
        PageObject,
        "extract_text",
        failed_extract_text,
    )

    source = discover_source(path)
    with path.open("rb") as stream:
        result = PdfExtractor().extract(source, stream)

    assert result.status == ExtractionStatus.FAILED
    assert result.blocks == ()
    assert len(result.errors) == 1
    assert result.errors[0].kind == ExtractionErrorKind.MALFORMED_DOCUMENT


def test_unsupported_pdf_filter_is_a_recoverable_page_error(
    tmp_path: Path, discover_source, add_text_page
):
    path = tmp_path / "unsupported_filter.pdf"
    writer = PdfWriter()
    add_text_page(writer, "Before")
    unreadable = writer.add_blank_page(width=100, height=100)
    content = EncodedStreamObject()
    content._data = b"q Q"
    content[NameObject("/Filter")] = NameObject("/SyntheticUnknownFilter")
    unreadable[NameObject("/Contents")] = content
    add_text_page(writer, "After")
    writer.write(path)

    result = create_default_service().extract(discover_source(path), tmp_path)

    assert result.status == ExtractionStatus.PARTIAL
    assert result.extractor_version == "pdf-v2"
    assert [(block.text.strip(), block.location.number) for block in result.blocks] == [
        ("Before", 1),
        ("After", 3),
    ]
    error, = result.errors
    assert error.kind == ExtractionErrorKind.MALFORMED_DOCUMENT
    assert error.error_type == "NotImplementedError"
    assert "unsupported content-stream filter" in error.message
    assert error.location == SourceLocation(LocationKind.PAGE, 2)
    assert result.ocr_locations == ()


@pytest.mark.parametrize(
    "representation",
    ["absent", "null", "indirect-null", "empty-array"],
)
def test_valid_blank_pdf_contents_remain_empty(tmp_path: Path, discover_source, representation):
    path = tmp_path / "blank.pdf"
    writer = PdfWriter()
    page = writer.add_blank_page(width=100, height=100)
    if representation == "null":
        page[NameObject("/Contents")] = NullObject()
    elif representation == "indirect-null":
        page[NameObject("/Contents")] = writer._add_object(NullObject())
    elif representation == "empty-array":
        page[NameObject("/Contents")] = ArrayObject()
    writer.write(path)

    result = create_default_service().extract(discover_source(path), tmp_path)

    assert result.status == ExtractionStatus.EMPTY
    assert result.extractor_version == "pdf-v2"
    assert result.blocks == result.ocr_locations == result.errors == ()


@pytest.mark.parametrize("representation", ["number", "dictionary", "indirect-number", "bad-array"])
def test_malformed_pdf_contents_is_not_empty(tmp_path: Path, discover_source, representation):
    path = tmp_path / "malformed_contents.pdf"
    writer = PdfWriter()
    page = writer.add_blank_page(width=100, height=100)
    if representation == "number":
        contents = NumberObject(17)
    elif representation == "dictionary":
        contents = DictionaryObject()
    elif representation == "indirect-number":
        contents = writer._add_object(NumberObject(17))
    else:
        contents = ArrayObject([writer._add_object(NumberObject(17))])
    page[NameObject("/Contents")] = contents
    writer.write(path)

    result = create_default_service().extract(discover_source(path), tmp_path)

    assert result.status == ExtractionStatus.FAILED
    assert result.extractor_version == "pdf-v2"
    assert result.blocks == result.ocr_locations == ()
    error, = result.errors
    assert error.kind == ExtractionErrorKind.MALFORMED_DOCUMENT
    assert error.location == SourceLocation(LocationKind.PAGE, 1)


def test_pdf_contents_validation_preserves_stream_arrays_and_other_pages(
    tmp_path: Path, discover_source, add_text_page
):
    path = tmp_path / "mixed_contents.pdf"
    writer = PdfWriter()
    add_text_page(writer, "Before")
    unreadable = writer.add_blank_page(width=100, height=100)
    unreadable[NameObject("/Contents")] = NumberObject(17)
    image_page = add_image_page(writer)
    image_stream = image_page["/Contents"]
    padding_stream = DecodedStreamObject()
    padding_stream.set_data(b"q Q")
    streams = ArrayObject([writer._add_object(padding_stream), writer._add_object(image_stream)])
    image_page[NameObject("/Contents")] = writer._add_object(streams)
    add_text_page(writer, "After")
    writer.write(path)

    result = create_default_service().extract(discover_source(path), tmp_path)

    assert result.status == ExtractionStatus.PARTIAL
    assert result.extractor_version == "pdf-v2"
    assert [(block.text.strip(), block.location.number) for block in result.blocks] == [
        ("Before", 1),
        ("After", 4),
    ]
    assert result.ocr_locations == (SourceLocation(LocationKind.PAGE, 3),)
    error, = result.errors
    assert error.kind == ExtractionErrorKind.MALFORMED_DOCUMENT
    assert error.location == SourceLocation(LocationKind.PAGE, 2)


def test_pdf_contents_validation_checks_array_limit_before_resolving_members(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, discover_source
):
    path = tmp_path / "array_limit.pdf"
    writer = PdfWriter()
    page = writer.add_blank_page(width=100, height=100)
    page[NameObject("/Contents")] = ArrayObject([
        writer._add_object(NumberObject(17)),
        writer._add_object(NumberObject(18)),
    ])
    writer.write(path)

    monkeypatch.setattr(pdf_module, "CONTENT_STREAM_ARRAY_MAX_LENGTH", 1)
    result = create_default_service().extract(discover_source(path), tmp_path)

    assert result.status == ExtractionStatus.FAILED
    assert result.extractor_version == "pdf-v2"
    error, = result.errors
    assert error.kind == ExtractionErrorKind.RESOURCE_LIMIT
    assert error.location == SourceLocation(LocationKind.PAGE, 1)


@pytest.mark.parametrize("failure_type", [TypeError, NotImplementedError])
def test_unexpected_pdf_page_error_propagates(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    extract_with_service,
    failure_type: type[Exception],
    discover_source,
    add_text_page,
):
    path = tmp_path / "report.pdf"
    writer = PdfWriter()
    add_text_page(writer, "Synthetic")
    writer.write(path)

    def failed_extract_text(self, *args, **kwargs):
        raise failure_type("Unexpected page implementation error")

    monkeypatch.setattr(PageObject, "extract_text", failed_extract_text)
    with pytest.raises(failure_type, match="Unexpected page implementation error"):
        extract_with_service(PdfExtractor(), discover_source(path), tmp_path)


def test_preserves_source_and_version(tmp_path: Path, discover_source, add_text_page):
    path = tmp_path / "report.pdf"

    writer = PdfWriter()
    add_text_page(writer, "Aether")
    writer.write(path)

    source = discover_source(path)
    extractor = PdfExtractor()

    with path.open("rb") as stream:
        result = extractor.extract(source, stream)
        assert not stream.closed

    assert result.source == source
    assert result.extractor_version == extractor.version


@pytest.mark.parametrize("maximum", [3, 2, 1], ids=["below", "at", "above"])
def test_checks_pdf_page_count_before_extracting_pages(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    maximum: int,
    discover_source,
    add_text_page,
):
    path = tmp_path / "report.pdf"
    writer = PdfWriter()
    add_text_page(writer, "One")
    add_text_page(writer, "Two")
    writer.write(path)
    source = discover_source(path)
    calls = []
    extract_text = PageObject.extract_text

    def count_pages(page, *args, **kwargs):
        calls.append(page)
        return extract_text(page, *args, **kwargs)

    monkeypatch.setattr(PageObject, "extract_text", count_pages)
    with path.open("rb") as stream:
        result = PdfExtractor(ExtractionLimits(max_pdf_pages=maximum)).extract(source, stream)
        assert not stream.closed

    assert result.extractor_version == "pdf-v2"
    if maximum >= 2:
        assert result.status == ExtractionStatus.SUCCESS
        assert len(calls) == len(result.blocks) == 2
    else:
        assert result.status == ExtractionStatus.FAILED
        assert calls == []
        assert result.blocks == result.ocr_locations == ()
        error, = result.errors
        assert error.kind == ExtractionErrorKind.RESOURCE_LIMIT
        assert error.location is None
        assert error.message == "PDF pages (2) exceeds the limit (1)."


@pytest.mark.parametrize("maximum", [4, 3, 2], ids=["below", "at", "above"])
def test_pdf_output_budget_discards_previous_text_and_ocr_candidates(
    tmp_path: Path,
    maximum: int,
    discover_source,
    add_text_page,
):
    path = tmp_path / "report.pdf"
    writer = PdfWriter()
    add_text_page(writer, "A")
    add_image_page(writer)
    add_text_page(writer, "BB")
    writer.write(path)
    source = discover_source(path)
    with path.open("rb") as stream:
        result = PdfExtractor(ExtractionLimits(max_output_characters=maximum)).extract(source, stream)

    assert result.extractor_version == "pdf-v2"
    if maximum >= 3:
        assert result.status == ExtractionStatus.PARTIAL
        assert [block.text for block in result.blocks] == ["A", "BB"]
        assert result.ocr_locations == (SourceLocation(LocationKind.PAGE, 2),)
    else:
        assert result.status == ExtractionStatus.FAILED
        assert result.blocks == result.ocr_locations == ()
        error, = result.errors
        assert error.kind == ExtractionErrorKind.RESOURCE_LIMIT
        assert error.location == SourceLocation(LocationKind.PAGE, 3)
        assert error.message == "Retained characters (3) exceeds the limit (2)."


@pytest.mark.parametrize(
    ("drawing", "is_candidate"),
    [
        ("unused-image", False),
        ("invoked-image", True),
        ("inline-image", True),
        ("invoked-form", True),
        ("nested-form", True),
        ("legacy-form", True),
        ("unused-form", False),
        ("repeated-empty-form", False),
    ],
)
def test_ocr_candidates_follow_invoked_content(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    drawing: str,
    is_candidate: bool,
    discover_source,
):
    path = tmp_path / "graphics.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    page = writer.add_blank_page(width=100, height=100)
    if drawing == "inline-image":
        set_contents(page, b"q BI /W 1 /H 1 /BPC 8 /CS /G ID \x80 EI Q")
    elif drawing in {"unused-image", "invoked-image"}:
        set_xobjects(page, Im1=make_image().flate_encode())
        set_contents(page, b"q /Im1 Do Q" if drawing == "invoked-image" else b"q Q")
    elif drawing == "repeated-empty-form":
        form = writer._add_object(make_form(b"q Q"))
        set_xobjects(page, Paint=form)
        set_contents(page, b"/Paint Do /Paint Do")
    else:
        form = make_form(b"/Im1 Do")
        if drawing == "legacy-form":
            set_xobjects(page, Paint=writer._add_object(form), Im1=make_image())
        else:
            set_xobjects(form, Im1=make_image())
            if drawing == "nested-form":
                child = writer._add_object(form)
                form = make_form(b"/Child Do")
                set_xobjects(form, Child=child)
            set_xobjects(page, Paint=writer._add_object(form))
        set_contents(page, b"q Q" if drawing == "unused-form" else b"/Paint Do")
    writer.write(path)

    def unexpected_image_access(*args, **kwargs):
        pytest.fail("OCR detection must not enumerate or convert image objects")

    decode_stream = pdf_filters.decode_stream_data

    def decode_content_only(stream):
        assert stream.get("/Subtype") != "/Image", "Image pixels must not be decoded"
        return decode_stream(stream)

    monkeypatch.setattr(PageObject, "images", property(unexpected_image_access))
    monkeypatch.setattr(StreamObject, "decode_as_image", unexpected_image_access)
    monkeypatch.setattr(pdf_filters, "decode_stream_data", decode_content_only)
    source = discover_source(path)
    with path.open("rb") as stream:
        result = PdfExtractor().extract(source, stream)
        assert not stream.closed

    assert result.extractor_version == "pdf-v2"
    assert result.blocks == ()
    assert result.errors == ()
    if is_candidate:
        assert result.status == ExtractionStatus.NEEDS_OCR
        assert result.ocr_locations == (SourceLocation(LocationKind.PAGE, 2),)
    else:
        assert result.status == ExtractionStatus.EMPTY
        assert result.ocr_locations == ()


def test_does_not_check_ocr_candidate_for_page_with_native_text(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    discover_source,
    add_text_page,
):
    path = tmp_path / "mixed-page.pdf"
    writer = PdfWriter()
    add_text_page(writer, "Native text")
    page = writer.pages[0]
    page["/Resources"][NameObject("/XObject")] = DictionaryObject({
        NameObject("/Im1"): make_image(),
    })
    contents = page.get_contents()
    assert contents is not None
    set_contents(page, contents.get_data() + b" /Im1 Do")
    writer.write(path)

    def unexpected_candidate_check(self, page):
        pytest.fail("A page with native text must bypass the OCR candidate check")

    monkeypatch.setattr(PdfExtractor, "_has_ocr_candidate", unexpected_candidate_check)
    with path.open("rb") as stream:
        result = PdfExtractor().extract(discover_source(path), stream)

    assert result.status == ExtractionStatus.SUCCESS
    assert [block.text.strip() for block in result.blocks] == ["Native text"]
    assert result.ocr_locations == result.errors == ()


@pytest.mark.parametrize(
    ("fault", "kind", "message"),
    [
        ("cycle", ExtractionErrorKind.MALFORMED_DOCUMENT, "Cyclic PDF Form XObject"),
        ("depth", ExtractionErrorKind.RESOURCE_LIMIT, "PDF OCR form depth"),
        ("invocations", ExtractionErrorKind.RESOURCE_LIMIT, "PDF OCR form invocations"),
        ("operations", ExtractionErrorKind.RESOURCE_LIMIT, "PDF OCR operations"),
        ("missing-xobject", ExtractionErrorKind.MALFORMED_DOCUMENT, "missing XObject"),
        ("bad-resources", ExtractionErrorKind.MALFORMED_DOCUMENT, "resource dictionary"),
        ("bad-xobject", ExtractionErrorKind.MALFORMED_DOCUMENT, "does not resolve to a stream"),
        ("bad-operand", ExtractionErrorKind.MALFORMED_DOCUMENT, "must name one XObject"),
    ],
)
def test_ocr_traversal_reports_page_error_and_continues(
    tmp_path: Path,
    fault: str,
    kind: ExtractionErrorKind,
    message: str,
    discover_source,
    add_text_page,
):
    path = tmp_path / "malformed-graphics.pdf"
    writer = PdfWriter()
    page = writer.add_blank_page(width=100, height=100)
    set_contents(page, b"/Paint Do")
    limits = ExtractionLimits(
        max_pdf_ocr_form_depth=1,
        max_pdf_ocr_form_invocations=1,
        max_pdf_ocr_operations=2,
    )
    if fault == "cycle":
        form = make_form(b"/Self Do")
        reference = writer._add_object(form)
        set_xobjects(form, Self=reference)
        set_xobjects(page, Paint=reference)
    elif fault == "depth":
        form = make_form(b"/Child Do")
        set_xobjects(form, Child=writer._add_object(make_form(b"/Im1 Do")))
        set_xobjects(page, Paint=writer._add_object(form), Im1=make_image())
    elif fault == "invocations":
        set_xobjects(page, Paint=writer._add_object(make_form(b"")))
        set_contents(page, b"/Paint Do /Paint Do")
    elif fault == "operations":
        set_contents(page, b"q Q q Q")
    elif fault == "missing-xobject":
        set_xobjects(page, Unused=make_image())
    elif fault == "bad-resources":
        page[NameObject("/Resources")] = NumberObject(1)
    elif fault == "bad-xobject":
        set_xobjects(page, Paint=NumberObject(1))
    elif fault == "bad-operand":
        set_contents(page, b"42 Do")
    candidate = add_image_page(writer)
    set_contents(candidate, b"/Im1 Do")
    add_text_page(writer, "Later text")
    writer.write(path)

    with path.open("rb") as stream:
        result = PdfExtractor(limits).extract(discover_source(path), stream)

    assert result.status == ExtractionStatus.PARTIAL
    assert [block.location.number for block in result.blocks] == [3]
    assert result.ocr_locations == (SourceLocation(LocationKind.PAGE, 2),)
    error, = result.errors
    assert error.kind == kind
    assert error.location == SourceLocation(LocationKind.PAGE, 1)
    assert message in error.message


@pytest.mark.parametrize(
    ("has_text", "has_ocr", "has_error", "status"),
    [
        (False, False, False, ExtractionStatus.EMPTY),
        (False, True, False, ExtractionStatus.NEEDS_OCR),
        (False, False, True, ExtractionStatus.FAILED),
        (False, True, True, ExtractionStatus.FAILED),
        (True, False, False, ExtractionStatus.SUCCESS),
        (True, True, False, ExtractionStatus.PARTIAL),
        (True, False, True, ExtractionStatus.PARTIAL),
        (True, True, True, ExtractionStatus.PARTIAL),
    ],
)
def test_pdf_status_precedence_and_retained_locations(
    tmp_path: Path,
    has_text: bool,
    has_ocr: bool,
    has_error: bool,
    status: ExtractionStatus,
    discover_source,
    add_text_page,
):
    path = tmp_path / "status.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    if has_error:
        page = writer.add_blank_page(width=100, height=100)
        set_contents(page, b"/Missing Do")
    if has_text:
        add_text_page(writer, "Native text")
    if has_ocr:
        add_image_page(writer)
    writer.write(path)

    with path.open("rb") as stream:
        result = PdfExtractor().extract(discover_source(path), stream)

    assert result.status == status
    assert result.extractor_version == "pdf-v2"
    assert [block.location.number for block in result.blocks] == ([2 + has_error] if has_text else [])
    assert result.ocr_locations == (
        (SourceLocation(LocationKind.PAGE, 2 + has_error + has_text),)
        if has_ocr
        else ()
    )
    assert [error.location for error in result.errors] == (
        [SourceLocation(LocationKind.PAGE, 2)] if has_error else []
    )


def test_stale_pdf_discards_candidates_and_keeps_dispatched_version(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    extract_with_service,
    discover_source,
    add_text_page,
):
    path = tmp_path / "changing.pdf"
    writer = PdfWriter()
    add_text_page(writer, "Native text")
    add_image_page(writer)
    writer.write(path)
    source = discover_source(path)
    extractor = PdfExtractor()
    has_ocr_candidate = extractor._has_ocr_candidate

    def detect_then_update(page):
        candidate = has_ocr_candidate(page)
        assert candidate
        with path.open("ab") as output:
            output.write(b"\n% Synthetic update\n")
        return candidate

    monkeypatch.setattr(extractor, "_has_ocr_candidate", detect_then_update)
    rejected = extract_with_service(extractor, source, tmp_path)
    stale_before_dispatch = extract_with_service(extractor, source, tmp_path)

    for result in (rejected, stale_before_dispatch):
        assert result.status == ExtractionStatus.FAILED
        assert result.blocks == result.ocr_locations == ()
        error, = result.errors
        assert error.kind == ExtractionErrorKind.STALE_SOURCE
    assert rejected.extractor_version == "pdf-v2"
    assert stale_before_dispatch.extractor_version is None
