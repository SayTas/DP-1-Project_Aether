"""Integration tests for the document extraction service."""

import os
import stat
from dataclasses import FrozenInstanceError, replace
from pathlib import Path
from types import SimpleNamespace
from typing import BinaryIO

import pytest

from aether.modules.retrieval.models import FileRecord
from aether.modules.retrieval.extraction import service as service_module
from aether.modules.retrieval.extraction.limits import ExtractionLimits
from aether.modules.retrieval.extraction.models import (
    ExtractionErrorKind,
    ExtractionResult,
    ExtractionStatus,
    LocationKind,
    SourceLocation,
    TextBlock,
)
from aether.modules.retrieval.extraction.registry import (
    ExtractorRegistry,
)
from aether.modules.retrieval.extraction.service import (
    ExtractionService,
)
from aether.modules.retrieval.extraction.txt import TxtExtractor
from aether.modules.retrieval.extraction.csv import CsvExtractor


class SpyExtractor:
    """Record extraction calls without reading document content."""

    version = "spy-v1"

    def __init__(self) -> None:
        self.calls: list[FileRecord] = []
        self.streams: list[BinaryIO] = []

    def extract(self, source: FileRecord, stream: BinaryIO) -> ExtractionResult:
        self.calls.append(source)
        assert not stream.closed
        self.streams.append(stream)

        return ExtractionResult(
            source=source,
            status=ExtractionStatus.EMPTY,
            extractor_version=self.version,
        )


@pytest.fixture
def spy_service():
    """Provide a service and its instrumented extractor."""

    registry = ExtractorRegistry()
    extractor = SpyExtractor()

    registry.register(".txt", extractor)

    return ExtractionService(registry), extractor


def test_delegates_to_registered_extractor(
    tmp_path: Path,
    spy_service,
    discover_source,
):
    service, extractor = spy_service

    path = tmp_path / "report.txt"
    path.touch()

    source = discover_source(path)

    result = service.extract(source, tmp_path.resolve())

    assert extractor.calls == [source]
    assert len(extractor.streams) == 1
    assert extractor.streams[0].closed
    assert result.source == source
    assert result.status == ExtractionStatus.EMPTY
    assert result.extractor_version == "spy-v1"


def test_extracts_real_txt(tmp_path: Path, discover_source):
    path = tmp_path / "report.txt"
    path.write_text("Aether Project", encoding="utf-8")

    registry = ExtractorRegistry()
    registry.register(".txt", TxtExtractor())

    service = ExtractionService(registry)

    result = service.extract(
        discover_source(path),
        tmp_path.resolve(),
    )

    assert result.status == ExtractionStatus.SUCCESS
    assert result.blocks[0].text == "Aether Project"
    assert result.extractor_version == "txt-v1"


def test_extracts_real_csv(tmp_path: Path, discover_source):
    path = tmp_path / "students.csv"
    path.write_text(
        "ID,Name\n00127,Ayman\n",
        encoding="utf-8",
    )

    registry = ExtractorRegistry()
    registry.register(".csv", CsvExtractor())

    service = ExtractionService(registry)

    result = service.extract(
        discover_source(path),
        tmp_path.resolve(),
    )

    assert result.status == ExtractionStatus.SUCCESS
    assert result.blocks[1].cells == ("00127", "Ayman")
    assert result.extractor_version == "csv-v1"


def test_reports_unregistered_format(tmp_path: Path, discover_source):
    path = tmp_path / "report.txt"
    path.touch()

    source = discover_source(path)

    service = ExtractionService(ExtractorRegistry())

    result = service.extract(source, tmp_path.resolve())

    assert result.status == ExtractionStatus.UNSUPPORTED
    assert result.source == source
    assert result.extractor_version is None
    assert result.blocks == ()
    assert len(result.errors) == 1
    assert result.errors[0].kind == ExtractionErrorKind.UNSUPPORTED_FORMAT
    assert result.errors[0].error_type == "UnsupportedFormat"


