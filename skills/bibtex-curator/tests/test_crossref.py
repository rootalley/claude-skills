"""Tests for Crossref client: response parsing, caching, polite pool (§10.1)."""

import json
import sys
import time
from pathlib import Path

import pytest
import respx
import httpx

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from bibtex_curator.config import load_config
from bibtex_curator.crossref import (
    _format_issn,
    _parse_date_parts,
    fetch_entry,
    lookup_doi,
    parse_crossref_response,
)
from bibtex_curator.exceptions import LookupError

FIXTURES = Path(__file__).parent / "fixtures" / "crossref_responses"


def cfg(tmp_path: Path, content: str = "") -> object:
    p = tmp_path / "config.toml"
    p.write_text(content, encoding="utf-8")
    c = load_config(p)
    # Override cache_dir to a temp dir so tests don't pollute ~/.cache
    from dataclasses import replace
    return replace(c, cache_dir=tmp_path / "cache")


def load_fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# _parse_date_parts
# ---------------------------------------------------------------------------


class TestParseDateParts:
    def test_year_only(self):
        assert _parse_date_parts([[2020]]) == "2020"

    def test_year_month(self):
        assert _parse_date_parts([[2019, 1]]) == "2019-01"

    def test_full_date(self):
        assert _parse_date_parts([[2019, 1, 15]]) == "2019-01-15"

    def test_empty_returns_empty(self):
        assert _parse_date_parts([]) == ""

    def test_inner_empty(self):
        assert _parse_date_parts([[]]) == ""

    def test_month_zero_padded(self):
        assert _parse_date_parts([[2020, 3]]) == "2020-03"


# ---------------------------------------------------------------------------
# parse_crossref_response — journal article
# ---------------------------------------------------------------------------


class TestParseJournalArticle:
    def setup_method(self):
        self._data = load_fixture("journal_article.json")

    def test_entry_type(self, tmp_path):
        c = cfg(tmp_path)
        entry = parse_crossref_response(self._data, c)
        assert entry.entry_type == "article"

    def test_key_from_doi(self, tmp_path):
        c = cfg(tmp_path)
        entry = parse_crossref_response(self._data, c)
        assert entry.key == "doi_10.1037_0096-3445.137.2.201"

    def test_title_extracted(self, tmp_path):
        c = cfg(tmp_path)
        entry = parse_crossref_response(self._data, c)
        assert "Unity and Diversity" in entry.fields["title"]

    def test_authors_formatted(self, tmp_path):
        c = cfg(tmp_path)
        entry = parse_crossref_response(self._data, c)
        assert "Miyake, Akira" in entry.fields["author"]
        assert " and " in entry.fields["author"]

    def test_journal_extracted(self, tmp_path):
        c = cfg(tmp_path)
        entry = parse_crossref_response(self._data, c)
        assert entry.fields["journal"] == "Cognitive Psychology"

    def test_date_extracted(self, tmp_path):
        c = cfg(tmp_path)
        entry = parse_crossref_response(self._data, c)
        assert entry.fields["date"] == "2000-08"

    def test_volume_extracted(self, tmp_path):
        c = cfg(tmp_path)
        entry = parse_crossref_response(self._data, c)
        assert entry.fields["volume"] == "41"

    def test_issue_to_number(self, tmp_path):
        c = cfg(tmp_path)
        entry = parse_crossref_response(self._data, c)
        assert entry.fields["number"] == "1"

    def test_pages_extracted(self, tmp_path):
        c = cfg(tmp_path)
        entry = parse_crossref_response(self._data, c)
        assert entry.fields["pages"] == "49-100"

    def test_doi_extracted(self, tmp_path):
        c = cfg(tmp_path)
        entry = parse_crossref_response(self._data, c)
        assert entry.fields["doi"] == "10.1037/0096-3445.137.2.201"

    def test_issn_combined_format(self, tmp_path):
        c = cfg(tmp_path)
        entry = parse_crossref_response(self._data, c)
        assert "0010-0285" in entry.fields.get("issn", "")

    def test_abstract_html_stripped(self, tmp_path):
        c = cfg(tmp_path)
        entry = parse_crossref_response(self._data, c)
        abstract = entry.fields.get("abstract", "")
        assert "<jats:p>" not in abstract
        assert "executive functions" in abstract.lower()

    def test_abstract_not_stored_when_empty_after_cleaning(self, tmp_path):
        c = cfg(tmp_path)
        # Abstract consisting of only JATS tags with no visible text must not
        # be stored — it would otherwise overwrite a richer snippet abstract.
        data = {
            "message": {
                **self._data["message"],
                "abstract": "<jats:p></jats:p>",
            }
        }
        entry = parse_crossref_response(data, c)
        assert "abstract" not in entry.fields

    def test_publisher_extracted(self, tmp_path):
        c = cfg(tmp_path)
        entry = parse_crossref_response(self._data, c)
        assert "Psychological" in entry.fields.get("publisher", "")


