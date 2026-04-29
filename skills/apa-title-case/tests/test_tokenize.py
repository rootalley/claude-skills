"""Tests for the tokenizer."""

import pytest
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from title_case.tokenizer import tokenize, detokenize, Token, TokenKind, TRIGGER_PUNCT


def words(text: str) -> list[str]:
    return [t.text for t in tokenize(text) if t.is_word]


def kinds(text: str) -> list[TokenKind]:
    return [t.kind for t in tokenize(text)]


# ── roundtrip ────────────────────────────────────────────────────────────────


def test_detokenize_roundtrip_simple():
    assert detokenize(tokenize("hello world")) == "hello world"


def test_detokenize_roundtrip_with_punct():
    s = "iPhone vs Android: A Comparison"
    assert detokenize(tokenize(s)) == s


def test_detokenize_roundtrip_em_dash():
    s = "Mind—Body Connection"
    assert detokenize(tokenize(s)) == s


def test_detokenize_roundtrip_complex():
    s = "Self-Regulation in Early Childhood: A Review (2024)"
    assert detokenize(tokenize(s)) == s


def test_detokenize_empty():
    assert detokenize(tokenize("")) == ""


# ── whitespace preservation ──────────────────────────────────────────────────


def test_single_space_preserved():
    tokens = tokenize("a b")
    assert tokens[1].is_space
    assert tokens[1].text == " "


def test_leading_trailing_whitespace_preserved():
    tokens = tokenize("  hello  ")
    assert tokens[0].is_space
    assert tokens[-1].is_space


def test_multiple_spaces_single_space_token():
    tokens = tokenize("a   b")
    space_tokens = [t for t in tokens if t.is_space]
    assert len(space_tokens) == 1
    assert space_tokens[0].text == "   "


def test_newline_preserved():
    s = "hello\nworld"
    assert detokenize(tokenize(s)) == s


# ── word tokenization ─────────────────────────────────────────────────────────


def test_single_word():
    assert words("hello") == ["hello"]


def test_multiple_words():
    assert words("the quick brown fox") == ["the", "quick", "brown", "fox"]


def test_uppercase_words():
    assert words("DNA RNA") == ["DNA", "RNA"]


def test_hyphenated_compound_is_single_token():
    assert words("state-of-the-art") == ["state-of-the-art"]


def test_hyphenated_alphanumeric_is_single_token():
    assert words("COVID-19") == ["COVID-19"]
    assert words("GPT-4") == ["GPT-4"]
    assert words("UTF-8") == ["UTF-8"]


def test_contraction_is_single_token():
    assert words("don't") == ["don't"]
    assert words("won't") == ["won't"]
    assert words("it's") == ["it's"]


def test_curly_apostrophe_contraction_is_single_token():
    # U+2019 RIGHT SINGLE QUOTATION MARK
    assert words("don’t") == ["don’t"]


def test_pure_number_is_word():
    assert words("2026") == ["2026"]


def test_leading_hyphen_not_part_of_word():
    tokens = tokenize("-word")
    assert tokens[0].is_punct
    assert tokens[0].text == "-"
    assert tokens[1].is_word
    assert tokens[1].text == "word"


def test_trailing_hyphen_not_part_of_word():
    tokens = tokenize("word-")
    assert tokens[0].is_word
    assert tokens[0].text == "word"
    assert tokens[1].is_punct
    assert tokens[1].text == "-"


# ── punctuation tokenization ─────────────────────────────────────────────────


def test_period_is_punct():
    tokens = tokenize("end.")
    assert tokens[-1].is_punct
    assert tokens[-1].text == "."


def test_comma_is_punct():
    tokens = tokenize("word,")
    assert tokens[-1].is_punct


def test_colon_is_separate_punct():
    tokens = tokenize("title: subtitle")
    punct_tokens = [t for t in tokens if t.is_punct]
    assert any(t.text == ":" for t in punct_tokens)


def test_em_dash_is_punct():
    tokens = tokenize("mind—body")
    punct = [t for t in tokens if t.is_punct]
    assert any(t.text == "—" for t in punct)


def test_en_dash_is_punct():
    tokens = tokenize("2000–2010")
    punct = [t for t in tokens if t.is_punct]
    assert any(t.text == "–" for t in punct)


def test_em_dash_splits_words():
    tokens = tokenize("mind—body")
    assert words("mind—body") == ["mind", "body"]


def test_ellipsis_three_separate_punct():
    tokens = tokenize("wait...")
    punct = [t for t in tokens if t.is_punct]
    assert len(punct) == 3
    assert all(t.text == "." for t in punct)


def test_parentheses_are_punct():
    tokens = tokenize("(example)")
    kinds_list = [t.kind for t in tokens]
    assert TokenKind.PUNCT in kinds_list


def test_double_quotes_are_punct():
    tokens = tokenize('"quoted"')
    assert tokens[0].is_punct
    assert tokens[-1].is_punct


def test_single_quotes_are_punct_standalone():
    # standalone single quote (not part of a contraction)
    tokens = tokenize("'quoted'")
    assert tokens[0].is_punct
    assert tokens[-1].is_punct


# ── trigger punct set ────────────────────────────────────────────────────────


def test_trigger_punct_contains_expected():
    assert ":" in TRIGGER_PUNCT
    assert "." in TRIGGER_PUNCT
    assert "!" in TRIGGER_PUNCT
    assert "?" in TRIGGER_PUNCT
    assert "—" in TRIGGER_PUNCT
    assert "–" in TRIGGER_PUNCT


def test_comma_not_in_trigger_punct():
    assert "," not in TRIGGER_PUNCT
