"""Internal consistency checks: build indices, detect field conflicts (§9)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from .bib_io import BibEntry
from .normalize import latex_to_utf8, parse_author_field

ConflictKind = Literal["journal_name", "issn", "publisher", "author_name"]


def _normalize(s: str) -> str:
    """Case-fold and collapse whitespace for comparison."""
    return " ".join(latex_to_utf8(s).lower().split())


@dataclass(frozen=True)
class ConsistencyConflict:
    """A detected inconsistency between a proposed entry and the existing bib."""

    kind: ConflictKind
    field: str
    proposed_value: str
    existing_value: str
    existing_keys: tuple[str, ...]  # citation keys that have the existing form


@dataclass
class BibIndex:
    """Indices built from the existing bib for consistency checking (§9.1)."""

    # normalized journal name → (canonical spelling, issn, [citation keys])
    journals: dict[str, tuple[str, str, list[str]]] = field(default_factory=dict)
    # normalized publisher → (canonical spelling, [citation keys])
    publishers: dict[str, tuple[str, list[str]]] = field(default_factory=dict)
    # normalized author family name → (canonical "Family, Given" form, [citation keys])
    authors: dict[str, tuple[str, list[str]]] = field(default_factory=dict)
    # doi (lowercased) → citation key
    dois: dict[str, str] = field(default_factory=dict)
    # citation key → entry
    keys: dict[str, BibEntry] = field(default_factory=dict)


def build_index(entries: list[BibEntry]) -> BibIndex:
    """Build a BibIndex from a list of existing bib entries."""
    idx = BibIndex()
    for entry in entries:
        key = entry.key
        idx.keys[key] = entry

        doi = entry.fields.get("doi", "").strip().lower()
        if doi:
            idx.dois[doi] = key

        journal = entry.fields.get("journal", "").strip()
        if journal:
            nj = _normalize(journal)
            issn = entry.fields.get("issn", "")
            if nj not in idx.journals:
                idx.journals[nj] = (journal, issn, [key])
            else:
                idx.journals[nj][2].append(key)

        publisher = entry.fields.get("publisher", "").strip()
        if publisher:
            np_ = _normalize(publisher)
            if np_ not in idx.publishers:
                idx.publishers[np_] = (publisher, [key])
            else:
                idx.publishers[np_][1].append(key)

        author_field = entry.fields.get("author", "").strip()
        if author_field:
            for author in parse_author_field(author_field):
                nf = _normalize(author.family)
                canonical = (
                    f"{author.family}, {author.given}" if author.given else author.family
                )
                if nf not in idx.authors:
                    idx.authors[nf] = (canonical, [key])
                else:
                    idx.authors[nf][1].append(key)

    return idx


def check_entry(entry: BibEntry, index: BibIndex) -> list[ConsistencyConflict]:
    """Return all consistency conflicts between *entry* and the existing *index*.

    Does not check for duplicate DOIs or key collisions — those are handled by
    the orchestrator separately.
    """
    conflicts: list[ConsistencyConflict] = []

    # Journal name and ISSN
    journal = entry.fields.get("journal", "").strip()
    if journal:
        nj = _normalize(journal)
        if nj in index.journals:
            canonical, existing_issn, existing_keys = index.journals[nj]
            if journal != canonical:
                conflicts.append(
                    ConsistencyConflict(
                        kind="journal_name",
                        field="journal",
                        proposed_value=journal,
                        existing_value=canonical,
                        existing_keys=tuple(existing_keys),
                    )
                )
            proposed_issn = entry.fields.get("issn", "")
            if proposed_issn and existing_issn and proposed_issn != existing_issn:
                conflicts.append(
                    ConsistencyConflict(
                        kind="issn",
                        field="issn",
                        proposed_value=proposed_issn,
                        existing_value=existing_issn,
                        existing_keys=tuple(existing_keys),
                    )
                )

    # Publisher
    publisher = entry.fields.get("publisher", "").strip()
    if publisher:
        np_ = _normalize(publisher)
        if np_ in index.publishers:
            canonical, existing_keys = index.publishers[np_]
            if publisher != canonical:
                conflicts.append(
                    ConsistencyConflict(
                        kind="publisher",
                        field="publisher",
                        proposed_value=publisher,
                        existing_value=canonical,
                        existing_keys=tuple(existing_keys),
                    )
                )

    # Authors
    author_field = entry.fields.get("author", "").strip()
    if author_field:
        seen_family: set[str] = set()
        for author in parse_author_field(author_field):
            nf = _normalize(author.family)
            if nf in seen_family:
                continue
            seen_family.add(nf)
            if nf in index.authors:
                canonical_author, existing_keys = index.authors[nf]
                proposed_form = (
                    f"{author.family}, {author.given}" if author.given else author.family
                )
                if proposed_form != canonical_author:
                    conflicts.append(
                        ConsistencyConflict(
                            kind="author_name",
                            field="author",
                            proposed_value=proposed_form,
                            existing_value=canonical_author,
                            existing_keys=tuple(existing_keys),
                        )
                    )

    return conflicts


def issn_for_journal(journal_name: str, index: BibIndex) -> str | None:
    """Return the ISSN stored in the index for *journal_name*, or None.

    The bib-as-canonical-source rule (§9.2) means this value takes priority
    over whatever Crossref returns.
    """
    record = index.journals.get(_normalize(journal_name))
    if record:
        return record[1] or None
    return None
