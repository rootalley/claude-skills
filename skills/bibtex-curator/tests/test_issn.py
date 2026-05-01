"""Tests for ISSN handling: validation, scraping, and resolution chain (§9.2, §10.3)."""

import sys
from pathlib import Path

import pytest
import respx
import httpx

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from bibtex_curator.bib_io import BibEntry
from bibtex_curator.consistency import build_index
from bibtex_curator.issn import (
    _parse_issn_org_html,
    is_valid_issn_format,
    resolve_issn,
    scrape_issn_org,
)


# ---------------------------------------------------------------------------
# is_valid_issn_format
# ---------------------------------------------------------------------------


class TestIsValidIssnFormat:
    def test_valid_print(self):
        assert is_valid_issn_format("0028-0836")

    def test_valid_with_x(self):
        assert is_valid_issn_format("0378-216X")

    def test_valid_with_lowercase_x(self):
        assert is_valid_issn_format("0378-216x")

    def test_missing_hyphen(self):
        assert not is_valid_issn_format("00280836")

    def test_too_short(self):
        assert not is_valid_issn_format("028-0836")

    def test_letters_in_number(self):
        assert not is_valid_issn_format("ABCD-0836")

    def test_empty(self):
        assert not is_valid_issn_format("")

    def test_strips_whitespace(self):
        assert is_valid_issn_format("  0028-0836  ")


# ---------------------------------------------------------------------------
# _parse_issn_org_html
# ---------------------------------------------------------------------------


class TestParseIssnOrgHtml:
    def test_print_issn_extracted(self):
        html = '<p>Print ISSN: 0028-0836</p>'
        result = _parse_issn_org_html(html)
        assert result.get("print_issn") == "0028-0836"

    def test_online_issn_extracted(self):
        html = '<p>Online ISSN: 1476-4687</p>'
        result = _parse_issn_org_html(html)
        assert result.get("online_issn") == "1476-4687"

    def test_eissn_variant(self):
        html = '<p>e-ISSN 1476-4687</p>'
        result = _parse_issn_org_html(html)
        assert result.get("online_issn") == "1476-4687"

    def test_issn_l_treated_as_print(self):
        html = '<p>ISSN-L: 0028-0836</p>'
        result = _parse_issn_org_html(html)
        assert result.get("print_issn") == "0028-0836"

    def test_both_issns_extracted(self):
        html = '<p>Print ISSN: 0028-0836</p><p>Online ISSN: 1476-4687</p>'
        result = _parse_issn_org_html(html)
        assert result.get("print_issn") == "0028-0836"
        assert result.get("online_issn") == "1476-4687"

    def test_empty_html_returns_empty(self):
        assert _parse_issn_org_html("") == {}

    def test_no_issn_in_html_returns_empty(self):
        assert _parse_issn_org_html("<html><body>No ISSN here</body></html>") == {}


# ---------------------------------------------------------------------------
# scrape_issn_org (mocked HTTP)
# ---------------------------------------------------------------------------


class TestScrapeIssnOrg:
    @respx.mock
    def test_successful_scrape(self):
        issn = "0028-0836"
        html = "<p>Print ISSN: 0028-0836</p><p>Online ISSN: 1476-4687</p>"
        respx.get(f"https://portal.issn.org/resource/ISSN/{issn}").mock(
            return_value=httpx.Response(200, text=html)
        )
        result = scrape_issn_org(issn)
        assert result.get("print_issn") == "0028-0836"
        assert result.get("online_issn") == "1476-4687"

    @respx.mock
    def test_404_returns_empty(self):
        issn = "0000-0000"
        respx.get(f"https://portal.issn.org/resource/ISSN/{issn}").mock(
            return_value=httpx.Response(404)
        )
        assert scrape_issn_org(issn) == {}

    @respx.mock
    def test_network_error_returns_empty(self):
        issn = "0028-0836"
        respx.get(f"https://portal.issn.org/resource/ISSN/{issn}").mock(
            side_effect=httpx.ConnectError("timeout")
        )
        assert scrape_issn_org(issn) == {}


# ---------------------------------------------------------------------------
# resolve_issn — lookup chain (§9.2)
# ---------------------------------------------------------------------------


class TestResolveIssn:
    def _make_entry(self, key: str, journal: str, issn: str) -> BibEntry:
        return BibEntry(
            entry_type="article",
            key=key,
            fields={"journal": journal, "issn": issn},
        )

    def test_bib_wins_over_crossref(self):
        entry = self._make_entry("a1", "Nature", "0028-0836")
        idx = build_index([entry])
        result = resolve_issn("Nature", crossref_issn="1476-4687", index=idx)
        assert result == "0028-0836"

    def test_crossref_used_when_no_bib_entry(self):
        idx = build_index([])
        result = resolve_issn("Nature", crossref_issn="0028-0836", index=idx)
        assert result == "0028-0836"

    def test_crossref_used_when_no_index(self):
        result = resolve_issn("Nature", crossref_issn="0028-0836")
        assert result == "0028-0836"

    def test_empty_when_nothing_available(self):
        idx = build_index([])
        result = resolve_issn("Nature", crossref_issn="", index=idx)
        assert result == ""

    @respx.mock
    def test_scrape_enriches_when_crossref_has_issn(self):
        issn = "0028-0836"
        html = "<p>Print ISSN: 0028-0836</p><p>Online ISSN: 1476-4687</p>"
        respx.get(f"https://portal.issn.org/resource/ISSN/{issn}").mock(
            return_value=httpx.Response(200, text=html)
        )
        result = resolve_issn("Nature", crossref_issn=issn, scrape=True)
        # Scrape returns print_issn, which matches — either value acceptable
        assert result in ("0028-0836", "1476-4687")

    @respx.mock
    def test_scrape_failure_falls_back_to_crossref(self):
        issn = "0028-0836"
        respx.get(f"https://portal.issn.org/resource/ISSN/{issn}").mock(
            return_value=httpx.Response(500)
        )
        result = resolve_issn("Nature", crossref_issn=issn, scrape=True)
        assert result == "0028-0836"

    def test_no_scrape_when_crossref_empty(self):
        # scrape=True but no crossref_issn — should not attempt scrape, return ""
        result = resolve_issn("Nature", crossref_issn="", scrape=True)
        assert result == ""

    def test_bib_case_insensitive(self):
        entry = self._make_entry("a1", "Cognitive Psychology", "0010-0285")
        idx = build_index([entry])
        result = resolve_issn("cognitive psychology", crossref_issn="9999-9999", index=idx)
        assert result == "0010-0285"
