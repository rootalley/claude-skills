"""Configuration loading and validation for the apa-title-case skill."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .exceptions import ConfigError

VALID_STYLES = frozenset({"apa", "title_case", "sentence_case", "as_provided"})
VALID_HYPHENATION = frozenset({"both_segments", "first_only", "preserve_input"})

# scripts/title_case/config.py → scripts/title_case/ → scripts/ → skill root
SKILL_DIR = Path(__file__).parent.parent.parent
DEFAULT_CONFIG_PATH = SKILL_DIR / "config.toml"


@dataclass(frozen=True)
class Config:
    title_case_style: str
    hyphenated_word_capitalization: str
    title_case_languages: list[str]
    preserve_case_file: Path
    preserve_case_user_file: Path | None
    major_word_length_threshold: int
    capitalize_after_colon: bool
    warn_on_unknown_mixed_case: bool


def _resolve(value: str, base: Path) -> Path:
    p = Path(value)
    return p if p.is_absolute() else base / p


def load_config(path: Path | None = None) -> Config:
    """Load configuration from the given path or the default skill location."""
    config_path = path or DEFAULT_CONFIG_PATH
    try:
        with open(config_path, "rb") as f:
            raw: dict[str, Any] = tomllib.load(f)
    except FileNotFoundError:
        raise ConfigError(f"Config file not found: {config_path}")
    except tomllib.TOMLDecodeError as e:
        raise ConfigError(f"Config file is malformed ({config_path}): {e}")

    return _validate(raw, config_path.parent)


def _validate(raw: dict[str, Any], base: Path) -> Config:
    errors: list[str] = []

    style = raw.get("title_case_style", "apa")
    if style not in VALID_STYLES:
        errors.append(
            f"title_case_style: must be one of {sorted(VALID_STYLES)}, got {style!r}"
        )

    hyphen = raw.get("hyphenated_word_capitalization", "both_segments")
    if hyphen not in VALID_HYPHENATION:
        errors.append(
            f"hyphenated_word_capitalization: must be one of "
            f"{sorted(VALID_HYPHENATION)}, got {hyphen!r}"
        )

    langs = raw.get("title_case_languages", ["en"])
    if not isinstance(langs, list) or not all(isinstance(x, str) for x in langs):
        errors.append("title_case_languages: must be a list of strings")
        langs = ["en"]

    threshold = raw.get("major_word_length_threshold", 4)
    if not isinstance(threshold, int) or isinstance(threshold, bool) or threshold < 1:
        errors.append("major_word_length_threshold: must be a positive integer")
        threshold = 4

    preserve_raw = raw.get("preserve_case_file", "preserve_case.txt")
    preserve_path = _resolve(str(preserve_raw), base)
    if not preserve_path.exists():
        errors.append(f"preserve_case_file: file not found at {preserve_path}")

    user_raw = raw.get("preserve_case_user_file", "")
    if user_raw == "":
        user_path: Path | None = None
    else:
        user_path = _resolve(str(user_raw), base)
        if not user_path.exists():
            errors.append(
                f"preserve_case_user_file: file not found at {user_path}"
            )

    capitalize_after_colon = bool(raw.get("capitalize_after_colon", True))
    warn_on_unknown = bool(raw.get("warn_on_unknown_mixed_case", True))

    if errors:
        msg = "Config validation failed:\n" + "\n".join(f"  - {e}" for e in errors)
        raise ConfigError(msg)

    return Config(
        title_case_style=style,
        hyphenated_word_capitalization=hyphen,
        title_case_languages=list(langs),
        preserve_case_file=preserve_path,
        preserve_case_user_file=user_path,
        major_word_length_threshold=threshold,
        capitalize_after_colon=capitalize_after_colon,
        warn_on_unknown_mixed_case=warn_on_unknown,
    )
