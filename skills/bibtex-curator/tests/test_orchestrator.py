"""Tests for the add_entry() orchestrator (§12)."""

import json
import sys
import tempfile
import os
from dataclasses import replace
from pathlib import Path

import pytest
import respx
import httpx

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from bibtex_curator.bib_io import BibEntry, parse_bib
from bibtex_curator.config import load_config
from bibtex_curator.orchestrator import (
    AddEntryResult,
    BibSnippetInput,
    CitationInput,
    PDFInput,
    ValidationReport,
    _add_placeholders,
    _apply_title_casing,
    _check_missing_fields,
    add_entry,
    validate_bib,
)

FIXTURES = Path(__file__).parent / "fixtures"
CR_FIXTURES = FIXTURES / "crossref_responses"


def cfg(tmp_path: Path, content: str = "") -> object:
    p = tmp_path / "config.toml"
    p.write_text(content, encoding="utf-8")
    c = load_config(p)
    return replace(c, cache_dir=tmp_path / "cache")


def load_cr_fixture(name: str) -> dict:
    return json.loads((CR_FIXTURES / name).read_text(encoding="utf-8"))


def empty_bib(tmp_path: Path) -> Path:
    p = tmp_path / "refs.bib"
    p.write_text("", encoding="utf-8")
    return p


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


class TestAddPlaceholders:
    def test_missing_required_field_added(self, tmp_path):
        c = cfg(tmp_path)
        entry = BibEntry(
            entry_type="article",
            key="k1",
            fields={"author": "Smith, John", "title": "Foo", "date": "2020"},
        )
        result, warnings = _add_placeholders(entry, c)
        # placeholder_style "todo" writes "TODO" as the field text
        assert result.fields.get("journal") == "TODO"
        assert result.fields.get("volume") == "TODO"
        assert any("journal" in w for w in warnings)

    def test_present_fields_not_overwritten(self, tmp_path):
        c = cfg(tmp_path)
        entry = BibEntry(
            entry_type="article",
            key="k1",
            fields={
                "author": "Smith, John",
                "title": "Foo",
                "journal": "Nature",
                "date": "2020",
                "volume": "5",
            },
        )
        result, warnings = _add_placeholders(entry, c)
        assert result.fields["journal"] == "Nature"
        assert result.fields["volume"] == "5"
        assert not warnings

    def test_misc_only_title_required(self, tmp_path):
        c = cfg(tmp_path)
        entry = BibEntry(
            entry_type="misc",
            key="k1",
            fields={"title": "Something"},
        )
        _, warnings = _add_placeholders(entry, c)
        assert warnings == []


class TestCheckMissingFields:
    def test_article_missing_volume(self):
        entry = BibEntry(
            entry_type="article",
            key="k",
            fields={
                "author": "A",
                "title": "T",
                "journal": "J",
                "date": "2020",
            },
        )
        missing = _check_missing_fields(entry)
        assert "volume" in missing

    def test_no_missing(self):
        entry = BibEntry(
            entry_type="misc",
            key="k",
            fields={"title": "T"},
        )
        assert _check_missing_fields(entry) == []


class TestApplyTitleCasing:
    def test_apply_mode_cases_title(self, tmp_path):
        c = cfg(tmp_path, 'title_case = "apply"\n')
        entry = BibEntry(
            entry_type="article",
            key="k",
            fields={"title": "the unity and diversity"},
        )
        result = _apply_title_casing(entry, c)
        assert result.fields["title"][0].isupper()

    def test_preserve_mode_unchanged(self, tmp_path):
        c = cfg(tmp_path, 'title_case = "preserve_input"\n')
        entry = BibEntry(
            entry_type="article",
            key="k",
            fields={"title": "lowercase title"},
        )
        result = _apply_title_casing(entry, c)
        assert result.fields["title"] == "lowercase title"


# ---------------------------------------------------------------------------
# add_entry — Mode B (snippet)
# ---------------------------------------------------------------------------


