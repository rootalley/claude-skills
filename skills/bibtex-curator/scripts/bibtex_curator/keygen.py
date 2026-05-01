"""Citation key generation (§5)."""

from __future__ import annotations

import hashlib
import re
import uuid

from .config import Config

# Characters not allowed in BibTeX keys or filenames (§5.2).
_UNSAFE_RE = re.compile(r'[:/\\<>*?"|\s]')

# Non-word ASCII characters for name/title sanitization.
_NON_WORD_RE = re.compile(r"[^a-zA-Z0-9]")

# English articles to skip when picking the first title word.
_ARTICLES = frozenset({"the", "a", "an"})


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def sanitize_id(s: str) -> str:
    """Lowercase *s* and replace BibTeX/filename-unsafe characters with ``_``.

    Used for DOI and ISBN key segments (§5.2).
    """
    return _UNSAFE_RE.sub("_", s.lower())


def generate_key(
    *,
    doi: str | None = None,
    isbn: str | None = None,
    author: str | None = None,
    title: str | None = None,
    year: str | int | None = None,
    config: Config,
) -> str:
    """Generate a citation key per §5.

    Priority: DOI-based → ISBN-based → hash (matching §5.1).
    Style and fallback are controlled by ``config.key_style`` and
    ``config.key_fallback``.  ``config.key_case`` is applied last.
    """
    raw = _build_key(
        doi=doi, isbn=isbn, author=author, title=title,
        year=str(year) if year is not None else "",
        config=config,
    )
    return _apply_case(raw, config.key_case)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _build_key(
    *,
    doi: str | None,
    isbn: str | None,
    author: str | None,
    title: str | None,
    year: str,
    config: Config,
) -> str:
    # DOI-based styles (doi_prefix / doi_only) when DOI is available.
    if doi:
        if config.key_style == "doi_prefix":
            return f"doi_{sanitize_id(doi)}"
        if config.key_style == "doi_only":
            return sanitize_id(doi)

    # Author-based styles never use the DOI even when one is present.
    if config.key_style == "author_year":
        return _author_year_key(author, year)
    if config.key_style == "author_year_word":
        return _author_year_key(author, year, title)

    # No DOI (or DOI style but no DOI supplied) — apply fallback.
    if config.key_fallback == "isbn_prefix" and isbn:
        return f"isbn_{sanitize_id(isbn)}"
    if config.key_fallback == "author_year":
        return _author_year_key(author, year)
    if config.key_fallback == "uuid":
        return f"uuid_{uuid.uuid4().hex}"

    # "hash" or isbn_prefix with no ISBN available.
    return _hash_key(author, title, year)


def _apply_case(key: str, mode: str) -> str:
    if mode == "lower":
        return key.lower()
    if mode == "upper":
        return key.upper()
    return key  # "preserve"


def _first_author_family(author: str) -> str:
    """Extract the first author's family name from 'Family, Given and ...' format.

    Returns the raw family name string (may contain spaces for compound names).
    Callers that use this for key generation should apply their own sanitization.
    """
    if not author:
        return "Unknown"
    first = author.split(" and ")[0].strip()
    return first.split(",")[0].strip() if "," in first else first


def _first_title_word(title: str) -> str:
    """Return the first non-article word of *title*, stripped of punctuation."""
    for word in title.split():
        clean = _NON_WORD_RE.sub("", word)
        if clean and clean.lower() not in _ARTICLES:
            return clean
    return _NON_WORD_RE.sub("", title.split()[0]) if title.split() else "Unknown"


def _author_year_key(
    author: str | None,
    year: str,
    title: str | None = None,
) -> str:
    family_raw = _first_author_family(author or "")
    # Remove non-ASCII-word chars (spaces, accents, hyphens) for key safety.
    family = _NON_WORD_RE.sub("", family_raw) or "Unknown"
    year_part = year or "undated"
    if title is not None:
        word_raw = _first_title_word(title)
        word = _NON_WORD_RE.sub("", word_raw) or "Unknown"
        return f"{family}_{year_part}_{word}"
    return f"{family}_{year_part}"


def _hash_key(
    author: str | None,
    title: str | None,
    year: str,
) -> str:
    """Deterministic 8-hex-char hash of author + title + year (§5.1 item 3)."""
    text = f"{author or ''}{title or ''}{year}".lower()
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return f"hash_{digest[:8]}"
