"""Tests for the config module."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from bibtex_curator.config import (
    DEFAULT_CACHE_DIR,
    SKILL_DIR,
    Config,
    _DEFAULTS,
    load_config,
)
from bibtex_curator.exceptions import ConfigError


def write_toml(tmp_path: Path, content: str) -> Path:
    p = tmp_path / "config.toml"
    p.write_text(content, encoding="utf-8")
    return p


# ---------------------------------------------------------------------------
# Defaults
# ---------------------------------------------------------------------------

def test_all_defaults_load(tmp_path: Path) -> None:
    cfg = load_config(write_toml(tmp_path, ""))
    assert cfg.crossref_email == ""
    assert cfg.date_field == "date"
    assert cfg.title_protection == "double_brace"
    assert cfg.range_separator == "endash"
    assert cfg.author_name_order == "family_given"
    assert cfg.issn_format == "combined"
    assert cfg.unicode_mode == "utf8"
    assert cfg.title_case == "apply"
    assert cfg.key_style == "doi_prefix"
    assert cfg.key_fallback == "isbn_prefix"
    assert cfg.key_case == "lower"
    assert cfg.sort_order == "key"
    assert cfg.field_order_style == "semantic_per_type"
    assert cfg.placeholder_style == "empty_braces"
    assert cfg.dry_run_default is True
    assert cfg.find_pdf_tag == "find-pdf"
    assert cfg.secondary_lookup == "on_incomplete"
    assert cfg.secondary_source == "semantic_scholar"
    assert cfg.crossref_timeout_seconds == 10
    assert cfg.lookup_retry_count == 2
    assert cfg.cache_dir == DEFAULT_CACHE_DIR
    assert cfg.cache_ttl_days == 30
    assert cfg.pdf_naming == "key_based"
    assert cfg.pdf_collision_handling == "hash_compare"
    assert cfg.file_field_format == "jabref"
    assert cfg.percent_handling == "replace_with_word"
    assert cfg.preprint_entry_type == "online_with_eprint"


def test_apa_title_case_path_defaults_to_sibling(tmp_path: Path) -> None:
    cfg = load_config(write_toml(tmp_path, ""))
    expected = (SKILL_DIR / "../apa-title-case").resolve()
    assert cfg.apa_title_case_path == expected


def test_cache_dir_empty_string_uses_default(tmp_path: Path) -> None:
    cfg = load_config(write_toml(tmp_path, 'cache_dir = ""\n'))
    assert cfg.cache_dir == DEFAULT_CACHE_DIR


# ---------------------------------------------------------------------------
# File not found / malformed
# ---------------------------------------------------------------------------

def test_missing_config_raises(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="not found"):
        load_config(tmp_path / "nonexistent.toml")


def test_malformed_toml_raises(tmp_path: Path) -> None:
    p = tmp_path / "config.toml"
    p.write_text("this is not = [valid toml", encoding="utf-8")
    with pytest.raises(ConfigError, match="malformed"):
        load_config(p)


# ---------------------------------------------------------------------------
# Custom values round-trip
# ---------------------------------------------------------------------------

def test_custom_values_set_correctly(tmp_path: Path) -> None:
    toml = """
