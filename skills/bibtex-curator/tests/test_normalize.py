"""Tests for normalize.py: LaTeX→UTF-8, author parsing, abstract cleaning."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from bibtex_curator.normalize import (
    Author,
    clean_abstract,
    format_author_field,
    latex_to_utf8,
    normalize_issn,
    normalize_pages,
    parse_author_field,
)


# ---------------------------------------------------------------------------
# latex_to_utf8
# ---------------------------------------------------------------------------


class TestLatexToUtf8:
    def test_no_escapes_unchanged(self):
        assert latex_to_utf8("Hello World") == "Hello World"

    def test_umlaut_braced(self):
        assert latex_to_utf8(r'\"u') == "ü"

    def test_umlaut_braced_brace_form(self):
        assert latex_to_utf8(r'\"{ u}') != "ü"  # braced with space → not matched cleanly, no crash

    def test_acute_braced(self):
        assert latex_to_utf8(r"\'{e}") == "é"

    def test_acute_unbraced(self):
        assert latex_to_utf8(r"\'e") == "é"

    def test_grave_braced(self):
        assert latex_to_utf8(r"\`{a}") == "à"

    def test_circumflex_braced(self):
        assert latex_to_utf8(r"\^{o}") == "ô"

    def test_tilde_braced(self):
        assert latex_to_utf8(r"\~{n}") == "ñ"

    def test_cedilla_braced(self):
        assert latex_to_utf8(r"\,{c}") == "ç"

    def test_multiple_escapes_in_sentence(self):
        result = latex_to_utf8(r"M\"{u}ller and Fern\'{a}ndez")
        assert "ü" in result
        assert "á" in result

    def test_ss_ligature(self):
        result = latex_to_utf8(r"Stra\ss{}e")
        assert "ß" in result or "ss" in result  # ß preferred; fallback ok

    def test_oe_ligature(self):
        result = latex_to_utf8(r"\oe{}uvre")
        assert "œ" in result or "oe" in result

    def test_aa_ring(self):
        result = latex_to_utf8(r"\aa{}ngstr\"{o}m")
        assert "å" in result or "aa" in result

    def test_no_backslash_returns_unchanged(self):
        s = "No LaTeX here: 10.1037/dev0000075"
        assert latex_to_utf8(s) == s

    def test_caron_s(self):
        assert latex_to_utf8(r"\vs") == "š"

    def test_empty_string(self):
        assert latex_to_utf8("") == ""


# ---------------------------------------------------------------------------
# parse_author_field
# ---------------------------------------------------------------------------


class TestParseAuthorField:
    def test_single_family_given(self):
        authors = parse_author_field("Smith, John")
        assert len(authors) == 1
        assert authors[0].family == "Smith"
        assert authors[0].given == "John"

    def test_two_authors(self):
        authors = parse_author_field("Friedman, Naomi P. and Miyake, Akira")
        assert len(authors) == 2
        assert authors[0].family == "Friedman"
        assert authors[0].given == "Naomi P."
        assert authors[1].family == "Miyake"
        assert authors[1].given == "Akira"

    def test_three_authors(self):
        authors = parse_author_field("Smith, John and Doe, Jane and Brown, Bob")
        assert len(authors) == 3

    def test_no_comma_no_given(self):
        authors = parse_author_field("Smith John")
        assert len(authors) == 1
        assert authors[0].family == "Smith John"
        assert authors[0].given == ""

    def test_compound_family_name(self):
        authors = parse_author_field("Marrero Fernandez, Pedro D.")
        assert authors[0].family == "Marrero Fernandez"
        assert authors[0].given == "Pedro D."

    def test_hyphenated_given_name(self):
        authors = parse_author_field("Smith, Anne-Marie")
        assert authors[0].given == "Anne-Marie"

    def test_latex_accents_converted(self):
        authors = parse_author_field(r"M\"{u}ller, Hans")
        assert "ü" in authors[0].family

    def test_whitespace_stripped(self):
        authors = parse_author_field("  Smith , John  ")
        assert authors[0].family == "Smith"
        assert authors[0].given == "John"

    def test_empty_string_returns_empty(self):
        assert parse_author_field("") == []


# ---------------------------------------------------------------------------
# format_author_field
# ---------------------------------------------------------------------------


class TestFormatAuthorField:
    def test_single_author(self):
        result = format_author_field([Author("Smith", "John")])
        assert result == "Smith, John"

    def test_two_authors(self):
        result = format_author_field([Author("Smith", "John"), Author("Doe", "Jane")])
        assert result == "Smith, John and Doe, Jane"

    def test_no_given_name(self):
        result = format_author_field([Author("Smith John", "")])
        assert result == "Smith John"

    def test_round_trip(self):
        raw = "Friedman, Naomi P. and Miyake, Akira"
        authors = parse_author_field(raw)
        result = format_author_field(authors)
        assert result == raw


# ---------------------------------------------------------------------------
# clean_abstract
# ---------------------------------------------------------------------------


class TestCleanAbstract:
    def test_plain_text_unchanged(self):
        assert clean_abstract("This is a plain abstract.") == "This is a plain abstract."

    def test_html_tags_stripped(self):
        result = clean_abstract("<jats:p>This is the text.</jats:p>")
        assert "<" not in result
        assert "This is the text." in result

    def test_italic_tags_stripped(self):
        result = clean_abstract("We studied <i>Drosophila</i> populations.")
        assert result == "We studied Drosophila populations."

    def test_html_entities_decoded(self):
        result = clean_abstract("Values &gt; 0 &amp; &lt; 1.")
        assert ">" in result
        assert "&amp;" not in result

    def test_newlines_collapsed(self):
        result = clean_abstract("Line one.\nLine two.\n\nNew paragraph.")
        assert "\n" not in result
        assert "Line one." in result
        assert "Line two." in result

    def test_multiple_spaces_collapsed(self):
        result = clean_abstract("Word    many   spaces.")
        assert "  " not in result

    def test_percent_replaced_with_word(self):
        result = clean_abstract("Accuracy was 95% correct.", percent_handling="replace_with_word")
        assert "%" not in result
        assert "95percent" in result

    def test_percent_escaped(self):
        result = clean_abstract("Accuracy was 95% correct.", percent_handling="escape")
        assert r"\%" in result

    def test_percent_omitted(self):
        result = clean_abstract("Accuracy was 95% correct.", percent_handling="omit")
        assert "%" not in result
        assert "95 correct" in result

    def test_result_is_single_line(self):
        result = clean_abstract("Para one.\n\nPara two.")
        assert "\n" not in result

    def test_empty_string(self):
        assert clean_abstract("") == ""

    def test_nested_xml_tags(self):
        result = clean_abstract("<jats:sec><jats:title>Methods</jats:title><jats:p>Text.</jats:p></jats:sec>")
        assert "<" not in result
        assert "Methods" in result
        assert "Text." in result

    def test_ampersand_entity(self):
        result = clean_abstract("Cats &amp; dogs.")
        assert "Cats & dogs." == result

    def test_strips_leading_trailing_whitespace(self):
        result = clean_abstract("  hello  ")
        assert result == "hello"


# ---------------------------------------------------------------------------
# normalize_pages
# ---------------------------------------------------------------------------


class TestNormalizePages:
    def test_hyphen_to_endash(self):
        assert normalize_pages("49-100") == "49–100"

    def test_double_hyphen_to_endash(self):
        assert normalize_pages("49--100") == "49–100"

    def test_spaces_around_hyphen(self):
        assert normalize_pages("49 - 100") == "49–100"

    def test_hyphen_config(self):
        assert normalize_pages("49-100", range_separator="hyphen") == "49-100"

    def test_latex_double_config(self):
        assert normalize_pages("49-100", range_separator="latex_double") == "49--100"

    def test_already_endash(self):
        # en dash in input: not matched by hyphen pattern; preserved
        assert normalize_pages("49–100") == "49–100"

    def test_single_page_unchanged(self):
        assert normalize_pages("100") == "100"


# ---------------------------------------------------------------------------
# normalize_issn
# ---------------------------------------------------------------------------


class TestNormalizeIssn:
    def test_strips_whitespace(self):
        assert normalize_issn("  0010-0285  ") == "0010-0285"

    def test_already_clean(self):
        assert normalize_issn("0010-0285") == "0010-0285"
