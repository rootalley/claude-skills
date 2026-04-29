"""Per-word casing functions for each title_case_style value.

Each public function takes a single WORD token and returns
(cased_text, warnings). The caller supplies preserve_entries, force flag,
and config knobs so these functions stay pure and testable.
"""

from __future__ import annotations

from .hyphenation import apply_hyphenation
from .minor_words import MINOR_WORDS


# ── helpers ───────────────────────────────────────────────────────────────────


def _capitalize(word: str) -> str:
    """First char upper, rest lower."""
    if not word:
        return word
    return word[0].upper() + word[1:].lower()


def _has_mixed_case(word: str) -> bool:
    """Return True if *word* has internal mixed case (like iPhone, macOS, LaTeX).

    Checks each hyphen-split segment independently so that legitimately
    title-cased segments ("Self-Regulation") don't trigger the warning.
    """
    for seg in word.split("-"):
        alpha = [c for c in seg if c.isalpha()]
        if len(alpha) < 2:
            continue
        has_upper = any(c.isupper() for c in alpha)
        has_lower = any(c.islower() for c in alpha)
        if has_upper and has_lower:
            # Standard title-case (first alpha upper, rest lower) is not mixed.
            if not (seg[0].isupper() and all(c.islower() for c in alpha[1:])):
                return True
    return False


def _mixed_case_warning(word: str) -> str:
    return (
        f"Mixed-case word {word!r} is not in the preserve-case allowlist; "
        f"standard casing will be applied (result may be incorrect)"
    )


def _preserve_lookup(word: str, preserve_entries: dict[str, str]) -> str | None:
    return preserve_entries.get(word.lower())


# ── APA style ─────────────────────────────────────────────────────────────────


def apply_apa(
    word: str,
    *,
    is_force: bool,
    threshold: int,
    preserve_entries: dict[str, str],
    hyphen_mode: str,
    warn_mixed_case: bool,
) -> tuple[str, list[str]]:
    """Apply APA title case rules to one word token."""
    warnings: list[str] = []

    preserved = _preserve_lookup(word, preserve_entries)
    if preserved is not None:
        return preserved, warnings

    if warn_mixed_case and _has_mixed_case(word):
        warnings.append(_mixed_case_warning(word))

    if "-" in word:
        result = apply_hyphenation(
            word,
            is_force=is_force,
            mode=hyphen_mode,
            threshold=threshold,
            preserve_entries=preserve_entries,
        )
        return result, warnings

    if is_force:
        return _capitalize(word), warnings

    key = word.lower()
    if key in MINOR_WORDS and len(key) < threshold:
        return word.lower(), warnings

    return _capitalize(word), warnings


# ── Title Case style ──────────────────────────────────────────────────────────


def apply_title_case_style(
    word: str,
    *,
    preserve_entries: dict[str, str],
    warn_mixed_case: bool,
) -> tuple[str, list[str]]:
    """Capitalize every word; no minor-word exceptions."""
    warnings: list[str] = []

    preserved = _preserve_lookup(word, preserve_entries)
    if preserved is not None:
        return preserved, warnings

    if warn_mixed_case and _has_mixed_case(word):
        warnings.append(_mixed_case_warning(word))

    if "-" in word:
        parts = []
        for seg in word.split("-"):
            p = _preserve_lookup(seg, preserve_entries)
            parts.append(p if p is not None else _capitalize(seg))
        return "-".join(parts), warnings

    return _capitalize(word), warnings


# ── Sentence Case style ───────────────────────────────────────────────────────


def apply_sentence_case(
    word: str,
    *,
    is_force: bool,
    preserve_entries: dict[str, str],
) -> tuple[str, list[str]]:
    """Capitalize only the first/post-trigger word; everything else lowercase."""
    warnings: list[str] = []

    preserved = _preserve_lookup(word, preserve_entries)
    if preserved is not None:
        return preserved, warnings

    if is_force:
        if "-" in word:
            segs = word.split("-")
            return _capitalize(segs[0]) + "-" + "-".join(s.lower() for s in segs[1:]), warnings
        return _capitalize(word), warnings

    return word.lower(), warnings
