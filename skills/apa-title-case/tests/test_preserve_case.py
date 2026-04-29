"""Tests for preserve-case file loading."""

import pytest
import warnings as warnings_module
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from title_case.preserve_case import load_preserve_case, PreserveCaseSet
from title_case.exceptions import PreserveCaseFileError

FIXTURES = Path(__file__).parent / "fixtures"
MAIN = FIXTURES / "preserve_case_test.txt"
OOO = FIXTURES / "preserve_case_out_of_order.txt"


# ── loading and structure ────────────────────────────────────────────────────


def test_load_returns_preserve_case_set():
    result = load_preserve_case(MAIN)
    assert isinstance(result, PreserveCaseSet)


def test_entries_keyed_by_lowercase():
    result = load_preserve_case(MAIN)
    assert "ai" in result.entries
    assert "latex" in result.entries
    assert "iphone" in result.entries
    assert "new york times" in result.entries


def test_entries_preserve_original_case():
    result = load_preserve_case(MAIN)
    assert result.entries["ai"] == "AI"
    assert result.entries["latex"] == "LaTeX"
    assert result.entries["iphone"] == "iPhone"
    assert result.entries["macos"] == "macOS"


def test_multi_word_entries_detected():
    result = load_preserve_case(MAIN)
    assert "New York Times" in result.multi_word_entries


def test_single_word_entries_not_in_multi_word():
    result = load_preserve_case(MAIN)
    for entry in result.multi_word_entries:
        assert " " in entry


# ── case-insensitive matching ────────────────────────────────────────────────


def test_lookup_uppercase_input():
    result = load_preserve_case(MAIN)
    assert result.entries.get("IPHONE".lower()) == "iPhone"


def test_lookup_mixed_case_input():
    result = load_preserve_case(MAIN)
    assert result.entries.get("LaTeX".lower()) == "LaTeX"


# ── file format ───────────────────────────────────────────────────────────────


def test_comments_ignored(tmp_path):
    f = tmp_path / "pc.txt"
    f.write_text("# this is a comment\nAPI\n# another comment\nCPU\n")
    result = load_preserve_case(f)
    assert "api" in result.entries
    assert "cpu" in result.entries
    assert not any(k.startswith("#") for k in result.entries)


def test_blank_lines_ignored(tmp_path):
    f = tmp_path / "pc.txt"
    f.write_text("\nAI\n\nAPI\n\n")
    result = load_preserve_case(f)
    assert len(result.entries) == 2


def test_leading_trailing_whitespace_stripped(tmp_path):
    f = tmp_path / "pc.txt"
    f.write_text("  API  \n  CPU  \n")
    result = load_preserve_case(f)
    assert result.entries.get("api") == "API"
    assert result.entries.get("cpu") == "CPU"


# ── alphabetization warning ──────────────────────────────────────────────────


def test_no_warning_for_sorted_file():
    with warnings_module.catch_warnings(record=True) as caught:
        warnings_module.simplefilter("always")
        load_preserve_case(MAIN)
    assert not any(issubclass(w.category, UserWarning) for w in caught)


def test_warning_for_out_of_order_file():
    with warnings_module.catch_warnings(record=True) as caught:
        warnings_module.simplefilter("always")
        load_preserve_case(OOO)
    user_warns = [w for w in caught if issubclass(w.category, UserWarning)]
    assert len(user_warns) >= 1
    assert "out of alphabetical order" in str(user_warns[0].message)


def test_out_of_order_still_loads(tmp_path):
    f = tmp_path / "pc.txt"
    f.write_text("CPU\nAI\n")
    with warnings_module.catch_warnings(record=True):
        warnings_module.simplefilter("always")
        result = load_preserve_case(f)
    assert "cpu" in result.entries
    assert "ai" in result.entries


# ── user file merging ────────────────────────────────────────────────────────


def test_user_file_entries_included(tmp_path):
    main = tmp_path / "main.txt"
    main.write_text("API\nCPU\n")
    user = tmp_path / "user.txt"
    user.write_text("MyTerm\n")
    result = load_preserve_case(main, user)
    assert "myterm" in result.entries
    assert result.entries["myterm"] == "MyTerm"


def test_user_file_wins_on_conflict(tmp_path):
    main = tmp_path / "main.txt"
    main.write_text("iPhone\n")
    user = tmp_path / "user.txt"
    user.write_text("iphone\n")  # user prefers all-lowercase
    result = load_preserve_case(main, user)
    assert result.entries["iphone"] == "iphone"


def test_no_user_file_none(tmp_path):
    main = tmp_path / "main.txt"
    main.write_text("API\n")
    result = load_preserve_case(main, None)
    assert "api" in result.entries


# ── error handling ────────────────────────────────────────────────────────────


def test_missing_main_file_raises(tmp_path):
    with pytest.raises(PreserveCaseFileError, match="Cannot read"):
        load_preserve_case(tmp_path / "nonexistent.txt")


def test_missing_user_file_raises(tmp_path):
    main = tmp_path / "main.txt"
    main.write_text("API\n")
    with pytest.raises(PreserveCaseFileError, match="Cannot read"):
        load_preserve_case(main, tmp_path / "nonexistent_user.txt")


# ── NFC normalization ─────────────────────────────────────────────────────────


def test_nfc_normalization_applied(tmp_path):
    import unicodedata
    # Compose "é" as NFC vs NFD
    nfc_entry = unicodedata.normalize("NFC", "Café")
    nfd_entry = unicodedata.normalize("NFD", "Café")
    f = tmp_path / "pc.txt"
    f.write_bytes(nfd_entry.encode("utf-8") + b"\n")
    result = load_preserve_case(f)
    key = nfc_entry.lower()
    assert key in result.entries
    assert result.entries[key] == nfc_entry