# ---------------------------------------------------------------------------
# parse_crossref_response — book chapter
# ---------------------------------------------------------------------------


class TestParseBookChapter:
    def setup_method(self):
        self._data = load_fixture("book_chapter.json")

    def test_entry_type_incollection(self, tmp_path):
        c = cfg(tmp_path)
        entry = parse_crossref_response(self._data, c)
        assert entry.entry_type == "incollection"

    def test_booktitle_extracted(self, tmp_path):
        c = cfg(tmp_path)
        entry = parse_crossref_response(self._data, c)
        assert "Cognitive" in entry.fields.get("booktitle", "")

    def test_editor_extracted(self, tmp_path):
        c = cfg(tmp_path)
        entry = parse_crossref_response(self._data, c)
        assert "Jones" in entry.fields.get("editor", "")

    def test_isbn_extracted(self, tmp_path):
        c = cfg(tmp_path)
        entry = parse_crossref_response(self._data, c)
        assert "978" in entry.fields.get("isbn", "")


# ---------------------------------------------------------------------------
# parse_crossref_response — preprint
# ---------------------------------------------------------------------------


class TestParsePreprint:
    def setup_method(self):
        self._data = load_fixture("preprint.json")

    def test_entry_type_online(self, tmp_path):
        c = cfg(tmp_path)
        entry = parse_crossref_response(self._data, c)
        assert entry.entry_type == "online"

    def test_eprint_type_arxiv(self, tmp_path):
        c = cfg(tmp_path)
        entry = parse_crossref_response(self._data, c)
        assert entry.fields.get("eprinttype") == "arxiv"

    def test_eprint_class(self, tmp_path):
        c = cfg(tmp_path)
        entry = parse_crossref_response(self._data, c)
        assert entry.fields.get("eprintclass") == "cs.AI"

    def test_full_date(self, tmp_path):
        c = cfg(tmp_path)
        entry = parse_crossref_response(self._data, c)
        assert entry.fields.get("date") == "2023-01-01"


# ---------------------------------------------------------------------------
# _format_issn
# ---------------------------------------------------------------------------


