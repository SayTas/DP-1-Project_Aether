"""Native Windows acceptance tests for document extraction."""

import os
import stat
import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import BinaryIO

import pytest

from aether.modules.retrieval.extraction.composition import create_default_service
from aether.modules.retrieval.extraction.models import ExtractionErrorKind, ExtractionStatus
from aether.modules.retrieval.extraction.txt import TxtExtractor
from aether.modules.retrieval.models import FileRecord


pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Requires native Windows")


@contextmanager
def directory_junction(link: Path, target: Path) -> Iterator[None]:
    """Create a junction and remove only that junction during cleanup."""
    env = {
        **os.environ,
        "AETHER_TEST_JUNCTION_PATH": str(link),
        "AETHER_TEST_JUNCTION_TARGET": str(target),
    }
    try:
        try:
            creation = subprocess.run(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-NonInteractive",
                    "-Command",
                    "New-Item -ItemType Junction -Path $env:AETHER_TEST_JUNCTION_PATH "
                    "-Target $env:AETHER_TEST_JUNCTION_TARGET -ErrorAction Stop | Out-Null",
                ],
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
            )
        except FileNotFoundError:
            pytest.skip("Windows PowerShell is unavailable for junction creation")
        assert creation.returncode == 0, creation.stderr or creation.stdout
        assert link.is_junction()
        assert link.resolve(strict=True) == target
        yield
    finally:
        if link.is_junction():
            link.rmdir()


@pytest.mark.parametrize("case", ["source-ancestor", "approved-root", "root-beneath-junction"])
def test_windows_rejects_junction_paths_before_parser_dispatch(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    discover_source,
    case: str,
):
    base = tmp_path.resolve()
    root = base / "approved"
    root.mkdir()
    link = root / "junction"
    target = root / "target"
    contents = b"Synthetic junction test document"

    if case == "source-ancestor":
        link.mkdir()
        physical_document = link / "report.txt"
        physical_document.write_bytes(contents)
        source = discover_source(physical_document, root)
        link.rename(target)
        physical_document = target / "report.txt"
        approved_root = root
        message = "Source path contains a filesystem link."
    else:
        nested = target / "nested"
        nested.mkdir(parents=True)
        physical_document = nested / "report.txt"
        physical_document.write_bytes(contents)
        source = discover_source(physical_document, target)
        approved_root = link if case == "approved-root" else link / "nested"
        message = "The scan root must not be a filesystem link."

    def unexpected_extract(self, source, stream):
        pytest.fail("Junction path reached the extractor")

    monkeypatch.setattr(TxtExtractor, "extract", unexpected_extract)
    service = create_default_service()
    with directory_junction(link, target):
        result = service.extract(source, approved_root)
        assert result.status == ExtractionStatus.FAILED
        assert result.extractor_version is None
        assert result.blocks == result.ocr_locations == ()
        error, = result.errors
        assert error.kind == ExtractionErrorKind.SOURCE_VALIDATION
        assert error.message == message

    assert not link.exists()
    assert physical_document.read_bytes() == contents


@contextmanager
def deny_file_sharing(path: Path) -> Iterator[None]:
    """Hold a read handle that denies sharing until CloseHandle releases it."""
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    create_file = kernel32.CreateFileW
    create_file.argtypes = [
        wintypes.LPCWSTR,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.LPVOID,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.HANDLE,
    ]
    create_file.restype = wintypes.HANDLE
    close_handle = kernel32.CloseHandle
    close_handle.argtypes = [wintypes.HANDLE]
    close_handle.restype = wintypes.BOOL

    generic_read = 0x80000000
    open_existing = 3
    file_attribute_normal = 0x80
    invalid_handle = ctypes.c_void_p(-1).value
    handle = create_file(str(path), generic_read, 0, None, open_existing, file_attribute_normal, None)
    if handle in (None, invalid_handle):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        yield
    finally:
        if not close_handle(handle):
            raise ctypes.WinError(ctypes.get_last_error())


