"""Native text extraction for PDF documents."""

from collections.abc import Iterator
from typing import BinaryIO

from pypdf import PageObject, PdfReader
from pypdf.errors import (
    DependencyError,
    EmptyImageDataError,
    FileNotDecryptedError,
    LimitReachedError,
    ParseError,
    PdfReadError,
)
from pypdf.generic import (
    ArrayObject,
    ContentStream,
    DictionaryObject,
    IndirectObject,
    NameObject,
    NullObject,
    StreamObject,
)
from pypdf.generic._data_structures import CONTENT_STREAM_ARRAY_MAX_LENGTH

from ..models import FileRecord
from .limits import (
    DEFAULT_LIMITS,
    ExtractionLimits,
    OutputBudget,
    ResourceLimitError,
    check_limit,
)
from .models import (
    ExtractionError,
    ExtractionErrorKind,
    ExtractionResult,
    ExtractionStatus,
    LocationKind,
    SourceLocation,
    TextBlock,
)


_PDF_INPUT_ERRORS = (
    DependencyError,
    EmptyImageDataError,
    LimitReachedError,
    ParseError,
    PdfReadError,
    KeyError,
    ValueError,
    NotImplementedError,
    OSError,
)


class OcrContentError(PdfReadError):
    """An invalid graphics operation or reference prevents OCR classification."""


def _pdf_error(
    error: Exception,
    location: SourceLocation | None = None,
) -> ExtractionError:
    """Classify expected pypdf failures without copying document data into diagnostics."""
    if isinstance(error, OSError):
        return ExtractionError.from_exception(
            ExtractionErrorKind.FILESYSTEM, error, location=location
        )

    if isinstance(error, LimitReachedError):
        kind = ExtractionErrorKind.RESOURCE_LIMIT
        message = "The PDF parser reached a resource limit."
    elif isinstance(error, FileNotDecryptedError):
        kind = ExtractionErrorKind.ENCRYPTION
        message = "The PDF requires decryption."
    elif isinstance(error, DependencyError):
        if str(error) != "cryptography>=3.1 is required for AES algorithm":
            raise error
        kind = ExtractionErrorKind.ENCRYPTION
        message = "The dependency for PDF AES encryption is unavailable."
    elif isinstance(error, NotImplementedError):
        # pypdf 7.4.2 also uses NotImplementedError for non-encryption features.
        detail = str(error)
        encryption_messages = (
            "only Standard PDF encryption handler is available",
            "/SubFilter NOT supported",
            "/Crypt filter with /Name or /Type not supported yet",
        )
        encryption_prefixes = ("Encryption V=", "StmF Method ", "StrF Method ", "EFF Method ")
        if detail in encryption_messages or detail.startswith(encryption_prefixes):
            kind = ExtractionErrorKind.UNSUPPORTED_ENCRYPTION
            message = "The PDF uses an unsupported encryption mechanism."
        elif location is not None and detail.startswith("Unsupported filter "):
            kind = ExtractionErrorKind.MALFORMED_DOCUMENT
            message = "The PDF page uses an unsupported content-stream filter."
        else:
            raise error
    elif isinstance(error, OcrContentError):
        kind = ExtractionErrorKind.MALFORMED_DOCUMENT
        message = str(error)
    else:
        kind = ExtractionErrorKind.MALFORMED_DOCUMENT
        message = (
            "Could not parse the PDF page."
            if location is not None
            else "Could not read the PDF document structure."
        )

    return ExtractionError.from_exception(kind, error, message=message, location=location)


def _validate_page_contents(page: PageObject) -> None:
    """Check the resolved Contents entry before pypdf processes page content."""
    if "/Contents" not in page:
        return

    # Dictionary lookup resolves indirect entries. Array iteration yields
    # the raw items, so each member needs its own reference lookup.
    contents = page["/Contents"]
    if isinstance(contents, (NullObject, StreamObject)):
        return
    if isinstance(contents, ArrayObject):
        # Respect pypdf's array limit before resolving member references.
        if len(contents) > CONTENT_STREAM_ARRAY_MAX_LENGTH:
            raise LimitReachedError("The PDF Contents array exceeds the parser's stream limit.")
        if all(isinstance(item.get_object(), StreamObject) for item in contents):
            return

    raise PdfReadError("A present PDF Contents entry must be null, a stream, or an array of streams.")


def _invoked_xobject(
    operands: object,
    owner: DictionaryObject,
    page: PageObject,
) -> StreamObject:
    if (
        not isinstance(operands, list)
        or len(operands) != 1
        or not isinstance(operands[0], NameObject)
    ):
        raise OcrContentError("A PDF Do operation must name one XObject.")

    # Forms without their own resources use the page's resources. pypdf has
    # already applied inherited page resources while flattening the page tree.
    resource_owner = owner if "/Resources" in owner else page
    resources = resource_owner["/Resources"] if "/Resources" in resource_owner else None
    if not isinstance(resources, DictionaryObject) or isinstance(resources, StreamObject):
        raise OcrContentError("A PDF Do operation has no valid resource dictionary.")

    objects = resources["/XObject"] if "/XObject" in resources else None
    name = operands[0]
    if (
        not isinstance(objects, DictionaryObject)
        or isinstance(objects, StreamObject)
        or name not in objects
    ):
        raise OcrContentError("A PDF Do operation refers to a missing XObject.")
    target = objects[name]
    if not isinstance(target, StreamObject):
        raise OcrContentError("An invoked PDF XObject does not resolve to a stream.")
    return target


