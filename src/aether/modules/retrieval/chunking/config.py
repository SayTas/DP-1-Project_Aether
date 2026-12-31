"""Configuration for structure-aware document chunking."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ChunkingConfig:
    """Chunking limits with character lengths measured in logical code points.

    The output budgets limit chunk count and cumulative code points. They do
    not guarantee a hard ceiling on process memory.
    """

    max_characters: int = 800
    overlap_characters: int = 100
    max_chunks: int = 20_000
    max_output_characters: int = 10_000_000

    def __post_init__(self) -> None:
        for name in (
            "max_characters",
            "overlap_characters",
            "max_chunks",
            "max_output_characters",
        ):
            value = getattr(self, name)

            if type(value) is not int:
                raise TypeError(f"{name} must be an integer.")

        if self.max_characters <= 0:
            raise ValueError("Maximum characters must be positive.")

        if not 0 <= self.overlap_characters < self.max_characters:
            raise ValueError(
                "Overlap must be nonnegative and smaller "
                "than maximum characters."
            )

        if self.max_chunks <= 0:
            raise ValueError("Maximum chunks must be positive.")

        if self.max_output_characters <= 0:
            raise ValueError("Maximum output characters must be positive.")


DEFAULT_CONFIG = ChunkingConfig()
