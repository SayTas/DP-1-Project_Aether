"""Whitespace-aware splitting within a single oversized block."""

from collections.abc import Iterator

from ..extraction.models import TextBlock
from .models import SourceSpan


def iter_block_spans(
    block: TextBlock,
    max_characters: int,
    overlap_characters: int,
) -> Iterator[SourceSpan]:
    """Yield overlapping source spans in Unicode code-point offsets.

    Size and overlap must satisfy the validated ChunkingConfig constraints.
    Splitting preserves full source coverage and may emit whitespace-only
    fragments. Searchability filtering belongs to a future indexing policy.
    """
    text = block.text
    start = 0

    while start < len(text):
        end = _find_split_end(text, start, max_characters, overlap_characters)
        yield SourceSpan(location=block.location, start_offset=start, end_offset=end)

        if end == len(text):
            break
        start = end - overlap_characters


def _find_split_end(
    text: str,
    start: int,
    max_characters: int,
    overlap_characters: int,
) -> int:
    """Choose a whitespace boundary while ensuring forward progress."""
    hard_end = min(start + max_characters, len(text))
    if hard_end == len(text):
        return hard_end

    minimum_end = start + max(overlap_characters + 1, max_characters // 2)
    for end in range(hard_end, minimum_end - 1, -1):
        if text[end - 1].isspace():
            return end

    return hard_end
