"""Every number frozen for the paper still matches its source file (team note 5, section 6)."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_frozen_numbers_match_sources():
    proc = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "scripts/paper/freeze_numbers.py"), "--check"],
                          capture_output=True, text=True, cwd=ROOT)
    assert proc.returncode == 0, proc.stdout + proc.stderr
