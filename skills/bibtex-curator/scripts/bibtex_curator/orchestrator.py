"""add_entry() orchestration: the main pipeline tying all modules together (§12, §13)."""

from __future__ import annotations

import hashlib
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .bib_io import BibEntry, format_entry, insert_entry, parse_bib
from .config import Config, load_config as _load_config
from .consistency import BibIndex, build_index, check_entry
from .crossref import fetch_entry as crossref_fetch_entry, lookup_doi, parse_crossref_response
from .exceptions import BibFileError, LookupError, PDFError
from .issn import resolve_issn
from .keygen import generate_key
from .normalize import clean_abstract
from .pdf_metadata import extract_from_pdf
from .secondary_lookup import fetch_secondary, reconcile
from .title_case_integration import apply_title_case

# ---------------------------------------------------------------------------
# Required fields per entry type (§8 table)
# ---------------------------------------------------------------------------

_REQUIRED_FIELDS: dict[str, list[str]] = {
    "article":       ["author", "title", "journal", "date", "volume"],
    "book":          ["author", "title", "publisher", "date"],
    "booklet":       ["title", "date"],
    "incollection":  ["author", "title", "booktitle", "editor", "publisher", "date"],
    "inbook":        ["author", "title", "booktitle", "pages", "publisher", "date"],
    "inproceedings": ["author", "title", "booktitle", "date"],
    "proceedings":   ["editor", "title", "date"],
    "manual":        ["title", "date"],
    "thesis":        ["author", "title", "type", "institution", "date"],
    "report":        ["author", "title", "type", "institution", "date"],
    "misc":          ["title"],
    "unpublished":   ["author", "title", "date", "note"],
    "online":        ["author", "title", "date"],
}

# ---------------------------------------------------------------------------
# Input / output types
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PDFInput:
    pdf_path: Path
    user_hint_doi: str | None = None
    user_hint_title: str | None = None


@dataclass(frozen=True)
class BibSnippetInput:
    snippet_text: str
    pdf_path: Path | None = None


@dataclass(frozen=True)
class CitationInput:
    title: str | None = None
    author: str | None = None
    year: int | None = None
    additional_hints: str | None = None


@dataclass(frozen=True)
class AddEntryResult:
    entry: BibEntry
    citation_key: str
    bib_path: Path
    pdf_destination: Path | None
    warnings: list[str]
    sources_used: list[str]
    written: bool


@dataclass
class ValidationReport:
    bib_path: Path
    issues: list[str] = field(default_factory=list)
    checked: int = 0


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _apply_title_casing(entry: BibEntry, config: Config) -> BibEntry:
    """Apply APA title case to title fields; return updated entry."""
    if config.title_case == "preserve_input":
        return entry
    title_fields = ("title", "journal", "booktitle", "series")
    new_fields = dict(entry.fields)
    for f in title_fields:
        val = new_fields.get(f)
        if val:
            try:
                new_fields[f] = apply_title_case(val, config)
            except Exception:
                pass  # title case failure is non-fatal
    from dataclasses import replace
    return replace(entry, fields=new_fields)


_PLACEHOLDER_TEXT: dict[str, str | None] = {
    "todo":              "TODO",
    "empty_braces":      "",
    "omit_with_warning": None,  # field omitted
}


def _add_placeholders(entry: BibEntry, config: Config) -> tuple[BibEntry, list[str]]:
    """Add placeholder values for missing required fields; return (entry, warnings)."""
    required = _REQUIRED_FIELDS.get(entry.entry_type, [])
    placeholder = _PLACEHOLDER_TEXT.get(config.placeholder_style, "TODO")
    warnings: list[str] = []
    new_fields = dict(entry.fields)
    for f in required:
        if not new_fields.get(f):
            if placeholder is not None:
                new_fields[f] = placeholder
            warnings.append(f"Missing required field: {f}")
    from dataclasses import replace
    return replace(entry, fields=new_fields), warnings


