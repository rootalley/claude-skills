"""Tests for secondary lookup clients: Semantic Scholar, OpenAlex, reconciliation (§10.2)."""

import json
import sys
import tempfile
import os
from pathlib import Path
from dataclasses import replace

import pytest
import respx
import httpx

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from bibtex_curator.bib_io import BibEntry
from bibtex_curator.config import load_config
from bibtex_curator.secondary_lookup import (
    _parse_openalex,
    _parse_semantic_scholar,
    _reconstruct_abstract,
    _ss_author_to_bibtex,
    _oa_author_to_bibtex,
    fetch_secondary,
    reconcile,
)

FIXTURES = Path(__file__).parent / "fixtures" / "secondary"


def cfg(tmp_path: Path, content: str = "") -> object:
    p = tmp_path / "config.toml"
    p.write_text(content, encoding="utf-8")
    c = load_config(p)
    return replace(c, cache_dir=tmp_path / "cache")


def load_fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Helper: author name conversion
# ---------------------------------------------------------------------------


class TestAuthorNameConversion:
    def test_ss_given_family(self):
        assert _ss_author_to_bibtex("Akira Miyake") == "Miyake, Akira"

    def test_ss_already_family_given(self):
        assert _ss_author_to_bibtex("Miyake, Akira") == "Miyake, Akira"

    def test_ss_single_name(self):
        assert _ss_author_to_bibtex("UNESCO") == "UNESCO"

    def test_ss_three_part_name(self):
        assert _ss_author_to_bibtex("Naomi P. Friedman") == "Friedman, Naomi P."

    def test_oa_given_family(self):
        assert _oa_author_to_bibtex("Akira Miyake") == "Miyake, Akira"

    def test_oa_single_name(self):
        assert _oa_author_to_bibtex("WHO") == "WHO"


# ---------------------------------------------------------------------------
# Helper: OpenAlex abstract reconstruction
# ---------------------------------------------------------------------------


class TestReconstructAbstract:
    def test_basic_reconstruction(self):
        inv = {"Hello": [0], "world": [1]}
        assert _reconstruct_abstract(inv) == "Hello world"

    def test_out_of_order_keys(self):
        inv = {"world": [1], "Hello": [0]}
        assert _reconstruct_abstract(inv) == "Hello world"

    def test_word_at_multiple_positions(self):
        inv = {"the": [0, 2], "cat": [1]}
        assert _reconstruct_abstract(inv) == "the cat the"

    def test_empty_returns_empty(self):
        assert _reconstruct_abstract({}) == ""


# ---------------------------------------------------------------------------
# _parse_semantic_scholar
# ---------------------------------------------------------------------------


class TestParseSemanticScholar:
    def setup_method(self):
        self._data = load_fixture("semantic_scholar.json")

    def test_title_extracted(self):
        entry = _parse_semantic_scholar(self._data)
        assert "Unity and Diversity" in entry.fields["title"]

    def test_authors_converted_to_family_given(self):
        entry = _parse_semantic_scholar(self._data)
        author = entry.fields["author"]
        assert "Miyake, Akira" in author
        assert " and " in author

    def test_year_as_date(self):
        entry = _parse_semantic_scholar(self._data)
        assert entry.fields["date"] == "2000"

    def test_venue_as_journal(self):
        entry = _parse_semantic_scholar(self._data)
        assert entry.fields["journal"] == "Cognitive Psychology"

    def test_doi_extracted(self):
        entry = _parse_semantic_scholar(self._data)
        assert entry.fields["doi"] == "10.1037/0096-3445.137.2.201"

    def test_abstract_extracted(self):
        entry = _parse_semantic_scholar(self._data)
        assert "executive functions" in entry.fields.get("abstract", "").lower()

    def test_key_uses_doi(self):
        entry = _parse_semantic_scholar(self._data)
        assert entry.key.startswith("ss_")
        assert "10.1037" in entry.key


# ---------------------------------------------------------------------------
# _parse_openalex
# ---------------------------------------------------------------------------


class TestParseOpenAlex:
    def setup_method(self):
        self._data = load_fixture("openalex.json")

    def test_title_extracted(self):
        entry = _parse_openalex(self._data)
        assert "Unity and Diversity" in entry.fields["title"]

    def test_authors_converted(self):
        entry = _parse_openalex(self._data)
        assert "Miyake, Akira" in entry.fields["author"]

    def test_year_as_date(self):
        entry = _parse_openalex(self._data)
        assert entry.fields["date"] == "2000"

    def test_journal_from_primary_location(self):
        entry = _parse_openalex(self._data)
        assert entry.fields["journal"] == "Cognitive Psychology"

    def test_issn_from_primary_location(self):
        entry = _parse_openalex(self._data)
        assert entry.fields["issn"] == "0010-0285"

    def test_volume_issue_pages(self):
        entry = _parse_openalex(self._data)
        assert entry.fields["volume"] == "41"
        assert entry.fields["number"] == "1"
        assert entry.fields["pages"] == "49-100"

    def test_doi_strips_url_prefix(self):
        entry = _parse_openalex(self._data)
        assert entry.fields["doi"] == "10.1037/0096-3445.137.2.201"

    def test_abstract_reconstructed(self):
        entry = _parse_openalex(self._data)
        assert "This paper" in entry.fields.get("abstract", "")

    def test_key_uses_oa_prefix(self):
        entry = _parse_openalex(self._data)
        assert entry.key.startswith("oa_")


