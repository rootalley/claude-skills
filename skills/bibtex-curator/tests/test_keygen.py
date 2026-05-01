"""Tests for citation key generation (§5)."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from bibtex_curator.config import Config, load_config
from bibtex_curator.keygen import (
    _author_year_key,
    _first_author_family,
    _first_title_word,
    _hash_key,
    generate_key,
    sanitize_id,
)


def cfg_from_toml(tmp_path: Path, content: str = "") -> Config:
    p = tmp_path / "config.toml"
    p.write_text(content, encoding="utf-8")
    return load_config(p)


# ---------------------------------------------------------------------------
# sanitize_id
# ---------------------------------------------------------------------------


class TestSanitizeId:
    def test_slash_replaced(self):
        assert sanitize_id("10.1037/dev0000075") == "10.1037_dev0000075"

    def test_colon_replaced(self):
        assert sanitize_id("doi:10.1000/test") == "doi_10.1000_test"

    def test_backslash_replaced(self):
        assert sanitize_id("a\\b") == "a_b"

    def test_angle_brackets_replaced(self):
        assert sanitize_id("a<b>c") == "a_b_c"

    def test_asterisk_replaced(self):
        assert sanitize_id("a*b") == "a_b"

    def test_question_mark_replaced(self):
        assert sanitize_id("a?b") == "a_b"

    def test_pipe_replaced(self):
        assert sanitize_id("a|b") == "a_b"

    def test_double_quote_replaced(self):
        assert sanitize_id('a"b') == "a_b"

    def test_whitespace_replaced(self):
        assert sanitize_id("a b\tc") == "a_b_c"

    def test_lowercased(self):
        assert sanitize_id("10.1037/ABCdef") == "10.1037_abcdef"

    def test_hyphens_preserved(self):
        # Hyphens are NOT in the unsafe set (§5.2)
        assert sanitize_id("10.1037/0096-3445.137.2.201") == "10.1037_0096-3445.137.2.201"

    def test_dots_preserved(self):
        assert sanitize_id("10.1000/test.abc") == "10.1000_test.abc"

    def test_already_clean(self):
        assert sanitize_id("10.1000_clean") == "10.1000_clean"


# ---------------------------------------------------------------------------
# §18.1 anchor cases
# ---------------------------------------------------------------------------


class TestAnchorCases:
    def test_dev0000075_produces_correct_key(self, tmp_path):
        cfg = cfg_from_toml(tmp_path)
        key = generate_key(doi="10.1037/dev0000075", config=cfg)
        assert key == "doi_10.1037_dev0000075"

    def test_spec_example_doi(self, tmp_path):
        """§5.2 example: 10.1037/0096-3445.137.2.201 → doi_10.1037_0096-3445.137.2.201"""
        cfg = cfg_from_toml(tmp_path)
        key = generate_key(doi="10.1037/0096-3445.137.2.201", config=cfg)
        assert key == "doi_10.1037_0096-3445.137.2.201"


# ---------------------------------------------------------------------------
# doi_prefix style (default)
# ---------------------------------------------------------------------------


class TestDoiPrefixStyle:
    def test_doi_prefix_default(self, tmp_path):
        cfg = cfg_from_toml(tmp_path)
        key = generate_key(doi="10.1000/xyz", config=cfg)
        assert key == "doi_10.1000_xyz"

    def test_doi_uppercase_lowercased(self, tmp_path):
        cfg = cfg_from_toml(tmp_path)
        key = generate_key(doi="10.1000/XYZ.ABC", config=cfg)
        assert key == "doi_10.1000_xyz.abc"

    def test_doi_with_complex_path(self, tmp_path):
        cfg = cfg_from_toml(tmp_path)
        key = generate_key(doi="10.1016/j.cognition.2020.104271", config=cfg)
        assert key == "doi_10.1016_j.cognition.2020.104271"


# ---------------------------------------------------------------------------
# doi_only style
# ---------------------------------------------------------------------------


class TestDoiOnlyStyle:
    def test_no_prefix(self, tmp_path):
        cfg = cfg_from_toml(tmp_path, 'key_style = "doi_only"\n')
        key = generate_key(doi="10.1037/dev0000075", config=cfg)
        assert key == "10.1037_dev0000075"

    def test_no_doi_falls_to_fallback(self, tmp_path):
        cfg = cfg_from_toml(tmp_path, 'key_style = "doi_only"\n')
        key = generate_key(
            isbn="978-0-262-01209-4",
            author="Smith, John",
            config=cfg,
        )
        assert key.startswith("isbn_")


# ---------------------------------------------------------------------------
# author_year style
# ---------------------------------------------------------------------------


class TestAuthorYearStyle:
    def test_basic(self, tmp_path):
        cfg = cfg_from_toml(tmp_path, 'key_style = "author_year"\n')
        key = generate_key(
            doi="10.1037/test",  # DOI is ignored for author_year style
            author="Friedman, Naomi P. and Miyake, Akira",
            year=2008,
            config=cfg,
        )
        assert key == "friedman_2008"  # default key_case is lower

    def test_preserve_case(self, tmp_path):
        cfg = cfg_from_toml(tmp_path, 'key_style = "author_year"\nkey_case = "preserve"\n')
        key = generate_key(author="Friedman, Naomi P.", year=2008, config=cfg)
        assert key == "Friedman_2008"

    def test_upper_case(self, tmp_path):
        cfg = cfg_from_toml(tmp_path, 'key_style = "author_year"\nkey_case = "upper"\n')
        key = generate_key(author="Smith, John", year=2020, config=cfg)
        assert key == "SMITH_2020"

    def test_multiple_authors_uses_first(self, tmp_path):
        cfg = cfg_from_toml(tmp_path, 'key_style = "author_year"\n')
        key = generate_key(
            author="Diamond, Adele and Smith, John",
            year=2013,
            config=cfg,
        )
        assert key == "diamond_2013"

    def test_no_comma_author(self, tmp_path):
        # No comma → whole string treated as name; spaces stripped for key safety.
        cfg = cfg_from_toml(tmp_path, 'key_style = "author_year"\n')
        key = generate_key(author="Smith John", year=2020, config=cfg)
        assert key == "smithjohn_2020"

    def test_missing_year_uses_undated(self, tmp_path):
        cfg = cfg_from_toml(tmp_path, 'key_style = "author_year"\n')
        key = generate_key(author="Smith, John", config=cfg)
        assert key == "smith_undated"

    def test_missing_author_uses_unknown(self, tmp_path):
        cfg = cfg_from_toml(tmp_path, 'key_style = "author_year"\n')
        key = generate_key(year=2020, config=cfg)
        assert key == "unknown_2020"


# ---------------------------------------------------------------------------
# author_year_word style
# ---------------------------------------------------------------------------


class TestAuthorYearWordStyle:
    def test_first_word_appended(self, tmp_path):
        cfg = cfg_from_toml(tmp_path, 'key_style = "author_year_word"\n')
        key = generate_key(
            author="Friedman, Naomi P.",
            year=2008,
            title="Executive Functions and Memory",
            config=cfg,
        )
        assert key == "friedman_2008_executive"

    def test_article_skipped(self, tmp_path):
        cfg = cfg_from_toml(tmp_path, 'key_style = "author_year_word"\n')
        key = generate_key(
            author="Smith, John",
            year=2020,
            title="The Unity of Mind",
            config=cfg,
        )
        # "The" is skipped; first word is "Unity"
        assert key == "smith_2020_unity"

    def test_article_a_skipped(self, tmp_path):
        cfg = cfg_from_toml(tmp_path, 'key_style = "author_year_word"\n')
        key = generate_key(
            author="Smith, John",
            year=2020,
            title="A New Theory",
            config=cfg,
        )
        assert key == "smith_2020_new"

    def test_no_title_falls_back_to_author_year(self, tmp_path):
        cfg = cfg_from_toml(tmp_path, 'key_style = "author_year_word"\n')
        key = generate_key(author="Smith, John", year=2020, config=cfg)
        # No title → _first_title_word not called; title=None → no word appended
        assert key == "smith_2020"


# ---------------------------------------------------------------------------
# Fallbacks
# ---------------------------------------------------------------------------


class TestIsbnFallback:
    def test_isbn_prefix_when_no_doi(self, tmp_path):
        cfg = cfg_from_toml(tmp_path)  # key_fallback = "isbn_prefix" by default
        key = generate_key(isbn="978-0-262-01209-4", config=cfg)
        assert key == "isbn_978-0-262-01209-4"

    def test_isbn_sanitized(self, tmp_path):
        cfg = cfg_from_toml(tmp_path)
        key = generate_key(isbn="978 0 262 01209 4", config=cfg)
        assert key == "isbn_978_0_262_01209_4"

    def test_no_doi_no_isbn_uses_hash(self, tmp_path):
        cfg = cfg_from_toml(tmp_path)
        key = generate_key(
            author="Smith, John",
            title="Some Title",
            year=2020,
            config=cfg,
        )
        assert key.startswith("hash_")
        assert len(key) == len("hash_") + 8


class TestHashFallback:
    def test_explicit_hash_fallback(self, tmp_path):
        cfg = cfg_from_toml(tmp_path, 'key_fallback = "hash"\n')
        key = generate_key(author="Smith, John", title="A Title", year=2020, config=cfg)
        assert key.startswith("hash_")

    def test_hash_deterministic(self, tmp_path):
        cfg = cfg_from_toml(tmp_path, 'key_fallback = "hash"\n')
        k1 = generate_key(author="Smith, John", title="A Title", year=2020, config=cfg)
        k2 = generate_key(author="Smith, John", title="A Title", year=2020, config=cfg)
        assert k1 == k2

    def test_different_inputs_different_hash(self, tmp_path):
        cfg = cfg_from_toml(tmp_path, 'key_fallback = "hash"\n')
        k1 = generate_key(author="Smith", title="A", year=2020, config=cfg)
        k2 = generate_key(author="Jones", title="B", year=2021, config=cfg)
        assert k1 != k2

    def test_hash_length(self, tmp_path):
        cfg = cfg_from_toml(tmp_path, 'key_fallback = "hash"\n')
        key = generate_key(author="A", title="B", year=2020, config=cfg)
        assert key.startswith("hash_")
        hex_part = key[len("hash_"):]
        assert len(hex_part) == 8
        assert all(c in "0123456789abcdef" for c in hex_part)

    def test_isbn_prefix_with_no_isbn_falls_to_hash(self, tmp_path):
        cfg = cfg_from_toml(tmp_path)  # isbn_prefix default, no ISBN given
        key = generate_key(author="Smith", title="T", year=2020, config=cfg)
        assert key.startswith("hash_")


class TestAuthorYearFallback:
    def test_author_year_fallback(self, tmp_path):
        cfg = cfg_from_toml(tmp_path, 'key_fallback = "author_year"\n')
        key = generate_key(author="Smith, John", year=2020, config=cfg)
        assert key == "smith_2020"


class TestUuidFallback:
    def test_uuid_fallback_format(self, tmp_path):
        cfg = cfg_from_toml(tmp_path, 'key_fallback = "uuid"\n')
        key = generate_key(author="Smith", title="T", year=2020, config=cfg)
        assert key.startswith("uuid_")
        hex_part = key[len("uuid_"):]
        assert len(hex_part) == 32
        assert all(c in "0123456789abcdef" for c in hex_part)

    def test_uuid_fallback_non_deterministic(self, tmp_path):
        cfg = cfg_from_toml(tmp_path, 'key_fallback = "uuid"\n')
        k1 = generate_key(author="Smith", title="T", year=2020, config=cfg)
        k2 = generate_key(author="Smith", title="T", year=2020, config=cfg)
        # Extremely unlikely to collide
        assert k1 != k2


# ---------------------------------------------------------------------------
# key_case
# ---------------------------------------------------------------------------


class TestKeyCase:
    def test_lower_is_default(self, tmp_path):
        cfg = cfg_from_toml(tmp_path)
        key = generate_key(doi="10.1037/TEST.ABC", config=cfg)
        assert key == key.lower()

    def test_upper(self, tmp_path):
        cfg = cfg_from_toml(tmp_path, 'key_case = "upper"\n')
        key = generate_key(doi="10.1037/test.abc", config=cfg)
        assert key == "DOI_10.1037_TEST.ABC"

    def test_preserve_doi(self, tmp_path):
        # DOI is lowercased by sanitize_id before key_case is applied;
        # preserve leaves it as-is (already lowercase from sanitize_id).
        cfg = cfg_from_toml(tmp_path, 'key_case = "preserve"\n')
        key = generate_key(doi="10.1037/Test.Abc", config=cfg)
        assert key == "doi_10.1037_test.abc"

    def test_preserve_author_year(self, tmp_path):
        cfg = cfg_from_toml(tmp_path, 'key_style = "author_year"\nkey_case = "preserve"\n')
        key = generate_key(author="Friedman, Naomi", year=2008, config=cfg)
        assert key == "Friedman_2008"


# ---------------------------------------------------------------------------
# _first_author_family helper
# ---------------------------------------------------------------------------


class TestFirstAuthorFamily:
    def test_family_given(self):
        assert _first_author_family("Smith, John") == "Smith"

    def test_multiple_authors(self):
        assert _first_author_family("Smith, John and Doe, Jane") == "Smith"

    def test_no_comma(self):
        assert _first_author_family("John Smith") == "John Smith"

    def test_compound_family(self):
        assert _first_author_family("Marrero Fernandez, Pedro") == "Marrero Fernandez"

    def test_empty_returns_unknown(self):
        assert _first_author_family("") == "Unknown"


# ---------------------------------------------------------------------------
# _first_title_word helper
# ---------------------------------------------------------------------------


class TestFirstTitleWord:
    def test_plain(self):
        assert _first_title_word("Executive Functions") == "Executive"

    def test_the_skipped(self):
        assert _first_title_word("The Unity of Mind") == "Unity"

    def test_a_skipped(self):
        assert _first_title_word("A New Theory") == "New"

    def test_an_skipped(self):
        assert _first_title_word("An Investigation") == "Investigation"

    def test_punctuation_stripped(self):
        assert _first_title_word("Unity: A Study") == "Unity"


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


class TestEdgeCases:
    def test_doi_none_isbn_none_author_none(self, tmp_path):
        cfg = cfg_from_toml(tmp_path)
        key = generate_key(config=cfg)
        assert key.startswith("hash_")

    def test_doi_overrides_isbn(self, tmp_path):
        cfg = cfg_from_toml(tmp_path)
        key = generate_key(doi="10.1000/test", isbn="978-0-000-00000-0", config=cfg)
        assert key.startswith("doi_")

    def test_no_length_limit(self, tmp_path):
        """§5.3: Keys are not truncated."""
        cfg = cfg_from_toml(tmp_path)
        long_doi = "10.1000/" + "x" * 200
        key = generate_key(doi=long_doi, config=cfg)
        assert len(key) > 200
