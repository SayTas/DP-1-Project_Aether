"""Application budgets for native document extraction."""

from collections.abc import Sequence
from dataclasses import dataclass, fields

from ..models import FileRecord
from .models import (
    ExtractionError,
    ExtractionErrorKind,
    ExtractionResult,
    SourceLocation,
    TextBlock,
)


@dataclass(frozen=True)
class ExtractionLimits:
    """Inclusive budgets shared by the service and built-in strategies."""

    max_input_bytes: int = 50 * 1024**2
    max_output_characters: int = 5_000_000
    max_blocks: int = 100_000
    max_pdf_pages: int = 1_000
    max_docx_members: int = 10_000
    max_docx_member_bytes: int = 64 * 1024**2
    max_docx_total_bytes: int = 256 * 1024**2
    # These three budgets apply independently to each textless PDF page.
    max_pdf_ocr_form_depth: int = 32
    max_pdf_ocr_form_invocations: int = 1_000
    max_pdf_ocr_operations: int = 100_000

    def __post_init__(self) -> None:
        for field in fields(self):
            value = getattr(self, field.name)
            if type(value) is not int or value < 0:
                raise ValueError(f"{field.name} must be a nonnegative integer.")


DEFAULT_LIMITS = ExtractionLimits()


class ResourceLimitError(Exception):
    """An application budget was exceeded."""

    def __init__(self, message: str, location: SourceLocation | None) -> None:
        super().__init__(message)
        self.location = location

    def failure(self, source: FileRecord, version: str | None = None) -> ExtractionResult:
        """Return a document-level failure without retained content."""
        return ExtractionResult.failed(
            source,
            ExtractionError.from_exception(
                ExtractionErrorKind.RESOURCE_LIMIT, self, location=self.location
            ),
            version,
        )


def check_limit(
    measure: str,
    observed: int,
    maximum: int,
    location: SourceLocation | None = None,
) -> None:
    if observed > maximum:
        raise ResourceLimitError(f"{measure} ({observed}) exceeds the limit ({maximum}).", location)


class OutputBudget:
    """Count blocks and code points across both the text and cell representations."""

    def __init__(self, limits: ExtractionLimits) -> None:
        self.blocks: list[TextBlock] = []
        self._limits = limits
        self._characters = 0

    def add_text(self, text: str, location: SourceLocation) -> None:
        self._reserve(len(text), location)
        self.blocks.append(TextBlock(text=text, location=location))

    def add_row(self, cells: Sequence[str], location: SourceLocation) -> None:
        separator = " | "
        cell_characters = sum(map(len, cells))
        joined_characters = cell_characters + len(separator) * max(0, len(cells) - 1)
        self._reserve(cell_characters + joined_characters, location)
        self.blocks.append(
            TextBlock(text=separator.join(cells), location=location, cells=tuple(cells))
        )

    def _reserve(self, characters: int, location: SourceLocation) -> None:
        check_limit("Retained text blocks", len(self.blocks) + 1, self._limits.max_blocks, location)
        total = self._characters + characters
        check_limit("Retained characters", total, self._limits.max_output_characters, location)
        self._characters = total
