"""Integration tests: duplicate DOI detection and key collision handling."""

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
from bibtex_curator.exceptions import DuplicateError
from bibtex_curator.orchestrator import BibSnippetInput, add_entry

FIXTURES = Path(__file__).parent / "fixtures"
CR = FIXTURES / "crossref_responses"


def cfg(tmp_path: Path, extra: str = "") -> object:
    p = tmp_path / "config.toml"
    p.write_text(f'dry_run_default = false\nsecondary_lookup = "never"\n{extra}', encoding="utf-8")
    c = load_config(p)
    return replace(c, cache_dir=tmp_path / "cache")


def load_cr(name: str) -> dict:
    return json.loads((CR / name).read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Duplicate by DOI
# ---------------------------------------------------------------------------


class TestDuplicateByDoi:
    def test_exact_doi_match_raises_duplicate_error(self, tmp_path):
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
        snippet = f"@article{{newkey,\n  doi = {{{doi}}},\n  title = {{Other}},\n}}\n"
        with pytest.raises(DuplicateError, match="already exists"):
            add_entry(BibSnippetInput(snippet), bib, config=cfg(tmp_path))

    def test_different_doi_no_duplicate_error(self, tmp_path):
        bib = tmp_path / "refs.bib"
        bib.write_text(
            "@article{existing,\n"
            "  author  = {Smith, J.},\n"
            "  title   = {T},\n"
            "  journal = {J},\n"
            "  date    = {2020},\n"
            "  volume  = {1},\n"
            "  doi     = {10.0000/different},\n"
            "}\n",
            encoding="utf-8",
        )
        snippet = "@article{k2,\n  doi = {10.9999/another},\n  title = {Other},\n}\n"
        # Should not raise — different DOI
        result = add_entry(BibSnippetInput(snippet), bib, config=cfg(tmp_path))
        assert result.written


# ---------------------------------------------------------------------------
# Key collision (same key, different DOI)
# ---------------------------------------------------------------------------


class TestKeyCollision:
    @respx.mock
    def test_key_collision_produces_warning(self, tmp_path):
        doi = "10.1037/0096-3445.137.2.201"
        respx.get(f"https://api.crossref.org/works/{doi}").mock(
            return_value=httpx.Response(200, json=load_cr("journal_article.json"))
        )
        bib = tmp_path / "refs.bib"
        # Put an entry with the SAME key but a DIFFERENT DOI
        collision_key = f"doi_{doi.replace('/', '_')}"
        bib.write_text(
            f"@article{{{collision_key},\n"
            f"  author  = {{Other, Author}},\n"
            f"  title   = {{Different Paper}},\n"
            f"  journal = {{J}},\n"
            f"  date    = {{2019}},\n"
            f"  volume  = {{1}},\n"
            f"  doi     = {{10.0000/completely-different}},\n"
            f"}}\n",
            encoding="utf-8",
        )
        snippet = f"@article{{s,\n  doi = {{{doi}}},\n}}\n"
        result = add_entry(BibSnippetInput(snippet), bib, config=cfg(tmp_path))
        assert any("collision" in w.lower() for w in result.warnings)


# ---------------------------------------------------------------------------
# No bib file yet → created on first write
# ---------------------------------------------------------------------------


class TestBibCreation:
    def test_new_bib_created_if_not_exists(self, tmp_path):
        bib = tmp_path / "new_refs.bib"
        assert not bib.exists()
        snippet = "@misc{k1,\n  title = {Created},\n}\n"
        result = add_entry(BibSnippetInput(snippet), bib, config=cfg(tmp_path))
        assert result.written
        assert bib.exists()

    def test_append_to_existing_bib(self, tmp_path):
        bib = tmp_path / "refs.bib"
        bib.write_text(
            "@misc{first,\n  title = {First},\n}\n",
            encoding="utf-8",
        )
        snippet = "@misc{second,\n  title = {Second},\n}\n"
        add_entry(BibSnippetInput(snippet), bib, config=cfg(tmp_path))
        entries = parse_bib(bib)
        assert len(entries) == 2

    def test_bib_sorted_after_insert(self, tmp_path):
        # Use DOI-based snippets so keys are deterministic and sortable
        bib = tmp_path / "refs.bib"
        bib.write_text(
            "@misc{doi_zzz_999,\n  title = {Last},\n  doi = {zzz/999},\n}\n",
            encoding="utf-8",
        )
        snippet = "@misc{doi_aaa_001,\n  title = {First},\n  doi = {aaa/001},\n}\n"
        add_entry(BibSnippetInput(snippet), bib, config=cfg(tmp_path))
        content = bib.read_text(encoding="utf-8")
        # doi_aaa (alphabetically first) should appear before doi_zzz
        assert content.index("doi_aaa") < content.index("doi_zzz")
