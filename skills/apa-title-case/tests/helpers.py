"""Test helpers shared across test modules."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from title_case.config import Config

BUNDLED_PC = Path(__file__).parent.parent / "preserve_case.txt"


def make_config(
    *,
    style: str = "apa",
    hyphen_mode: str = "both_segments",
    languages: list[str] | None = None,
    threshold: int = 4,
    capitalize_after_colon: bool = True,
    warn_mixed: bool = True,
    user_pc: Path | None = None,
) -> Config:
    """Return a Config pointing at the bundled preserve_case.txt."""
    return Config(
        title_case_style=style,
        hyphenated_word_capitalization=hyphen_mode,
        title_case_languages=languages or ["en"],
        preserve_case_file=BUNDLED_PC,
        preserve_case_user_file=user_pc,
        major_word_length_threshold=threshold,
        capitalize_after_colon=capitalize_after_colon,
        warn_on_unknown_mixed_case=warn_mixed,
    )
