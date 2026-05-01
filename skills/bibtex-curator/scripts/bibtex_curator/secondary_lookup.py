"""Secondary lookup clients: Semantic Scholar and OpenAlex (§10.2)."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

from .bib_io import BibEntry
from .config import Config
from .exceptions import LookupError

# ---------------------------------------------------------------------------
# Result type
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SecondaryResult:
    source: str  # "semantic_scholar" or "openalex"
    entry: BibEntry  # partial fields — only what the source provided


# ---------------------------------------------------------------------------
# Cache helpers (same strategy as crossref.py)
# ---------------------------------------------------------------------------


def _cache_path(doi: str, source: str, cache_dir: Path) -> Path:
    from .keygen import sanitize_id
    return cache_dir / source / f"{sanitize_id(doi)}.json"


def _load_cache(doi: str, source: str, cache_dir: Path, ttl_days: int) -> dict[str, Any] | None:
    path = _cache_path(doi, source, cache_dir)
    if not path.exists():
        return None
    age_days = (time.time() - path.stat().st_mtime) / 86400
    if age_days > ttl_days:
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _save_cache(doi: str, source: str, data: dict[str, Any], cache_dir: Path) -> None:
    path = _cache_path(doi, source, cache_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


# ---------------------------------------------------------------------------
# Semantic Scholar
# ---------------------------------------------------------------------------

_SS_FIELDS = "title,authors,year,venue,abstract,externalIds,publicationTypes"
_SS_BASE = "https://api.semanticscholar.org/graph/v1/paper"


def _ss_author_to_bibtex(name: str) -> str:
    """Convert a S2 display name ('Given Family') to 'Family, Given'."""
    name = name.strip()
    if "," in name:
        return name  # already "Family, Given"
    parts = name.split()
    if len(parts) == 1:
        return parts[0]
    return f"{parts[-1]}, {' '.join(parts[:-1])}"


def _parse_semantic_scholar(data: dict[str, Any]) -> BibEntry:
    fields: dict[str, str] = {}

    title = data.get("title", "").strip()
    if title:
        fields["title"] = title

    authors = data.get("authors", [])
    if authors:
        formatted = " and ".join(
            _ss_author_to_bibtex(a.get("name", "")) for a in authors if a.get("name")
        )
        if formatted:
            fields["author"] = formatted

    year = data.get("year")
    if year:
        fields["date"] = str(year)

    venue = data.get("venue", "").strip()
    if venue:
        fields["journal"] = venue

    abstract = data.get("abstract", "").strip()
    if abstract:
        fields["abstract"] = abstract

    ext = data.get("externalIds", {})
    doi = ext.get("DOI", "").strip()
    if doi:
        fields["doi"] = doi

    from .keygen import sanitize_id
    key = f"ss_{sanitize_id(doi)}" if doi else "ss_unknown"
    return BibEntry(entry_type="article", key=key, fields=fields)


def fetch_semantic_scholar(doi: str, config: Config) -> dict[str, Any]:
    cached = _load_cache(doi, "semantic_scholar", config.cache_dir, config.cache_ttl_days)
    if cached is not None:
        return cached

    url = f"{_SS_BASE}/DOI:{doi}"
    params = {"fields": _SS_FIELDS}
    try:
        resp = httpx.get(
            url,
            params=params,
            timeout=config.crossref_timeout_seconds,
            headers={"User-Agent": "bibtex-curator/1 (mailto:bibtex-curator@example.com)"},
            follow_redirects=True,
        )
        if resp.status_code == 404:
            raise LookupError(f"DOI not found in Semantic Scholar: {doi}")
        resp.raise_for_status()
        data: dict[str, Any] = resp.json()
        _save_cache(doi, "semantic_scholar", data, config.cache_dir)
        return data
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            raise LookupError(f"DOI not found in Semantic Scholar: {doi}") from e
        raise LookupError(f"Semantic Scholar lookup failed for {doi!r}: {e}") from e
    except httpx.RequestError as e:
        raise LookupError(f"Semantic Scholar lookup failed for {doi!r}: {e}") from e


# ---------------------------------------------------------------------------
# OpenAlex
# ---------------------------------------------------------------------------

_OA_BASE = "https://api.openalex.org/works"


def _reconstruct_abstract(inverted_index: dict[str, list[int]]) -> str:
    if not inverted_index:
        return ""
    max_pos = max(pos for positions in inverted_index.values() for pos in positions)
    words: list[str] = [""] * (max_pos + 1)
    for word, positions in inverted_index.items():
        for pos in positions:
            words[pos] = word
    return " ".join(w for w in words if w)


def _oa_author_to_bibtex(display_name: str) -> str:
    """Convert an OpenAlex display name to 'Family, Given'."""
    display_name = display_name.strip()
    if "," in display_name:
        return display_name
    parts = display_name.split()
    if len(parts) == 1:
        return parts[0]
    return f"{parts[-1]}, {' '.join(parts[:-1])}"


def _parse_openalex(data: dict[str, Any]) -> BibEntry:
    fields: dict[str, str] = {}

    title = data.get("title", "").strip()
    if title:
        fields["title"] = title

    authorships = data.get("authorships", [])
    if authorships:
        formatted = " and ".join(
            _oa_author_to_bibtex(a["author"]["display_name"])
            for a in authorships
            if a.get("author", {}).get("display_name")
        )
        if formatted:
            fields["author"] = formatted

    year = data.get("publication_year")
    if year:
        fields["date"] = str(year)

    # Primary source (journal/venue)
    primary = data.get("primary_location") or {}
    source = primary.get("source") or {}
    venue = source.get("display_name", "").strip()
    if venue:
        fields["journal"] = venue
    issn_l = source.get("issn_l", "").strip()
    if issn_l:
        fields["issn"] = issn_l

    # Abstract (inverted index)
    inv = data.get("abstract_inverted_index")
    if inv:
        abstract = _reconstruct_abstract(inv)
        if abstract:
            fields["abstract"] = abstract

    doi_raw = data.get("doi", "").strip()
    doi = doi_raw.removeprefix("https://doi.org/").removeprefix("http://doi.org/")
    if doi:
        fields["doi"] = doi

    volume = str(data.get("biblio", {}).get("volume", "") or "").strip()
    if volume:
        fields["volume"] = volume
    issue = str(data.get("biblio", {}).get("issue", "") or "").strip()
    if issue:
        fields["number"] = issue
    first_page = data.get("biblio", {}).get("first_page", "")
    last_page = data.get("biblio", {}).get("last_page", "")
    if first_page and last_page:
        fields["pages"] = f"{first_page}-{last_page}"
    elif first_page:
        fields["pages"] = str(first_page)

    from .keygen import sanitize_id
    key = f"oa_{sanitize_id(doi)}" if doi else "oa_unknown"
    return BibEntry(entry_type="article", key=key, fields=fields)


def fetch_openalex(doi: str, config: Config) -> dict[str, Any]:
    cached = _load_cache(doi, "openalex", config.cache_dir, config.cache_ttl_days)
    if cached is not None:
        return cached

    url = f"{_OA_BASE}/https://doi.org/{doi}"
    try:
        resp = httpx.get(
            url,
            timeout=config.crossref_timeout_seconds,
            headers={
                "User-Agent": "bibtex-curator/1 (mailto:bibtex-curator@example.com)",
                "Accept": "application/json",
            },
            follow_redirects=True,
        )
        if resp.status_code == 404:
            raise LookupError(f"DOI not found in OpenAlex: {doi}")
        resp.raise_for_status()
        data: dict[str, Any] = resp.json()
        _save_cache(doi, "openalex", data, config.cache_dir)
        return data
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            raise LookupError(f"DOI not found in OpenAlex: {doi}") from e
        raise LookupError(f"OpenAlex lookup failed for {doi!r}: {e}") from e
    except httpx.RequestError as e:
        raise LookupError(f"OpenAlex lookup failed for {doi!r}: {e}") from e


# ---------------------------------------------------------------------------
# Dispatcher
# ---------------------------------------------------------------------------


def fetch_secondary(doi: str, config: Config) -> SecondaryResult:
    """Fetch secondary metadata for *doi* using the configured source (§10.2)."""
    source = config.secondary_source
    if source == "semantic_scholar":
        data = fetch_semantic_scholar(doi, config)
        entry = _parse_semantic_scholar(data)
        return SecondaryResult(source="semantic_scholar", entry=entry)
    if source == "openalex":
        data = fetch_openalex(doi, config)
        entry = _parse_openalex(data)
        return SecondaryResult(source="openalex", entry=entry)
    raise LookupError(f"Unknown secondary_source: {source!r}")


# ---------------------------------------------------------------------------
# Reconciliation
# ---------------------------------------------------------------------------

_RECONCILE_FIELDS = (
    "title",
    "author",
    "date",
    "journal",
    "volume",
    "number",
    "pages",
    "issn",
    "publisher",
    "doi",
)


def reconcile(primary: BibEntry, secondary: BibEntry) -> list[str]:
    """Return human-readable descriptions of field differences.

    Only reports fields where both sources have a non-empty value that differs.
    """
    diffs: list[str] = []
    for f in _RECONCILE_FIELDS:
        p = primary.fields.get(f, "").strip()
        s = secondary.fields.get(f, "").strip()
        if p and s and p != s:
            diffs.append(f"{f}: primary={p!r}  secondary={s!r}")
    return diffs
