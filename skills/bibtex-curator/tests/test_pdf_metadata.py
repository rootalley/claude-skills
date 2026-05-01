"""Tests for PDF metadata extraction (§10.4)."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from bibtex_curator.pdf_metadata import (
    PDFExtractionResult,
    _clean_doi,
    _extract_doi_from_text,
    _extract_title_heuristic,
    extract_from_pdf,
)
from bibtex_curator.exceptions import PDFError

FIXTURES = Path(__file__).parent / "fixtures" / "pdfs"


# ---------------------------------------------------------------------------
# _clean_doi helper
# ---------------------------------------------------------------------------


class TestCleanDoi:
    def test_strips_trailing_period(self):
        assert _clean_doi("10.1037/test.") == "10.1037/test"

    def test_strips_trailing_comma(self):
        assert _clean_doi("10.1037/test,") == "10.1037/test"

    def test_strips_trailing_paren(self):
        assert _clean_doi("10.1037/test)") == "10.1037/test"

    def test_strips_trailing_multiple(self):
        assert _clean_doi("10.1037/test.,") == "10.1037/test"

    def test_clean_unchanged(self):
        assert _clean_doi("10.1037/dev0000075") == "10.1037/dev0000075"

    def test_strips_whitespace(self):
        assert _clean_doi("  10.1037/test  ") == "10.1037/test"


# ---------------------------------------------------------------------------
# _extract_doi_from_text
# ---------------------------------------------------------------------------


class TestExtractDoiFromText:
    def test_doi_url_form(self):
        text = "Available at https://doi.org/10.1037/0096-3445.137.2.201"
        assert _extract_doi_from_text(text) == "10.1037/0096-3445.137.2.201"

    def test_dx_doi_url(self):
        text = "See http://dx.doi.org/10.1016/j.cognition.2020.104271"
        assert _extract_doi_from_text(text) == "10.1016/j.cognition.2020.104271"

    def test_doi_label_colon(self):
        text = "DOI: 10.1037/dev0000075"
        assert _extract_doi_from_text(text) == "10.1037/dev0000075"

    def test_doi_label_no_colon(self):
        text = "DOI 10.1037/dev0000075"
        assert _extract_doi_from_text(text) == "10.1037/dev0000075"

    def test_doi_label_case_insensitive(self):
        text = "doi: 10.1037/dev0000075"
        assert _extract_doi_from_text(text) == "10.1037/dev0000075"

    def test_bare_doi(self):
        text = "10.1016/j.cognition.2020.104271 was published"
        assert _extract_doi_from_text(text) == "10.1016/j.cognition.2020.104271"

    def test_no_doi_returns_none(self):
        assert _extract_doi_from_text("No identifier here.") is None

    def test_doi_with_trailing_period_cleaned(self):
        text = "DOI: 10.1037/dev0000075."
        assert _extract_doi_from_text(text) == "10.1037/dev0000075"

    def test_prefers_url_form_first(self):
        text = "https://doi.org/10.1000/first DOI: 10.1000/second"
        doi = _extract_doi_from_text(text)
        assert doi == "10.1000/first"


# ---------------------------------------------------------------------------
# _extract_title_heuristic
# ---------------------------------------------------------------------------


class TestExtractTitleHeuristic:
    def test_finds_title_line(self):
        text = "Title of the Paper\nAuthor Name\nJournal Name, 2020"
        result = _extract_title_heuristic(text)
        assert result is not None
        assert "Title" in result

    def test_skips_all_caps(self):
        text = "JOURNAL OF COGNITIVE SCIENCE\nThe Real Title Here\nAuthor"
        result = _extract_title_heuristic(text)
        assert result == "The Real Title Here"

    def test_returns_none_for_empty(self):
        assert _extract_title_heuristic("") is None

    def test_skips_short_lines(self):
        text = "A B\nThis Is A Proper Title Line\nMore text"
        result = _extract_title_heuristic(text)
        assert result == "This Is A Proper Title Line"


# ---------------------------------------------------------------------------
# extract_from_pdf — integration with fixture PDFs
# ---------------------------------------------------------------------------


class TestExtractFromPdf:
    def test_doi_url_form_detected(self):
        result = extract_from_pdf(FIXTURES / "with_doi_url.pdf")
        assert result.doi == "10.1037/0096-3445.137.2.201"
        assert result.strategy == "text_scan"

    def test_doi_label_form_detected(self):
        result = extract_from_pdf(FIXTURES / "with_doi_label.pdf")
        assert result.doi == "10.1037/dev0000075"
        assert result.strategy == "text_scan"

    def test_doi_bare_form_detected(self):
        result = extract_from_pdf(FIXTURES / "with_doi_bare.pdf")
        assert result.doi == "10.1016/j.cognition.2020.104271"
        assert result.strategy == "text_scan"

    def test_no_doi_returns_title_hint(self):
        result = extract_from_pdf(FIXTURES / "no_doi_with_title.pdf")
        assert result.doi is None
        assert result.title_hint is not None
        assert result.strategy in ("title_heuristic", "failed")

    def test_empty_page_returns_none(self):
        result = extract_from_pdf(FIXTURES / "empty_page.pdf")
        assert result.doi is None

    def test_user_hint_doi_takes_priority(self):
        # Even with a PDF containing a different DOI, the hint wins.
        result = extract_from_pdf(
            FIXTURES / "with_doi_url.pdf",
            user_hint_doi="10.9999/override",
        )
        assert result.doi == "10.9999/override"
        assert result.strategy == "user_hint"

    def test_missing_pdf_raises(self):
        with pytest.raises(PDFError, match="Cannot open"):
            extract_from_pdf(Path("/nonexistent/paper.pdf"))

    def test_result_has_snippet(self):
        result = extract_from_pdf(FIXTURES / "with_doi_url.pdf")
        assert isinstance(result.raw_text_snippet, str)

    def test_user_hint_title_propagated(self):
        result = extract_from_pdf(
            FIXTURES / "no_doi_with_title.pdf",
            user_hint_title="My Explicit Title",
        )
        assert result.title_hint == "My Explicit Title"
