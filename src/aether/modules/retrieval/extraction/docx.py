"""Native text extraction for DOCX documents."""

from typing import BinaryIO
from zipfile import BadZipFile, ZipFile
from zlib import error as DeflateError

from docx import Document
from docx.exceptions import InvalidXmlError
from docx.opc.exceptions import PackageNotFoundError
from docx.oxml.exceptions import InvalidXmlError as InvalidOxmlError
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph
from lxml.etree import XMLSyntaxError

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
    LocationKind,
    SourceLocation,
)


class DocxExtractor:
    """Extract supported top-level body paragraphs and tables in document order.

    Merged cells follow python-docx's layout grid, so a cell spanning multiple
    positions can repeat its value across columns or rows.
    """

    def __init__(self, limits: ExtractionLimits = DEFAULT_LIMITS) -> None:
        self._limits = limits

    @property
    def version(self) -> str:
        return "docx-v1"

    def extract(self, source: FileRecord, stream: BinaryIO) -> ExtractionResult:
        """Extract content from the supplied binary stream."""

        try:
            self._preflight_archive(stream)
            document = Document(stream)
        except ResourceLimitError as error:
            return error.failure(source, self.version)
        except OSError as error:
            return ExtractionResult.failed(
                source,
                ExtractionError.from_exception(ExtractionErrorKind.FILESYSTEM, error),
                self.version,
            )
        except XMLSyntaxError as error:
            line, column = error.position
            return ExtractionResult.failed(
                source,
                ExtractionError.from_exception(
                    ExtractionErrorKind.MALFORMED_DOCUMENT,
                    error,
                    message=f"Invalid DOCX package XML at line {line}, column {column}.",
                ),
                self.version,
            )
        except (
            BadZipFile,
            DeflateError,
            PackageNotFoundError,
            InvalidXmlError,
            InvalidOxmlError,
            KeyError,
            ValueError,
        ) as error:
            return ExtractionResult.failed(
                source,
                ExtractionError.from_exception(
                    ExtractionErrorKind.MALFORMED_DOCUMENT,
                    error,
                    message="Could not read the DOCX package structure.",
                ),
                self.version,
            )
        except RuntimeError as error:
            # zipfile uses generic exception types for unsupported features.
            detail = str(error)
            if detail.endswith("is encrypted, password required for extraction"):
                kind = ExtractionErrorKind.ENCRYPTION
                message = "A DOCX archive member requires a password."
            elif detail == "strong encryption (flag bit 6)":
                kind = ExtractionErrorKind.UNSUPPORTED_ENCRYPTION
                message = "The DOCX archive uses unsupported encryption."
            elif detail.startswith(
                (
                    "zip file version ",
                    "compression type ",
                    "Compression requires the (missing) ",
                    "compressed patched data ",
                )
            ) or detail == "That compression method is not supported":
                kind = ExtractionErrorKind.UNSUPPORTED_ARCHIVE
                message = f"The DOCX archive uses an unsupported ZIP feature ({detail})."
            else:
                raise
            return ExtractionResult.failed(
                source,
                ExtractionError.from_exception(kind, error, message=message),
                self.version,
            )

        if document.element.find(qn("w:body")) is None:
            return ExtractionResult.failed(
                source,
                ExtractionError(
                    error_type="MissingDocumentBody",
                    kind=ExtractionErrorKind.MALFORMED_DOCUMENT,
                    message="The DOCX main document lacks its required w:body element.",
                ),
                self.version,
            )

        output = OutputBudget(self._limits)
        paragraph_number = 0
        table_number = 0

        try:
            for element in document.iter_inner_content():
                if isinstance(element, Paragraph):
                    paragraph_number += 1

                    text = element.text
                    if text.strip():
                        output.add_text(
                            text, SourceLocation(LocationKind.PARAGRAPH, paragraph_number)
                        )

                elif isinstance(element, Table):
                    table_number += 1

                    error = self._extract_table(element, table_number, output)
                    if error is not None:
                        return ExtractionResult.failed(source, error, self.version)

        except ResourceLimitError as error:
            return error.failure(source, self.version)
        except (InvalidXmlError, InvalidOxmlError) as error:
            return ExtractionResult.failed(
                source,
                ExtractionError.from_exception(
                    ExtractionErrorKind.MALFORMED_DOCUMENT,
                    error,
                    message="Invalid XML structure in the DOCX body.",
                ),
                self.version,
            )

        return ExtractionResult.from_native_blocks(source, self.version, output.blocks)

    def _preflight_archive(self, stream: BinaryIO) -> None:
        """Check ZIP sizes and headers without reading member payloads."""
        with ZipFile(stream) as archive:
            members = archive.infolist()
            check_limit("DOCX archive members", len(members), self._limits.max_docx_members)
            total = 0
            for number, member in enumerate(members, start=1):
                check_limit(
                    f"DOCX member {number} declared uncompressed bytes",
                    member.file_size,
                    self._limits.max_docx_member_bytes,
                )
                total += member.file_size
                check_limit(
                    "DOCX total declared uncompressed bytes",
                    total,
                    self._limits.max_docx_total_bytes,
                )

            for member in members:
                # Opening validates the local header and compression method.
                # No payload is read or written out.
                with archive.open(member):
                    pass

        stream.seek(0)

    def _extract_table(
        self,
        table: Table,
        table_number: int,
        output: OutputBudget,
    ) -> ExtractionError | None:
        """Extract nonempty table rows."""

        for number, row in enumerate(table.rows, start=1):
            location = SourceLocation(LocationKind.TABLE_ROW, number, table_number)
            try:
                cells = tuple(cell.text for cell in row.cells)
            except (InvalidXmlError, InvalidOxmlError, ValueError) as error:
                return ExtractionError.from_exception(
                    ExtractionErrorKind.MALFORMED_DOCUMENT,
                    error,
                    message="Invalid XML structure in a DOCX table row.",
                    location=location,
                )

            if not any(cell.strip() for cell in cells):
                continue

            output.add_row(cells, location)

        return None
