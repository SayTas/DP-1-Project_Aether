"""Coordinate native document extraction."""

from os import fstat
from pathlib import Path

from ..models import FileRecord
from .limits import DEFAULT_LIMITS, ExtractionLimits, ResourceLimitError, check_limit
from .models import (
    ExtractionError,
    ExtractionErrorKind,
    ExtractionResult,
    ExtractionStatus,
)
from .registry import ExtractorRegistry
from .source_validation import (
    StaleSourceError,
    require_same_source,
    revalidate_source,
    validate_source,
)


class ExtractionService:
    """Validate sources and delegate format-specific extraction."""

    def __init__(
        self,
        registry: ExtractorRegistry,
        limits: ExtractionLimits = DEFAULT_LIMITS,
    ) -> None:
        self._registry = registry
        self._limits = limits

    def extract(
        self,
        source: FileRecord,
        approved_root: Path,
    ) -> ExtractionResult:
        """Extract a source within a caller-authorized root.

        Service failures carry no extractor version before strategy dispatch.
        Once called, the strategy's version identifies the attempted extraction
        even if the service later discards its result because the source changed.
        """

        try:
            validated = validate_source(source, approved_root)

        except (OSError, RuntimeError, ValueError) as error:
            return self._failure(source, error)

        extractor = self._registry.get(source.extension)

        if extractor is None:
            return ExtractionResult(
                source=source,
                status=ExtractionStatus.UNSUPPORTED,
                errors=(
                    ExtractionError(
                        error_type="UnsupportedFormat",
                        kind=ExtractionErrorKind.UNSUPPORTED_FORMAT,
                        message=(
                            "No extractor registered for "
                            f"{source.extension}."
                        ),
                    ),
                ),
            )

        version = None
        try:
            with source.path.open("rb") as stream:
                opened = fstat(stream.fileno())
                require_same_source(opened, validated)
                revalidate_source(source, approved_root, validated, opened)
                check_limit("Input bytes", opened.st_size, self._limits.max_input_bytes)

                version = extractor.version
                result = extractor.extract(source, stream)

                after = fstat(stream.fileno())
                require_same_source(after, opened)
                revalidate_source(source, approved_root, validated, after)
        except ResourceLimitError as error:
            return error.failure(source, version)
        except (OSError, StaleSourceError) as error:
            return self._failure(source, error, version)

        return result

    @staticmethod
    def _failure(
        source: FileRecord,
        error: Exception,
        version: str | None = None,
    ) -> ExtractionResult:
        if isinstance(error, StaleSourceError):
            kind = ExtractionErrorKind.STALE_SOURCE
        elif isinstance(error, OSError):
            kind = ExtractionErrorKind.FILESYSTEM
        else:
            kind = ExtractionErrorKind.SOURCE_VALIDATION

        return ExtractionResult.failed(
            source, ExtractionError.from_exception(kind, error), version
        )
