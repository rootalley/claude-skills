"""Configuration loading and validation for the bibtex-curator skill."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .exceptions import ConfigError

# scripts/bibtex_curator/config.py → scripts/bibtex_curator/ → scripts/ → skill root
SKILL_DIR = Path(__file__).parent.parent.parent
DEFAULT_CONFIG_PATH = SKILL_DIR / "config.toml"
DEFAULT_CACHE_DIR = Path.home() / ".cache" / "bibtex-curator"

_VALID: dict[str, frozenset[str]] = {
    "date_field":            frozenset({"date", "year"}),
    "title_protection":      frozenset({"double_brace", "single_brace", "none"}),
    "range_separator":       frozenset({"endash", "hyphen", "latex_double"}),
    "author_name_order":     frozenset({"family_given", "given_family"}),
    "issn_format":           frozenset({"combined", "print_only", "online_only", "crossref_default"}),
    "unicode_mode":          frozenset({"utf8", "latex_escape", "xetex_safe"}),
    "title_case":            frozenset({"apply", "preserve_input"}),
    "key_style":             frozenset({"doi_prefix", "doi_only", "author_year", "author_year_word"}),
    "key_fallback":          frozenset({"isbn_prefix", "hash", "author_year", "uuid"}),
    "key_case":              frozenset({"lower", "preserve", "upper"}),
    "sort_order":            frozenset({"key", "author_year", "append_only", "type_then_key"}),
    "field_order_style":     frozenset({"semantic_per_type", "alphabetical", "bibtex_traditional"}),
    "placeholder_style":     frozenset({"empty_braces", "todo", "omit_with_warning"}),
    "secondary_lookup":      frozenset({"on_incomplete", "always", "never"}),
    "secondary_source":      frozenset({"semantic_scholar", "openalex"}),
    "pdf_naming":            frozenset({"key_based", "original", "key_plus_original"}),
    "pdf_collision_handling":frozenset({"hash_compare", "always_overwrite", "always_skip", "ask"}),
    "file_field_format":     frozenset({"jabref", "path_only", "bibdesk", "zotero"}),
    "percent_handling":      frozenset({"replace_with_word", "escape", "omit"}),
    "preprint_entry_type":   frozenset({"online_with_eprint", "misc", "unpublished", "article"}),
}

_DEFAULTS: dict[str, Any] = {
    # Identity / API
    "crossref_email":           "",
    # Field formatting
    "date_field":               "date",
    "title_protection":         "double_brace",
    "range_separator":          "endash",
    "author_name_order":        "family_given",
    "issn_format":              "combined",
    "unicode_mode":             "utf8",
    # Title casing
    "title_case":               "apply",
    "apa_title_case_path":      "../apa-title-case",
    # Citation keys
    "key_style":                "doi_prefix",
    "key_fallback":             "isbn_prefix",
    "key_case":                 "lower",
    # Bibliography behavior
    "sort_order":               "key",
    "field_order_style":        "semantic_per_type",
    "placeholder_style":        "empty_braces",
    "dry_run_default":          True,
    "find_pdf_tag":             "find-pdf",
    # Lookups
    "secondary_lookup":         "on_incomplete",
    "secondary_source":         "semantic_scholar",
    "crossref_timeout_seconds": 10,
    "lookup_retry_count":       2,
    "cache_dir":                "",
    "cache_ttl_days":           30,
    # File handling
    "pdf_naming":               "key_based",
    "pdf_collision_handling":   "hash_compare",
    "file_field_format":        "jabref",
    # Special handling
    "percent_handling":         "replace_with_word",
    "preprint_entry_type":      "online_with_eprint",
}


@dataclass(frozen=True)
class Config:
    # Identity / API
    crossref_email: str
    # Field formatting
    date_field: str
    title_protection: str
    range_separator: str
    author_name_order: str
    issn_format: str
    unicode_mode: str
    # Title casing
    title_case: str
    apa_title_case_path: Path
    # Citation keys
    key_style: str
    key_fallback: str
    key_case: str
    # Bibliography behavior
    sort_order: str
    field_order_style: str
    placeholder_style: str
    dry_run_default: bool
    find_pdf_tag: str
    # Lookups
    secondary_lookup: str
    secondary_source: str
    crossref_timeout_seconds: int
    lookup_retry_count: int
    cache_dir: Path
    cache_ttl_days: int
    # File handling
    pdf_naming: str
    pdf_collision_handling: str
    file_field_format: str
    # Special handling
    percent_handling: str
    preprint_entry_type: str


def load_config(path: Path | None = None) -> Config:
    """Load configuration from path or default location."""
    config_path = path or DEFAULT_CONFIG_PATH
    try:
        with open(config_path, "rb") as f:
            raw: dict[str, Any] = tomllib.load(f)
    except FileNotFoundError:
        raise ConfigError(f"Config file not found: {config_path}")
    except tomllib.TOMLDecodeError as e:
        raise ConfigError(f"Config file is malformed ({config_path}): {e}")

    return _validate(raw, config_path.parent)


def load_config_with_defaults(path: Path | None = None) -> Config:
    """Load config from *path*; fall back to built-in defaults if no file exists."""
    config_path = path or DEFAULT_CONFIG_PATH
    if not config_path.exists():
        return _validate({}, config_path.parent)
    return load_config(config_path)


def _validate(raw: dict[str, Any], base: Path) -> Config:
    errors: list[str] = []
    merged: dict[str, Any] = {**_DEFAULTS, **raw}

    # Validate string-enum fields
    for field, valid in _VALID.items():
        value = merged.get(field)
        if not isinstance(value, str) or value not in valid:
            errors.append(
                f"{field}: must be one of {sorted(valid)}, got {value!r}"
            )

    # Validate integer fields
    for field, min_val in [
        ("crossref_timeout_seconds", 1),
        ("lookup_retry_count", 0),
        ("cache_ttl_days", 1),
    ]:
        value = merged.get(field)
        if not isinstance(value, int) or isinstance(value, bool) or value < min_val:
            errors.append(
                f"{field}: must be an integer >= {min_val}, got {value!r}"
            )

    # Validate bool fields
    for field in ("dry_run_default",):
        value = merged.get(field)
        if not isinstance(value, bool):
            errors.append(f"{field}: must be a boolean, got {value!r}")

    # Validate string fields (free-form, no enum)
    for field in ("crossref_email", "find_pdf_tag"):
        value = merged.get(field)
        if not isinstance(value, str):
            errors.append(f"{field}: must be a string, got {value!r}")

    if errors:
        msg = "Config validation failed:\n" + "\n".join(f"  - {e}" for e in errors)
        raise ConfigError(msg)

    # Resolve cache_dir
    cache_raw = str(merged["cache_dir"]).strip()
    cache_dir = Path(cache_raw).expanduser() if cache_raw else DEFAULT_CACHE_DIR

    # Resolve apa_title_case_path (relative to skill root, not config file location)
    apa_raw = str(merged["apa_title_case_path"]).strip()
    apa_path = Path(apa_raw)
    if not apa_path.is_absolute():
        apa_path = (SKILL_DIR / apa_path).resolve()

    return Config(
        crossref_email=merged["crossref_email"],
        date_field=merged["date_field"],
        title_protection=merged["title_protection"],
        range_separator=merged["range_separator"],
        author_name_order=merged["author_name_order"],
        issn_format=merged["issn_format"],
        unicode_mode=merged["unicode_mode"],
        title_case=merged["title_case"],
        apa_title_case_path=apa_path,
        key_style=merged["key_style"],
        key_fallback=merged["key_fallback"],
        key_case=merged["key_case"],
        sort_order=merged["sort_order"],
        field_order_style=merged["field_order_style"],
        placeholder_style=merged["placeholder_style"],
        dry_run_default=merged["dry_run_default"],
        find_pdf_tag=merged["find_pdf_tag"],
        secondary_lookup=merged["secondary_lookup"],
        secondary_source=merged["secondary_source"],
        crossref_timeout_seconds=merged["crossref_timeout_seconds"],
        lookup_retry_count=merged["lookup_retry_count"],
        cache_dir=cache_dir,
        cache_ttl_days=merged["cache_ttl_days"],
        pdf_naming=merged["pdf_naming"],
        pdf_collision_handling=merged["pdf_collision_handling"],
        file_field_format=merged["file_field_format"],
        percent_handling=merged["percent_handling"],
        preprint_entry_type=merged["preprint_entry_type"],
    )
