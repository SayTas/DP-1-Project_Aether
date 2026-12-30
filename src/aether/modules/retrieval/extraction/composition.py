"""Wire the built-in extraction strategies for the default service."""

from ..models import NativeDocumentFormat
from .csv import CsvExtractor
from .docx import DocxExtractor
from .limits import DEFAULT_LIMITS, ExtractionLimits
from .pdf import PdfExtractor
from .registry import ExtractorRegistry
from .service import ExtractionService
from .txt import TxtExtractor


def create_default_registry(limits: ExtractionLimits = DEFAULT_LIMITS) -> ExtractorRegistry:
    """Create a fresh registry with all built-in strategies."""
    registry = ExtractorRegistry()
    for document_format, extractor in (
        (NativeDocumentFormat.TXT, TxtExtractor),
        (NativeDocumentFormat.CSV, CsvExtractor),
        (NativeDocumentFormat.DOCX, DocxExtractor),
        (NativeDocumentFormat.PDF, PdfExtractor),
    ):
        registry.register(document_format.value, extractor(limits))
    return registry


def create_default_service(limits: ExtractionLimits = DEFAULT_LIMITS) -> ExtractionService:
    """Share one immutable limits configuration across the service and strategies."""
    return ExtractionService(create_default_registry(limits), limits)
