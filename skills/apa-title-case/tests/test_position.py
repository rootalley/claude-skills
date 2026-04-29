"""Tests for position-aware force-capitalize logic."""

import pytest
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from title_case.tokenizer import tokenize, TokenKind
from title_case.position import build_force_flags


def force_words(text: str, **kwargs) -> list[tuple[str, bool]]:
    """Return (word_text, is_forced) pairs for every WORD token in text."""
    tokens = tokenize(text)
    flags = build_force_flags(tokens, **kwargs)
    return [(t.text, flags[i]) for i, t in enumerate(tokens) if t.kind is TokenKind.WORD]


# ── first word ────────────────────────────────────────────────────────────────


def test_first_word_is_forced():
    pairs = force_words("the quick brown fox")
    assert pairs[0] == ("the", True)


def test_remaining_words_not_forced_by_default():
    pairs = force_words("the quick brown fox")
    assert all(not forced for _, forced in pairs[1:])


def test_first_word_with_leading_space():
    pairs = force_words("  hello world")
    assert pairs[0] == ("hello", True)


# ── post-trigger punctuation ──────────────────────────────────────────────────


def test_word_after_period_forced():
    pairs = force_words("end. Start again")
    word_map = dict(pairs)
    assert word_map["Start"] is True


def test_word_after_exclamation_forced():
    pairs = force_words("stop! go now")
    word_map = dict(pairs)
    assert word_map["go"] is True


def test_word_after_question_forced():
    pairs = force_words("why? because")
    word_map = dict(pairs)
    assert word_map["because"] is True


def test_word_after_colon_forced_by_default():
    pairs = force_words("title: subtitle")
    word_map = dict(pairs)
    assert word_map["subtitle"] is True


def test_word_after_colon_not_forced_when_disabled():
    pairs = force_words("title: subtitle", capitalize_after_colon=False)
    word_map = dict(pairs)
    assert word_map["subtitle"] is False


def test_word_after_em_dash_forced():
    pairs = force_words("part—chapter")
    word_map = dict(pairs)
    assert word_map["chapter"] is True


def test_word_after_en_dash_forced():
    pairs = force_words("part–chapter")
    word_map = dict(pairs)
    assert word_map["chapter"] is True


def test_comma_does_not_trigger_force():
    pairs = force_words("first, second")
    word_map = dict(pairs)
    assert word_map["second"] is False


# ── opening delimiters suppress force-capitalize ──────────────────────────────


def test_word_after_open_paren_not_forced():
    pairs = force_words("(example)")
    assert pairs[0] == ("example", False)


def test_word_after_open_paren_mid_title_not_forced():
    pairs = force_words("title (example) end")
    word_map = dict(pairs)
    assert word_map["example"] is False


def test_word_after_double_quote_not_forced():
    pairs = force_words('"quoted" text')
    word_map = dict(pairs)
    assert word_map["quoted"] is False


def test_word_after_single_quote_not_forced():
    pairs = force_words("'quoted' text")
    word_map = dict(pairs)
    assert word_map["quoted"] is False


def test_trigger_then_open_paren_suppresses_force():
    # ": (" → the word after "(" is not forced even though colon precedes
    pairs = force_words("title: (subtitle)")
    word_map = dict(pairs)
    assert word_map["subtitle"] is False


# ── mid-title words with no trigger ──────────────────────────────────────────


def test_mid_title_word_not_forced():
    pairs = force_words("a b c d e")
    assert not any(forced for _, forced in pairs[1:])


# ── multi-trigger in sequence ────────────────────────────────────────────────


def test_word_after_second_trigger():
    pairs = force_words("start. middle. end")
    word_map = dict(pairs)
    assert word_map["start"] is True
    assert word_map["middle"] is True
    assert word_map["end"] is True
