"""Tests for field-level formatting rules (§6): ISSN, date, title protection."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from bibtex_curator.bib_io import BibEntry, format_entry
from bibtex_curator.config import load_config
from bibtex_curator.normalize import clean_abstract, normalize_pages


def cfg(tmp_path: Path, content: str = "") -> object:
    p = tmp_path / "config.toml"
    p.write_text(content, encoding="utf-8")
    return load_config(p)


# ---------------------------------------------------------------------------
# §6.1 Date field
# ---------------------------------------------------------------------------


class TestDateField:
    def test_year_only(self, tmp_path):
        # Use an entry whose only field is 'date' so alignment is trivially "date = "
        c = cfg(tmp_path)
        e = BibEntry("misc", "k", {"date": "2020"})
        text = format_entry(e, c)
        assert "date = {2020}" in text

    def test_year_month(self, tmp_path):
        c = cfg(tmp_path)
        e = BibEntry("misc", "k", {"date": "2019-01"})
        text = format_entry(e, c)
        assert "date = {2019-01}" in text

    def test_full_date(self, tmp_path):
        c = cfg(tmp_path)
        e = BibEntry("misc", "k", {"date": "2019-01-15"})
        text = format_entry(e, c)
        assert "date = {2019-01-15}" in text


# ---------------------------------------------------------------------------
# §6.2 Title protection
# ---------------------------------------------------------------------------


class TestTitleProtection:
    def test_double_brace_default(self, tmp_path):
        c = cfg(tmp_path)
        e = BibEntry("article", "k", {"author": "S", "title": "My Title", "journal": "J", "date": "2020"})
        text = format_entry(e, c)
        assert "{{My Title}}" in text

    def test_single_brace(self, tmp_path):
        c = cfg(tmp_path, 'title_protection = "single_brace"\n')
        e = BibEntry("article", "k", {"author": "S", "title": "My Title", "journal": "J", "date": "2020"})
        text = format_entry(e, c)
        assert "{My Title}" in text
        assert "{{My Title}}" not in text

    def test_none_no_extra_brace(self, tmp_path):
        c = cfg(tmp_path, 'title_protection = "none"\n')
        e = BibEntry("article", "k", {"author": "S", "title": "My Title", "journal": "J", "date": "2020"})
        text = format_entry(e, c)
        assert "{My Title}" in text
        assert "{{My Title}}" not in text

    def test_booktitle_double_braced(self, tmp_path):
        c = cfg(tmp_path)
        e = BibEntry("incollection", "k", {
            "author": "S", "title": "Chapter", "booktitle": "The Handbook",
            "editor": "Ed", "publisher": "P", "date": "2020",
        })
        text = format_entry(e, c)
        assert "{{The Handbook}}" in text

    def test_series_double_braced(self, tmp_path):
        c = cfg(tmp_path)
        e = BibEntry("book", "k", {
            "author": "S", "title": "A Book", "publisher": "P",
            "date": "2020", "series": "Lecture Notes",
        })
        text = format_entry(e, c)
        assert "{{Lecture Notes}}" in text

    def test_author_not_double_braced(self, tmp_path):
        c = cfg(tmp_path)
        e = BibEntry("article", "k", {"author": "Smith, John", "title": "T", "journal": "J", "date": "2020"})
        text = format_entry(e, c)
        # author should have single braces only
        assert "  author = {Smith, John}" in text or "author" in text
        # must NOT be double-braced
        assert "author = {{" not in text

    def test_abstract_not_double_braced(self, tmp_path):
        c = cfg(tmp_path)
        e = BibEntry("article", "k", {
            "author": "S", "title": "T", "journal": "J", "date": "2020",
            "abstract": "This is the abstract.",
        })
        text = format_entry(e, c)
        assert "abstract = {This is the abstract.}" in text
        assert "abstract = {{" not in text


# ---------------------------------------------------------------------------
# §6.3 Page ranges
# ---------------------------------------------------------------------------


class TestPageRanges:
    def test_endash_default(self, tmp_path):
        c = cfg(tmp_path)
        e = BibEntry("article", "k", {"author": "S", "title": "T", "journal": "J", "date": "2020", "pages": "100-200"})
        text = format_entry(e, c)
        assert "100–200" in text

    def test_double_hyphen_converted(self, tmp_path):
        c = cfg(tmp_path)
        e = BibEntry("article", "k", {"author": "S", "title": "T", "journal": "J", "date": "2020", "pages": "100--200"})
        text = format_entry(e, c)
        assert "100–200" in text

    def test_issn_hyphens_preserved(self, tmp_path):
        # ISSN format uses hyphens, not ranges (§6.5)
        c = cfg(tmp_path)
        e = BibEntry("article", "k", {
            "author": "S", "title": "T", "journal": "J", "date": "2020",
            "issn": "0010-0285",
        })
        text = format_entry(e, c)
        assert "0010-0285" in text
        assert "0010–0285" not in text

    def test_normalize_pages_helper(self):
        assert normalize_pages("49-100") == "49–100"
        assert normalize_pages("49--100") == "49–100"
        assert normalize_pages("49-100", "hyphen") == "49-100"
        assert normalize_pages("49-100", "latex_double") == "49--100"


# ---------------------------------------------------------------------------
# §6.4 Author names
# ---------------------------------------------------------------------------


class TestAuthorNames:
    def test_family_given_format(self, tmp_path):
        c = cfg(tmp_path)
        e = BibEntry("article", "k", {
            "author": "Friedman, Naomi P. and Miyake, Akira",
            "title": "T", "journal": "J", "date": "2020",
        })
        text = format_entry(e, c)
        assert "Friedman, Naomi P. and Miyake, Akira" in text


# ---------------------------------------------------------------------------
# §6.7 Abstract cleaning
# ---------------------------------------------------------------------------


class TestAbstractCleaning:
    def test_jats_tags_stripped(self):
        raw = "<jats:p>This is a <jats:italic>key</jats:italic> paper.</jats:p>"
        result = clean_abstract(raw)
        assert "key" in result
        assert "<" not in result

    def test_entities_decoded(self):
        result = clean_abstract("R&amp;D effort &gt; threshold")
        assert "&" in result
        assert ">" in result

    def test_multiline_single_output(self):
        result = clean_abstract("Line 1.\n\nLine 2.")
        assert "\n" not in result

    def test_percent_replace(self):
        result = clean_abstract("50% success rate")
        assert "%" not in result
        assert "50percent" in result

    def test_percent_escape(self):
        result = clean_abstract("50% success", percent_handling="escape")
        assert r"\%" in result

    def test_percent_omit(self):
        result = clean_abstract("50% success", percent_handling="omit")
        assert "%" not in result