def _check_missing_fields(entry: BibEntry) -> list[str]:
    required = _REQUIRED_FIELDS.get(entry.entry_type, [])
    return [f for f in required if not entry.fields.get(f)]


def _apply_issn_resolution(entry: BibEntry, index: BibIndex, config: Config) -> tuple[BibEntry, list[str]]:
    """Resolve ISSN using bib-as-canonical-source (§9.2)."""
    sources: list[str] = []
    journal = entry.fields.get("journal", "")
    if not journal:
        return entry, sources
    crossref_issn = entry.fields.get("issn", "")
    resolved = resolve_issn(journal, crossref_issn=crossref_issn, index=index)
    if resolved and resolved != crossref_issn:
        from dataclasses import replace
        new_fields = {**entry.fields, "issn": resolved}
        sources.append("issn_from_existing_bib")
        return replace(entry, fields=new_fields), sources
    return entry, sources


def _pdf_destination(bib_path: Path, citation_key: str) -> Path:
    return bib_path.parent / f"{citation_key}.pdf"


def _format_file_field(filename: str, config: Config) -> str:
    fmt = config.file_field_format
    if fmt == "jabref":
        return f":{filename}:PDF"
    if fmt == "path_only":
        return filename
    # bibdesk / zotero: use jabref-style as a safe default
    return f":{filename}:PDF"


