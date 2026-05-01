"""Integration tests: Mode B (BibTeX snippet) end-to-end."""

import json
import sys
from dataclasses import replace
from pathlib import Path

import pytest
import respx
import httpx

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from bibtex_curator.bib_io import parse_bib
from bibtex_curator.config import load_config
from bibtex_curator.orchestrator import BibSnippetInput, add_entry

FIXTURES = Path(__file__).parent / "fixtures"
CR = FIXTURES / "crossref_responses"
SNIPPETS = FIXTURES / "snippets"


def cfg(tmp_path: Path, extra: str = "") -> object:
    p = tmp_path / "config.toml"
    p.write_text(f'dry_run_default = false\nsecondary_lookup = "never"\n{extra}', encoding="utf-8")
    c = load_config(p)
    return replace(c, cache_dir=tmp_path / "cache")


def load_cr(name: str) -> dict:
    return json.loads((CR / name).read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Snippet without DOI
# ---------------------------------------------------------------------------


class TestSnippetNoDoi:
    def test_snippet_parsed_and_written(self, tmp_path):
        bib = tmp_path / "refs.bib"
        bib.write_text("", encoding="utf-8")
        snippet = (
            "@article{diamond2013,\n"
            "  author  = {Diamond, Adele},\n"
            "  title   = {executive functions},\n"
            "  journal = {Annual Review of Psychology},\n"
            "  year    = {2013},\n"
            "  volume  = {64},\n"
            "}\n"
        )
        result = add_entry(BibSnippetInput(snippet), bib, config=cfg(tmp_path))
        assert result.written
        assert result.sources_used == ["snippet"]

    def test_title_gets_apa_casing(self, tmp_path):
        bib = tmp_path / "refs.bib"
        bib.write_text("", encoding="utf-8")
        snippet = "@misc{k,\n  title = {the quick brown fox},\n}\n"
        result = add_entry(BibSnippetInput(snippet), bib, config=cfg(tmp_path))
        assert result.entry.fields["title"][0].isupper()

    def test_pages_en_dash(self, tmp_path):
        bib = tmp_path / "refs.bib"
        bib.write_text("", encoding="utf-8")
        snippet = (
            "@article{k,\n"
            "  author  = {A, B},\n"
            "  title   = {T},\n"
            "  journal = {J},\n"
            "  date    = {2020},\n"
            "  volume  = {1},\n"
            "  pages   = {1--30},\n"
            "}\n"
        )
        result = add_entry(BibSnippetInput(snippet), bib, config=cfg(tmp_path))
        # Range separator is applied at format time, not stored in BibEntry.fields
        from bibtex_curator.bib_io import format_entry
        c = cfg(tmp_path)
        formatted = format_entry(result.entry, c)
        assert "–" in formatted

    def test_publisher_export_fixture(self, tmp_path):
        bib = tmp_path / "refs.bib"
        bib.write_text("", encoding="utf-8")
        snippet_text = (SNIPPETS / "publisher_export.bib").read_text(encoding="utf-8")
        result = add_entry(BibSnippetInput(snippet_text), bib, config=cfg(tmp_path))
        # Snippet had a DOI so crossref lookup would be attempted — but we test without mock
        # by using a snippet that produces a usable entry regardless
        assert result.entry.fields.get("author") is not None


# ---------------------------------------------------------------------------
# Snippet with DOI → Crossref enrichment
# ---------------------------------------------------------------------------


class TestSnippetWithDoi:
    @respx.mock
    def test_crossref_title_wins_over_snippet(self, tmp_path):
        doi = "10.1037/0096-3445.137.2.201"
        respx.get(f"https://api.crossref.org/works/{doi}").mock(
            return_value=httpx.Response(200, json=load_cr("journal_article.json"))
        )
        bib = tmp_path / "refs.bib"
        bib.write_text("", encoding="utf-8")
        snippet = f"@article{{s1,\n  doi = {{{doi}}},\n  title = {{Wrong Title}},\n}}\n"
        result = add_entry(BibSnippetInput(snippet), bib, config=cfg(tmp_path))
        assert "Unity" in result.entry.fields.get("title", "")

    @respx.mock
    def test_key_derived_from_doi(self, tmp_path):
        doi = "10.1037/0096-3445.137.2.201"
        respx.get(f"https://api.crossref.org/works/{doi}").mock(
            return_value=httpx.Response(200, json=load_cr("journal_article.json"))
        )
        bib = tmp_path / "refs.bib"
        bib.write_text("", encoding="utf-8")
        snippet = f"@article{{s1,\n  doi = {{{doi}}},\n}}\n"
        result = add_entry(BibSnippetInput(snippet), bib, config=cfg(tmp_path))
        assert result.citation_key == f"doi_{doi.replace('/', '_')}"

    @respx.mock
    def test_snippet_fields_not_in_crossref_are_kept(self, tmp_path):
        doi = "10.1037/0096-3445.137.2.201"
        respx.get(f"https://api.crossref.org/works/{doi}").mock(
            return_value=httpx.Response(200, json=load_cr("journal_article.json"))
        )
        bib = tmp_path / "refs.bib"
        bib.write_text("", encoding="utf-8")
        snippet = (
            f"@article{{s1,\n"
            f"  doi = {{{doi}}},\n"
            f"  keywords = {{my-custom-tag}},\n"
            f"}}\n"
        )
        result = add_entry(BibSnippetInput(snippet), bib, config=cfg(tmp_path))
        assert result.entry.fields.get("keywords") == "my-custom-tag"


# ---------------------------------------------------------------------------
# Error paths
# ---------------------------------------------------------------------------


class TestSnippetErrors:
    def test_empty_snippet_raises(self, tmp_path):
        from bibtex_curator.exceptions import BibFileError
        bib = tmp_path / "refs.bib"
        bib.write_text("", encoding="utf-8")
        with pytest.raises(BibFileError):
            add_entry(BibSnippetInput(""), bib, config=cfg(tmp_path))

    def test_malformed_snippet_raises(self, tmp_path):
        from bibtex_curator.exceptions import BibFileError
        bib = tmp_path / "refs.bib"
        bib.write_text("", encoding="utf-8")
        with pytest.raises(BibFileError):
            add_entry(BibSnippetInput("not a bib entry at all"), bib, config=cfg(tmp_path))

    def test_dry_run_does_not_write(self, tmp_path):
        bib = tmp_path / "refs.bib"
        bib.write_text("", encoding="utf-8")
        snippet = "@misc{k,\n  title = {Test},\n}\n"
        result = add_entry(BibSnippetInput(snippet), bib, config=cfg(tmp_path), dry_run=True)
        assert not result.written
        assert bib.read_text() == ""