def test_rejects_stale_source_before_extraction(
    tmp_path: Path,
    spy_service,
    discover_source,
):
    service, extractor = spy_service

    path = tmp_path / "report.txt"
    path.write_text("Aether", encoding="utf-8")

    source = discover_source(path)

    path.write_text(
        "Aether updated document",
        encoding="utf-8",
    )

    result = service.extract(source, tmp_path.resolve())

    assert result.status == ExtractionStatus.FAILED
    assert result.errors[0].kind == ExtractionErrorKind.STALE_SOURCE
    assert result.errors[0].error_type == "StaleSourceError"
    assert result.extractor_version is None
    assert result.blocks == ()
    assert extractor.calls == []


def test_accepts_rediscovered_source(
    tmp_path: Path,
    spy_service,
    discover_source,
):
    service, extractor = spy_service

    path = tmp_path / "report.txt"
    path.write_text("Aether", encoding="utf-8")

    original = discover_source(path)

    path.write_text("Updated Aether", encoding="utf-8")

    rejected = service.extract(
        original,
        tmp_path.resolve(),
    )

    refreshed = discover_source(path)

    accepted = service.extract(
        refreshed,
        tmp_path.resolve(),
    )

    assert rejected.status == ExtractionStatus.FAILED
    assert accepted.status == ExtractionStatus.EMPTY
    assert extractor.calls == [refreshed]


def test_rejects_outside_source_before_extraction(
    tmp_path: Path,
    spy_service,
    discover_source,
):
    service, extractor = spy_service

    approved = tmp_path / "approved"
    approved.mkdir()

    outside = tmp_path / "outside"
    outside.mkdir()

    path = outside / "report.txt"
    path.write_text("Synthetic content", encoding="utf-8")

    source = discover_source(path)

    result = service.extract(source, approved)

    assert result.status == ExtractionStatus.FAILED
    assert result.errors[0].kind == ExtractionErrorKind.SOURCE_VALIDATION
    assert "outside the approved root" in (
        result.errors[0].message
    )
    assert result.extractor_version is None
    assert extractor.calls == []


def test_rejects_deleted_source_before_extraction(
    tmp_path: Path,
    spy_service,
    discover_source,
):
    service, extractor = spy_service

    path = tmp_path / "report.txt"
    path.touch()

    source = discover_source(path)
    path.unlink()

    result = service.extract(source, tmp_path.resolve())

    assert result.status == ExtractionStatus.FAILED
    assert result.errors[0].kind == ExtractionErrorKind.FILESYSTEM
    assert result.errors[0].error_type == "FileNotFoundError"
    assert extractor.calls == []


def test_rejects_extension_mismatch(
    tmp_path: Path,
    spy_service,
    discover_source,
):
    service, extractor = spy_service

    path = tmp_path / "report.txt"
    path.touch()

    source = discover_source(path)

    invalid = replace(source, extension=".pdf")

    result = service.extract(invalid, tmp_path.resolve())

    assert result.status == ExtractionStatus.FAILED
    assert result.errors[0].kind == ExtractionErrorKind.SOURCE_VALIDATION
    assert "extension does not match" in (
        result.errors[0].message
    )
    assert extractor.calls == []


def test_validates_before_registry_lookup(tmp_path: Path, discover_source):
    path = tmp_path / "report.txt"
    path.touch()

    source = discover_source(path)
    path.unlink()

    service = ExtractionService(ExtractorRegistry())

    result = service.extract(source, tmp_path.resolve())

    assert result.status == ExtractionStatus.FAILED
    assert result.errors[0].kind == ExtractionErrorKind.FILESYSTEM
    assert result.errors[0].error_type == "FileNotFoundError"


def test_preserves_extractor_failure(tmp_path: Path, discover_source):
    path = tmp_path / "report.txt"
    path.write_bytes(b"\xff\xfe\xfa")

    registry = ExtractorRegistry()
    registry.register(".txt", TxtExtractor())

    service = ExtractionService(registry)

    result = service.extract(
        discover_source(path),
        tmp_path.resolve(),
    )

    assert result.status == ExtractionStatus.FAILED
    assert result.extractor_version == "txt-v1"
    assert result.errors[0].kind == ExtractionErrorKind.INVALID_ENCODING
    assert result.errors[0].error_type == "UnicodeDecodeError"
    assert result.blocks == ()


