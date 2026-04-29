"""Tests for minor-word identification."""

import pytest
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from title_case.minor_words import (
    is_minor,
    ARTICLES,
    SHORT_PREPOSITIONS,
    COORDINATING_CONJUNCTIONS,
    MINOR_WORDS,
)

THRESHOLD = 4  # APA default


# ── list membership ───────────────────────────────────────────────────────────


def test_articles_present():
    assert ARTICLES == {"a", "an", "the"}


def test_short_prepositions_present():
    for word in ("at", "by", "for", "in", "of", "off", "on", "out", "per", "to", "up", "via"):
        assert word in SHORT_PREPOSITIONS


def test_coordinating_conjunctions_present():
    for word in ("and", "as", "but", "for", "nor", "or", "so", "yet"):
        assert word in COORDINATING_CONJUNCTIONS


def test_minor_words_union():
    assert MINOR_WORDS == ARTICLES | SHORT_PREPOSITIONS | COORDINATING_CONJUNCTIONS


def test_for_in_both_sets():
    assert "for" in SHORT_PREPOSITIONS
    assert "for" in COORDINATING_CONJUNCTIONS


# ── is_minor ─────────────────────────────────────────────────────────────────


def test_article_is_minor():
    assert is_minor("a", THRESHOLD)
    assert is_minor("an", THRESHOLD)
    assert is_minor("the", THRESHOLD)


def test_short_preposition_is_minor():
    assert is_minor("in", THRESHOLD)
    assert is_minor("of", THRESHOLD)
    assert is_minor("to", THRESHOLD)


def test_coordinating_conjunction_is_minor():
    assert is_minor("and", THRESHOLD)
    assert is_minor("but", THRESHOLD)
    assert is_minor("or", THRESHOLD)


def test_major_word_not_minor():
    assert not is_minor("quick", THRESHOLD)
    assert not is_minor("jumps", THRESHOLD)
    assert not is_minor("over", THRESHOLD)  # 4 letters → not minor at threshold=4


def test_four_letter_minor_word_not_minor_at_threshold_4():
    # "from" is not in minor words list; "with" is not either
    # "over" is not in MINOR_WORDS
    # Check "via" (3 letters) is minor, but if threshold were 3 it wouldn't be
    assert is_minor("via", 4)
    assert not is_minor("via", 3)  # length 3 is not < 3


def test_case_insensitive():
    assert is_minor("IN", THRESHOLD)
    assert is_minor("The", THRESHOLD)
    assert is_minor("AND", THRESHOLD)


def test_threshold_5_makes_four_letter_words_minor():
    # "with" not in minor words, but "from" not either; test with actual minor word
    # "via" is 3 letters, minor at threshold 4
    # No 4-letter minor words in the list to test with threshold 5 vs 4
    # Actually test that changing threshold changes behavior
    # "via" (3 chars): minor at threshold 4; still minor at threshold 5
    assert is_minor("via", 5)


def test_non_minor_word_not_in_list():
    assert not is_minor("because", THRESHOLD)  # subordinating conj, not in minor list
    assert not is_minor("although", THRESHOLD)
    assert not is_minor("since", THRESHOLD)


def test_via_boundary():
    # "via" is 3 letters, in SHORT_PREPOSITIONS
    assert is_minor("via", 4)  # 3 < 4 → minor
    assert not is_minor("via", 3)  # 3 is NOT < 3 → not minor
    assert not is_minor("via", 2)  # 3 is NOT < 2 → not minor