class PdfExtractor:
    """Extract native PDF text and report image-based OCR candidates.

    Candidate locations identify pages for later recognition, which can then
    determine whether the images contain text.
    """

    def __init__(self, limits: ExtractionLimits = DEFAULT_LIMITS) -> None:
        self._limits = limits

    @property
    def version(self) -> str:
        return "pdf-v2"

    def extract(self, source: FileRecord, stream: BinaryIO) -> ExtractionResult:
        """Extract content from the supplied binary stream."""

        output = OutputBudget(self._limits)
        ocr_locations: list[SourceLocation] = []
        errors: list[ExtractionError] = []

        page_count = 0
        try:
            reader = PdfReader(stream)
            if reader.is_encrypted:
                errors.append(
                    ExtractionError(
                        error_type="EncryptedPdfError",
                        kind=ExtractionErrorKind.ENCRYPTION,
                        message="Encrypted PDFs are not supported.",
                    )
                )
            else:
                pages = reader.pages
                # pypdf flattens the page tree under its own parser limits.
                page_count = len(pages)
                check_limit("PDF pages", page_count, self._limits.max_pdf_pages)
        except ResourceLimitError as error:
            return error.failure(source, self.version)
        except _PDF_INPUT_ERRORS as error:
            errors.append(_pdf_error(error))

        for index in range(page_count):
            location = SourceLocation(kind=LocationKind.PAGE, number=index + 1)
            try:
                page = pages[index]
                _validate_page_contents(page)
                text = page.extract_text() or ""
                has_text = bool(text.strip())
                needs_ocr = not has_text and self._has_ocr_candidate(page)
            except ResourceLimitError as error:
                # OCR traversal limits apply to this page. The application
                # document-wide output budget is handled separately below.
                errors.append(
                    ExtractionError.from_exception(
                        ExtractionErrorKind.RESOURCE_LIMIT, error, location=location
                    )
                )
                continue
            except _PDF_INPUT_ERRORS as error:
                errors.append(_pdf_error(error, location))
                continue

            if has_text:
                try:
                    output.add_text(text, location)
                except ResourceLimitError as error:
                    return error.failure(source, self.version)
            elif needs_ocr:
                ocr_locations.append(location)

        status = self._determine_status(
            output.blocks,
            ocr_locations,
            errors,
        )

        return ExtractionResult(
            source=source,
            status=status,
            extractor_version=self.version,
            blocks=tuple(output.blocks),
            ocr_locations=tuple(ocr_locations),
            errors=tuple(errors),
        )

    def _has_ocr_candidate(self, page: PageObject) -> bool:
        """Inspect invoked graphics operations without decoding image pixels."""
        contents = page.get_contents()
        if contents is None:
            return False

        # Keep iterators on the active path so repeated uses of the same form
        # are legal and nested forms do not consume the Python call stack.
        stack: list[
            tuple[Iterator[tuple[object, bytes]], DictionaryObject, IndirectObject | int | None]
        ] = [(iter(contents.operations), page, None)]
        active_forms: set[IndirectObject | int] = set()
        operations_seen = 0
        form_invocations = 0
        while stack:
            operations, owner, form_id = stack[-1]
            operation = next(operations, None)
            if operation is None:
                stack.pop()
                if form_id is not None:
                    active_forms.remove(form_id)
                continue

            operations_seen += 1
            check_limit("PDF OCR operations", operations_seen, self._limits.max_pdf_ocr_operations)
            operands, operator = operation
            if operator == b"INLINE IMAGE":
                return True
            if operator != b"Do":
                continue

            target = _invoked_xobject(operands, owner, page)
            subtype = target["/Subtype"] if "/Subtype" in target else None
            if not isinstance(subtype, NameObject):
                raise OcrContentError("An invoked PDF XObject has an invalid subtype.")
            if subtype == "/Image":
                return True
            if subtype == "/PS":
                continue
            if subtype != "/Form":
                raise OcrContentError("An invoked PDF XObject has an invalid subtype.")

            identity = target.indirect_reference or id(target)
            if identity in active_forms:
                raise OcrContentError("Cyclic PDF Form XObject invocation.")
            check_limit("PDF OCR form depth", len(stack), self._limits.max_pdf_ocr_form_depth)
            form_invocations += 1
            check_limit(
                "PDF OCR form invocations",
                form_invocations,
                self._limits.max_pdf_ocr_form_invocations,
            )
            form_contents = ContentStream(target, contents.pdf)
            stack.append((iter(form_contents.operations), target, identity))
            active_forms.add(identity)

        return False

    @staticmethod
    def _determine_status(
        blocks: list[TextBlock],
        ocr_locations: list[SourceLocation],
        errors: list[ExtractionError],
    ) -> ExtractionStatus:
        """Determine the overall outcome from page-level results."""

        if blocks:
            if ocr_locations or errors:
                return ExtractionStatus.PARTIAL

            return ExtractionStatus.SUCCESS

        if errors:
            return ExtractionStatus.FAILED

        if ocr_locations:
            return ExtractionStatus.NEEDS_OCR

        return ExtractionStatus.EMPTY