def test_windows_sharing_violation_recovers_after_handle_close(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, discover_source
):
    path = tmp_path / "locked.txt"
    path.write_bytes(b"Synthetic sharing test")
    source = discover_source(path)
    service = create_default_service()
    extract = TxtExtractor.extract
    opened: list[BinaryIO] = []

    def observe_extract(self, record: FileRecord, stream: BinaryIO):
        opened.append(stream)
        return extract(self, record, stream)

    monkeypatch.setattr(TxtExtractor, "extract", observe_extract)
    with deny_file_sharing(source.path):
        rejected = service.extract(source, tmp_path)
        assert rejected.status == ExtractionStatus.FAILED
        assert rejected.extractor_version is None
        error, = rejected.errors
        assert error.kind == ExtractionErrorKind.FILESYSTEM
        assert error.error_type == "PermissionError"
        assert opened == []

    accepted = service.extract(source, tmp_path)
    assert accepted.status == ExtractionStatus.SUCCESS
    assert [block.text for block in accepted.blocks] == ["Synthetic sharing test"]
    assert len(opened) == 1
    assert opened[0].closed


def test_windows_open_handle_agrees_with_pathname_metadata(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, discover_source, record_property
):
    path = tmp_path / "identity.txt"
    path.write_bytes(b"Synthetic identity test")
    source = discover_source(path)
    extract = TxtExtractor.extract
    opened: list[BinaryIO] = []

    def observe_extract(self, record: FileRecord, stream: BinaryIO):
        opened.append(stream)
        pathname = record.path.lstat()
        handle = os.fstat(stream.fileno())
        assert stat.S_ISREG(pathname.st_mode) and stat.S_ISREG(handle.st_mode)
        assert pathname.st_size == handle.st_size == record.size_bytes
        assert pathname.st_mtime_ns == handle.st_mtime_ns == record.modified_ns
        identity_available = bool(pathname.st_ino and handle.st_ino)
        record_property("windows_file_identity_available", identity_available)
        if identity_available:
            assert os.path.samestat(pathname, handle)
        return extract(self, record, stream)

    monkeypatch.setattr(TxtExtractor, "extract", observe_extract)
    result = create_default_service().extract(source, tmp_path)

    assert result.status == ExtractionStatus.SUCCESS
    assert [block.text for block in result.blocks] == ["Synthetic identity test"]
    assert len(opened) == 1
    assert opened[0].closed


def test_windows_rejects_same_metadata_wrong_handle_when_identity_is_available(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, discover_source
):
    path = tmp_path / "intended.txt"
    path.write_bytes(b"first")
    other = tmp_path / "alternate.txt"
    other.write_bytes(b"other")
    source = discover_source(path)
    pathname = source.path.lstat()
    os.utime(other, ns=(pathname.st_atime_ns, pathname.st_mtime_ns))

    service = create_default_service()
    with other.open("rb") as wrong_stream:
        handle = os.fstat(wrong_stream.fileno())
        assert pathname.st_size == handle.st_size
        assert pathname.st_mtime_ns == handle.st_mtime_ns
        if not pathname.st_ino or not handle.st_ino:
            pytest.skip("The Windows filesystem did not provide both file identities")
        assert not os.path.samestat(pathname, handle)

        def wrong_open(entry: Path, mode: str) -> BinaryIO:
            assert entry == source.path
            assert mode == "rb"
            return wrong_stream

        def unexpected_extract(self, record, stream):
            pytest.fail("Mismatched file handle reached the extractor")

        with monkeypatch.context() as patch:
            patch.setattr(Path, "open", wrong_open)
            patch.setattr(TxtExtractor, "extract", unexpected_extract)
            result = service.extract(source, tmp_path)
            assert wrong_stream.closed

    assert result.status == ExtractionStatus.FAILED
    assert result.extractor_version is None
    assert result.blocks == result.ocr_locations == ()
    error, = result.errors
    assert error.kind == ExtractionErrorKind.STALE_SOURCE
