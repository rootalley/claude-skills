"""Preserve-case allowlist loading for the apa-title-case skill."""

from __future__ import annotations

import unicodedata
import warnings as _warnings
from dataclasses import dataclass
from pathlib import Path

from .exceptions import PreserveCaseFileError


@dataclass(frozen=True)
class PreserveCaseSet:
    entries: dict[str, str]        # lowercase key → preserved-case value
    multi_word_entries: list[str]  # preserved-case phrases that contain spaces


def _load_file(path: Path) -> tuple[dict[str, str], list[str]]:
    """Parse one preserve-case file. Returns (entries, out-of-order warnings)."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise PreserveCaseFileError(
            f"Cannot read preserve-case file {path}: {exc}"
        ) from exc

    entries: dict[str, str] = {}
    order_warnings: list[str] = []
    prev_key: str | None = None

    for raw_line in text.splitlines():
        line = unicodedata.normalize("NFC", raw_line).strip()
        if not line or line.startswith("#"):
            continue

        key = line.lower()
        if prev_key is not None and key < prev_key:
            order_warnings.append(
                f"Preserve-case file {path}: {line!r} is out of alphabetical order"
            )
        prev_key = key
        entries[key] = line

    return entries, order_warnings


def _load_with_warnings(
    main_path: Path,
    user_path: Path | None = None,
) -> tuple[PreserveCaseSet, list[str]]:
    """Load and merge files; return (PreserveCaseSet, warnings)."""
    main_entries, warns = _load_file(main_path)
    merged = dict(main_entries)

    if user_path is not None:
        user_entries, user_warns = _load_file(user_path)
        merged.update(user_entries)  # user file wins on conflicts
        warns = warns + user_warns

    multi_word = sorted(v for v in merged.values() if " " in v)
    return PreserveCaseSet(entries=merged, multi_word_entries=multi_word), warns


def load_preserve_case(
    main_path: Path,
    user_path: Path | None = None,
) -> PreserveCaseSet:
    """Load and merge preserve-case files.

    Out-of-order entries emit UserWarning; the set is still loaded.
    """
    pset, warns = _load_with_warnings(main_path, user_path)
    for w in warns:
        _warnings.warn(w, stacklevel=2)
    return pset
