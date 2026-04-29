"""End-to-end integration tests including §10.3 anchor cases."""

import pytest
from pathlib import Path

from title_case import title_case
from helpers import make_config


def apa(text: str, *, hyphen_mode: str = "both_segments") -> str:
    cfg = make_config(style="apa", hyphen_mode=hyphen_mode)
    return title_case(text, config=cfg).text


def tc_style(text: str) -> str:
    cfg = make_config(style="title_case")
    return title_case(text, config=cfg).text


def sc_style(text: str) -> str:
    cfg = make_config(style="sentence_case")
    return title_case(text, config=cfg).text


# ── §10.3 anchor cases — APA both_segments ───────────────────────────────────


def test_anchor_quick_brown_fox(tmp_path):
    assert apa("the quick brown fox jumps over the lazy dog") == \
        "The Quick Brown Fox Jumps Over the Lazy Dog"


def test_anchor_state_of_the_art():
    assert apa(
        "a state-of-the-art method for bibtex reference file management"
    ) == "A State-of-the-Art Method for BibTeX Reference File Management"


def test_anchor_self_regulation(tmp_path):
    assert apa("self-regulation in early childhood") == \
        "Self-Regulation in Early Childhood"


def test_anchor_dna(tmp_path):
    assert apa("the role of dna in genetic disorders") == \
        "The Role of DNA in Genetic Disorders"


def test_anchor_covid(tmp_path):
    assert apa("effects of covid-19 on remote work") == \
        "Effects of COVID-19 on Remote Work"


def test_anchor_iphone_colon(tmp_path):
    assert apa("iphone vs android: a comparison") == \
        "iPhone vs Android: A Comparison"


def test_anchor_latex(tmp_path):
    assert apa("learning latex for academic writing") == \
        "Learning LaTeX for Academic Writing"


def test_anchor_executive_functions(tmp_path):
    assert apa("the unity and diversity of executive functions") == \
        "The Unity and Diversity of Executive Functions"


def test_anchor_co_author_first_word(tmp_path):
    assert apa("co-author of the paper") == \
        "Co-Author of the Paper"


def test_anchor_co_author_mid_title(tmp_path):
    assert apa("the co-author of the paper") == \
        "The Co-Author of the Paper"


def test_anchor_wild_things(tmp_path):
    assert apa("where the wild things are") == \
        "Where the Wild Things Are"


def test_anchor_to_be_or_not(tmp_path):
    assert apa("to be or not to be") == \
        "To Be or Not to Be"


# ── §10.3 anchor cases — APA first_only ──────────────────────────────────────


def test_anchor_first_only_state_of_the_art(tmp_path):
    assert apa("a state-of-the-art method", hyphen_mode="first_only") == \
        "A State-of-the-art Method"


def test_anchor_first_only_self_regulation(tmp_path):
    assert apa("self-regulation in early childhood", hyphen_mode="first_only") == \
        "Self-regulation in Early Childhood"


# ── multi-word preserve-case ──────────────────────────────────────────────────


def test_multiword_preserve_case(tmp_path):
    from title_case.config import Config
    from pathlib import Path
    pc = tmp_path / "pc.txt"
    pc.write_text("New York Times\niPhone\n")
    cfg = Config(
        title_case_style="apa",
        hyphenated_word_capitalization="both_segments",
        title_case_languages=["en"],
        preserve_case_file=pc,
        preserve_case_user_file=None,
        major_word_length_threshold=4,
        capitalize_after_colon=True,
        warn_on_unknown_mixed_case=True,
    )
    result = title_case("reading the new york times on iphone", config=cfg)
    assert result.text == "Reading the New York Times on iPhone"


# ── post-colon capitalization ─────────────────────────────────────────────────


def test_post_colon_minor_word_capitalized(tmp_path):
    assert apa("iphone vs android: a comparison") == \
        "iPhone vs Android: A Comparison"


def test_post_colon_disabled(tmp_path):
    cfg = make_config(capitalize_after_colon=False)
    result = title_case("title: a subtitle", config=cfg)
    assert result.text == "Title: a Subtitle"


# ── title_case style ──────────────────────────────────────────────────────────


def test_tc_all_words_capitalized(tmp_path):
    assert tc_style("the quick brown fox") == "The Quick Brown Fox"


def test_tc_minor_words_also_capitalized(tmp_path):
    assert tc_style("to be or not to be") == "To Be Or Not To Be"


# ── sentence case style ───────────────────────────────────────────────────────


def test_sc_only_first_capitalized(tmp_path):
    assert sc_style("the quick brown fox") == "The quick brown fox"


def test_sc_preserve_case_mid_sentence(tmp_path):
    assert sc_style("learning latex for academic writing") == \
        "Learning LaTeX for academic writing"


# ── preserve-case: colon trigger with sentence ending ────────────────────────


def test_post_period_capitalized(tmp_path):
    assert apa("end. start again") == "End. Start Again"


def test_post_em_dash_capitalized(tmp_path):
    assert apa("mind—body connection") == "Mind—Body Connection"
