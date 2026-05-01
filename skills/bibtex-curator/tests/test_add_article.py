"""Integration tests: Mode A (PDF → Crossref → BibEntry) end-to-end."""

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
from bibtex_curator.orchestrator import PDFInput, add_entry

FIXTURES = Path(__file__).parent / "fixtures"
PDFS = FIXTURES / "pdfs"
CR = FIXTURES / "crossref_responses"


def cfg(tmp_path: Path, extra: str = "") -> object:
    p = tmp_path / "config.toml"
    p.write_text(f'dry_run_default = false\nsecondary_lookup = "never"\n{extra}', encoding="utf-8")
    c = load_config(p)
    return replace(c, cache_dir=tmp_path / "cache")


def load_cr(name: str) -> dict:
    return json.loads((CR / name).read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Happy path: PDF with DOI URL → Crossref → written BibEntry
# ---------------------------------------------------------------------------


class TestModeAHappyPath:
    @respx.mock
    def test_article_entry_written(self, tmp_path):
        doi = "10.1037/0096-3445.137.2.201"
        respx.get(f"https://api.crossref.org/works/{doi}").mock(
            return_value=httpx.Response(200, json=load_cr("journal_article.json"))
        )
        bib = tmp_path / "refs.bib"
        bib.write_text("", encoding="utf-8")
        result = add_entry(PDFInput(PDFS / "with_doi_url.pdf"), bib, config=cfg(tmp_path))
        assert result.written
        assert result.entry.entry_type == "article"

    @respx.mock
    def test_citation_key_is_doi_based(self, tmp_path):
        doi = "10.1037/0096-3445.137.2.201"
        respx.get(f"https://api.crossref.org/works/{doi}").mock(
            return_value=httpx.Response(200, json=load_cr("journal_article.json"))
        )
        bib = tmp_path / "refs.bib"
        bib.write_text("", encoding="utf-8")
        result = add_entry(PDFInput(PDFS / "with_doi_url.pdf"), bib, config=cfg(tmp_path))
        assert result.citation_key.startswith("doi_")
        assert "10.1037" in result.citation_key

    @respx.mock
    def test_bib_file_contains_entry(self, tmp_path):
        doi = "10.1037/0096-3445.137.2.201"
        respx.get(f"https://api.crossref.org/works/{doi}").mock(
            return_value=httpx.Response(200, json=load_cr("journal_article.json"))
        )
        bib = tmp_path / "refs.bib"
        bib.write_text("", encoding="utf-8")
        result = add_entry(PDFInput(PDFS / "with_doi_url.pdf"), bib, config=cfg(tmp_path))
        entries = parse_bib(bib)
        assert len(entries) == 1
        assert entries[0].fields.get("doi") == doi

    @respx.mock
    def test_title_is_apa_cased(self, tmp_path):
        doi = "10.1037/0096-3445.137.2.201"
        respx.get(f"https://api.crossref.org/works/{doi}").mock(
            return_value=httpx.Response(200, json=load_cr("journal_article.json"))
        )
        bib = tmp_path / "refs.bib"
        bib.write_text("", encoding="utf-8")
        result = add_entry(PDFInput(PDFS / "with_doi_url.pdf"), bib, config=cfg(tmp_path))
        title = result.entry.fields.get("title", "")
        assert title[0].isupper()

    @respx.mock
    def test_doi_label_pdf_works(self, tmp_path):
        # with_doi_label.pdf contains DOI: 10.1037/dev0000075 via text_scan
        doi = "10.1037/dev0000075"
        respx.get(f"https://api.crossref.org/works/{doi}").mock(
            return_value=httpx.Response(200, json=load_cr("journal_article.json"))
        )
        bib = tmp_path / "refs.bib"
        bib.write_text("", encoding="utf-8")
        result = add_entry(PDFInput(PDFS / "with_doi_label.pdf"), bib, config=cfg(tmp_path))
        assert result.entry.entry_type == "article"

    @respx.mock
    def test_hint_doi_overrides_extraction(self, tmp_path):
        doi = "10.1037/0096-3445.137.2.201"
        respx.get(f"https://api.crossref.org/works/{doi}").mock(
            return_value=httpx.Response(200, json=load_cr("journal_article.json"))
        )
        bib = tmp_path / "refs.bib"
        bib.write_text("", encoding="utf-8")
        result = add_entry(
            PDFInput(PDFS / "empty_page.pdf", user_hint_doi=doi), bib, config=cfg(tmp_path)
        )
        assert result.entry.fields.get("doi") == doi


# ---------------------------------------------------------------------------
# Error paths
# ---------------------------------------------------------------------------


class TestModeAErrors:
    def test_no_doi_in_pdf_raises_pdf_error(self, tmp_path):
        from bibtex_curator.exceptions import PDFError
        bib = tmp_path / "refs.bib"
        bib.write_text("", encoding="utf-8")
        with pytest.raises(PDFError, match="No DOI"):
            add_entry(PDFInput(PDFS / "no_doi_with_title.pdf"), bib, config=cfg(tmp_path))

    @respx.mock
    def test_crossref_404_raises_lookup_error(self, tmp_path):
        from bibtex_curator.exceptions import LookupError
        doi = "10.1037/0096-3445.137.2.201"
        respx.get(f"https://api.crossref.org/works/{doi}").mock(
            return_value=httpx.Response(404)
        )
        bib = tmp_path / "refs.bib"
        bib.write_text("", encoding="utf-8")
        with pytest.raises(LookupError):
            add_entry(PDFInput(PDFS / "with_doi_url.pdf"), bib, config=cfg(tmp_path))

    def test_nonexistent_pdf_raises_pdf_error(self, tmp_path):
        from bibtex_curator.exceptions import PDFError
        bib = tmp_path / "refs.bib"
        bib.write_text("", encoding="utf-8")
        with pytest.raises(PDFError):
            add_entry(
                PDFInput(PDFS / "nonexistent.pdf"),
                bib,
                config=cfg(tmp_path),
            )
