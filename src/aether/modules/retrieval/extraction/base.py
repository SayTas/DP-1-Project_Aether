"""Common interface for native document extraction strategies."""

from typing import BinaryIO, Protocol

from ..models import FileRecord
from .models import ExtractionResult


class Extractor(Protocol):
    """Contract implemented by format-specific extractors."""

    @property
    def version(self) -> str:
        """Identify the extraction implementation version."""
        ...

    def extract(self, source: FileRecord, stream: BinaryIO) -> ExtractionResult:
        """Read the validated, seekable binary stream at its start without closing it."""
        ...
