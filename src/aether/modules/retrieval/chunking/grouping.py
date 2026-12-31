"""Greedy grouping and chunk construction in extraction order."""

from collections.abc import Iterator
from dataclasses import dataclass

from ..extraction.models import LocationKind, SourceLocation, TextBlock
from .config import ChunkingConfig
from .models import Chunk, SourceSpan
from .splitting import iter_block_spans


BLOCK_SEPARATOR = "\n"
GROUPABLE_KINDS = frozenset({LocationKind.LINE, LocationKind.PARAGRAPH})


@dataclass(frozen=True, slots=True)
class ChunkCandidate:
    """A sized group or split span whose text is produced after admission.

    Immutability relies on correctly typed internal inputs.
    """

    blocks: tuple[TextBlock, ...]
    length: int
    split_span: SourceSpan | None = None

    @property
    def location(self) -> SourceLocation:
        return self.blocks[0].location

    def materialize(self, ordinal: int) -> Chunk:
        if self.split_span is not None:
            span = self.split_span
            text = self.blocks[0].text[span.start_offset:span.end_offset]
            return Chunk(ordinal=ordinal, text=text, spans=(span,))

        text = BLOCK_SEPARATOR.join(block.text for block in self.blocks)
        spans = tuple(
            SourceSpan(block.location, 0, len(block.text)) for block in self.blocks
        )
        return Chunk(ordinal=ordinal, text=text, spans=spans)


def iter_chunk_candidates(
    blocks: tuple[TextBlock, ...],
    config: ChunkingConfig,
) -> Iterator[ChunkCandidate]:
    """Yield whole groups and oversized block spans in extraction order.

    Grouping follows consecutive retained extraction blocks. Physical
    structures omitted by extraction, such as blank DOCX tables and blank TXT
    lines, do not interrupt grouping.
    """
    pending: list[TextBlock] = []
    pending_length = 0

    for block in blocks:
        block_length = len(block.text)
        if block_length == 0:
            continue

        if pending and (
            pending_length + len(BLOCK_SEPARATOR) + block_length > config.max_characters
            or not _can_group(pending[-1], block)
        ):
            yield ChunkCandidate(tuple(pending), pending_length)
            pending.clear()
            pending_length = 0

        if block_length > config.max_characters:
            split_blocks = (block,)
            for span in iter_block_spans(
                block,
                max_characters=config.max_characters,
                overlap_characters=config.overlap_characters,
            ):
                yield ChunkCandidate(split_blocks, span.end_offset - span.start_offset, span)
            continue

        if pending:
            pending_length += len(BLOCK_SEPARATOR)
        pending.append(block)
        pending_length += block_length

    if pending:
        yield ChunkCandidate(tuple(pending), pending_length)


def _can_group(previous: TextBlock, current: TextBlock) -> bool:
    """Return whether neighboring blocks may share a chunk."""
    previous_kind = previous.location.kind
    current_kind = current.location.kind
    return previous_kind == current_kind and current_kind in GROUPABLE_KINDS
