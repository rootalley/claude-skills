"""Tests for APA title case integration (§6.2, step 11)."""

import sys
from pathlib import Path
from dataclasses import replace

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from bibtex_curator.config import load_config, SKILL_DIR
from bibtex_curator.title_case_integration import apply_title_case


def cfg(tmp_path: Path, content: str = "") -> object:
    p = tmp_path / "config.toml"
    p.write_text(content, encoding="utf-8")
    return load_config(p)


class TestApplyTitleCase:
    def test_apply_mode_capitalises_title(self, tmp_path):
        c = cfg(tmp_path, 'title_case = "apply"\n')
        result = apply_title_case("the unity and diversity of executive functions", c)
        assert result[0].isupper()
        assert "Unity" in result
        assert "Diversity" in result

    def test_apply_mode_lowercases_minor_words(self, tmp_path):
        c = cfg(tmp_path, 'title_case = "apply"\n')
        result = apply_title_case("memory in the brain and behavior", c)
        # "in" and "and" and "the" are minor words — should be lowercase mid-title
        assert result.startswith("Memory")
        assert " in " in result
        assert " the " in result
        assert " and " in result

    def test_preserve_input_returns_unchanged(self, tmp_path):
        c = cfg(tmp_path, 'title_case = "preserve_input"\n')
        raw = "all lowercase title that stays unchanged"
        assert apply_title_case(raw, c) == raw

    def test_preserve_input_does_not_import_sibling(self, tmp_path, monkeypatch):
        # Even if sibling path is invalid, preserve_input should not touch it
        c = cfg(tmp_path, 'title_case = "preserve_input"\n')
        bad_path = tmp_path / "nonexistent"
        c = replace(c, apa_title_case_path=bad_path)
        result = apply_title_case("hello world", c)
        assert result == "hello world"

    def test_invalid_path_raises_dependency_error(self, tmp_path):
        from bibtex_curator.exceptions import DependencyError
        c = cfg(tmp_path, 'title_case = "apply"\n')
        c = replace(c, apa_title_case_path=tmp_path / "nonexistent_skill")
        with pytest.raises(DependencyError):
            apply_title_case("some title", c)

    def test_already_correct_case_unchanged(self, tmp_path):
        c = cfg(tmp_path, 'title_case = "apply"\n')
        text = "Executive Functions"
        result = apply_title_case(text, c)
        assert "Executive" in result
        assert "Functions" in result

    def test_returns_string(self, tmp_path):
        c = cfg(tmp_path, 'title_case = "apply"\n')
        result = apply_title_case("a brief test", c)
        assert isinstance(result, str)