crossref_email = "user@example.com"
date_field = "year"
title_protection = "single_brace"
range_separator = "hyphen"
dry_run_default = false
find_pdf_tag = ""
crossref_timeout_seconds = 30
lookup_retry_count = 0
cache_ttl_days = 7
key_style = "author_year"
key_fallback = "hash"
key_case = "upper"
sort_order = "append_only"
field_order_style = "alphabetical"
placeholder_style = "todo"
secondary_lookup = "always"
secondary_source = "openalex"
pdf_naming = "original"
pdf_collision_handling = "ask"
file_field_format = "path_only"
percent_handling = "escape"
preprint_entry_type = "misc"
"""
    cfg = load_config(write_toml(tmp_path, toml))
    assert cfg.crossref_email == "user@example.com"
    assert cfg.date_field == "year"
    assert cfg.title_protection == "single_brace"
    assert cfg.range_separator == "hyphen"
    assert cfg.dry_run_default is False
    assert cfg.find_pdf_tag == ""
    assert cfg.crossref_timeout_seconds == 30
    assert cfg.lookup_retry_count == 0
    assert cfg.cache_ttl_days == 7
    assert cfg.key_style == "author_year"
    assert cfg.key_fallback == "hash"
    assert cfg.key_case == "upper"
    assert cfg.sort_order == "append_only"
    assert cfg.field_order_style == "alphabetical"
    assert cfg.placeholder_style == "todo"
    assert cfg.secondary_lookup == "always"
    assert cfg.secondary_source == "openalex"
    assert cfg.pdf_naming == "original"
    assert cfg.pdf_collision_handling == "ask"
    assert cfg.file_field_format == "path_only"
    assert cfg.percent_handling == "escape"
    assert cfg.preprint_entry_type == "misc"


def test_custom_cache_dir_absolute(tmp_path: Path) -> None:
    custom = tmp_path / "my_cache"
    cfg = load_config(write_toml(tmp_path, f'cache_dir = "{custom}"\n'))
    assert cfg.cache_dir == custom


def test_apa_title_case_path_absolute(tmp_path: Path) -> None:
    cfg = load_config(write_toml(tmp_path, f'apa_title_case_path = "{tmp_path}"\n'))
    assert cfg.apa_title_case_path == tmp_path


# ---------------------------------------------------------------------------
# Validation — each enum field rejects bad values
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("field,bad_value", [
    ("date_field", "month"),
    ("title_protection", "triple_brace"),
    ("range_separator", "dash"),
    ("author_name_order", "both"),
    ("issn_format", "both"),
    ("unicode_mode", "ascii"),
    ("title_case", "yes"),
    ("key_style", "numeric"),
    ("key_fallback", "sha256"),
    ("key_case", "title"),
    ("sort_order", "random"),
    ("field_order_style", "custom"),
    ("placeholder_style", "question_marks"),
    ("secondary_lookup", "sometimes"),
    ("secondary_source", "pubmed"),
    ("pdf_naming", "author_year"),
    ("pdf_collision_handling", "rename"),
    ("file_field_format", "mendeley"),
    ("percent_handling", "urlencode"),
    ("preprint_entry_type", "preprint"),
])
def test_invalid_enum_raises_with_field_name(
    tmp_path: Path, field: str, bad_value: str
) -> None:
    cfg_text = f'{field} = "{bad_value}"\n'
    with pytest.raises(ConfigError) as exc_info:
        load_config(write_toml(tmp_path, cfg_text))
    assert field in str(exc_info.value)
    assert bad_value in str(exc_info.value)


# ---------------------------------------------------------------------------
# Validation — integer fields
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("field,bad_value", [
    ("crossref_timeout_seconds", 0),
    ("crossref_timeout_seconds", -5),
    ("cache_ttl_days", 0),
])
def test_integer_below_minimum_raises(
    tmp_path: Path, field: str, bad_value: int
) -> None:
    with pytest.raises(ConfigError) as exc_info:
        load_config(write_toml(tmp_path, f"{field} = {bad_value}\n"))
    assert field in str(exc_info.value)


def test_lookup_retry_count_zero_is_valid(tmp_path: Path) -> None:
    cfg = load_config(write_toml(tmp_path, "lookup_retry_count = 0\n"))
    assert cfg.lookup_retry_count == 0


def test_integer_field_rejects_string(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="crossref_timeout_seconds"):
        load_config(write_toml(tmp_path, 'crossref_timeout_seconds = "fast"\n'))


def test_integer_field_rejects_bool(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="crossref_timeout_seconds"):
        load_config(write_toml(tmp_path, "crossref_timeout_seconds = true\n"))


# ---------------------------------------------------------------------------
# Validation — all errors collected in one raise
# ---------------------------------------------------------------------------

def test_multiple_errors_reported_together(tmp_path: Path) -> None:
    toml = """
date_field = "bad"
key_style = "bad"
"""
    with pytest.raises(ConfigError) as exc_info:
        load_config(write_toml(tmp_path, toml))
    msg = str(exc_info.value)
    assert "date_field" in msg
    assert "key_style" in msg


# ---------------------------------------------------------------------------
# Config is frozen (immutable)
# ---------------------------------------------------------------------------

def test_config_is_frozen(tmp_path: Path) -> None:
    cfg = load_config(write_toml(tmp_path, ""))
    with pytest.raises((AttributeError, TypeError)):
        cfg.crossref_email = "changed"  # type: ignore[misc]
