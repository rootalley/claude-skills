"""Pytest configuration — adds scripts/ and tests/ to sys.path."""

import sys
from pathlib import Path

_BASE = Path(__file__).parent
sys.path.insert(0, str(_BASE.parent / "scripts"))
sys.path.insert(0, str(_BASE))
