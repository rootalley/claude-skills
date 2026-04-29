"""Tests for the public module API (§7 of SPEC.md)."""

import pytest
from pathlib import Path

import title_case as tc_pkg
from title_case import title_case, TitleCaseResult, Config, load_config, load_preserve_case
from title_case.exceptions import ConfigError
from helpers import make_config


# ── importability ─────────────────────────────────────────────────────────────


def test_title_case_importable():
    from title_case import title_case as fn
    assert callable(fn)


def test_load_config_importable():
    from title_case import load_config as fn
    assert callable(fn)


def test_load_preserve_case_importable():
    from title_case import load_preserve_case as fn
    assert callable(fn)


# ── TitleCaseResult type ──────────────────────────────────────────────────────


def test_result_has_text_field(tmp_path):
    cfg = make_config()
    result = title_case("hello world", config=cfg)
    assert hasattr(result, "text")
    assert isinstance(result.text, str)


def test_result_has_warnings_field(tmp_path):
    cfg = make_config()
    result = title_case("hello world", config=cfg)
    assert hasattr(result, "warnings")
    assert isinstance(result.warnings, list)


def test_result_has_transformed_field(tmp_path):
    cfg = make_config()
    result = title_case("hello world", config=cfg)
    assert hasattr(result, "transformed")
    assert isinstance(result.transformed, bool)


def test_result_is_frozen(tmp_path):
    cfg = make_config()
    result = title_case("hello world", config=cfg)
    with pytest.raises((AttributeError, TypeError)):
        result.text = "something else"  # type: ignore[misc]


# ── language gate ─────────────────────────────────────────────────────────────


def test_english_is_transformed(tmp_path):
    cfg = make_config()
    result = title_case("hello world", language="en", config=cfg)
    assert result.transformed is True
    assert result.text != "hello world"


def test_non_english_returned_unchanged(tmp_path):
    cfg = make_config()
    result = title_case("le petit prince", language="fr", config=cfg)
    assert result.transformed is False
    assert result.text == "le petit prince"
    assert result.warnings == []


def test_language_in_config_list_transformed(tmp_path):
    cfg = make_config(languages=["en", "fr"])
    result = title_case("le petit prince", language="fr", config=cfg)
    assert result.transformed is True


# ── as_provided style ─────────────────────────────────────────────────────────


def test_as_provided_returns_unchanged(tmp_path):
    cfg = make_config(style="as_provided")
    result = title_case("hello world", config=cfg)
    assert result.transformed is False
    assert result.text == "hello world"


# ── basic casing ──────────────────────────────────────────────────────────────


def test_title_case_apa_basic(tmp_path):
    cfg = make_config()
    result = title_case("the quick brown fox", config=cfg)
    assert result.text == "The Quick Brown Fox"
    assert result.transformed is True


def test_title_case_title_style(tmp_path):
    cfg = make_config(style="title_case")
    result = title_case("the quick brown fox", config=cfg)
    assert result.text == "The Quick Brown Fox"


def test_title_case_sentence_style(tmp_path):
    cfg = make_config(style="sentence_case")
    result = title_case("the quick brown fox", config=cfg)
    assert result.text == "The quick brown fox"


# ── warnings flow through result ──────────────────────────────────────────────


def test_mixed_case_warning_in_result(tmp_path):
    cfg = make_config(warn_mixed=True)
    result = title_case("iPhone vs macOS", config=cfg)
    # iPhone and macOS ARE in the preserve list → no warning
    assert all("iPhone" not in w and "macOS" not in w for w in result.warnings)


def test_mixed_case_unknown_word_warns(tmp_path):
    cfg = make_config(warn_mixed=True)
    result = title_case("myBrand new product", config=cfg)
    assert any("myBrand" in w for w in result.warnings)


# ── config=None uses default path (raises if no config.toml) ─────────────────


def test_no_config_raises_config_error():
    with pytest.raises(ConfigError):
        title_case("hello", config=None)