class TestFormatIssn:
    def _cfg(self, tmp_path, content=""):
        return cfg(tmp_path, content)

    def test_combined_both(self, tmp_path):
        c = self._cfg(tmp_path)
        issn_types = [
            {"value": "0010-0285", "type": "print"},
            {"value": "1095-5623", "type": "electronic"},
        ]
        result = _format_issn(issn_types, [], c)
        assert result == "0010-0285 (print), 1095-5623 (electronic)"

    def test_combined_single_print(self, tmp_path):
        c = self._cfg(tmp_path)
        issn_types = [{"value": "0262-8856", "type": "print"}]
        result = _format_issn(issn_types, ["0262-8856"], c)
        assert result == "0262-8856 (print)"

    def test_combined_single_electronic(self, tmp_path):
        c = self._cfg(tmp_path)
        issn_types = [{"value": "1872-8138", "type": "electronic"}]
        result = _format_issn(issn_types, ["1872-8138"], c)
        assert result == "1872-8138 (electronic)"

    def test_combined_same_issn(self, tmp_path):
        c = self._cfg(tmp_path)
        issn_types = [
            {"value": "0010-0285", "type": "print"},
            {"value": "0010-0285", "type": "electronic"},
        ]
        result = _format_issn(issn_types, [], c)
        assert "print" not in result  # label omitted when both values identical
        assert "0010-0285" in result

    def test_print_only_config(self, tmp_path):
        c = self._cfg(tmp_path, 'issn_format = "print_only"\n')
        issn_types = [
            {"value": "0010-0285", "type": "print"},
            {"value": "1095-5623", "type": "electronic"},
        ]
        result = _format_issn(issn_types, [], c)
        assert result == "0010-0285"

    def test_online_only_config(self, tmp_path):
        c = self._cfg(tmp_path, 'issn_format = "online_only"\n')
        issn_types = [
            {"value": "0010-0285", "type": "print"},
            {"value": "1095-5623", "type": "electronic"},
        ]
        result = _format_issn(issn_types, [], c)
        assert result == "1095-5623"

    def test_fallback_to_raw(self, tmp_path):
        c = self._cfg(tmp_path)
        result = _format_issn([], ["0010-0285"], c)
        assert "0010-0285" in result

    def test_empty_returns_empty(self, tmp_path):
        c = self._cfg(tmp_path)
        assert _format_issn([], [], c) == ""


# ---------------------------------------------------------------------------
# HTTP lookup with mocked responses
# ---------------------------------------------------------------------------


class TestLookupDoi:
    @respx.mock
    def test_successful_lookup(self, tmp_path):
        c = cfg(tmp_path)
        doi = "10.1037/0096-3445.137.2.201"
        fixture = load_fixture("journal_article.json")
        respx.get(f"https://api.crossref.org/works/{doi}").mock(
            return_value=httpx.Response(200, json=fixture)
        )
        data = lookup_doi(doi, c)
        assert data["message"]["DOI"] == doi

    @respx.mock
    def test_404_raises_lookup_error(self, tmp_path):
        c = cfg(tmp_path)
        doi = "10.9999/nonexistent"
        respx.get(f"https://api.crossref.org/works/{doi}").mock(
            return_value=httpx.Response(404)
        )
        with pytest.raises(LookupError, match="not found"):
            lookup_doi(doi, c)

    @respx.mock
    def test_polite_pool_mailto(self, tmp_path):
        c = cfg(tmp_path, 'crossref_email = "user@example.com"\n')
        from dataclasses import replace
        c = replace(c, cache_dir=tmp_path / "cache")
        doi = "10.1037/0096-3445.137.2.201"
        fixture = load_fixture("journal_article.json")

        route = respx.get(
            f"https://api.crossref.org/works/{doi}",
        ).mock(return_value=httpx.Response(200, json=fixture))
        lookup_doi(doi, c)
        request = route.calls.last.request
        assert "mailto=user%40example.com" in str(request.url) or "mailto" in str(request.url)

    @respx.mock
    def test_result_is_cached(self, tmp_path):
        c = cfg(tmp_path)
        doi = "10.1037/0096-3445.137.2.201"
        fixture = load_fixture("journal_article.json")
        route = respx.get(f"https://api.crossref.org/works/{doi}").mock(
            return_value=httpx.Response(200, json=fixture)
        )
        lookup_doi(doi, c)
        lookup_doi(doi, c)  # second call should use cache
        assert route.call_count == 1

    @respx.mock
    def test_fetch_entry_returns_bib_entry(self, tmp_path):
        c = cfg(tmp_path)
        doi = "10.1037/0096-3445.137.2.201"
        fixture = load_fixture("journal_article.json")
        respx.get(f"https://api.crossref.org/works/{doi}").mock(
            return_value=httpx.Response(200, json=fixture)
        )
        entry = fetch_entry(doi, c)
        assert entry.entry_type == "article"
        assert entry.fields["doi"] == doi
