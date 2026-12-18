"""Le script de contrôle tourne sur les vraies données, sortie redirigée (pas de console)."""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_curriculum_check_runs_with_redirected_output():
    env = {k: v for k, v in os.environ.items() if k != "PYTHONIOENCODING"}
    env["PYTHONUTF8"] = "0"
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "curriculum_check.py"), "--calls", "3"],
        capture_output=True,
        cwd=ROOT,
        env=env,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr.decode("utf-8", "replace")
    out = result.stdout.decode("utf-8")
    assert "Données valides" in out and "→" in out