@pytest.mark.parametrize(
    "change",
    ["none", "modify", "delete", "replace", "replace-without-handle-id"],
)
def test_checks_source_again_after_parser_returns(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    spy_service,
    extract_with_service,
    change: str,
    discover_source,
):
    service, extractor = spy_service
    path = tmp_path / "report.txt"
    path.write_bytes(b"first")
    source = discover_source(path)
    replacement = tmp_path / "replacement.txt"
    replacement.write_bytes(b"other")
    original = path.stat()
    os.utime(replacement, ns=(original.st_atime_ns, original.st_mtime_ns))
    replacement_stat = replacement.lstat()
    if change.startswith("replace"):
        if not original.st_ino or not replacement_stat.st_ino:
            pytest.skip("The filesystem did not provide pathname file identity")
        assert replacement_stat.st_mtime_ns == original.st_mtime_ns
        assert replacement_stat.st_size == original.st_size

    record_call = extractor.extract

    def extract_then_change(
        source: FileRecord,
        stream: BinaryIO,
    ) -> ExtractionResult:
        result = record_call(source, stream)
        text = stream.read().decode("utf-8")
        if change == "modify":
            path.write_bytes(b"updated content")
        elif change == "delete" or change.startswith("replace"):
            try:
                if change == "delete":
                    path.unlink()
                else:
                    replacement.replace(path)
            except PermissionError:
                if os.name != "nt":
                    raise
                # The native sharing mode may forbid renaming or deleting an
                # open file. Simulate only the resulting pathname observation.
                lstat = Path.lstat

                def changed_lstat(entry: Path):
                    if entry != path:
                        return lstat(entry)
                    if change == "delete":
                        raise FileNotFoundError(path)
                    return replacement_stat

                patch.setattr(Path, "lstat", changed_lstat)

        return replace(
            result,
            status=ExtractionStatus.PARTIAL,
            blocks=(TextBlock(text, SourceLocation(LocationKind.PAGE, 1)),),
            ocr_locations=(SourceLocation(LocationKind.PAGE, 2),),
        )

    with monkeypatch.context() as patch:
        patch.setattr(extractor, "extract", extract_then_change)
        if change == "replace-without-handle-id":
            patch.setattr(
                service_module,
                "fstat",
                lambda fd: SimpleNamespace(
                    st_mode=original.st_mode,
                    st_size=original.st_size,
                    st_mtime_ns=original.st_mtime_ns,
                    st_ino=0,
                    st_dev=0,
                ),
            )
        result = service.extract(source, tmp_path)

        assert extractor.calls == [source]
        assert extractor.streams[0].closed
        assert result.source == source
        assert result.extractor_version == extractor.version
        if change == "none":
            assert result.status == ExtractionStatus.PARTIAL
            assert result.blocks == (
                TextBlock("first", SourceLocation(LocationKind.PAGE, 1)),
            )
            assert result.ocr_locations == (SourceLocation(LocationKind.PAGE, 2),)
            assert result.errors == ()
        else:
            assert result.status == ExtractionStatus.FAILED
            assert result.blocks == ()
            assert result.ocr_locations == ()
            assert [error.kind for error in result.errors] == [ExtractionErrorKind.STALE_SOURCE]
            assert [error.error_type for error in result.errors] == ["StaleSourceError"]

    if change == "modify":
        refreshed = discover_source(path)
        retry = extract_with_service(TxtExtractor(), refreshed, tmp_path)
        assert retry.status == ExtractionStatus.SUCCESS
        assert retry.source == refreshed
        assert retry.blocks[0].text == "updated content"


