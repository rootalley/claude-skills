"""Hyphenated-word capitalization handler (SS8.4 of SPEC.md).

Three modes:
  both_segments  — each segment gets independent APA evaluation; the first
                   segment inherits the token-level force-capitalize flag.
                   Minor-word segments remain lowercase. This matches the
                   "State-of-the-Art" anchor case (not "State-Of-The-Art").
  first_only     — capitalize the first segment per APA/position rules;
                   all subsequent segments lowercased (strict APA).
  preserve_input — return the token unchanged.
"""

from __future__ import annotations

from .minor_words import MINOR_WORDS


def apply_hyphenation(
    word: str,
    *,
    is_force: bool,
    mode: str,
    threshold: int,
    preserve_entries: dict[str, str],
) -> str:
    """Return *word* with hyphenated-word capitalization applied.

    Args:
        word:             A WORD token that contains at least one hyphen.
        is_force:         True when the token occupies a force-capitalize position.
        mode:             One of "both_segments", "first_only", "preserve_input".
        threshold:        major_word_length_threshold from config (default 4).
        preserve_entries: Lowercase-keyed preserve-case dict; checked per segment.
    """
    if mode == "preserve_input" or "-" not in word:
        return word

    segments = word.split("-")

    if mode == "first_only":
        return _join(
            [_cap_segment(seg, is_force=(i == 0 and is_force), threshold=threshold,
                          preserve_entries=preserve_entries, force_lower=(i > 0))
             for i, seg in enumerate(segments)]
        )

    # both_segments: each segment evaluated independently; first inherits force flag.
    return _join(
        [_cap_segment(seg, is_force=(i == 0 and is_force), threshold=threshold,
                      preserve_entries=preserve_entries, force_lower=False)
         for i, seg in enumerate(segments)]
    )


def _cap_segment(
    seg: str,
    *,
    is_force: bool,
    threshold: int,
    preserve_entries: dict[str, str],
    force_lower: bool,
) -> str:
    """Capitalize or lowercase one hyphen-split segment.

    force_lower overrides everything (used by first_only for non-first segments).
    """
    key = seg.lower()

    # Preserve-case list wins unconditionally.
    if key in preserve_entries:
        return preserve_entries[key]

    if force_lower:
        return seg.lower()

    if is_force:
        return _cap(seg)

    # Standard APA rules applied to the segment in isolation:
    # - minor word below threshold → lowercase
    # - everything else → capitalize
    if key in MINOR_WORDS and len(key) < threshold:
        return seg.lower()

    return _cap(seg)


def _cap(seg: str) -> str:
    """Title-capitalize a segment, preserving trailing non-alpha chars."""
    if not seg:
        return seg
    return seg[0].upper() + seg[1:].lower()


def _join(parts: list[str]) -> str:
    return "-".join(parts)
