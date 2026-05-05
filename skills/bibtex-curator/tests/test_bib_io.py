"""Tests for bib_io: parser, formatter, and file I/O."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from bibtex_curator.bib_io import (
    FIELD_ORDER,
    BibEntry,
    _is_balanced_wrap,
    _strip_wrapping_braces,
    format_entry,
    insert_entry,
    parse_bib,
    write_bib,
)
from bibtex_curator.config import Config, load_config
from bibtex_curator.exceptions import BibFileError

FIXTURES = Path(__file__).parent / "fixtures" / "bib_files"


def default_config(tmp_path: Path) -> Config:
    p = tmp_path / "config.toml"
    p.write_text("", encoding="utf-8")
    return load_config(p)


def make_article(
    key: str = "doi_10.1037_test",
    extra_fields: dict | None = None,
) -> BibEntry:
    fields: dict[str, str] = {
        "author": "Friedman, Naomi P. and Miyake, Akira",
        "title": "The Unity and Diversity of Executive Functions",
        "journal": "Cognitive Psychology",
        "date": "2008",
        "volume": "56",
        "number": "2",
        "pages": "49-100",
        "doi": "10.1037/test",
    }
    if extra_fields:
        fields.update(extra_fields)
    return BibEntry(entry_type="article", key=key, fields=fields)


# ---------------------------------------------------------------------------
# Parser helpers
# ---------------------------------------------------------------------------


class TestIsBalancedWrap:
    def test_simple(self):
        assert _is_balanced_wrap("{hello}") is True

    def test_nested(self):
        assert _is_balanced_wrap("{hello {world}}") is True

    def test_not_wrapped(self):
        assert _is_balanced_wrap("hello world") is False

    def test_early_close(self):
        # outer } closes before end of string
        assert _is_balanced_wrap("{a} and {b}") is False

    def test_double_wrapped(self):
        assert _is_balanced_wrap("{{Title}}") is True

    def test_empty_braces(self):
        assert _is_balanced_wrap("{}") is True


class TestStripWrappingBraces:
    def test_single_wrap(self):
        assert _strip_wrapping_braces("{hello}") == "hello"

    def test_double_wrap(self):
        assert _strip_wrapping_braces("{{Title}}") == "Title"

    def test_no_wrap(self):
        assert _strip_wrapping_braces("hello world") == "hello world"

    def test_inner_braces_preserved(self):
        assert _strip_wrapping_braces("{Smith, {PhD}}") == "Smith, {PhD}"

    def test_multi_segment_not_stripped(self):
        # outer { and } don't match at the very end
        assert _strip_wrapping_braces("{a} and {b}") == "{a} and {b}"

    def test_whitespace_stripped(self):
        assert _strip_wrapping_braces("  { hello }  ") == "hello"


# ---------------------------------------------------------------------------
# parse_bib
# ---------------------------------------------------------------------------


class TestParseBib:
    def test_parses_simple_file(self):
        entries = parse_bib(FIXTURES / "simple.bib")
        assert len(entries) == 2
        keys = {e.key for e in entries}
        assert "doi_10.1037_0096-3445.137.2.201" in keys
        assert "doi_10.1016_j.cognition.2020.104271" in keys

    def test_field_values_stripped(self):
        entries = parse_bib(FIXTURES / "simple.bib")
        friedman = next(e for e in entries if "Friedman" in e.fields.get("author", ""))
        # Protection braces should be stripped
        assert friedman.fields["title"] == "The Unity and Diversity of Executive Functions"
        assert friedman.fields["journal"] == "Cognitive Psychology"

    def test_empty_file_returns_empty_list(self):
        entries = parse_bib(FIXTURES / "empty.bib")
        assert entries == []

    def test_missing_file_raises(self):
        with pytest.raises(BibFileError, match="Cannot read"):
            parse_bib(Path("/nonexistent/path/refs.bib"))

    def test_entry_type_lowercase(self):
        entries = parse_bib(FIXTURES / "simple.bib")
        for e in entries:
            assert e.entry_type == e.entry_type.lower()

    def test_nested_braces_in_value(self, tmp_path):
        bib = tmp_path / "test.bib"
        bib.write_text(
            "@article{key1,\n  title = {The {Big} Deal},\n  author = {Smith},\n  date = {2020},\n}\n",
            encoding="utf-8",
        )
        entries = parse_bib(bib)
        assert entries[0].fields["title"] == "The {Big} Deal"

    def test_double_quote_values(self, tmp_path):
        bib = tmp_path / "test.bib"
        bib.write_text(
            '@article{key1,\n  author = "Smith, John",\n  date = {2020},\n  title = {T},\n}\n',
            encoding="utf-8",
        )
        entries = parse_bib(bib)
        assert entries[0].fields["author"] == "Smith, John"

    def test_comment_blocks_ignored(self, tmp_path):
        bib = tmp_path / "test.bib"
        bib.write_text(
            "@comment{jabref-meta: databaseType:bibtex;}\n"
            "@article{key1,\n  author = {Smith},\n  title = {T},\n  date = {2020},\n}\n",
            encoding="utf-8",
        )
        entries = parse_bib(bib)
        assert len(entries) == 1
        assert entries[0].key == "key1"

    def test_numeric_field_value(self, tmp_path):
        bib = tmp_path / "test.bib"
        bib.write_text(
            "@article{key1,\n  author = {Smith},\n  title = {T},\n  date = 2020,\n}\n",
            encoding="utf-8",
        )
        entries = parse_bib(bib)
        assert entries[0].fields["date"] == "2020"


# ---------------------------------------------------------------------------
# format_entry
# ---------------------------------------------------------------------------


class TestFormatEntry:
    def test_article_field_order(self, tmp_path):
        cfg = default_config(tmp_path)
        entry = make_article()
        text = format_entry(entry, cfg)
        # Verify fields appear in canonical order
        field_positions = {
            name: text.index(f"  {name}") for name in ["author", "title", "journal", "date", "volume"]
            if f"  {name}" in text
        }
        assert field_positions["author"] < field_positions["title"]
        assert field_positions["title"] < field_positions["journal"]
        assert field_positions["journal"] < field_positions["date"]

    def test_double_brace_title_protection(self, tmp_path):
        cfg = default_config(tmp_path)  # double_brace is default
        entry = make_article()
        text = format_entry(entry, cfg)
        assert "title   = {{The Unity and Diversity of Executive Functions}}" in text

    def test_double_brace_journal_protection(self, tmp_path):
        cfg = default_config(tmp_path)
        entry = make_article()
        text = format_entry(entry, cfg)
        assert "journal = {{Cognitive Psychology}}" in text

    def test_single_brace_title_protection(self, tmp_path):
        p = tmp_path / "config.toml"
        p.write_text('title_protection = "single_brace"\n', encoding="utf-8")
        cfg = load_config(p)
        entry = make_article()
        text = format_entry(entry, cfg)
        assert "title   = {The Unity and Diversity of Executive Functions}" in text
        assert "{{" not in text

    def test_endash_page_range(self, tmp_path):
        cfg = default_config(tmp_path)  # endash is default
        entry = make_article()  # pages = "49-100"
        text = format_entry(entry, cfg)
        assert "pages   = {49–100}" in text

    def test_hyphen_page_range_when_config_hyphen(self, tmp_path):
        p = tmp_path / "config.toml"
        p.write_text('range_separator = "hyphen"\n', encoding="utf-8")
        cfg = load_config(p)
        entry = make_article()
        text = format_entry(entry, cfg)
        assert "pages   = {49-100}" in text

    def test_latex_double_page_range(self, tmp_path):
        p = tmp_path / "config.toml"
        p.write_text('range_separator = "latex_double"\n', encoding="utf-8")
        cfg = load_config(p)
        entry = make_article()
        text = format_entry(entry, cfg)
        assert "pages   = {49--100}" in text

    def test_equals_signs_aligned(self, tmp_path):
        cfg = default_config(tmp_path)
        entry = make_article()
        text = format_entry(entry, cfg)
        lines = [l for l in text.splitlines() if " = " in l and l.startswith("  ")]
        eq_positions = [l.index(" = ") for l in lines]
        # All = signs should be at the same column
        assert len(set(eq_positions)) == 1, f"Unaligned = signs: {eq_positions}"

    def test_two_space_indent(self, tmp_path):
        cfg = default_config(tmp_path)
        entry = make_article()
        text = format_entry(entry, cfg)
        field_lines = [l for l in text.splitlines() if l.startswith("  ") and " = " in l]
        for line in field_lines:
            assert line[:2] == "  "
            assert line[2] != " "  # exactly two spaces

    def test_entry_header_format(self, tmp_path):
        cfg = default_config(tmp_path)
        entry = make_article(key="doi_10.1037_test")
        text = format_entry(entry, cfg)
        assert text.startswith("@article{doi_10.1037_test,\n")

    def test_entry_ends_with_closing_brace_newline(self, tmp_path):
        cfg = default_config(tmp_path)
        entry = make_article()
        text = format_entry(entry, cfg)
        assert text.endswith("}\n")

    def test_last_field_has_no_trailing_comma(self, tmp_path):
        cfg = default_config(tmp_path)
        entry = make_article()
        text = format_entry(entry, cfg)
        # The line before "}" should not end with ","
        lines = text.rstrip("\n").splitlines()
        last_field_line = lines[-2]  # lines[-1] is "}"
        assert not last_field_line.endswith(",")

    def test_all_other_fields_have_comma(self, tmp_path):
        cfg = default_config(tmp_path)
        entry = make_article()
        text = format_entry(entry, cfg)
        lines = [l for l in text.splitlines() if " = " in l]
        for line in lines[:-1]:
            assert line.endswith(","), f"Missing comma: {line!r}"

    def test_publisher_excluded_from_article(self, tmp_path):
        cfg = default_config(tmp_path)
        entry = make_article(extra_fields={"publisher": "Elsevier BV"})
        text = format_entry(entry, cfg)
        # publisher is "N" for @article per §8; must not appear
        assert "publisher" not in text

    def test_unknown_field_included_as_extra(self, tmp_path):
        cfg = default_config(tmp_path)
        entry = make_article(extra_fields={"myfield": "custom_value"})
        text = format_entry(entry, cfg)
        # user-defined fields not in any canonical list should still appear
        assert "myfield" in text

    def test_unknown_entry_type_uses_sorted_fields(self, tmp_path):
        cfg = default_config(tmp_path)
        entry = BibEntry(
            entry_type="customtype",
            key="custom_key",
            fields={"zebra": "z", "apple": "a"},
        )
        text = format_entry(entry, cfg)
        # Should still produce valid output
        assert "@customtype{custom_key," in text
        assert "apple" in text
        assert "zebra" in text

    def test_book_canonical_order(self, tmp_path):
        cfg = default_config(tmp_path)
        entry = BibEntry(
            entry_type="book",
            key="isbn_test",
            fields={
                "publisher": "MIT Press",
                "title": "A Book",
                "author": "Smith, John",
                "date": "2020",
                "isbn": "978-0-000-00000-0",
            },
        )
        text = format_entry(entry, cfg)
        pos_author = text.index("  author")
        pos_title = text.index("  title")
        pos_publisher = text.index("  publisher")
        assert pos_author < pos_title < pos_publisher

    def test_endash_not_applied_to_non_range_fields(self, tmp_path):
        cfg = default_config(tmp_path)
        entry = make_article(extra_fields={"issn": "0010-0285"})
        text = format_entry(entry, cfg)
        # ISSN hyphens should be preserved (not converted to en dash)
        assert "issn    = {0010-0285}" in text

    def test_empty_entry_graceful(self, tmp_path):
        cfg = default_config(tmp_path)
        entry = BibEntry(entry_type="misc", key="empty_key", fields={})
        text = format_entry(entry, cfg)
        assert "@misc{empty_key" in text

    def test_abstract_not_double_braced(self, tmp_path):
        cfg = default_config(tmp_path)
        entry = make_article(extra_fields={"abstract": "This is the abstract."})
        text = format_entry(entry, cfg)
        assert "abstract = {This is the abstract.}" in text
        # abstract should NOT be in TITLE_FIELDS (no double brace)
        assert "abstract = {{" not in text

    def test_anchor_case_doi_key(self, tmp_path):
        """§18.1 anchor: DOI 10.1037/dev0000075 → key doi_10.1037_dev0000075."""
        cfg = default_config(tmp_path)
        entry = BibEntry(
            entry_type="article",
            key="doi_10.1037_dev0000075",
            fields={
                "author": "Friedman, Naomi P. and Miyake, Akira",
                "title": "Stability and Change in Executive Function Abilities",
                "journal": "Developmental Psychology",
                "date": "2004",
                "volume": "40",
                "number": "4",
                "pages": "602-621",
                "doi": "10.1037/dev0000075",
            },
        )
        text = format_entry(entry, cfg)
        assert "@article{doi_10.1037_dev0000075," in text
        assert "  author  = {Friedman, Naomi P. and Miyake, Akira}," in text
        assert "  title   = {{Stability and Change in Executive Function Abilities}}," in text
        assert "  journal = {{Developmental Psychology}}," in text
        assert "  pages   = {602–621}" in text


# ---------------------------------------------------------------------------
# write_bib
# ---------------------------------------------------------------------------


class TestWriteBib:
    def test_entries_sorted_by_key(self, tmp_path):
        cfg = default_config(tmp_path)
        bib = tmp_path / "out.bib"
        entries = [
            BibEntry("article", "zzz_last", {"author": "Z", "title": "Z", "date": "2020", "journal": "J"}),
            BibEntry("article", "aaa_first", {"author": "A", "title": "A", "date": "2020", "journal": "J"}),
            BibEntry("article", "mmm_mid", {"author": "M", "title": "M", "date": "2020", "journal": "J"}),
        ]
        write_bib(bib, entries, cfg)
        text = bib.read_text(encoding="utf-8")
        assert text.index("aaa_first") < text.index("mmm_mid") < text.index("zzz_last")

    def test_utf8_encoding(self, tmp_path):
        cfg = default_config(tmp_path)
        bib = tmp_path / "out.bib"
        entries = [
            BibEntry("article", "key1", {"author": "Müller, Hans", "title": "Über etwas", "date": "2020", "journal": "J"}),
        ]
        write_bib(bib, entries, cfg)
        raw_bytes = bib.read_bytes()
        assert "Müller".encode("utf-8") in raw_bytes

    def test_lf_line_endings(self, tmp_path):
        cfg = default_config(tmp_path)
        bib = tmp_path / "out.bib"
        entries = [make_article()]
        write_bib(bib, entries, cfg)
        raw = bib.read_bytes()
        assert b"\r\n" not in raw
        assert b"\n" in raw

    def test_trailing_newline(self, tmp_path):
        cfg = default_config(tmp_path)
        bib = tmp_path / "out.bib"
        entries = [make_article()]
        write_bib(bib, entries, cfg)
        raw = bib.read_bytes()
        assert raw.endswith(b"\n")

    def test_jabref_comment_preserved(self, tmp_path):
        cfg = default_config(tmp_path)
        bib = tmp_path / "out.bib"
        bib.write_text(
            "@Comment{jabref-meta: databaseType:bibtex;}\n",
            encoding="utf-8",
        )
        entries = [make_article()]
        write_bib(bib, entries, cfg)
        text = bib.read_text(encoding="utf-8")
        assert "jabref-meta" in text

    def test_empty_entry_list(self, tmp_path):
        cfg = default_config(tmp_path)
        bib = tmp_path / "out.bib"
        write_bib(bib, [], cfg)
        assert bib.exists()


# ---------------------------------------------------------------------------
# insert_entry
# ---------------------------------------------------------------------------


class TestInsertEntry:
    def test_creates_file_if_missing(self, tmp_path):
        cfg = default_config(tmp_path)
        bib = tmp_path / "new.bib"
        assert not bib.exists()
        insert_entry(bib, make_article(), cfg)
        assert bib.exists()
        entries = parse_bib(bib)
        assert len(entries) == 1

    def test_inserts_in_sorted_order(self, tmp_path):
        cfg = default_config(tmp_path)
        bib = tmp_path / "refs.bib"
        e1 = BibEntry("article", "aaa", {"author": "A", "title": "A", "date": "2020", "journal": "J"})
        e3 = BibEntry("article", "ccc", {"author": "C", "title": "C", "date": "2020", "journal": "J"})
        e2 = BibEntry("article", "bbb", {"author": "B", "title": "B", "date": "2020", "journal": "J"})
        insert_entry(bib, e1, cfg)
        insert_entry(bib, e3, cfg)
        insert_entry(bib, e2, cfg)
        text = bib.read_text(encoding="utf-8")
        assert text.index("aaa") < text.index("bbb") < text.index("ccc")

    def test_insert_into_existing_file(self, tmp_path):
        cfg = default_config(tmp_path)
        bib = tmp_path / "refs.bib"
        e1 = make_article(key="doi_aaa")
        insert_entry(bib, e1, cfg)
        e2 = BibEntry("article", "doi_bbb", {"author": "B", "title": "B2", "date": "2021", "journal": "J2"})
        insert_entry(bib, e2, cfg)
        entries = parse_bib(bib)
        assert len(entries) == 2

    def test_duplicate_key_replaced(self, tmp_path):
        """insert_entry removes any existing entry with the same key first."""
        cfg = default_config(tmp_path)
        bib = tmp_path / "refs.bib"
        e1 = make_article(key="doi_test", extra_fields={"volume": "1"})
        insert_entry(bib, e1, cfg)
        e2 = make_article(key="doi_test", extra_fields={"volume": "2"})
        insert_entry(bib, e2, cfg)
        entries = parse_bib(bib)
        assert len(entries) == 1
        assert entries[0].fields["volume"] == "2"

    def test_round_trip_parse_format(self, tmp_path):
        """An entry written and re-read should have the same field values."""
        cfg = default_config(tmp_path)
        bib = tmp_path / "refs.bib"
        original = make_article()
        insert_entry(bib, original, cfg)
        parsed = parse_bib(bib)
        assert len(parsed) == 1
        e = parsed[0]
        assert e.key == original.key
        assert e.fields["author"] == original.fields["author"]
        assert e.fields["title"] == original.fields["title"]
        assert e.fields["journal"] == original.fields["journal"]
        # Pages: written as en-dash, re-parsed as en-dash
        assert e.fields["pages"] == "49–100"
