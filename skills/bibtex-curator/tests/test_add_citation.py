"""Integration tests: Mode C (CitationInput → Crossref title search) end-to-end."""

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
from bibtex_curator.orchestrator import CitationInput, add_entry

FIXTURES = Path(__file__).parent / "fixtures"
CR = FIXTURES / "crossref_responses"


def cfg(tmp_path: Path, extra: str = "") -> object:
    p = tmp_path / "config.toml"
    p.write_text(f'dry_run_default = false\nsecondary_lookup = "never"\n{extra}', encoding="utf-8")
    c = load_config(p)
    return replace(c, cache_dir=tmp_path / "cache")


def load_cr(name: str) -> dict:
    return json.loads((CR / name).read_text(encoding="utf-8"))


def _cr_search_response(item: dict) -> dict:
    """Wrap a single Crossref message in a search-result list envelope."""
    return {
        "status": "ok",
        "message-type": "work-list",
        "message": {
            "total-results": 1,
            "items": [item],
        },
    }


# ---------------------------------------------------------------------------
# Happy path
# ---------------------------------------------------------------------------


class TestModeCHappyPath:
    @respx.mock
    def test_top_result_used(self, tmp_path):
        item = load_cr("journal_article.json")["message"]
        search_resp = _cr_search_response(item)
        respx.get("https://api.crossref.org/works").mock(
            return_value=httpx.Response(200, json=search_resp)
        )
        bib = tmp_path / "refs.bib"
        bib.write_text("", encoding="utf-8")
        result = add_entry(
            CitationInput(title="Unity and Diversity of Executive Functions"),
            bib,
            config=cfg(tmp_path),
        )
        assert result.entry.entry_type == "article"
        assert "Unity" in result.entry.fields.get("title", "")

    @respx.mock
    def test_author_and_year_hint(self, tmp_path):
        item = load_cr("journal_article.json")["message"]
        search_resp = _cr_search_response(item)
        respx.get("https://api.crossref.org/works").mock(
            return_value=httpx.Response(200, json=search_resp)
        )
        bib = tmp_path / "refs.bib"
        bib.write_text("", encoding="utf-8")
        result = add_entry(
            CitationInput(title="Executive Functions", author="Miyake", year=2000),
            bib,
            config=cfg(tmp_path),
        )
        assert result.sources_used == ["crossref_title_search"]

    @respx.mock
    def test_entry_written_to_bib(self, tmp_path):
        item = load_cr("journal_article.json")["message"]
        search_resp = _cr_search_response(item)
        respx.get("https://api.crossref.org/works").mock(
            return_value=httpx.Response(200, json=search_resp)
        )
        bib = tmp_path / "refs.bib"
        bib.write_text("", encoding="utf-8")
        result = add_entry(
            CitationInput(title="Executive Functions"),
            bib,
            config=cfg(tmp_path),
        )
        assert result.written
        entries = parse_bib(bib)
        assert len(entries) == 1


# ---------------------------------------------------------------------------
# Error paths
# ---------------------------------------------------------------------------


class TestModeCErrors:
    @respx.mock
    def test_no_results_raises_lookup_error(self, tmp_path):
        from bibtex_curator.exceptions import LookupError
        empty_resp = {"status": "ok", "message-type": "work-list",
                      "message": {"total-results": 0, "items": []}}
        respx.get("https://api.crossref.org/works").mock(
            return_value=httpx.Response(200, json=empty_resp)
        )
        bib = tmp_path / "refs.bib"
        bib.write_text("", encoding="utf-8")
        with pytest.raises(LookupError):
            add_entry(CitationInput(title="Completely Unknown Title XYZ"), bib, config=cfg(tmp_path))

    def test_no_hints_raises_lookup_error(self, tmp_path):
        from bibtex_curator.exceptions import LookupError
        bib = tmp_path / "refs.bib"
        bib.write_text("", encoding="utf-8")
        with pytest.raises(LookupError):
            add_entry(CitationInput(), bib, config=cfg(tmp_path))