class TestAddEntryModeB:
    @respx.mock
    def test_snippet_without_doi_uses_snippet_as_is(self, tmp_path):
        c = cfg(tmp_path, 'dry_run_default = false\nsecondary_lookup = "never"\n')
        bib = empty_bib(tmp_path)
        snippet = (
            "@misc{mykey,\n"
            "  author = {Smith, John},\n"
            "  title = {A Miscellaneous Work},\n"
            "}\n"
        )
        result = add_entry(BibSnippetInput(snippet), bib, config=c)
        assert result.entry.fields.get("title") is not None
        assert result.sources_used == ["snippet"]

    @respx.mock
    def test_snippet_with_doi_enriches_from_crossref(self, tmp_path):
        c = cfg(tmp_path, 'dry_run_default = false\nsecondary_lookup = "never"\n')
        bib = empty_bib(tmp_path)
        doi = "10.1037/0096-3445.137.2.201"
        fixture = load_cr_fixture("journal_article.json")
        respx.get(f"https://api.crossref.org/works/{doi}").mock(
            return_value=httpx.Response(200, json=fixture)
        )
        snippet = f"@article{{k1,\n  doi = {{{doi}}},\n  title = {{Old Title}},\n}}\n"
        result = add_entry(BibSnippetInput(snippet), bib, config=c)
        # Crossref title wins over snippet title
        assert "Unity" in result.entry.fields.get("title", "")
        assert "crossref" in result.sources_used

    @respx.mock
    def test_snippet_abstract_preserved_when_crossref_has_none(self, tmp_path):
        c = cfg(tmp_path, 'dry_run_default = false\nsecondary_lookup = "never"\n')
        bib = empty_bib(tmp_path)
        doi = "10.1037/0096-3445.137.2.201"
        fixture = load_cr_fixture("journal_article.json")
        # Return fixture without abstract so Crossref provides none
        msg = {k: v for k, v in fixture["message"].items() if k != "abstract"}
        respx.get(f"https://api.crossref.org/works/{doi}").mock(
            return_value=httpx.Response(200, json={"status": "ok", "message": msg})
        )
        snippet_abstract = "Publisher-supplied abstract text."
        snippet = (
            f"@article{{k1,\n"
            f"  doi = {{{doi}}},\n"
            f"  abstract = {{{snippet_abstract}}},\n"
            f"}}\n"
        )
        result = add_entry(BibSnippetInput(snippet), bib, config=c)
        assert result.entry.fields.get("abstract") == snippet_abstract

    @respx.mock
    def test_snippet_abstract_preserved_over_crossref_abstract(self, tmp_path):
        c = cfg(tmp_path, 'dry_run_default = false\nsecondary_lookup = "never"\n')
        bib = empty_bib(tmp_path)
        doi = "10.1037/0096-3445.137.2.201"
        fixture = load_cr_fixture("journal_article.json")
        respx.get(f"https://api.crossref.org/works/{doi}").mock(
            return_value=httpx.Response(200, json=fixture)
        )
        snippet_abstract = "Publisher-supplied abstract text."
        snippet = (
            f"@article{{k1,\n"
            f"  doi = {{{doi}}},\n"
            f"  abstract = {{{snippet_abstract}}},\n"
            f"}}\n"
        )
        result = add_entry(BibSnippetInput(snippet), bib, config=c)
        # Snippet abstract must win over Crossref abstract
        assert result.entry.fields.get("abstract") == snippet_abstract

    @respx.mock
    def test_snippet_written_to_bib(self, tmp_path):
        c = cfg(tmp_path, 'dry_run_default = false\nsecondary_lookup = "never"\n')
        bib = empty_bib(tmp_path)
        snippet = (
            "@misc{writtenkey,\n"
            "  title = {Written Work},\n"
            "}\n"
        )
        result = add_entry(BibSnippetInput(snippet), bib, config=c)
        assert result.written
        entries = parse_bib(bib)
        assert len(entries) == 1

    def test_dry_run_does_not_write(self, tmp_path):
        c = cfg(tmp_path, 'secondary_lookup = "never"\n')
        bib = empty_bib(tmp_path)
        snippet = "@misc{k1,\n  title = {Test},\n}\n"
        result = add_entry(BibSnippetInput(snippet), bib, config=c, dry_run=True)
        assert not result.written
        assert bib.read_text() == ""

    def test_empty_snippet_raises_bib_file_error(self, tmp_path):
        from bibtex_curator.exceptions import BibFileError
        c = cfg(tmp_path, 'secondary_lookup = "never"\n')
        bib = empty_bib(tmp_path)
        with pytest.raises(BibFileError):
            add_entry(BibSnippetInput(""), bib, config=c)


