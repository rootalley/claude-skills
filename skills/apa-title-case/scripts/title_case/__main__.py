"""CLI entry point: python -m title_case "text to case"

Usage:
    python -m title_case "the quick brown fox"
    echo "hello world" | python -m title_case
    python -m title_case --language fr "le petit prince"
    python -m title_case --style title_case "text"
    python -m title_case --config /path/to/config.toml "text"
    python -m title_case --show-warnings "iPhone is great"
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import title_case
from .config import Config, load_config
from .exceptions import ConfigError, DependencyError, PreserveCaseFileError


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="python -m title_case",
        description="Convert text to APA-style title case.",
    )
    p.add_argument(
        "text",
        nargs="?",
        help="Text to convert. Reads from stdin if omitted.",
    )
    p.add_argument(
        "--language",
        metavar="CODE",
        default="en",
        help="ISO 639-1 language code (default: en).",
    )
    p.add_argument(
        "--config",
        metavar="PATH",
        type=Path,
        default=None,
        help="Override config file location.",
    )
    p.add_argument(
        "--style",
        choices=["apa", "title_case", "sentence_case", "as_provided"],
        default=None,
        help="Override title_case_style for this invocation.",
    )
    p.add_argument(
        "--show-warnings",
        action="store_true",
        help="Print warnings to stderr.",
    )
    return p


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        cfg = load_config(args.config)
    except (ConfigError, DependencyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.style is not None:
        cfg = Config(
            title_case_style=args.style,
            hyphenated_word_capitalization=cfg.hyphenated_word_capitalization,
            title_case_languages=cfg.title_case_languages,
            preserve_case_file=cfg.preserve_case_file,
            preserve_case_user_file=cfg.preserve_case_user_file,
            major_word_length_threshold=cfg.major_word_length_threshold,
            capitalize_after_colon=cfg.capitalize_after_colon,
            warn_on_unknown_mixed_case=cfg.warn_on_unknown_mixed_case,
        )

    text = args.text if args.text is not None else sys.stdin.read().rstrip("\n")

    try:
        result = title_case(text, language=args.language, config=cfg)
    except (PreserveCaseFileError, ConfigError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print(result.text)

    if args.show_warnings and result.warnings:
        for w in result.warnings:
            print(f"warning: {w}", file=sys.stderr)

    return 0


if __name__ == "__main__":
    sys.exit(main())
