"""Bib file reading, parsing, and writing."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from .config import Config
from .exceptions import BibFileError

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

TITLE_FIELDS: frozenset[str] = frozenset({"title", "journal", "booktitle", "series"})
RANGE_FIELDS: frozenset[str] = frozenset({"pages"})

# Canonical field order per entry type (§7.1).
FIELD_ORDER: dict[str, list[str]] = {
    "article": [
        "author", "title", "journal", "date", "volume", "number",
        "pages", "issn", "doi", "url", "abstract", "file",
    ],
    "book": [
        "author", "editor", "title", "edition", "date", "publisher",
        "address", "volume", "series", "isbn", "doi", "url", "abstract", "file",
    ],
    "booklet": [
        "author", "title", "howpublished", "address", "date", "abstract", "file",
    ],
    "incollection": [
        "author", "title", "booktitle", "editor", "edition", "date", "publisher",
        "address", "volume", "number", "pages", "series", "chapter",
        "isbn", "doi", "url", "abstract", "file",
    ],
    "inbook": [
        "author", "title", "booktitle", "chapter", "pages", "publisher",
        "address", "edition", "date", "volume", "series",
        "isbn", "doi", "url", "abstract", "file",
    ],
    "inproceedings": [
        "author", "title", "booktitle", "editor", "date", "publisher",
        "address", "pages", "series", "volume",
        "eventtitle", "eventdate", "venue",
        "doi", "url", "isbn", "abstract", "file",
    ],
    "proceedings": [
        "editor", "title", "date", "publisher", "address", "series", "volume",
        "eventtitle", "eventdate", "venue",
        "isbn", "doi", "url", "abstract", "file",
    ],
    "manual": [
        "author", "organization", "title", "edition", "date",
        "address", "url", "abstract", "file",
    ],
    "thesis": [
        "author", "title", "type", "institution", "date",
        "address", "doi", "url", "abstract", "file",
    ],
    "report": [
        "author", "title", "type", "institution", "date",
        "address", "number", "doi", "url", "abstract", "file",
    ],
    "misc": [
        "author", "title", "howpublished", "date",
        "doi", "url", "abstract", "file",
    ],
    "unpublished": [
        "author", "title", "date", "note", "abstract", "file",
    ],
    "online": [
        "author", "title", "date", "url", "urldate",
        "eprint", "eprinttype", "eprintclass", "version",
        "doi", "abstract", "file",
    ],
}

# All fields that appear in any canonical entry-type list.
# Fields in this set that are absent from a specific type's canonical list are "N"
# (not-used) for that type and must be excluded from its output.
_ALL_KNOWN_FIELDS: frozenset[str] = frozenset(
    f for fields in FIELD_ORDER.values() for f in fields
)

# Entry types that are regular citable entries (not @comment/@string/@preamble).
_SKIP_TYPES: frozenset[str] = frozenset({"comment", "string", "preamble"})

# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------


@dataclass
class BibEntry:
    """A single BibTeX/BibLaTeX entry.

    ``fields`` stores plain-text values: outer BibTeX delimiters and
    protection braces have been stripped.  The formatter re-adds them.
    """

    entry_type: str          # lowercase: "article", "book", …
    key: str                 # citation key
    fields: dict[str, str]   # field name (lowercase) → plain-text value


# ---------------------------------------------------------------------------
# Parser helpers
# ---------------------------------------------------------------------------


def _is_balanced_wrap(s: str) -> bool:
    """Return True if the outer { } of *s* wrap the entire string."""
    if not (s.startswith("{") and s.endswith("}")):
        return False
    depth = 0
    for i, c in enumerate(s):
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0 and i < len(s) - 1:
                return False
    return depth == 0


def _strip_wrapping_braces(s: str) -> str:
    """Strip outer { } layers recursively while they wrap the whole string.

    Preserves inner groups: ``{Smith, {PhD}}`` → ``Smith, {PhD}``.
    Strips protection braces: ``{{The Title}}`` → ``The Title``.
    """
    s = s.strip()
    while _is_balanced_wrap(s):
        s = s[1:-1].strip()
    return s


def _scan_value(s: str, pos: int) -> tuple[str, int]:
    """Scan a BibTeX field value starting at ``s[pos]``.

    Handles ``{...}``, ``"..."``, and bare numerics.
    Returns ``(content_without_outer_delimiters, new_pos)``.
    """
    while pos < len(s) and s[pos].isspace():
        pos += 1
    if pos >= len(s):
        return "", pos

    if s[pos] == "{":
        depth = 0
        start = pos + 1
        i = pos
        while i < len(s):
            if s[i] == "{":
                depth += 1
            elif s[i] == "}":
                depth -= 1
                if depth == 0:
                    return s[start:i], i + 1
            i += 1
        raise BibFileError(
            f"Unmatched '{{' in field value near: {s[pos:pos+50]!r}"
        )

    if s[pos] == '"':
        i = pos + 1
        while i < len(s):
            if s[i] == '"':
                return s[pos + 1 : i], i + 1
            if s[i] == "\\":
                i += 1
            i += 1
        raise BibFileError(
            f"Unmatched '\"' in field value near: {s[pos:pos+50]!r}"
        )

    # Bare numeric or identifier
    i = pos
    while i < len(s) and s[i] not in (",", "}", "\n", "\r", " ", "\t"):
        i += 1
    return s[pos:i].strip(), i


def _parse_entry_content(content: str) -> tuple[str, dict[str, str]]:
    """Parse the interior of ``@type{...}``.

    Returns ``(citation_key, {field_name: plain_value})``.
    """
    # Extract key: scan to first top-level comma.
    i = 0
    depth = 0
    while i < len(content):
        c = content[i]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
        elif c == "," and depth == 0:
            break
        i += 1
    key = content[:i].strip()
    rest = content[i + 1 :]  # skip comma

    fields: dict[str, str] = {}
    i = 0
    n = len(rest)
    while i < n:
        # Skip whitespace and commas between fields.
        while i < n and (rest[i].isspace() or rest[i] == ","):
            i += 1
        if i >= n:
            break

        # Find '=' separating field name from value.
        eq_pos = rest.find("=", i)
        if eq_pos == -1:
            break

        name = rest[i:eq_pos].strip().lower()
        if not name:
            i = eq_pos + 1
            continue
        i = eq_pos + 1

        # Skip whitespace before value.
        while i < n and rest[i].isspace():
            i += 1

        try:
            raw_value, i = _scan_value(rest, i)
        except BibFileError:
            break

        # Handle # concatenation (simplified).
        while i < n:
            j = i
            while j < n and rest[j].isspace():
                j += 1
            if j < n and rest[j] == "#":
                j += 1
                while j < n and rest[j].isspace():
                    j += 1
                try:
                    extra, j = _scan_value(rest, j)
                    raw_value += extra
                    i = j
                except BibFileError:
                    break
            else:
                break

        # Strip protection braces so stored value is plain text.
        fields[name] = _strip_wrapping_braces(raw_value)

    return key, fields


def _find_all_blocks(text: str) -> list[tuple[int, int, str, str]]:
    """Find all ``@type{...}`` blocks in *text*.

    Returns ``[(start, end, block_type, interior)]`` where *start* is the
    position of ``@``, *end* is the position after the closing ``}``, and
    *interior* is the text between the outer delimiters.
    """
    results: list[tuple[int, int, str, str]] = []
    i = 0
    n = len(text)
    while i < n:
        at = text.find("@", i)
        if at == -1:
            break
        i = at + 1
        while i < n and text[i].isspace():
            i += 1
        j = i
        while j < n and (text[j].isalpha() or text[j] == "_"):
            j += 1
        block_type = text[i:j].lower()
        i = j
        while i < n and text[i].isspace():
            i += 1
        if i >= n or text[i] not in ("{", "("):
            continue
        open_char = text[i]
        close_char = "}" if open_char == "{" else ")"
        depth = 0
        start_interior = i + 1
        while i < n:
            if text[i] == open_char:
                depth += 1
            elif text[i] == close_char:
                depth -= 1
                if depth == 0:
                    results.append((at, i + 1, block_type, text[start_interior:i]))
                    i += 1
                    break
            i += 1
    return results


# ---------------------------------------------------------------------------
# Public: parse
# ---------------------------------------------------------------------------


def parse_bib(path: Path) -> list[BibEntry]:
    """Parse a ``.bib`` file and return a list of BibEntry objects.

    Non-entry blocks (``@comment``, ``@string``, ``@preamble``) are ignored.
    Malformed entries are skipped with no error.
    """
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        raise BibFileError(f"Cannot read bib file {path}: {e}") from e

    entries: list[BibEntry] = []
    for _start, _end, block_type, interior in _find_all_blocks(text):
        if block_type in _SKIP_TYPES:
            continue
        try:
            key, fields = _parse_entry_content(interior)
        except BibFileError:
            continue
        if key:
            entries.append(BibEntry(entry_type=block_type, key=key, fields=fields))
    return entries


# ---------------------------------------------------------------------------
# Formatter helpers
# ---------------------------------------------------------------------------

_RANGE_RE = re.compile(r"(\d)\s*-{1,2}\s*(\d)")


def _apply_range_separator(value: str, config: Config) -> str:
    sep = {"endash": "–", "hyphen": "-", "latex_double": "--"}[
        config.range_separator
    ]
    return _RANGE_RE.sub(r"\1" + sep + r"\2", value)


def _wrap_value(name: str, value: str, config: Config) -> str:
    """Wrap *value* in BibTeX delimiters, adding title protection if configured."""
    if name in TITLE_FIELDS:
        if config.title_protection == "double_brace":
            return "{{" + value + "}}"
        # single_brace or none: no extra protection
        return "{" + value + "}"
    return "{" + value + "}"


# ---------------------------------------------------------------------------
# Public: format
# ---------------------------------------------------------------------------


def format_entry(entry: BibEntry, config: Config) -> str:
    """Format a BibEntry as a BibTeX string per §6 and §7.

    Field ordering follows the semantic-per-type order from §7.1.
    = signs are aligned to the longest field name in the entry.
    Indentation: two spaces.
    """
    etype = entry.entry_type.lower()
    canonical = FIELD_ORDER.get(etype, [])

    # Build rows in canonical order, then truly unknown extra fields alphabetically.
    # Known BibTeX fields absent from this type's canonical list are "N" (not-used)
    # per §8 and must be omitted. Only fields not recognised in any entry type's
    # canonical list (e.g. user-defined or JabRef-specific fields) are appended.
    extra = sorted(
        k for k in entry.fields
        if k not in canonical and k not in _ALL_KNOWN_FIELDS
    )
    all_names = canonical + extra

    rows: list[tuple[str, str]] = []
    for name in all_names:
        if name not in entry.fields:
            continue
        value = entry.fields[name]
        if name in RANGE_FIELDS:
            value = _apply_range_separator(value, config)
        rows.append((name, _wrap_value(name, value, config)))

    if not rows:
        return f"@{etype}{{{entry.key}\n}}\n"

    max_len = max(len(name) for name, _ in rows)
    lines = [f"@{etype}{{{entry.key},"]
    for idx, (name, wrapped) in enumerate(rows):
        pad = " " * (max_len - len(name))
        comma = "," if idx < len(rows) - 1 else ""
        lines.append(f"  {name}{pad} = {wrapped}{comma}")
    lines.append("}")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Public: write
# ---------------------------------------------------------------------------


def write_bib(path: Path, entries: list[BibEntry], config: Config) -> None:
    """Write *entries* to *path* sorted by citation key.

    UTF-8 encoding, LF line endings, single trailing newline (§4.4).

    Note: This rewrites the entire file.  ``@comment{jabref-meta:...}``
    blocks are preserved if the file already exists; other non-entry content
    (encoding comment, @string, @preamble) is not.
    """
    jabref_blocks: list[str] = []
    if path.exists():
        try:
            raw = path.read_text(encoding="utf-8", errors="replace")
            for _s, _e, btype, interior in _find_all_blocks(raw):
                if btype == "comment" and "jabref-meta" in interior.lower():
                    jabref_blocks.append(f"@Comment{{{interior}}}\n")
        except OSError:
            pass

    sorted_entries = sorted(entries, key=lambda e: e.key.lower())
    parts = [format_entry(e, config) for e in sorted_entries]

    text = "\n".join(parts)
    if jabref_blocks:
        text += "\n" + "".join(jabref_blocks)

    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if not text.endswith("\n"):
        text += "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


def insert_entry(bib_path: Path, entry: BibEntry, config: Config) -> None:
    """Insert *entry* into *bib_path* at the correct sorted position.

    If the file does not exist, it is created.
    If the file exists, all entries are re-sorted (including the new one)
    and the file is rewritten via ``write_bib``.
    """
    if bib_path.exists():
        existing = parse_bib(bib_path)
        # Remove any entry with the same key (caller handles duplicate logic).
        existing = [e for e in existing if e.key != entry.key]
    else:
        existing = []
    write_bib(bib_path, existing + [entry], config)