# ---------------------------------------------------------------------------
# add_entry — Mode A (PDF)
# ---------------------------------------------------------------------------


class TestAddEntryModeA:
    @respx.mock
    def test_pdf_with_doi_url_fetches_crossref(self, tmp_path):
        c = cfg(tmp_path, 'dry_run_default = false\nsecondary_lookup = "never"\n')
        bib = empty_bib(tmp_path)
        doi = "10.1037/0096-3445.137.2.201"
        fixture = load_cr_fixture("journal_article.json")
        respx.get(f"https://api.crossref.org/works/{doi}").mock(
            return_value=httpx.Response(200, json=fixture)
        )
        pdf = FIXTURES / "pdfs" / "with_doi_url.pdf"
        result = add_entry(PDFInput(pdf), bib, config=c)
        assert "crossref" in " ".join(result.sources_used)
        assert result.entry.entry_type == "article"

    def test_pdf_with_no_doi_raises_pdf_error(self, tmp_path):
        from bibtex_curator.exceptions import PDFError
        c = cfg(tmp_path, 'secondary_lookup = "never"\n')
        bib = empty_bib(tmp_path)
        pdf = FIXTURES / "pdfs" / "no_doi_with_title.pdf"
        with pytest.raises(PDFError, match="No DOI"):
            add_entry(PDFInput(pdf), bib, config=c)

    @respx.mock
    def test_pdf_hint_doi_overrides_extraction(self, tmp_path):
        c = cfg(tmp_path, 'dry_run_default = false\nsecondary_lookup = "never"\n')
        bib = empty_bib(tmp_path)
        doi = "10.1037/0096-3445.137.2.201"
        fixture = load_cr_fixture("journal_article.json")
        respx.get(f"https://api.crossref.org/works/{doi}").mock(
            return_value=httpx.Response(200, json=fixture)
        )
        pdf = FIXTURES / "pdfs" / "empty_page.pdf"
        result = add_entry(PDFInput(pdf, user_hint_doi=doi), bib, config=c)
        assert result.entry.fields.get("doi") == doi


# ---------------------------------------------------------------------------
# add_entry — consistency and duplicate handling
# ---------------------------------------------------------------------------


class TestAddEntryConsistency:
    @respx.mock
    def test_consistency_conflict_becomes_warning(self, tmp_path):
        c = cfg(tmp_path, 'dry_run_default = false\nsecondary_lookup = "never"\n')
        bib = tmp_path / "refs.bib"
        # Write existing entry with "cognitive psychology" (lowercase)
        bib.write_text(
            "@article{existing,\n"
            "  author  = {Smith, J.},\n"
            "  title   = {Other},\n"
            "  journal = {cognitive psychology},\n"
            "  date    = {2019},\n"
            "  volume  = {1},\n"
            "}\n",
            encoding="utf-8",
        )
        doi = "10.1037/0096-3445.137.2.201"
        fixture = load_cr_fixture("journal_article.json")
        respx.get(f"https://api.crossref.org/works/{doi}").mock(
            return_value=httpx.Response(200, json=fixture)
        )
        snippet = f"@article{{k,\n  doi = {{{doi}}},\n}}\n"
        result = add_entry(BibSnippetInput(snippet), bib, config=c)
        # Crossref says "Cognitive Psychology"; bib has "cognitive psychology"
        assert any("journal_name" in w or "Consistency" in w for w in result.warnings)

    def test_duplicate_doi_raises_duplicate_error(self, tmp_path):
        from bibtex_curator.exceptions import DuplicateError
        c = cfg(tmp_path, 'secondary_lookup = "never"\n')
        doi = "10.1037/0096-3445.137.2.201"
        bib = tmp_path / "refs.bib"
        bib.write_text(
            f"@article{{existing,\n"
            f"  author  = {{Smith, J.}},\n"
            f"  title   = {{T}},\n"
            f"  journal = {{J}},\n"
            f"  date    = {{2020}},\n"
            f"  volume  = {{1}},\n"
            f"  doi     = {{{doi}}},\n"
            f"}}\n",
            encoding="utf-8",
        )
        snippet = f"@article{{newkey,\n  doi = {{{doi}}},\n}}\n"
        with pytest.raises(DuplicateError):
            add_entry(BibSnippetInput(snippet), bib, config=c)


