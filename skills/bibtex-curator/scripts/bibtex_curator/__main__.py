"""CLI entry point: ``python -m bibtex_curator`` (§12.4)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .bib_io import format_entry
from .config import DEFAULT_CONFIG_PATH, load_config, load_config_with_defaults
from .exceptions import (
    BibFileError,
    ConfigError,
    DependencyError,
    DuplicateError,
    LookupError,
    PDFError,
)
from .orchestrator import (
    BibSnippetInput,
    CitationInput,
    PDFInput,
    add_entry,
    validate_bib,
)

# ---------------------------------------------------------------------------
# Bib file discovery
# ---------------------------------------------------------------------------


def _discover_bib(cwd: Path) -> Path | None:
    """Return the single .bib file in *cwd* or ``cwd/bib/``, or None."""
    candidates: list[Path] = list(cwd.glob("*.bib")) + list((cwd / "bib").glob("*.bib"))
    if len(candidates) == 1:
        return candidates[0]
    return None


def _resolve_bib(bib_arg: str | None) -> Path:
    if bib_arg:
        p = Path(bib_arg)
        if not p.parent.exists():
            p.parent.mkdir(parents=True, exist_ok=True)
        return p
    discovered = _discover_bib(Path.cwd())
    if discovered:
        return discovered
    _die(
        "No .bib file found in the current directory or bib/ subdirectory.\n"
        "Pass --bib PATH to specify one (it will be created if it does not exist)."
    )


# ---------------------------------------------------------------------------
# Output helpers
# ---------------------------------------------------------------------------


def _die(msg: str, code: int = 1) -> None:
    print(f"Error: {msg}", file=sys.stderr)
    sys.exit(code)


def _print_result(result, config) -> None:
    print()
    print(format_entry(result.entry, config))
    print()
    if result.warnings:
        print("Warnings:")
        for w in result.warnings:
            print(f"  ⚠  {w}")
        print()
    print(f"Sources: {', '.join(result.sources_used) or 'none'}")
    status = "Written" if result.written else "Dry run — not written"
    print(f"Status:  {status}")
    if result.written:
        print(f"Key:     {result.citation_key}")
        print(f"Bib:     {result.bib_path}")
    if result.pdf_destination and result.written:
        print(f"PDF:     {result.pdf_destination}")


# ---------------------------------------------------------------------------
# Sub-commands
# ---------------------------------------------------------------------------


def _cmd_add(args: argparse.Namespace) -> None:
    # Resolve config
    config_path = Path(args.config) if args.config else None
    try:
        config = load_config_with_defaults(config_path)
    except ConfigError as exc:
        _die(str(exc))

    bib_path = _resolve_bib(args.bib)

    # Determine dry_run
    if args.no_dry_run or args.yes:
        dry_run = False
    else:
        dry_run = None  # use config default

    # Build input object
    input_data = None
    if args.pdf:
        hint_doi = getattr(args, "doi", None)
        input_data = PDFInput(
            pdf_path=Path(args.pdf),
            user_hint_doi=hint_doi,
        )
    elif args.snippet:
        input_data = BibSnippetInput(snippet_text=args.snippet)
    elif args.snippet_file:
        p = Path(args.snippet_file)
        if not p.exists():
            _die(f"Snippet file not found: {p}")
        input_data = BibSnippetInput(snippet_text=p.read_text(encoding="utf-8"))
    elif args.title or args.author or args.year:
        input_data = CitationInput(
            title=args.title,
            author=args.author,
            year=int(args.year) if args.year else None,
        )
    else:
        _die(
            "Specify one of: --pdf, --snippet, --snippet-file, or --title/--author/--year"
        )

    try:
        result = add_entry(input_data, bib_path, config=config, dry_run=dry_run)
    except DuplicateError as exc:
        print(f"Duplicate: {exc}", file=sys.stderr)
        sys.exit(2)
    except (LookupError, PDFError, BibFileError, DependencyError) as exc:
        _die(str(exc))
    except ConfigError as exc:
        _die(str(exc))

    _print_result(result, config)

    # Dry-run prompt when not auto-approved
    if not result.written and dry_run is not False:
        print("\nApprove and write? [y/N] ", end="", flush=True)
        answer = ""
        try:
            answer = input().strip().lower()
        except (EOFError, KeyboardInterrupt):
            pass
        if answer in ("y", "yes"):
            try:
                result2 = add_entry(input_data, bib_path, config=config, dry_run=False)
                print(f"\nWritten: {result2.citation_key} → {result2.bib_path}")
            except DuplicateError as exc:
                print(f"Duplicate: {exc}", file=sys.stderr)
                sys.exit(2)
            except Exception as exc:
                _die(str(exc))
        else:
            print("Aborted.")


def _cmd_validate(args: argparse.Namespace) -> None:
    config_path = Path(args.config) if args.config else None
    try:
        config = load_config_with_defaults(config_path)
    except ConfigError as exc:
        _die(str(exc))

    bib_path = _resolve_bib(args.bib)
    if not bib_path.exists():
        _die(f"Bib file not found: {bib_path}")

    report = validate_bib(bib_path, config=config)
    print(f"Checked {report.checked} entries in {bib_path}")
    if report.issues:
        print(f"{len(report.issues)} issue(s):")
        for issue in report.issues:
            print(f"  ⚠  {issue}")
        sys.exit(1)
    else:
        print("No issues found.")


# ---------------------------------------------------------------------------
# Argument parser
# ---------------------------------------------------------------------------


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="python -m bibtex_curator",
        description="Maintain a BibLaTeX bibliography: add entries, validate consistency.",
    )
    sub = p.add_subparsers(dest="command", required=True)

    # -- add --
    add_p = sub.add_parser("add", help="Add a new entry to a .bib file.")
    add_p.add_argument("--pdf", metavar="PATH", help="Mode A: extract DOI from PDF.")
    add_p.add_argument("--doi", metavar="DOI", help="Hint DOI when using --pdf.")
    add_p.add_argument("--snippet", metavar="TEXT", help="Mode B: raw BibTeX snippet.")
    add_p.add_argument("--snippet-file", metavar="PATH", help="Mode B: BibTeX snippet from file.")
    add_p.add_argument("--title", metavar="TEXT", help="Mode C: paper title for Crossref search.")
    add_p.add_argument("--author", metavar="TEXT", help="Mode C: author name hint.")
    add_p.add_argument("--year", metavar="INT", help="Mode C: publication year hint.")
    add_p.add_argument("--bib", metavar="PATH", help="Target .bib file.")
    add_p.add_argument("--config", metavar="PATH", help="Config file override.")
    add_p.add_argument("--no-dry-run", action="store_true", help="Write immediately.")
    add_p.add_argument("--yes", action="store_true", help="Auto-approve all prompts.")

    # -- validate --
    val_p = sub.add_parser("validate", help="Check a .bib file for consistency issues.")
    val_p.add_argument("--bib", metavar="PATH", help="Target .bib file.")
    val_p.add_argument("--config", metavar="PATH", help="Config file override.")

    return p


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def main() -> None:
    parser = _build_parser()
    args = parser.parse_args()
    if args.command == "add":
        _cmd_add(args)
    elif args.command == "validate":
        _cmd_validate(args)
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
