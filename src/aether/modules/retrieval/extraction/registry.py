"""Registry for format-specific document extractors."""

from .base import Extractor


class ExtractorRegistry:
    """Associate file extensions with extraction strategies."""

    def __init__(self) -> None:
        self._extractors: dict[str, Extractor] = {}

    @property
    def extensions(self) -> frozenset[str]:
        """Return the normalized extensions currently registered."""
        return frozenset(self._extractors)

    def register(
        self,
        extension: str,
        extractor: Extractor,
    ) -> None:
        """Register an extractor for a file extension."""

        extension = extension.lower()

        if not extension.startswith(".") or len(extension) < 2:
            raise ValueError("Invalid file extension.")

        if extension in self._extractors:
            raise ValueError(
                f"Extractor already registered for {extension}."
            )

        self._extractors[extension] = extractor

    def get(self, extension: str) -> Extractor | None:
        """Return the registered extractor, if available."""

        return self._extractors.get(extension.lower())
