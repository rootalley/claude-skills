"""Tests for per-word style dispatch functions."""

import pytest
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from title_case.caser import apply_apa, apply_title_case_style, apply_sentence_case

PC: dict[str, str] = {}
THRESHOLD = 4


def apa(word, *, force=False, pc=PC, mode="both_segments", threshold=THRESHOLD):
    text, warns = apply_apa(word, is_force=force, threshold=threshold,
                             preserve_entries=pc, hyphen_mode=mode, warn_mixed_case=True)
    return text


def apa_warns(word, *, force=False, pc=PC):
    _, warns = apply_apa(word, is_force=force, threshold=THRESHOLD,
                          preserve_entries=pc, hyphen_mode="both_segments", warn_mixed_case=True)
    return warns


def tc(word, *, pc=PC):
    text, _ = apply_title_case_style(word, preserve_entries=pc, warn_mixed_case=True)
    return text


def sc(word, *, force=False, pc=PC):
    text, _ = apply_sentence_case(word, is_force=force, preserve_entries=pc)
    return text


# ── APA: basic capitalization ─────────────────────────────────────────────────


def test_apa_major_word_capitalized():
    assert apa("quick") == "Quick"
    assert apa("brown") == "Brown"
    assert apa("jumps") == "Jumps"


def test_apa_word_at_threshold_capitalized():
    # "over" = 4 letters → capitalize (not in minor list)
    assert apa("over") == "Over"


def test_apa_minor_word_lowercased():
    assert apa("the") == "the"
    assert apa("and") == "and"
    assert apa("in") == "in"
    assert apa("of") == "of"
    assert apa("a") == "a"


def test_apa_minor_word_force_capitalized():
    assert apa("the", force=True) == "The"
    assert apa("in", force=True) == "In"
    assert apa("a", force=True) == "A"


def test_apa_short_nonminor_word_capitalized():
    # "not" (3 letters, not in MINOR_WORDS) → capitalize
    assert apa("not") == "Not"
    # "be" (2 letters, not in MINOR_WORDS) → capitalize
    assert apa("be") == "Be"
    # "is" (2 letters, not in MINOR_WORDS) → capitalize
    assert apa("is") == "Is"


def test_apa_number_capitalized_first_char():
    # Pure numbers: first char is a digit, not alpha; _capitalize returns digit as-is
    result = apa("2026")
    assert result == "2026"


# ── APA: preserve-case ────────────────────────────────────────────────────────


def test_apa_preserve_case_single_word():
    pc = {"iphone": "iPhone"}
    assert apa("iphone", pc=pc) == "iPhone"
    assert apa("IPHONE", pc=pc) == "iPhone"


def test_apa_preserve_case_force_ignored():
    # Preserve-case wins even in force position
    pc = {"macos": "macOS"}
    assert apa("macos", force=True, pc=pc) == "macOS"


# ── APA: hyphenation ─────────────────────────────────────────────────────────


def test_apa_hyphenated_both_segments_force():
    assert apa("self-regulation", force=True) == "Self-Regulation"


def test_apa_hyphenated_both_segments_midtitle():
    assert apa("self-regulation") == "Self-Regulation"


def test_apa_hyphenated_state_of_the_art_force():
    assert apa("state-of-the-art", force=True) == "State-of-the-Art"


def test_apa_hyphenated_first_only():
    assert apa("self-regulation", force=True, mode="first_only") == "Self-regulation"


# ── APA: mixed-case warnings ──────────────────────────────────────────────────


def test_apa_mixed_case_not_in_list_warns():
    warns = apa_warns("iPhone")
    assert len(warns) == 1
    assert "iPhone" in warns[0]
    assert "preserve-case" in warns[0]


def test_apa_mixed_case_in_list_no_warn():
    pc = {"iphone": "iPhone"}
    warns = apa_warns("iPhone", pc=pc)
    assert len(warns) == 0


def test_apa_all_upper_no_warn():
    warns = apa_warns("DNA")
    assert len(warns) == 0


def test_apa_all_lower_no_warn():
    warns = apa_warns("quick")
    assert len(warns) == 0


def test_apa_standard_title_case_no_warn():
    warns = apa_warns("Quick")
    assert len(warns) == 0


# ── Title Case style ──────────────────────────────────────────────────────────


def test_tc_capitalizes_everything():
    assert tc("the") == "The"
    assert tc("and") == "And"
    assert tc("quick") == "Quick"
    assert tc("in") == "In"


def test_tc_preserve_case_wins():
    pc = {"iphone": "iPhone"}
    assert tc("iphone", pc=pc) == "iPhone"


def test_tc_hyphenated_all_segments():
    assert tc("state-of-the-art") == "State-Of-The-Art"
    assert tc("self-regulation") == "Self-Regulation"


def test_tc_hyphenated_preserve_case_per_segment():
    pc = {"latex": "LaTeX"}
    assert tc("learning-latex", pc=pc) == "Learning-LaTeX"


# ── Sentence Case style ───────────────────────────────────────────────────────


def test_sc_first_word_capitalized():
    assert sc("quick", force=True) == "Quick"
    assert sc("the", force=True) == "The"


def test_sc_non_first_word_lowercased():
    assert sc("Quick") == "quick"
    assert sc("The") == "the"
    assert sc("MAJOR") == "major"


def test_sc_preserve_case_always_wins():
    pc = {"iphone": "iPhone"}
    assert sc("iphone", force=False, pc=pc) == "iPhone"
    assert sc("iphone", force=True, pc=pc) == "iPhone"


def test_sc_hyphenated_force_first_segment_only():
    assert sc("self-regulation", force=True) == "Self-regulation"


def test_sc_hyphenated_mid_sentence_all_lower():
    assert sc("self-regulation", force=False) == "self-regulation"
