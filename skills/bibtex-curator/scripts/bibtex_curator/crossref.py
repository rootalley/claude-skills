"""Crossref API client: metadata lookup, response parsing, local caching (§10.1)."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import httpx

from .bib_io import BibEntry
from .config import Config
from .exceptions import LookupError
from .normalize import clean_abstract

# ---------------------------------------------------------------------------
# Crossref type → BibLaTeX entry type (§8.1)
# ---------------------------------------------------------------------------

_TYPE_MAP: dict[str, str] = {
    "journal-article":    "article",
    "book":               "book",
    "monograph":          "book",
    "book-chapter":       "incollection",   # may be @inbook; caller disambiguates
    "proceedings-article": "inproceedings",
    "proceedings":        "proceedings",
    "dissertation":       "thesis",
    "report":             "report",
    "posted-content":     "online",         # preprints
    "reference-entry":    "incollection",
}

# Crossref types that require user disambiguation.
_AMBIGUOUS_TYPES: frozenset[str] = frozenset({"book-chapter"})


# ---------------------------------------------------------------------------
# Helpers: date parsing
# ---------------------------------------------------------------------------


def _parse_date_parts(date_parts: list[list[int]]) -> str:
    """Convert Crossref ``date-parts`` array to BibLaTeX ``date`` field value."""
    if not date_parts or not date_parts[0]:
        return ""
    parts = date_parts[0]
    if len(parts) >= 3:
        return f"{parts[0]}-{parts[1]:02d}-{parts[2]:02d}"
    if len(parts) == 2:
        return f"{parts[0]}-{parts[1]:02d}"
    return str(parts[0])


# ---------------------------------------------------------------------------
# Helpers: author / editor formatting
# ---------------------------------------------------------------------------


def _format_author_list(persons: list[dict[str, str]]) -> str:
    parts: list[str] = []
    for p in persons:
        family = p.get("family", "").strip()
        given = p.get("given", "").strip()
        if family and given:
            parts.append(f"{family}, {given}")
        elif family:
            parts.append(family)
        elif given:
            parts.append(given)
    return " and ".join(parts)


# ---------------------------------------------------------------------------
# Helpers: ISSN
# ---------------------------------------------------------------------------


def _format_issn(issn_types: list[dict[str, str]], issn_raw: list[str], config: Config) -> str:
    """Build ISSN field value per §6.5 and config.issn_format."""
    print_issn: str | None = None
    electronic_issn: str | None = None
    has_typed_info = False

    for entry in issn_types:
        val = entry.get("value", "").strip()
        kind = entry.get("type", "").lower()
        if kind == "print":
            print_issn = val
            has_typed_info = True
        elif kind in ("electronic", "online"):
            electronic_issn = val
            has_typed_info = True

    # Fall back to raw ISSN list if typed entries are empty
    if not print_issn and not electronic_issn and issn_raw:
        print_issn = issn_raw[0] if len(issn_raw) > 0 else None
        electronic_issn = issn_raw[1] if len(issn_raw) > 1 else None

    fmt = config.issn_format
    if fmt == "print_only":
        return print_issn or electronic_issn or ""
    if fmt == "online_only":
        return electronic_issn or print_issn or ""
    if fmt == "crossref_default":
        return issn_raw[0] if issn_raw else ""

    # "combined" (default): include type labels when Crossref provided type info
    if has_typed_info:
        if print_issn and electronic_issn and print_issn != electronic_issn:
            return f"{print_issn} (print), {electronic_issn} (electronic)"
        if print_issn and not electronic_issn:
            return f"{print_issn} (print)"
        if electronic_issn and not print_issn:
            return f"{electronic_issn} (electronic)"
        # Both present but same value: omit label
        return print_issn or electronic_issn or ""
    return print_issn or electronic_issn or ""


# ---------------------------------------------------------------------------
# Response parser
# ---------------------------------------------------------------------------


def parse_crossref_response(data: dict[str, Any], config: Config) -> BibEntry:
    """Convert a Crossref ``/works/{doi}`` response dict into a BibEntry.

    The citation key is set to the sanitized DOI (``doi_<sanitized>``);
    callers may override it via :func:`~bibtex_curator.keygen.generate_key`.
    """
    msg = data.get("message", data)  # some responses omit the envelope

    doi: str = msg.get("DOI", "").strip()
    cr_type: str = msg.get("type", "")
    entry_type = _TYPE_MAP.get(cr_type, "misc")

    # Citation key from DOI (preliminary; orchestrator may override)
    from .keygen import sanitize_id
    key = f"doi_{sanitize_id(doi)}" if doi else "unknown"

    fields: dict[str, str] = {}

    # Author
    authors = _format_author_list(msg.get("author", []))
    if authors:
        fields["author"] = authors

    # Editor
    editors = _format_author_list(msg.get("editor", []))
    if editors:
        fields["editor"] = editors

    # Title
    titles = msg.get("title", [])
    if titles:
        fields["title"] = titles[0].strip()

    # Journal / booktitle / series
    container = msg.get("container-title", [])
    if container:
        if entry_type == "article":
            fields["journal"] = container[0].strip()
        elif entry_type in ("incollection", "inproceedings", "inbook"):
            fields["booktitle"] = container[0].strip()

    # Date
    for date_key in ("published", "published-print", "published-online", "created"):
        dp = msg.get(date_key, {}).get("date-parts")
        if dp:
            fields["date"] = _parse_date_parts(dp)
            break

    # Volume / issue / pages
    for src, dest in [("volume", "volume"), ("issue", "number"), ("page", "pages")]:
        val = msg.get(src, "")
        if val:
            fields[dest] = str(val).strip()

    # ISSN
    issn_types = msg.get("issn-type", [])
    issn_raw = msg.get("ISSN", [])
    issn = _format_issn(issn_types, issn_raw, config)
    if issn:
        fields["issn"] = issn

    # DOI
    if doi:
        fields["doi"] = doi

    # ISBN
    isbn_list = msg.get("ISBN", [])
    if isbn_list:
        fields["isbn"] = isbn_list[0].strip()

    # Publisher
    publisher = msg.get("publisher", "").strip()
    if publisher:
        fields["publisher"] = publisher

    # Abstract — only store when the cleaned result is non-empty; an abstract
    # that consists entirely of JATS tags with no visible text would otherwise
    # overwrite a richer abstract supplied in a publisher snippet.
    abstract_raw = msg.get("abstract", "")
    if abstract_raw:
        cleaned_abstract = clean_abstract(
            abstract_raw,
            percent_handling=config.percent_handling,
        )
        if cleaned_abstract:
            fields["abstract"] = cleaned_abstract

    # Preprint eprint fields
    if entry_type == "online":
        group = msg.get("group-title", "").strip()
        institution = msg.get("institution", [])
        inst_name = institution[0].get("name", "").lower() if institution else ""
        if "arxiv" in inst_name:
            bare_id = doi.replace("10.48550/arxiv.", "").replace("10.48550/", "")
            fields["eprint"] = bare_id
            fields["eprinttype"] = "arxiv"
            if group:
                fields["eprintclass"] = group

    return BibEntry(entry_type=entry_type, key=key, fields=fields)


# ---------------------------------------------------------------------------
# Cache
# ---------------------------------------------------------------------------


def _cache_path(doi: str, cache_dir: Path) -> Path:
    from .keygen import sanitize_id
    return cache_dir / "crossref" / f"{sanitize_id(doi)}.json"


def _load_cache(doi: str, cache_dir: Path, ttl_days: int) -> dict[str, Any] | None:
    path = _cache_path(doi, cache_dir)
    if not path.exists():
        return None
    age_days = (time.time() - path.stat().st_mtime) / 86400
    if age_days > ttl_days:
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _save_cache(doi: str, data: dict[str, Any], cache_dir: Path) -> None:
    path = _cache_path(doi, cache_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


# ---------------------------------------------------------------------------
# Public: lookup
# ---------------------------------------------------------------------------


def lookup_doi(doi: str, config: Config) -> dict[str, Any]:
    """Fetch metadata for *doi* from Crossref, using the local cache.

    Returns the raw Crossref response dict (``message`` envelope included).
    Raises :exc:`~bibtex_curator.exceptions.LookupError` on failure.
    """
    cached = _load_cache(doi, config.cache_dir, config.cache_ttl_days)
    if cached is not None:
        return cached

    url = f"https://api.crossref.org/works/{doi}"
    params: dict[str, str] = {}
    if config.crossref_email:
        params["mailto"] = config.crossref_email

    last_exc: Exception | None = None
    for attempt in range(config.lookup_retry_count + 1):
        try:
            resp = httpx.get(
                url,
                params=params,
                timeout=config.crossref_timeout_seconds,
                headers={"User-Agent": "bibtex-curator/1 (mailto:bibtex-curator@example.com)"},
                follow_redirects=True,
            )
            if resp.status_code == 429:
                # Rate limited — wait and retry
                retry_after = int(resp.headers.get("Retry-After", "5"))
                time.sleep(retry_after)
                continue
            resp.raise_for_status()
            data: dict[str, Any] = resp.json()
            _save_cache(doi, data, config.cache_dir)
            return data
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                raise LookupError(f"DOI not found in Crossref: {doi}") from e
            last_exc = e
        except httpx.RequestError as e:
            last_exc = e

    raise LookupError(
        f"Crossref lookup failed for {doi!r} after {config.lookup_retry_count + 1} attempts: {last_exc}"
    )


def fetch_entry(doi: str, config: Config) -> BibEntry:
    """Look up *doi* and return a parsed :class:`~bibtex_curator.bib_io.BibEntry`."""
    data = lookup_doi(doi, config)
    return parse_crossref_response(data, config)