# ---------------------------------------------------------------------------
# HTTP lookup with mocks
# ---------------------------------------------------------------------------


class TestFetchSecondary:
    @respx.mock
    def test_semantic_scholar_dispatch(self, tmp_path):
        c = cfg(tmp_path, 'secondary_source = "semantic_scholar"\n')
        doi = "10.1037/0096-3445.137.2.201"
        fixture = load_fixture("semantic_scholar.json")
        respx.get(
            f"https://api.semanticscholar.org/graph/v1/paper/DOI:{doi}"
        ).mock(return_value=httpx.Response(200, json=fixture))
        result = fetch_secondary(doi, c)
        assert result.source == "semantic_scholar"
        assert "Miyake" in result.entry.fields.get("author", "")

    @respx.mock
    def test_openalex_dispatch(self, tmp_path):
        c = cfg(tmp_path, 'secondary_source = "openalex"\n')
        doi = "10.1037/0096-3445.137.2.201"
        fixture = load_fixture("openalex.json")
        respx.get(
            f"https://api.openalex.org/works/https://doi.org/{doi}"
        ).mock(return_value=httpx.Response(200, json=fixture))
        result = fetch_secondary(doi, c)
        assert result.source == "openalex"
        assert "Miyake" in result.entry.fields.get("author", "")

    @respx.mock
    def test_result_is_cached(self, tmp_path):
        c = cfg(tmp_path, 'secondary_source = "semantic_scholar"\n')
        doi = "10.1037/0096-3445.137.2.201"
        fixture = load_fixture("semantic_scholar.json")
        route = respx.get(
            f"https://api.semanticscholar.org/graph/v1/paper/DOI:{doi}"
        ).mock(return_value=httpx.Response(200, json=fixture))
        fetch_secondary(doi, c)
        fetch_secondary(doi, c)
        assert route.call_count == 1

    @respx.mock
    def test_404_raises_lookup_error(self, tmp_path):
        from bibtex_curator.exceptions import LookupError
        c = cfg(tmp_path, 'secondary_source = "semantic_scholar"\n')
        doi = "10.9999/nonexistent"
        respx.get(
            f"https://api.semanticscholar.org/graph/v1/paper/DOI:{doi}"
        ).mock(return_value=httpx.Response(404))
        with pytest.raises(LookupError, match="not found"):
            fetch_secondary(doi, c)


# ---------------------------------------------------------------------------
# reconcile
# ---------------------------------------------------------------------------


class TestReconcile:
    def _entry(self, **fields) -> BibEntry:
        return BibEntry(entry_type="article", key="k", fields=dict(fields))

    def test_no_differences(self):
        a = self._entry(title="Foo", journal="Bar")
        b = self._entry(title="Foo", journal="Bar")
        assert reconcile(a, b) == []

    def test_title_difference_reported(self):
        a = self._entry(title="Foo Bar")
        b = self._entry(title="foo bar")
        diffs = reconcile(a, b)
        assert len(diffs) == 1
        assert "title" in diffs[0]
        assert "Foo Bar" in diffs[0]
        assert "foo bar" in diffs[0]

    def test_missing_field_in_secondary_not_reported(self):
        a = self._entry(title="Foo", journal="Nature")
        b = self._entry(title="Foo")  # no journal
        assert reconcile(a, b) == []

    def test_missing_field_in_primary_not_reported(self):
        a = self._entry(title="Foo")
        b = self._entry(title="Foo", journal="Nature")
        assert reconcile(a, b) == []

    def test_multiple_differences(self):
        a = self._entry(title="Foo", journal="Nature", volume="1")
        b = self._entry(title="foo", journal="NATURE", volume="1")
        diffs = reconcile(a, b)
        assert len(diffs) == 2

    def test_field_format(self):
        a = self._entry(journal="Cognitive Psychology")
        b = self._entry(journal="cognitive psychology")
        diffs = reconcile(a, b)
        assert diffs[0].startswith("journal:")
        assert "primary=" in diffs[0]
        assert "secondary=" in diffs[0]
