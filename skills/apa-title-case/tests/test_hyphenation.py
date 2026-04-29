"""Tests for hyphenated-word capitalization handler."""

import pytest
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from title_case.hyphenation import apply_hyphenation

PC: dict[str, str] = {}        # empty preserve_case
THRESHOLD = 4


def h(word: str, *, force: bool = False, mode: str = "both_segments",
      pc: dict = PC) -> str:
    return apply_hyphenation(word, is_force=force, mode=mode,
                             threshold=THRESHOLD, preserve_entries=pc)


# ── preserve_input ────────────────────────────────────────────────────────────


def test_preserve_input_returns_as_is():
    assert h("self-regulation", mode="preserve_input") == "self-regulation"
    assert h("STATE-OF-THE-ART", mode="preserve_input") == "STATE-OF-THE-ART"


# ── both_segments — first word (force=True) ───────────────────────────────────


def test_both_segments_first_word_simple():
    assert h("self-regulation", force=True) == "Self-Regulation"


def test_both_segments_first_word_problem_solving():
    assert h("problem-solving", force=True) == "Problem-Solving"


def test_both_segments_first_word_co_author():
    # "co" (2 letters, not minor) → capitalized; "author" (6 letters) → capitalized
    assert h("co-author", force=True) == "Co-Author"


def test_both_segments_first_word_state_of_the_art():
    # "of" and "the" are minor words → lowercase despite force on first segment
    assert h("state-of-the-art", force=True) == "State-of-the-Art"


def test_both_segments_first_word_re_evaluation():
    assert h("re-evaluation", force=True) == "Re-Evaluation"


# ── both_segments — mid-title (force=False) ───────────────────────────────────


def test_both_segments_mid_title_major_word():
    # "self" (4 letters, not minor) → capitalize; "regulation" (10) → capitalize
    assert h("self-regulation", force=False) == "Self-Regulation"


def test_both_segments_mid_title_state_of_the_art():
    # "state" (5 letters) → capitalize; "of"/"the" minor → lower; "art" not minor → capitalize
    assert h("state-of-the-art", force=False) == "State-of-the-Art"


def test_both_segments_mid_title_minor_leading():
    # "of-course" — "of" is minor → lowercase; "course" (6 letters) → capitalize
    assert h("of-course", force=False) == "of-Course"


# ── first_only — first word (force=True) ─────────────────────────────────────


def test_first_only_first_word_self_regulation():
    assert h("self-regulation", force=True, mode="first_only") == "Self-regulation"


def test_first_only_first_word_state_of_the_art():
    assert h("state-of-the-art", force=True, mode="first_only") == "State-of-the-art"


def test_first_only_first_word_co_author():
    assert h("co-author", force=True, mode="first_only") == "Co-author"


# ── first_only — mid-title (force=False) ─────────────────────────────────────


def test_first_only_mid_title_major_leading():
    # "self" (4 letters) → capitalize; "regulation" → first_only → lowercase
    assert h("self-regulation", force=False, mode="first_only") == "Self-regulation"


def test_first_only_mid_title_minor_leading():
    # "of" is minor → lowercase; "course" → first_only only applies to first → lowercase
    assert h("of-course", force=False, mode="first_only") == "of-course"


def test_first_only_mid_title_state_of_the_art():
    assert h("state-of-the-art", force=False, mode="first_only") == "State-of-the-art"


# ── preserve-case entries in segments ────────────────────────────────────────


def test_preserve_case_segment_wins():
    pc = {"macos": "macOS"}
    assert h("macos-specific", force=True, pc=pc) == "macOS-Specific"


def test_preserve_case_second_segment_both_mode():
    pc = {"latex": "LaTeX"}
    # first_only: second segment lowercased → "for-latex"
    # but preserve entry wins
    assert h("for-latex", force=False, mode="first_only", pc=pc) == "for-LaTeX"


def test_preserve_case_second_segment_both_segments():
    pc = {"latex": "LaTeX"}
    assert h("learning-latex", force=False, mode="both_segments", pc=pc) == "Learning-LaTeX"


# ── multi-segment (three or more hyphens) ────────────────────────────────────


def test_three_segment_both():
    assert h("state-of-the-art", force=True) == "State-of-the-Art"


def test_three_segment_first_only():
    assert h("state-of-the-art", force=True, mode="first_only") == "State-of-the-art"


# ── no hyphen (graceful handling) ────────────────────────────────────────────


def test_no_hyphen_returns_unchanged():
    # Without a hyphen the function should return unchanged (non-hyphenated
    # words are handled by the caller, not this module)
    assert h("hello", force=True) == "hello"
    assert h("hello", force=False) == "hello"