def test_rejects_opener_returning_a_different_file_before_dispatch(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    spy_service,
    discover_source,
):
    service, extractor = spy_service
    path = tmp_path / "report.txt"
    path.write_bytes(b"first")
    source = discover_source(path)
    other = tmp_path / "other.txt"
    other.write_bytes(b"other")
    original = path.stat()
    os.utime(other, ns=(original.st_atime_ns, original.st_mtime_ns))

    with other.open("rb") as wrong_stream:
        wrong = os.fstat(wrong_stream.fileno())
        assert wrong.st_size == original.st_size
        assert wrong.st_mtime_ns == original.st_mtime_ns
        if not original.st_ino or not wrong.st_ino:
            pytest.skip("The filesystem did not provide file identity")

        def wrong_open(entry: Path, mode: str) -> BinaryIO:
            assert entry == path
            assert mode == "rb"
            return wrong_stream

        monkeypatch.setattr(Path, "open", wrong_open)
        result = service.extract(source, tmp_path)

        assert result.status == ExtractionStatus.FAILED
        assert result.extractor_version is None
        assert [error.kind for error in result.errors] == [ExtractionErrorKind.STALE_SOURCE]
        assert [error.error_type for error in result.errors] == ["StaleSourceError"]
        assert extractor.calls == []
        assert wrong_stream.closed


@pytest.mark.parametrize(
    "changed_field",
    [None, "st_mode", "st_size", "st_mtime_ns", "st_dev"],
    ids=["no-file-id", "file-type", "size", "mtime", "device"],
)
def test_checks_opened_metadata_even_when_file_id_is_unavailable(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    spy_service,
    changed_field: str | None,
    discover_source,
):
    service, extractor = spy_service
    path = tmp_path / "report.txt"
    path.write_bytes(b"synthetic")
    source = discover_source(path)
    observed = path.lstat()

    opened_metadata = SimpleNamespace(
        st_mode=observed.st_mode,
        st_size=observed.st_size,
        st_mtime_ns=observed.st_mtime_ns,
        st_ino=0,
        st_dev=0,
    )
    if changed_field == "st_mode":
        opened_metadata.st_mode = stat.S_IFDIR
    elif changed_field == "st_dev":
        if not observed.st_ino:
            pytest.skip("The filesystem did not provide file identity")
        opened_metadata.st_ino = observed.st_ino
        opened_metadata.st_dev = observed.st_dev + 1
    elif changed_field is not None:
        setattr(
            opened_metadata,
            changed_field,
            getattr(opened_metadata, changed_field) + 1,
        )

    monkeypatch.setattr(service_module, "fstat", lambda fd: opened_metadata)
    result = service.extract(source, tmp_path)

    if changed_field is None:
        assert result.status == ExtractionStatus.EMPTY
        assert result.extractor_version == extractor.version
        assert extractor.calls == [source]
        assert extractor.streams[0].closed
    else:
        assert result.status == ExtractionStatus.FAILED
        assert result.extractor_version is None
        assert [error.kind for error in result.errors] == [ExtractionErrorKind.STALE_SOURCE]
        assert [error.error_type for error in result.errors] == ["StaleSourceError"]
        assert extractor.calls == []


def test_service_opens_once_and_closes_on_unexpected_strategy_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    spy_service,
    discover_source,
):
    service, extractor = spy_service
    path = tmp_path / "report.txt"
    path.write_bytes(b"synthetic")
    source = discover_source(path)
    original_open = Path.open
    streams: list[BinaryIO] = []

    def track_open(entry: Path, mode: str) -> BinaryIO:
        assert entry == path
        assert mode == "rb"
        stream = original_open(entry, mode)
        streams.append(stream)
        return stream

    def fail(source: FileRecord, stream: BinaryIO) -> ExtractionResult:
        assert streams == [stream]
        assert stream.read() == b"synthetic"
        raise RuntimeError("Unexpected strategy error")

    monkeypatch.setattr(Path, "open", track_open)
    monkeypatch.setattr(extractor, "extract", fail)

    with pytest.raises(RuntimeError, match="Unexpected strategy error"):
        service.extract(source, tmp_path)

    assert len(streams) == 1
    assert streams[0].closed


