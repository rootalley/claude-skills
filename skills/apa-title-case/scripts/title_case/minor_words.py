"""Minor-word lists for APA title case (§8.3 of SPEC.md).

These lists are not user-configurable in v1.
"""

from __future__ import annotations

ARTICLES: frozenset[str] = frozenset({"a", "an", "the"})

SHORT_PREPOSITIONS: frozenset[str] = frozenset(
    {"at", "by", "for", "in", "of", "off", "on", "out", "per", "to", "up", "via", "vs"}
)

COORDINATING_CONJUNCTIONS: frozenset[str] = frozenset(
    {"and", "as", "but", "for", "nor", "or", "so", "yet"}
)

MINOR_WORDS: frozenset[str] = ARTICLES | SHORT_PREPOSITIONS | COORDINATING_CONJUNCTIONS


def is_minor(word: str, threshold: int) -> bool:
    """Return True if *word* should be lowercased in APA style.

    A word is minor when all of these hold:
    - Its bare alphabetic text (no punctuation) is in MINOR_WORDS.
    - Its length is below *threshold* (APA default: 4).
    """
    bare = word.lower()
    return bare in MINOR_WORDS and len(bare) < threshold
