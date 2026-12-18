"""Tests de scripts/languagetool.ps1 (sans réseau) : version figée, empreinte, arrêt prudent."""

import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "languagetool.ps1"
POWERSHELL = shutil.which("powershell") or shutil.which("pwsh")
needs_powershell = pytest.mark.skipif(POWERSHELL is None, reason="PowerShell absent")


def test_version_is_pinned_and_archive_hash_is_checked() -> None:
    text = SCRIPT.read_text(encoding="utf-8")
    assert "LanguageTool-stable" not in text
    assert '$Url = "https://languagetool.org/download/LanguageTool-$Version.zip"' in text
    assert re.search(r'\$ExpectedSha256 = "[0-9a-f]{64}"', text)
    # L'empreinte est vérifiée avant l'extraction.
    assert text.index("Get-FileHash") < text.index("Expand-Archive")


def test_server_is_not_open_to_all_origins() -> None:
    code = [line for line in SCRIPT.read_text(encoding="utf-8").splitlines()
            if not line.strip().startswith("#")]
    assert not any("--allow-origin" in line for line in code)


@needs_powershell
def test_script_parses() -> None:
    command = (
        "$e = $null; [System.Management.Automation.Language.Parser]::ParseFile("
        f"'{SCRIPT}', [ref]$null, [ref]$e) | Out-Null; exit $e.Count"
    )
    result = subprocess.run([POWERSHELL, "-NoProfile", "-Command", command], capture_output=True)
    assert result.returncode == 0, result.stderr


@needs_powershell
def test_stop_refuses_to_kill_a_process_that_is_not_java(tmp_path: Path) -> None:
    other = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    try:
        (tmp_path / "server.pid").write_text(str(other.pid), encoding="ascii")
        result = subprocess.run(
            [POWERSHELL, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(SCRIPT),
             "-Action", "stop", "-InstallDir", str(tmp_path)],
            capture_output=True, text=True, timeout=60,
        )
        assert result.returncode == 0, result.stderr
        assert "pas Java" in result.stdout
        assert other.poll() is None  # toujours vivant
        assert not (tmp_path / "server.pid").exists()
    finally:
        other.kill()
        other.wait()