@pytest.mark.parametrize(
    ("maximum", "expected"),
    [(6, ExtractionStatus.EMPTY), (5, ExtractionStatus.EMPTY), (4, ExtractionStatus.FAILED)],
    ids=["below", "at", "above"],
)
def test_checks_open_handle_input_size_before_dispatch(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    maximum: int,
    expected: ExtractionStatus,
    discover_source,
):
    path = tmp_path / "report.txt"
    path.write_bytes(b"12345")
    source = discover_source(path)
    extractor = SpyExtractor()
    registry = ExtractorRegistry()
    registry.register(".txt", extractor)
    service = ExtractionService(registry, ExtractionLimits(max_input_bytes=maximum))
    original_open = Path.open
    opened: list[BinaryIO] = []

    def track_open(entry: Path, mode: str) -> BinaryIO:
        assert entry == path
        assert mode == "rb"
        stream = original_open(entry, mode)
        opened.append(stream)
        return stream

    monkeypatch.setattr(Path, "open", track_open)
    result = service.extract(source, tmp_path)

    assert result.status == expected
    assert result.source == source
    assert len(opened) == 1
    assert opened[0].closed
    if expected == ExtractionStatus.FAILED:
        assert extractor.calls == []
        assert result.extractor_version is None
        assert result.blocks == result.ocr_locations == ()
        error, = result.errors
        assert error.kind == ExtractionErrorKind.RESOURCE_LIMIT
        assert error.error_type == "ResourceLimitError"
        assert error.location is None
        assert error.message == "Input bytes (5) exceeds the limit (4)."
    else:
        assert extractor.calls == [source]
        assert result.extractor_version == extractor.version
        assert result.errors == ()


def test_closes_strategy_stream_and_accepts_next_document_after_budget_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    discover_source,
):
    limits = ExtractionLimits(max_blocks=1)
    registry = ExtractorRegistry()
    registry.register(".txt", TxtExtractor(limits))
    service = ExtractionService(registry, limits)
    oversized = tmp_path / "too_many_lines.txt"
    valid = tmp_path / "valid.txt"
    oversized.write_bytes(b"one\ntwo\n")
    valid.write_bytes(b"next document\n")
    rejected_source = discover_source(oversized)
    valid_source = discover_source(valid)
    original_open = Path.open
    opened: list[BinaryIO] = []

    def track_open(entry: Path, mode: str) -> BinaryIO:
        stream = original_open(entry, mode)
        opened.append(stream)
        return stream

    monkeypatch.setattr(Path, "open", track_open)
    rejected = service.extract(rejected_source, tmp_path)

    assert rejected.status == ExtractionStatus.FAILED
    assert rejected.extractor_version == "txt-v1"
    assert rejected.blocks == rejected.ocr_locations == ()
    error, = rejected.errors
    assert error.kind == ExtractionErrorKind.RESOURCE_LIMIT
    assert error.location == SourceLocation(LocationKind.LINE, 2)
    assert len(opened) == 1
    assert opened[0].closed

    accepted = service.extract(valid_source, tmp_path)
    assert accepted.status == ExtractionStatus.SUCCESS
    assert [block.text for block in accepted.blocks] == ["next document"]
    assert len(opened) == 2
    assert opened[1].closed


def test_freshness_check_still_runs_after_strategy_budget_failure(tmp_path: Path, discover_source):
    class UpdatingExtractor(TxtExtractor):
        def extract(self, source: FileRecord, stream: BinaryIO) -> ExtractionResult:
            result = super().extract(source, stream)
            assert result.errors[0].kind == ExtractionErrorKind.RESOURCE_LIMIT
            with source.path.open("ab") as writer:
                writer.write(b"source changed")
            return result

    path = tmp_path / "report.txt"
    path.write_bytes(b"one\ntwo\n")
    source = discover_source(path)
    limits = ExtractionLimits(max_blocks=1)
    extractor = UpdatingExtractor(limits)
    registry = ExtractorRegistry()
    registry.register(".txt", extractor)
    result = ExtractionService(registry, limits).extract(source, tmp_path)

    assert result.status == ExtractionStatus.FAILED
    assert result.extractor_version == extractor.version
    assert result.blocks == result.ocr_locations == ()
    error, = result.errors
    assert error.kind == ExtractionErrorKind.STALE_SOURCE


def test_limits_are_immutable_and_reject_invalid_values():
    limits = ExtractionLimits(max_blocks=0)
    with pytest.raises(FrozenInstanceError):
        limits.max_blocks = 1
    with pytest.raises(ValueError, match="max_blocks"):
        ExtractionLimits(max_blocks=-1)
