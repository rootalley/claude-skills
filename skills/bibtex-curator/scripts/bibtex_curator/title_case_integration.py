"""APA title case integration via apa-title-case sibling skill (§6.2, §11, step 11)."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from .config import Config
from .exceptions import DependencyError

# ---------------------------------------------------------------------------
# Import helper
# ---------------------------------------------------------------------------


def _import_title_case(apa_path: Path) -> Any:
    """Import the ``title_case`` module from the sibling skill at *apa_path*.

    Injects the sibling skill's ``scripts/`` directory into ``sys.path``
    temporarily so repeated calls are idempotent (the directory stays once
    added, but we only add it once).
    """
    scripts_dir = str(apa_path / "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    try:
        import title_case as _tc_module  # type: ignore[import]
        return _tc_module
    except ImportError as exc:
        raise DependencyError(
            f"Cannot import apa-title-case skill from {apa_path}. "
            "Ensure the sibling skill exists and its dependencies are installed."
        ) from exc


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def apply_title_case(text: str, config: Config) -> str:
    """Apply APA title case to *text* if config.title_case == 'apply'.

    Returns *text* unchanged when ``title_case = "preserve_input"``.
    Raises :exc:`~bibtex_curator.exceptions.DependencyError` if the sibling
    skill cannot be imported.
    """
    if config.title_case == "preserve_input":
        return text

    tc = _import_title_case(config.apa_title_case_path)

    # Load the sibling skill's config so its preserve_case.txt is respected
    apa_cfg_path = config.apa_title_case_path / "config.toml"
    apa_example_path = config.apa_title_case_path / "config.example.toml"
    apa_config_path = apa_cfg_path if apa_cfg_path.exists() else apa_example_path

    apa_config = None
    if apa_config_path.exists():
        try:
            apa_config = tc.config.load_config(apa_config_path)
        except Exception:
            pass  # proceed without custom config; skill has built-in defaults

    try:
        result = tc.core.title_case(text, config=apa_config)
        return result.text
    except Exception as exc:
        raise DependencyError(f"apa-title-case title_case() failed: {exc}") from exc
