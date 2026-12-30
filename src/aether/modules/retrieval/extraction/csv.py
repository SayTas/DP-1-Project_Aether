"""Native text extraction for CSV documents."""

import csv
from io import TextIOWrapper
from typing import BinaryIO

from ..models import FileRecord
from .limits import DEFAULT_LIMITS, ExtractionLimits, OutputBudget, ResourceLimitError
from .models import (
    ExtractionError,
    ExtractionErrorKind,
    ExtractionResult,
    LocationKind,
    SourceLocation,
)


class CsvExtractor:
    """Extract comma-delimited UTF-8 records with an optional BOM.

    Locations use one-based logical record numbers, counting headers and
    skipped records. Quoted line breaks stay within their record. Cell values
    remain strings.
    """

    def __init__(self, limits: ExtractionLimits = DEFAULT_LIMITS) -> None:
        self._limits = limits

    @property
    def version(self) -> str:
        return "csv-v1"

    def extract(self, source: FileRecord, stream: BinaryIO) -> ExtractionResult:
        """Extract content from the supplied binary stream."""

        output = OutputBudget(self._limits)

        try:
            file = TextIOWrapper(stream, encoding="utf-8-sig", newline="")
            try:
                reader = csv.reader(file, strict=True)

                for number, row in enumerate(reader, start=1):
                    if not any(cell.strip() for cell in row):
                        continue

                    output.add_row(row, SourceLocation(LocationKind.ROW, number))
            finally:
                file.detach()

        except ResourceLimitError as error:
            return error.failure(source, self.version)
        except (OSError, UnicodeDecodeError, csv.Error) as error:
            if isinstance(error, UnicodeDecodeError):
                failure = ExtractionError.from_exception(
                    ExtractionErrorKind.INVALID_ENCODING,
                    error,
                    message="CSV input is not valid UTF-8.",
                )
            elif isinstance(error, OSError):
                failure = ExtractionError.from_exception(
                    ExtractionErrorKind.FILESYSTEM, error
                )
            elif str(error).startswith("field larger than field limit ("):
                failure = ExtractionError.from_exception(
                    ExtractionErrorKind.RESOURCE_LIMIT, error
                )
            else:
                failure = ExtractionError.from_exception(
                    ExtractionErrorKind.MALFORMED_DOCUMENT, error
                )
            return ExtractionResult.failed(source, failure, self.version)

        return ExtractionResult.from_native_blocks(source, self.version, output.blocks)
