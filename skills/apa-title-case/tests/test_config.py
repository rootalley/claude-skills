"""Tests for config loading and validation."""

import pytest
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from title_case.config import load_config, Config
from title_case.exceptions import ConfigError


def write_config(tmp_path: Path, content: str, preserve_exists: bool = True) -> Path:
    """Write a config.toml and an optional preserve_case.txt to tmp_path."""
    if preserve_exists:
        (tmp_path / "preserve_case.txt").write_text("# test\n")
    cfg = tmp_path / "config.toml"
    cfg.write_text(content, encoding="utf-8")
    return cfg


# ── happy path ──────────────────────────────────────────────────────────────


def test_load_minimal_valid_config(tmp_path):
    cfg = write_config(tmp_path, 'preserve_case_file = "preserve_case.txt"\n')
    result = load_config(cfg)
    assert isinstance(result, Config)
    assert result.title_case_style == "apa"
    assert result.hyphenated_word_capitalization == "both_segments"
    assert result.title_case_languages == ["en"]
    assert result.major_word_length_threshold == 4
    assert result.capitalize_after_colon is True
    assert result.warn_on_unknown_mixed_case is True
    assert result.preserve_case_user_file is None


def test_load_all_options_explicit(tmp_path):
    (tmp_path / "preserve_case.txt").write_text("")
    (tmp_path / "user.txt").write_text("")
    cfg = tmp_path / "config.toml"
    cfg.write_text(
        'title_case_style = "title_case"\n'
        'hyphenated_word_capitalization = "first_only"\n'
        'title_case_languages = ["en", "fr"]\n'
        'preserve_case_file = "preserve_case.txt"\n'
        'preserve_case_user_file = "user.txt"\n'
        'major_word_length_threshold = 5\n'
        'capitalize_after_colon = false\n'
        'warn_on_unknown_mixed_case = false\n',
        encoding="utf-8",
    )
    result = load_config(cfg)
    assert result.title_case_style == "title_case"
    assert result.hyphenated_word_capitalization == "first_only"
    assert result.title_case_languages == ["en", "fr"]
    assert result.major_word_length_threshold == 5
    assert result.capitalize_after_colon is False
    assert result.warn_on_unknown_mixed_case is False
    assert result.preserve_case_user_file == tmp_path / "user.txt"


def test_preserve_case_user_file_empty_string_ok(tmp_path):
    """Empty string disables user file without requiring a path check."""
    cfg = write_config(
        tmp_path,
        'preserve_case_file = "preserve_case.txt"\n'
        'preserve_case_user_file = ""\n',
    )
    result = load_config(cfg)
    assert result.preserve_case_user_file is None


def test_absolute_preserve_case_path(tmp_path):
    pc = tmp_path / "my_preserve.txt"
    pc.write_text("")
    cfg = tmp_path / "config.toml"
    cfg.write_text(f'preserve_case_file = "{pc}"\n', encoding="utf-8")
    result = load_config(cfg)
    assert result.preserve_case_file == pc


# ── missing / malformed file ─────────────────────────────────────────────────


def test_missing_config_file_raises(tmp_path):
    with pytest.raises(ConfigError, match="not found"):
        load_config(tmp_path / "nonexistent.toml")


def test_malformed_toml_raises(tmp_path):
    cfg = tmp_path / "config.toml"
    cfg.write_text("this is not valid toml ===\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="malformed"):
        load_config(cfg)


# ── validation failures ───────────────────────────────────────────────────────


def test_invalid_title_case_style(tmp_path):
    cfg = write_config(
        tmp_path,
        'title_case_style = "chicago"\npreserve_case_file = "preserve_case.txt"\n',
    )
    with pytest.raises(ConfigError, match="title_case_style"):
        load_config(cfg)


def test_invalid_hyphenated_word_capitalization(tmp_path):
    cfg = write_config(
        tmp_path,
        'hyphenated_word_capitalization = "none"\npreserve_case_file = "preserve_case.txt"\n',
    )
    with pytest.raises(ConfigError, match="hyphenated_word_capitalization"):
        load_config(cfg)


def test_invalid_title_case_languages_not_list(tmp_path):
    cfg = write_config(
        tmp_path,
        'title_case_languages = "en"\npreserve_case_file = "preserve_case.txt"\n',
    )
    with pytest.raises(ConfigError, match="title_case_languages"):
        load_config(cfg)


def test_invalid_major_word_length_threshold_zero(tmp_path):
    cfg = write_config(
        tmp_path,
        'major_word_length_threshold = 0\npreserve_case_file = "preserve_case.txt"\n',
    )
    with pytest.raises(ConfigError, match="major_word_length_threshold"):
        load_config(cfg)


def test_invalid_major_word_length_threshold_bool(tmp_path):
    cfg = write_config(
        tmp_path,
        'major_word_length_threshold = true\npreserve_case_file = "preserve_case.txt"\n',
    )
    with pytest.raises(ConfigError, match="major_word_length_threshold"):
        load_config(cfg)


def test_missing_preserve_case_file(tmp_path):
    cfg = tmp_path / "config.toml"
    cfg.write_text('preserve_case_file = "nope.txt"\n', encoding="utf-8")
    with pytest.raises(ConfigError, match="preserve_case_file"):
        load_config(cfg)


def test_missing_preserve_case_user_file(tmp_path):
    cfg = write_config(
        tmp_path,
        'preserve_case_file = "preserve_case.txt"\n'
        'preserve_case_user_file = "nope.txt"\n',
    )
    with pytest.raises(ConfigError, match="preserve_case_user_file"):
        load_config(cfg)


def test_error_message_lists_all_failures(tmp_path):
    """Multiple validation failures should all appear in the error message."""
    cfg = tmp_path / "config.toml"
    cfg.write_text(
        'title_case_style = "bad"\n'
        'preserve_case_file = "missing.txt"\n',
        encoding="utf-8",
    )
    with pytest.raises(ConfigError) as exc_info:
        load_config(cfg)
    msg = str(exc_info.value)
    assert "title_case_style" in msg
    assert "preserve_case_file" in msg
