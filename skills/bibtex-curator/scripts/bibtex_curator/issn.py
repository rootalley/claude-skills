"""ISSN handling: bib-as-canonical-source logic and issn.org best-effort scrape (§9.2, §10.3)."""

from __future__ import annotations

import re
from typing import Any

import httpx

from .consistency import BibIndex, issn_for_journal

# ---------------------------------------------------------------------------
# ISSN validation helper
# ---------------------------------------------------------------------------

_ISSN_RE = re.compile(r"\d{4}-\d{3}[\dXx]")


def is_valid_issn_format(issn: str) -> bool:
    """Return True if *issn* matches the NNNN-NNNX pattern."""
    return bool(_ISSN_RE.fullmatch(issn.strip()))


# ---------------------------------------------------------------------------
# issn.org scraper
# ---------------------------------------------------------------------------

_ISSNORG_URL = "https://portal.issn.org/resource/ISSN/{issn}"
_ISSN_IN_HTML_RE = re.compile(r"\b(\d{4}-\d{3}[\dXx])\b")


def scrape_issn_org(issn: str, *, timeout: float = 5.0) -> dict[str, str]:
    """Attempt a best-effort scrape of issn.org for *issn*.

    Returns a dict with any of the keys ``"print_issn"``, ``"online_issn"``,
    ``"journal_title"`` that could be extracted.  Returns an empty dict on any
    failure (timeout, 404, parse error) — callers must degrade gracefully.
    """
    url = _ISSNORG_URL.format(issn=issn.strip())
    try:
        resp = httpx.get(
            url,
            timeout=timeout,
            headers={"User-Agent": "bibtex-curator/1 (research use; no bulk scraping)"},
            follow_redirects=True,
        )
        if resp.status_code != 200:
            return {}
        html = resp.text
        return _parse_issn_org_html(html)
    except (httpx.RequestError, httpx.HTTPStatusError):
        return {}


def _parse_issn_org_html(html: str) -> dict[str, str]:
    result: dict[str, str] = {}

    # Title: look for <title>ISSN Portal | ...</title> or common heading patterns
    title_m = re.search(
        r"<title[^>]*>ISSN\s+Portal\s*\|?\s*([^<]+)</title>", html, re.IGNORECASE
    )
    if title_m:
        raw_title = title_m.group(1).strip()
        if raw_title and raw_title.lower() not in ("", "issn portal"):
            result["journal_title"] = raw_title

    # Print / online ISSN labels
    print_m = re.search(
        r"(?:Print\s+ISSN|ISSN-L)[^\d]*(\d{4}-\d{3}[\dXx])", html, re.IGNORECASE
    )
    if print_m:
        result["print_issn"] = print_m.group(1)

    online_m = re.search(
        r"(?:Online\s+ISSN|e-ISSN|eISSN)[^\d]*(\d{4}-\d{3}[\dXx])", html, re.IGNORECASE
    )
    if online_m:
        result["online_issn"] = online_m.group(1)

    return result


# ---------------------------------------------------------------------------
# High-level ISSN resolution (§9.2 lookup chain)
# ---------------------------------------------------------------------------


def resolve_issn(
    journal_name: str,
    *,
    crossref_issn: str = "",
    index: BibIndex | None = None,
    scrape: bool = False,
    timeout: float = 5.0,
) -> str:
    """Return the best available ISSN for *journal_name*, following §9.2 priority.

    Priority:
    1. Existing bib (``index``), if provided — bib-as-canonical-source wins.
    2. Crossref response value (``crossref_issn``).
    3. issn.org scrape (only when ``scrape=True``).
    4. Return ``""`` if nothing is available.
    """
    # 1. Bib-as-canonical
    if index is not None:
        bib_issn = issn_for_journal(journal_name, index)
        if bib_issn:
            return bib_issn

    # 2. Crossref
    if crossref_issn:
        return crossref_issn

    # 3. issn.org (best-effort) — requires a seed ISSN; enriches print/online distinction
    if scrape and crossref_issn:
        scraped = scrape_issn_org(crossref_issn, timeout=timeout)
        found = scraped.get("print_issn") or scraped.get("online_issn")
        if found:
            return found

    return crossref_issn  # return Crossref value even if scrape was requested but failed