# ---------------------------------------------------------------------------
# add_entry — result structure
# ---------------------------------------------------------------------------


class TestAddEntryResult:
    def test_result_has_citation_key(self, tmp_path):
        c = cfg(tmp_path, 'secondary_lookup = "never"\n')
        bib = empty_bib(tmp_path)
        snippet = "@misc{k1,\n  title = {Test},\n}\n"
        result = add_entry(BibSnippetInput(snippet), bib, config=c, dry_run=True)
        assert result.citation_key
        assert isinstance(result.citation_key, str)

    def test_result_bib_path(self, tmp_path):
        c = cfg(tmp_path, 'secondary_lookup = "never"\n')
        bib = empty_bib(tmp_path)
        snippet = "@misc{k1,\n  title = {Test},\n}\n"
        result = add_entry(BibSnippetInput(snippet), bib, config=c, dry_run=True)
        assert result.bib_path == bib

    def test_sources_used_populated(self, tmp_path):
        c = cfg(tmp_path, 'secondary_lookup = "never"\n')
        bib = empty_bib(tmp_path)
        snippet = "@misc{k1,\n  title = {Test},\n}\n"
        result = add_entry(BibSnippetInput(snippet), bib, config=c, dry_run=True)
        assert "snippet" in result.sources_used

    def test_warnings_is_list(self, tmp_path):
        c = cfg(tmp_path, 'secondary_lookup = "never"\n')
        bib = empty_bib(tmp_path)
        snippet = "@misc{k1,\n  title = {Test},\n}\n"
        result = add_entry(BibSnippetInput(snippet), bib, config=c, dry_run=True)
        assert isinstance(result.warnings, list)

    def test_file_field_present_in_dry_run_when_pdf_provided(self, tmp_path):
        c = cfg(tmp_path, 'secondary_lookup = "never"\n')
        bib = empty_bib(tmp_path)
        pdf = FIXTURES / "pdfs" / "empty_page.pdf"
        snippet = "@misc{k1,\n  title = {Test},\n}\n"
        result = add_entry(BibSnippetInput(snippet, pdf_path=pdf), bib, config=c, dry_run=True)
        assert "file" in result.entry.fields
        file_val = result.entry.fields["file"]
        assert file_val.endswith(":PDF")
        assert file_val.startswith(":")

    def test_file_field_absent_without_pdf(self, tmp_path):
        c = cfg(tmp_path, 'secondary_lookup = "never"\n')
        bib = empty_bib(tmp_path)
        snippet = "@misc{k1,\n  title = {Test},\n}\n"
        result = add_entry(BibSnippetInput(snippet), bib, config=c, dry_run=True)
        assert "file" not in result.entry.fields


# ---------------------------------------------------------------------------
# validate_bib (stub)
# ---------------------------------------------------------------------------


class TestValidateBib:
    def test_returns_validation_report(self, tmp_path):
        bib = FIXTURES / "bib_files" / "simple.bib"
        c = cfg(tmp_path)
        report = validate_bib(bib, config=c)
        assert isinstance(report, ValidationReport)
        assert report.bib_path == bib

    def test_checked_count(self, tmp_path):
        bib = FIXTURES / "bib_files" / "simple.bib"
        c = cfg(tmp_path)
        report = validate_bib(bib, config=c)
        assert report.checked == 2

    def test_empty_bib_no_issues(self, tmp_path):
        bib = FIXTURES / "bib_files" / "empty.bib"
        c = cfg(tmp_path)
        report = validate_bib(bib, config=c)
        assert report.checked == 0
        assert report.issues == []
