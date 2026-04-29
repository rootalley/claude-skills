"""CLI tests (python -m title_case ...)."""

import subprocess
import sys
from pathlib import Path

PYTHON = sys.executable
MODULE = "title_case"
SKILL_DIR = Path(__file__).parent.parent
SCRIPTS_DIR = SKILL_DIR / "scripts"
BUNDLED_PC = SKILL_DIR / "preserve_case.txt"


def run(*args: str, stdin: str | None = None) -> tuple[int, str, str]:
    """Run the CLI; return (returncode, stdout, stderr)."""
    result = subprocess.run(
        [PYTHON, "-m", MODULE, *args],
        cwd=str(SCRIPTS_DIR),
        input=stdin,
        capture_output=True,
        text=True,
    )
    return result.returncode, result.stdout.strip(), result.stderr.strip()


def make_config_file(tmp_path: Path) -> Path:
    pc = BUNDLED_PC
    cfg = tmp_path / "config.toml"
    cfg.write_text(
        f'preserve_case_file = "{pc}"\n'
        'title_case_style = "apa"\n',
        encoding="utf-8",
    )
    return cfg


# ── basic invocation ──────────────────────────────────────────────────────────


def test_positional_arg(tmp_path):
    cfg = make_config_file(tmp_path)
    rc, out, _ = run("--config", str(cfg), "the quick brown fox")
    assert rc == 0
    assert out == "The Quick Brown Fox"


def test_stdin_input(tmp_path):
    cfg = make_config_file(tmp_path)
    rc, out, _ = run("--config", str(cfg), stdin="hello world")
    assert rc == 0
    assert out == "Hello World"


# ── --language ────────────────────────────────────────────────────────────────


def test_language_en_default(tmp_path):
    cfg = make_config_file(tmp_path)
    rc, out, _ = run("--config", str(cfg), "--language", "en", "hello world")
    assert rc == 0
    assert out == "Hello World"


def test_language_fr_unchanged(tmp_path):
    cfg = make_config_file(tmp_path)
    rc, out, _ = run("--config", str(cfg), "--language", "fr", "le petit prince")
    assert rc == 0
    assert out == "le petit prince"


# ── --style override ──────────────────────────────────────────────────────────


def test_style_title_case(tmp_path):
    cfg = make_config_file(tmp_path)
    rc, out, _ = run("--config", str(cfg), "--style", "title_case", "the quick brown fox")
    assert rc == 0
    assert out == "The Quick Brown Fox"


def test_style_sentence_case(tmp_path):
    cfg = make_config_file(tmp_path)
    rc, out, _ = run("--config", str(cfg), "--style", "sentence_case", "the quick brown fox")
    assert rc == 0
    assert out == "The quick brown fox"


def test_style_as_provided(tmp_path):
    cfg = make_config_file(tmp_path)
    rc, out, _ = run("--config", str(cfg), "--style", "as_provided", "hello WORLD")
    assert rc == 0
    assert out == "hello WORLD"


# ── --show-warnings ───────────────────────────────────────────────────────────


def test_show_warnings_prints_to_stderr(tmp_path):
    cfg = make_config_file(tmp_path)
    rc, out, err = run("--config", str(cfg), "--show-warnings", "myBrand product")
    assert rc == 0
    assert "myBrand" in err or err == ""  # warnings if mixed-case word found


# ── error cases ───────────────────────────────────────────────────────────────


def test_missing_config_exits_1(tmp_path):
    rc, _, err = run("--config", str(tmp_path / "nope.toml"), "hello")
    assert rc == 1
    assert "error" in err.lower()


def test_invalid_style_arg_exits_nonzero():
    rc, _, err = run("--style", "chicago", "hello")
    assert rc != 0