def _file_hash(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def _copy_pdf(src: Path, dest: Path) -> tuple[bool, str]:
    """Copy PDF; handle collisions. Returns (copied, warning_or_empty)."""
    if dest.exists():
        if _file_hash(src) == _file_hash(dest):
            return False, ""  # identical — idempotent re-add
        return False, f"PDF collision: {dest.name} already exists with different content. Skipping copy."
    shutil.copy2(src, dest)
    return True, ""


def _search_crossref_by_citation(
    title: str | None,
    author: str | None,
    year: int | None,
    config: Config,
) -> dict[str, Any] | None:
    """Search Crossref for a citation and return the top raw response, or None."""
    import httpx

    query_parts: list[str] = []
    if title:
        query_parts.append(title)
    if author:
        query_parts.append(author)
    if year:
        query_parts.append(str(year))
    if not query_parts:
        return None

    params: dict[str, str | int] = {
        "query": " ".join(query_parts),
        "rows": 3,
        "select": "DOI,title,author,type,published,container-title,volume,issue,page,ISSN,publisher",
    }
    if config.crossref_email:
        params["mailto"] = config.crossref_email

    try:
        resp = httpx.get(
            "https://api.crossref.org/works",
            params=params,
            timeout=config.crossref_timeout_seconds,
            headers={"User-Agent": "bibtex-curator/1 (mailto:bibtex-curator@example.com)"},
            follow_redirects=True,
        )
        resp.raise_for_status()
        items = resp.json().get("message", {}).get("items", [])
        if not items:
            return None
        # Return the highest-scored item wrapped in the standard message envelope
        return {"status": "ok", "message": items[0]}
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Mode-specific metadata gathering
# ---------------------------------------------------------------------------


def _gather_from_pdf(
    input_data: PDFInput, config: Config, sources: list[str]
) -> tuple[BibEntry, list[str]]:
    try:
        result = extract_from_pdf(
            input_data.pdf_path,
            user_hint_doi=input_data.user_hint_doi,
            user_hint_title=input_data.user_hint_title,
        )
    except Exception as exc:
        raise PDFError(f"Cannot extract metadata from PDF: {exc}") from exc

    doi = result.doi
    if not doi:
        raise PDFError(
            f"No DOI found in PDF {input_data.pdf_path.name}. "
            f"Strategy tried: {result.strategy}. "
            "Provide --doi to override."
        )

    sources.append(f"pdf:{result.strategy}")
    sources.append("crossref")
    entry = crossref_fetch_entry(doi, config)
    return entry, sources


def _gather_from_snippet(
    input_data: BibSnippetInput, config: Config, sources: list[str]
) -> tuple[BibEntry, list[str]]:
    from pathlib import Path as _Path
    import tempfile, os

    tmp = tempfile.NamedTemporaryFile(suffix=".bib", mode="w", encoding="utf-8", delete=False)
    try:
        tmp.write(input_data.snippet_text)
        tmp.flush()
        tmp.close()
        entries = parse_bib(_Path(tmp.name))
    except Exception as exc:
        raise BibFileError(f"Cannot parse bib snippet: {exc}") from exc
    finally:
        os.unlink(tmp.name)

    if not entries:
        raise BibFileError("Bib snippet contains no entries.")

    snippet_entry = entries[0]
    sources.append("snippet")
    doi = snippet_entry.fields.get("doi", "").strip()
    if doi:
        try:
            cr_entry = crossref_fetch_entry(doi, config)
            # Merge: Crossref wins for most fields; snippet provides extras.
            # Abstract is an exception: the publisher snippet is the authoritative
            # source, so its abstract takes precedence over Crossref's version.
            merged_fields = {**snippet_entry.fields, **cr_entry.fields}
            snippet_abstract = snippet_entry.fields.get("abstract", "")
            if snippet_abstract:
                merged_fields["abstract"] = snippet_abstract
            from dataclasses import replace
            entry = replace(cr_entry, fields=merged_fields)
            sources.append("crossref")
        except LookupError:
            entry = snippet_entry
    else:
        entry = snippet_entry
    return entry, sources


def _gather_from_citation(
    input_data: CitationInput, config: Config, sources: list[str]
) -> tuple[BibEntry, list[str]]:
    raw = _search_crossref_by_citation(
        input_data.title, input_data.author, input_data.year, config
    )
    if raw is None:
        raise LookupError(
            "Crossref title search returned no results. "
            "Try providing a more specific title or adding an author/year."
        )
    entry = parse_crossref_response(raw, config)
    sources.append("crossref_title_search")
    return entry, sources


# ---------------------------------------------------------------------------
# Public: add_entry
# ---------------------------------------------------------------------------


def add_entry(
    input_data: PDFInput | BibSnippetInput | CitationInput,
    bib_path: Path,
    *,
    config: Config | None = None,
    dry_run: bool | None = None,
) -> AddEntryResult:
    """Add a new entry to a .bib file from one of three input modes."""
    if config is None:
        config = _load_config()

    effective_dry_run = config.dry_run_default if dry_run is None else dry_run

    warnings: list[str] = []
    sources_used: list[str] = []

    # --- Step 3: Load existing bib and build index ---
    existing: list[BibEntry] = []
    if bib_path.exists():
        try:
            existing = parse_bib(bib_path)
        except Exception as exc:
            raise BibFileError(f"Cannot parse bib file: {exc}") from exc
    index = build_index(existing)

    # --- Step 4: Gather metadata ---
    if isinstance(input_data, PDFInput):
        entry, sources_used = _gather_from_pdf(input_data, config, sources_used)
    elif isinstance(input_data, BibSnippetInput):
        entry, sources_used = _gather_from_snippet(input_data, config, sources_used)
    else:
        entry, sources_used = _gather_from_citation(input_data, config, sources_used)

    # --- Step 5 / 6: Apply title casing; resolve ISSN ---
    entry = _apply_title_casing(entry, config)
    entry, issn_sources = _apply_issn_resolution(entry, index, config)
    sources_used.extend(issn_sources)

    # Regenerate citation key now that fields are finalised
    author = entry.fields.get("author", "")
    title = entry.fields.get("title", "")
    date = entry.fields.get("date", "")
    year_str = date[:4] if date else ""
    year = int(year_str) if year_str.isdigit() else None
    citation_key = generate_key(
        doi=entry.fields.get("doi", ""),
        isbn=entry.fields.get("isbn", ""),
        author=author,
        title=title,
        year=year,
        config=config,
    )
    from dataclasses import replace
    entry = replace(entry, key=citation_key)

    # --- Step 7: Internal consistency checks ---
    conflicts = check_entry(entry, index)
    for c in conflicts:
        warnings.append(
            f"Consistency conflict ({c.kind}): proposed {c.field}={c.proposed_value!r}, "
            f"existing bib has {c.existing_value!r} (in {', '.join(c.existing_keys)})"
        )

    # --- Step 8: Duplicate check ---
    doi = entry.fields.get("doi", "").lower()
    if doi and doi in index.dois:
        existing_key = index.dois[doi]
        if existing_key != citation_key:
            from .exceptions import DuplicateError
            raise DuplicateError(
                f"DOI {doi!r} already exists in bib as {existing_key!r}."
            )

    # --- Step 9: Key collision check ---
    if citation_key in index.keys:
        existing_entry = index.keys[citation_key]
        existing_doi = existing_entry.fields.get("doi", "").lower()
        if existing_doi != doi:
            warnings.append(
                f"Key collision: {citation_key!r} already exists with a different DOI "
                f"({existing_doi!r}). Consider a different key style."
            )

    # --- Step 10: Required field check / placeholders ---
    entry, field_warnings = _add_placeholders(entry, config)
    warnings.extend(field_warnings)

    # --- Step 11: Secondary lookup ---
    if config.secondary_lookup != "never":
        missing = _check_missing_fields(entry)
        should_fetch = config.secondary_lookup == "always" or (
            config.secondary_lookup == "on_incomplete" and bool(missing)
        )
        if should_fetch:
            try:
                sec_result = fetch_secondary(doi or entry.fields.get("doi", ""), config)
                diffs = reconcile(entry, sec_result.entry)
                if diffs:
                    sources_used.append(f"secondary:{sec_result.source}")
                    for d in diffs:
                        warnings.append(f"Secondary source ({sec_result.source}) differs: {d}")
            except (LookupError, Exception):
                pass  # secondary lookup failure is non-fatal

    # --- PDF destination ---
    pdf_destination: Path | None = None
    if isinstance(input_data, PDFInput):
        pdf_destination = _pdf_destination(bib_path, citation_key)
    elif isinstance(input_data, BibSnippetInput) and input_data.pdf_path:
        pdf_destination = _pdf_destination(bib_path, citation_key)

    # Add file field now so it appears in the dry-run preview
    if pdf_destination is not None:
        file_value = _format_file_field(pdf_destination.name, config)
        entry = replace(entry, fields={**entry.fields, "file": file_value})

    # --- Step 12 / dry-run: decide whether to write ---
    written = False
    if not effective_dry_run:
        insert_entry(bib_path, entry, config)
        written = True

        # Copy PDF
        pdf_src: Path | None = None
        if isinstance(input_data, PDFInput):
            pdf_src = input_data.pdf_path
        elif isinstance(input_data, BibSnippetInput) and input_data.pdf_path:
            pdf_src = input_data.pdf_path
        if pdf_src and pdf_destination:
            _copied, pdf_warn = _copy_pdf(pdf_src, pdf_destination)
            if pdf_warn:
                warnings.append(pdf_warn)

    return AddEntryResult(
        entry=entry,
        citation_key=citation_key,
        bib_path=bib_path,
        pdf_destination=pdf_destination,
        warnings=warnings,
        sources_used=sources_used,
        written=written,
    )


# ---------------------------------------------------------------------------
# Public: validate_bib (stub — full implementation deferred)
# ---------------------------------------------------------------------------


def validate_bib(bib_path: Path, *, config: Config | None = None) -> ValidationReport:
    """Read-only consistency check of *bib_path* (deferred; returns stub report)."""
    if config is None:
        config = _load_config()
    report = ValidationReport(bib_path=bib_path)
    try:
        entries = parse_bib(bib_path)
    except Exception as exc:
        report.issues.append(f"Cannot parse bib file: {exc}")
        return report
    report.checked = len(entries)
    index = build_index(entries)
    for entry in entries:
        for f in _check_missing_fields(entry):
            report.issues.append(f"{entry.key}: missing required field '{f}'")
    return report
