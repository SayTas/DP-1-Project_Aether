"""Native text extraction for TXT documents."""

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


class TxtExtractor:
    """Extract UTF-8 text with an optional BOM and one-based line locations."""

    def __init__(self, limits: ExtractionLimits = DEFAULT_LIMITS) -> None:
        self._limits = limits

    @property
    def version(self) -> str:
        return "txt-v1"

    def extract(self, source: FileRecord, stream: BinaryIO) -> ExtractionResult:
        """Extract text from the supplied binary stream."""

        output = OutputBudget(self._limits)

        try:
            file = TextIOWrapper(stream, encoding="utf-8-sig")
            try:
                for number, line in enumerate(file, start=1):
                    text = line.rstrip("\r\n")

                    if not text.strip():
                        continue

                    output.add_text(text, SourceLocation(LocationKind.LINE, number))
            finally:
                file.detach()

        except ResourceLimitError as error:
            return error.failure(source, self.version)
        except (OSError, UnicodeDecodeError) as error:
            if isinstance(error, UnicodeDecodeError):
                failure = ExtractionError.from_exception(
                    ExtractionErrorKind.INVALID_ENCODING,
                    error,
                    message="TXT input is not valid UTF-8.",
                )
            else:
                failure = ExtractionError.from_exception(
                    ExtractionErrorKind.FILESYSTEM, error
                )
            return ExtractionResult.failed(source, failure, self.version)

        return ExtractionResult.from_native_blocks(source, self.version, output.blocks)
