import subprocess
import sys
from pathlib import Path

import pytest

from aether.modules.retrieval.scanner import scan_directory


@pytest.mark.skipif(sys.platform != "win32", reason="Requires native Windows junctions")
def test_windows_junction_is_skipped_and_rejected_in_scan_roots(tmp_path: Path):
    base = tmp_path.resolve()
    approved = base / "approved"
    approved.mkdir()
    local_document = approved / "report.txt"
    local_document.touch()
    outside = base / "outside"
    nested = outside / "nested"
    nested.mkdir(parents=True)
    outside_document = nested / "outside.txt"
    outside_document.write_text("Synthetic junction target", encoding="utf-8")
    junction = approved / "junction"

    try:
        # Use fixed test names relative to cwd so the shell never parses tmp_path.
        creation = subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                r"New-Item -ItemType Junction -Path 'approved\junction' "
                "-Target (Join-Path (Get-Location).Path 'outside') -ErrorAction Stop",
            ],
            cwd=base,
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert creation.returncode == 0, creation.stderr or creation.stdout
        assert junction.is_junction()
        assert junction.resolve(strict=True) == outside

        result = scan_directory(approved)
        assert [record.path for record in result.files] == [local_document]
        assert result.errors == []

        for linked_root in (junction, junction / "nested"):
            with pytest.raises(ValueError, match="scan root must not be a filesystem link"):
                scan_directory(linked_root)
    finally:
        if junction.is_junction():
            junction.rmdir()

    assert outside_document.read_text(encoding="utf-8") == "Synthetic junction target"
