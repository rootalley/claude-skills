"""PDF metadata extraction and DOI detection (§10.4).

Strategy chain (highest confidence first):
  1. XMP metadata embedded in the PDF.
  2. First-page text scan for DOI patterns.
  3. First-page text scan for a likely title (heuristic).
  4. Return None and let the caller prompt the user.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from .exceptions import DependencyError, PDFError

# ---------------------------------------------------------------------------
# Dependency check
# ---------------------------------------------------------------------------


def _require_pdfplumber() -> object:
    try:
        import pdfplumber  # type: ignore[import]

        return pdfplumber
    except ImportError as e:
        raise DependencyError(
            "pdfplumber is required for PDF extraction. "
            "Install with: pip install pdfplumber>=0.10"
        ) from e


# ---------------------------------------------------------------------------
# DOI patterns
# ---------------------------------------------------------------------------

# Matches "doi.org/…", "DOI: …", "doi: …", bare 10.NNNN/… strings.
_DOI_URL_RE = re.compile(
    r"https?://(?:dx\.)?doi\.org/([^\s,;\"'<>]+)",
    re.IGNORECASE,
)
_DOI_LABEL_RE = re.compile(
    r"\bDOI\s*:?\s+([^\s,;\"'<>]+)",
    re.IGNORECASE,
)
_DOI_BARE_RE = re.compile(
    r"\b(10\.\d{4,}/[^\s,;\"'<>]+)",
)

# Trailing punctuation that accidentally gets swallowed.
_DOI_TRAILING_PUNCT_RE = re.compile(r"[.,;:)\]}>]+$")


def _clean_doi(raw: str) -> str:
    """Strip trailing punctuation and whitespace from a matched DOI."""
    return _DOI_TRAILING_PUNCT_RE.sub("", raw.strip())


def _extract_doi_from_text(text: str) -> str | None:
    """Scan *text* for the first recognisable DOI. Returns the canonical DOI or None."""
    for pattern in (_DOI_URL_RE, _DOI_LABEL_RE, _DOI_BARE_RE):
        m = pattern.search(text)
        if m:
            doi = _clean_doi(m.group(1))
            if doi:
                return doi
    return None


# ---------------------------------------------------------------------------
# XMP extraction
# ---------------------------------------------------------------------------


def _extract_doi_from_xmp(pdf: object) -> str | None:
    """Try to read DOI from embedded XMP metadata."""
    try:
        meta = pdf.metadata or {}  # type: ignore[attr-defined]
        # Common XMP keys for DOI
        for key in ("dc:identifier", "prism:doi", "crossmark:doi", "DOI"):
            val = meta.get(key, "") or ""
            if "10." in val:
                # Strip "doi:" prefix if present
                doi = re.sub(r"^doi:\s*", "", val.strip(), flags=re.IGNORECASE)
                return _clean_doi(doi)
    except Exception:  # noqa: BLE001
        pass
    return None


# ---------------------------------------------------------------------------
# Title heuristic
# ---------------------------------------------------------------------------

_TITLE_MIN_WORDS = 3
_TITLE_MAX_WORDS = 20


def _extract_title_heuristic(first_page_text: str) -> str | None:
    """Best-effort extraction of the article title from the first page.

    Uses the first non-trivial line (≥ 3 words) that looks like a title.
    This is deliberately conservative — it's only a search hint.
    """
    lines = [l.strip() for l in first_page_text.splitlines()]
    for line in lines:
        words = line.split()
        n = len(words)
        if _TITLE_MIN_WORDS <= n <= _TITLE_MAX_WORDS:
            # Skip lines that look like metadata (all caps = journal name, etc.)
            if line.isupper():
                continue
            # Skip lines that are mostly digits (page numbers, dates)
            digit_ratio = sum(c.isdigit() for c in line) / max(len(line), 1)
            if digit_ratio > 0.4:
                continue
            return line
    return None


# ---------------------------------------------------------------------------
# Public result type
# ---------------------------------------------------------------------------


@dataclass
class PDFExtractionResult:
    doi: str | None
    title_hint: str | None
    strategy: str  # which strategy produced the result
    raw_text_snippet: str  # first ~500 chars of first-page text (for debugging)


# ---------------------------------------------------------------------------
# Public: main extraction function
# ---------------------------------------------------------------------------


def extract_from_pdf(
    pdf_path: Path,
    *,
    user_hint_doi: str | None = None,
    user_hint_title: str | None = None,
) -> PDFExtractionResult:
    """Extract DOI (and optionally title hint) from a PDF.

    Returns a :class:`PDFExtractionResult` indicating which strategy
    succeeded.  ``doi`` and ``title_hint`` may both be ``None`` if all
    strategies fail.

    Raises :exc:`PDFError` if the PDF cannot be opened.
    """
    pdfplumber = _require_pdfplumber()

    # User hints take precedence over automated extraction.
    if user_hint_doi:
        return PDFExtractionResult(
            doi=_clean_doi(user_hint_doi),
            title_hint=user_hint_title,
            strategy="user_hint",
            raw_text_snippet="",
        )

    try:
        with pdfplumber.open(pdf_path) as pdf:  # type: ignore[attr-defined]
            # Strategy 1: XMP metadata
            doi = _extract_doi_from_xmp(pdf)
            if doi:
                return PDFExtractionResult(
                    doi=doi,
                    title_hint=user_hint_title,
                    strategy="xmp",
                    raw_text_snippet="",
                )

            # Strategy 2 & 3: first-page text
            first_page = pdf.pages[0] if pdf.pages else None
            if first_page is None:
                return PDFExtractionResult(
                    doi=None,
                    title_hint=user_hint_title,
                    strategy="no_pages",
                    raw_text_snippet="",
                )

            text = first_page.extract_text() or ""
            snippet = text[:500]

            # Strategy 2: DOI in text
            doi = _extract_doi_from_text(text)
            if doi:
                return PDFExtractionResult(
                    doi=doi,
                    title_hint=user_hint_title,
                    strategy="text_scan",
                    raw_text_snippet=snippet,
                )

            # Strategy 3: title heuristic (no DOI found)
            title = user_hint_title or _extract_title_heuristic(text)
            return PDFExtractionResult(
                doi=None,
                title_hint=title,
                strategy="title_heuristic" if title else "failed",
                raw_text_snippet=snippet,
            )

    except Exception as e:
        if isinstance(e, (DependencyError, PDFError)):
            raise
        raise PDFError(f"Cannot open or read PDF {pdf_path}: {e}") from e
