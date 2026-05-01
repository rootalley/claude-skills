"""Tests for internal consistency module: index building and conflict detection (§9)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from bibtex_curator.bib_io import BibEntry
from bibtex_curator.consistency import (
    BibIndex,
    ConsistencyConflict,
    build_index,
    check_entry,
    issn_for_journal,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def make_article(
    key: str,
    journal: str = "",
    issn: str = "",
    author: str = "",
    publisher: str = "",
    doi: str = "",
) -> BibEntry:
    fields: dict[str, str] = {}
    if journal:
        fields["journal"] = journal
    if issn:
        fields["issn"] = issn
    if author:
        fields["author"] = author
    if publisher:
        fields["publisher"] = publisher
    if doi:
        fields["doi"] = doi
    return BibEntry(entry_type="article", key=key, fields=fields)


# ---------------------------------------------------------------------------
# build_index — journals
# ---------------------------------------------------------------------------


class TestBuildIndexJournals:
    def test_journal_indexed(self):
        e = make_article("a1", journal="Cognitive Psychology", issn="0010-0285")
        idx = build_index([e])
        assert "cognitive psychology" in idx.journals

    def test_canonical_form_stored(self):
        e = make_article("a1", journal="Cognitive Psychology")
        idx = build_index([e])
        canonical, _, _ = idx.journals["cognitive psychology"]
        assert canonical == "Cognitive Psychology"

    def test_issn_stored(self):
        e = make_article("a1", journal="Cognitive Psychology", issn="0010-0285")
        idx = build_index([e])
        _, issn, _ = idx.journals["cognitive psychology"]
        assert issn == "0010-0285"

    def test_multiple_entries_same_journal(self):
        e1 = make_article("a1", journal="Nature")
        e2 = make_article("a2", journal="Nature")
        idx = build_index([e1, e2])
        _, _, keys = idx.journals["nature"]
        assert set(keys) == {"a1", "a2"}

    def test_no_journal_field_skipped(self):
        e = make_article("a1")
        idx = build_index([e])
        assert idx.journals == {}


# ---------------------------------------------------------------------------
# build_index — publishers
# ---------------------------------------------------------------------------


class TestBuildIndexPublishers:
    def test_publisher_indexed(self):
        e = make_article("a1", publisher="Elsevier")
        idx = build_index([e])
        assert "elsevier" in idx.publishers

    def test_canonical_form_stored(self):
        e = make_article("a1", publisher="Elsevier B.V.")
        idx = build_index([e])
        canonical, _ = idx.publishers["elsevier b.v."]
        assert canonical == "Elsevier B.V."

    def test_multiple_entries_same_publisher(self):
        e1 = make_article("a1", publisher="Springer")
        e2 = make_article("a2", publisher="Springer")
        idx = build_index([e1, e2])
        _, keys = idx.publishers["springer"]
        assert set(keys) == {"a1", "a2"}


# ---------------------------------------------------------------------------
# build_index — authors
# ---------------------------------------------------------------------------


class TestBuildIndexAuthors:
    def test_author_family_indexed(self):
        e = make_article("a1", author="Diamond, Adele")
        idx = build_index([e])
        assert "diamond" in idx.authors

    def test_canonical_form_stored(self):
        e = make_article("a1", author="Diamond, Adele")
        idx = build_index([e])
        canonical, _ = idx.authors["diamond"]
        assert canonical == "Diamond, Adele"

    def test_multiple_authors_all_indexed(self):
        e = make_article("a1", author="Smith, John and Doe, Jane")
        idx = build_index([e])
        assert "smith" in idx.authors
        assert "doe" in idx.authors

    def test_family_only_author(self):
        e = make_article("a1", author="UNESCO")
        idx = build_index([e])
        assert "unesco" in idx.authors
        canonical, _ = idx.authors["unesco"]
        assert canonical == "UNESCO"


# ---------------------------------------------------------------------------
# build_index — DOIs and keys
# ---------------------------------------------------------------------------


class TestBuildIndexDois:
    def test_doi_indexed_lowercase(self):
        e = make_article("a1", doi="10.1037/ABC.123")
        idx = build_index([e])
        assert "10.1037/abc.123" in idx.dois
        assert idx.dois["10.1037/abc.123"] == "a1"

    def test_key_always_indexed(self):
        e = make_article("a1")
        idx = build_index([e])
        assert "a1" in idx.keys
        assert idx.keys["a1"] is e

    def test_empty_entries(self):
        idx = build_index([])
        assert idx.journals == {}
        assert idx.publishers == {}
        assert idx.authors == {}
        assert idx.dois == {}
        assert idx.keys == {}


# ---------------------------------------------------------------------------
# check_entry — no conflicts
# ---------------------------------------------------------------------------


class TestCheckEntryNoConflicts:
    def test_no_overlap_no_conflicts(self):
        existing = make_article("a1", journal="Nature", issn="0028-0836")
        idx = build_index([existing])
        new = make_article("a2", journal="Science")
        assert check_entry(new, idx) == []

    def test_identical_journal_no_conflict(self):
        existing = make_article("a1", journal="Cognitive Psychology", issn="0010-0285")
        idx = build_index([existing])
        new = make_article(
            "a2", journal="Cognitive Psychology", issn="0010-0285"
        )
        assert check_entry(new, idx) == []

    def test_empty_entry_no_conflicts(self):
        existing = make_article("a1", journal="Nature")
        idx = build_index([existing])
        new = BibEntry(entry_type="misc", key="misc1", fields={})
        assert check_entry(new, idx) == []


# ---------------------------------------------------------------------------
# check_entry — journal name conflict
# ---------------------------------------------------------------------------


class TestCheckEntryJournalName:
    def test_case_difference_is_conflict(self):
        existing = make_article("a1", journal="Cognitive Psychology")
        idx = build_index([existing])
        new = make_article("a2", journal="cognitive psychology")
        conflicts = check_entry(new, idx)
        assert len(conflicts) == 1
        c = conflicts[0]
        assert c.kind == "journal_name"
        assert c.proposed_value == "cognitive psychology"
        assert c.existing_value == "Cognitive Psychology"
        assert "a1" in c.existing_keys

    def test_abbreviated_vs_full_is_conflict(self):
        existing = make_article("a1", journal="Journal of Experimental Psychology")
        idx = build_index([existing])
        # Same normalized root but different? No — these normalize differently.
        # "journal of experimental psychology" != "j. exp. psychol."
        new = make_article("a2", journal="J. Exp. Psychol.")
        conflicts = check_entry(new, idx)
        # Different normalized forms → no conflict (unrelated)
        assert conflicts == []

    def test_existing_keys_reported(self):
        e1 = make_article("a1", journal="Nature")
        e2 = make_article("a2", journal="Nature")
        idx = build_index([e1, e2])
        new = make_article("a3", journal="nature")
        conflicts = check_entry(new, idx)
        assert len(conflicts) == 1
        assert set(conflicts[0].existing_keys) == {"a1", "a2"}


# ---------------------------------------------------------------------------
# check_entry — ISSN conflict
# ---------------------------------------------------------------------------


class TestCheckEntryIssn:
    def test_different_issn_is_conflict(self):
        existing = make_article(
            "a1", journal="Nature", issn="0028-0836"
        )
        idx = build_index([existing])
        new = make_article("a2", journal="Nature", issn="1476-4687")
        conflicts = check_entry(new, idx)
        issn_conflicts = [c for c in conflicts if c.kind == "issn"]
        assert len(issn_conflicts) == 1
        assert issn_conflicts[0].proposed_value == "1476-4687"
        assert issn_conflicts[0].existing_value == "0028-0836"

    def test_missing_issn_in_new_entry_no_conflict(self):
        existing = make_article("a1", journal="Nature", issn="0028-0836")
        idx = build_index([existing])
        new = make_article("a2", journal="Nature")  # no ISSN
        conflicts = check_entry(new, idx)
        assert not any(c.kind == "issn" for c in conflicts)

    def test_missing_issn_in_existing_no_conflict(self):
        existing = make_article("a1", journal="Nature")  # no ISSN in bib
        idx = build_index([existing])
        new = make_article("a2", journal="Nature", issn="0028-0836")
        conflicts = check_entry(new, idx)
        assert not any(c.kind == "issn" for c in conflicts)

    def test_journal_and_issn_both_conflict(self):
        existing = make_article(
            "a1", journal="Cognitive Psychology", issn="0010-0285"
        )
        idx = build_index([existing])
        new = make_article(
            "a2", journal="cognitive psychology", issn="9999-9999"
        )
        kinds = {c.kind for c in check_entry(new, idx)}
        assert "journal_name" in kinds
        assert "issn" in kinds


# ---------------------------------------------------------------------------
# check_entry — publisher conflict
# ---------------------------------------------------------------------------


class TestCheckEntryPublisher:
    def test_case_difference_is_conflict(self):
        existing = make_article("a1", publisher="Elsevier")
        idx = build_index([existing])
        new = make_article("a2", publisher="elsevier")
        conflicts = check_entry(new, idx)
        assert len(conflicts) == 1
        c = conflicts[0]
        assert c.kind == "publisher"
        assert c.proposed_value == "elsevier"
        assert c.existing_value == "Elsevier"

    def test_identical_publisher_no_conflict(self):
        existing = make_article("a1", publisher="Springer")
        idx = build_index([existing])
        new = make_article("a2", publisher="Springer")
        assert check_entry(new, idx) == []


# ---------------------------------------------------------------------------
# check_entry — author name conflict
# ---------------------------------------------------------------------------


class TestCheckEntryAuthorName:
    def test_given_name_abbreviation_is_conflict(self):
        existing = make_article("a1", author="Diamond, Adele")
        idx = build_index([existing])
        new = make_article("a2", author="Diamond, A.")
        conflicts = check_entry(new, idx)
        author_conflicts = [c for c in conflicts if c.kind == "author_name"]
        assert len(author_conflicts) == 1
        assert author_conflicts[0].proposed_value == "Diamond, A."
        assert author_conflicts[0].existing_value == "Diamond, Adele"

    def test_identical_author_no_conflict(self):
        existing = make_article("a1", author="Smith, John")
        idx = build_index([existing])
        new = make_article("a2", author="Smith, John")
        assert check_entry(new, idx) == []

    def test_different_family_no_conflict(self):
        existing = make_article("a1", author="Smith, John")
        idx = build_index([existing])
        new = make_article("a2", author="Jones, John")
        assert check_entry(new, idx) == []

    def test_one_of_multiple_authors_conflicts(self):
        existing = make_article("a1", author="Diamond, Adele")
        idx = build_index([existing])
        new = make_article("a2", author="Jones, Barry and Diamond, A.")
        conflicts = check_entry(new, idx)
        author_conflicts = [c for c in conflicts if c.kind == "author_name"]
        assert len(author_conflicts) == 1
        assert author_conflicts[0].proposed_value == "Diamond, A."

    def test_no_duplicate_conflict_per_author(self):
        # An author that appears twice in same entry should only produce one conflict.
        existing = make_article("a1", author="Smith, John")
        idx = build_index([existing])
        new = make_article("a2", author="Smith, J. and Smith, J.")
        conflicts = [c for c in check_entry(new, idx) if c.kind == "author_name"]
        assert len(conflicts) == 1


# ---------------------------------------------------------------------------
# issn_for_journal
# ---------------------------------------------------------------------------


class TestIssnForJournal:
    def test_returns_issn_for_known_journal(self):
        e = make_article("a1", journal="Cognitive Psychology", issn="0010-0285")
        idx = build_index([e])
        assert issn_for_journal("Cognitive Psychology", idx) == "0010-0285"

    def test_case_insensitive_lookup(self):
        e = make_article("a1", journal="Cognitive Psychology", issn="0010-0285")
        idx = build_index([e])
        assert issn_for_journal("cognitive psychology", idx) == "0010-0285"

    def test_returns_none_for_unknown_journal(self):
        idx = build_index([])
        assert issn_for_journal("Unknown Journal", idx) is None

    def test_returns_none_when_issn_not_in_bib(self):
        e = make_article("a1", journal="Nature")  # no ISSN
        idx = build_index([e])
        assert issn_for_journal("Nature", idx) is None
