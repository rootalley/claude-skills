# BibTeX Curator — Specification

**Status:** Draft v1
**Last updated:** 2026-04-29

This document specifies the design and behavior of the `bibtex-curator` skill. It is the source of truth for implementation. When the spec and the code disagree, update one or the other deliberately — don't let them drift.

---

## 1. Purpose

Automate the most tedious parts of maintaining a BibTeX/BibLaTeX bibliography: looking up missing or incorrect metadata, enforcing consistent formatting, and validating internal consistency. The skill works alongside JabRef rather than replacing it. JabRef remains the canonical UI for browsing, group/tag management, and project-bib export. The skill handles the cleanup-on-import step that was previously manual.

---

## 2. Scope

### In scope (v1)

- Add a single new entry to a `.bib` file from one of three input modes:
  - A PDF file (DOI extracted from PDF, metadata fetched).
  - A publisher-supplied `.bib` snippet plus optional PDF.
  - Author + title (or just title), no PDF.
- Crossref metadata lookup (with optional polite-pool email).
- Secondary lookup (Semantic Scholar or OpenAlex) when Crossref data is incomplete.
- ISSN lookup with bib-as-canonical-source consistency checking.
- APA title casing via the `apa-title-case` skill.
- Citation key generation (DOI-based, ISBN-based, or hash fallback).
- Internal consistency checks (journal names, ISSNs, publishers, author names).
- Duplicate detection (by DOI and by citation key).
- Dry-run review with diff before committing changes.
- File field in JabRef format; PDF copied to bib's directory and renamed.
- BibLaTeX semantics throughout (proper `@article`, `@incollection`, etc.).
- Locking rule: existing entries are never modified without explicit user request.
- Config-driven behavior; opinionated defaults reflect the original author's preferences.
- Importable Python modules and standalone CLI entry point.

### Out of scope (deferred or never)

- Master/project bib synchronization. JabRef groups handle this.
- Bulk editing or migration of legacy entries. Deferred to a future linter mode.
- Search, browsing, citation insertion, or any UI for navigating the bib. JabRef does this.
- Bibliography statistics, reports, or analytics.
- Tag/group management. JabRef does this.
- Direct git operations. The surrounding agent (Claude Code) handles commits with user permission; the skill writes files only.
- Plugin development for JabRef. The skill's CLI design leaves room for "Push to External Application" integration later, but no plugin work in v1.
- Sentence-case mode, alternate citation styles, non-English title rules. (`apa-title-case` skill defers these.)

---

## 3. Workflow

### 3.1 Primary input modes

The skill accepts input in one of three forms:

**Mode A — PDF only.** User drops a PDF. The skill extracts DOI from PDF metadata or first-page text, queries Crossref, builds the entry.

**Mode B — Publisher BibTeX + optional PDF.** User provides a `.bib` snippet (often pasted, sometimes from a file) and optionally a PDF. The skill parses the snippet, validates and enriches its fields against Crossref, applies formatting rules. The snippet's `abstract` field, when present, takes precedence over the Crossref abstract: the publisher is the authoritative source for its own abstract. If a PDF is also provided, it's copied and the `file` field is set.

**Mode C — Author and/or title, no PDF.** User provides a citation in natural language ("the Friedman 2008 paper on heritability of executive functions") or structured. The skill searches Crossref by title, presents top matches for disambiguation, builds the entry from the chosen match. The `file` field is omitted.

In all three modes, the output is a single new entry appended to the target `.bib` file. Multi-entry processing is sequential: one entry at a time, with review between each.

### 3.2 The `find-pdf` tag pattern

For Mode C entries (no PDF available at add time), the skill writes the entry without a `file` field and adds a `keywords` field containing the value `find-pdf`. The user later locates the PDF, drops it on the entry (via JabRef or a future skill command), and removes the tag.

This is a convention the skill implements, not a separately-configured feature. The `keywords` field is otherwise out of scope (per earlier decisions); this is a narrow exception for tracking missing PDFs.

If the user prefers a different tag value, it's configurable via `find_pdf_tag` (default: `"find-pdf"`). Setting to empty string disables the behavior.

### 3.3 Output flow

For every input, the skill:

1. Builds a complete proposed entry.
2. Runs all validation and consistency checks; collects warnings and errors.
3. Presents the proposed entry plus warnings as a dry-run preview.
4. Waits for user approval (when `dry_run_default = true`, which is the default).
5. On approval: appends the entry to the bib, copies the PDF (if any), reports completion.
6. Does not commit to git. The surrounding agent handles that with user permission.

If `dry_run_default = false`, steps 3–4 are skipped and the skill writes immediately, but warnings are still reported.

### 3.4 Review presentation

The dry-run preview includes:

- The proposed entry, fully formatted.
- A list of any warnings (missing required fields, internal consistency conflicts, low-confidence Crossref matches, etc.).
- A summary of source data (e.g., "Crossref returned full metadata; ISSN derived from existing bib entry for this journal").
- A note about the PDF (filename it will be saved as, or "no PDF").

Review is presented as text in the conversation, suitable for terminal display in Claude Code. Users approve via natural conversation ("looks good," "yes," etc.) or modify ("change the journal name to X").

---

## 4. Operating Context

### 4.1 Single bib file model

The skill operates on whatever `.bib` file is in the current workspace. It does not maintain master/project state, does not synchronize files, does not know or care whether the file is a "master" or "project" bib.

The user's actual workflow uses JabRef groups for project tagging and JabRef export for project-bib generation. The skill is invoked against the master bib as part of that workflow. From the skill's perspective, this is just "the bib file in the workspace."

### 4.2 Bib file discovery

The skill operates on the bib file it's pointed at. Discovery rules:

1. If invoked with an explicit path, use that.
2. Otherwise, look for `.bib` files in the workspace root and `bib/` subdirectory.
3. If exactly one is found, use it.
4. If multiple are found, ask the user which one.
5. If none are found, ask the user where to create one.

### 4.3 PDF storage

PDFs are copied to the same directory as the target bib file. The PDF is renamed to `<citation_key>.pdf`. Original uploads are not modified.

If a file with the target name already exists:

- Hash both files. If identical, silently reuse (idempotent re-add).
- If different, warn and ask: overwrite, rename with suffix, or skip the PDF copy.

### 4.4 Encoding and line endings

- All bib output is UTF-8, no BOM, LF line endings.
- The bib file ends with a single trailing newline (a blank line at end of file).
- Input bib snippets in any encoding are normalized to UTF-8 on read.
- LaTeX-escaped characters in input (`\"u`, `\^o`, etc.) are converted to their UTF-8 equivalents on parse. The skill rejects (with a warning) any LaTeX-escaped output.

---

## 5. Citation Keys

### 5.1 Generation rules

Keys are generated in priority order:

1. **DOI-based:** `doi_<sanitized_doi>` if a DOI is present.
2. **ISBN-based:** `isbn_<sanitized_isbn>` if no DOI but an ISBN is present.
3. **Hash fallback:** `hash_<8 hex chars>` derived from author + title + year.

### 5.2 Sanitization

DOIs and ISBNs are lowercased. Characters not allowed in BibTeX keys or filenames (`:`, `/`, `\`, `<`, `>`, `*`, `?`, `"`, `|`, whitespace) are replaced with `_`.

DOI `10.1037/0096-3445.137.2.201` becomes key `doi_10.1037_0096-3445.137.2.201`.

### 5.3 No length limit

Keys are not truncated, regardless of length. Modern filesystems handle long filenames; truncation introduces collision risk.

### 5.4 Configurability

The key style is configurable. Defaults match the above. Options:

- `key_style`: `"doi_prefix"` (default), `"doi_only"`, `"author_year"`, `"author_year_word"`
- `key_fallback`: `"isbn_prefix"` (default), `"hash"`, `"author_year"`, `"uuid"`
- `key_case`: `"lower"` (default), `"preserve"`, `"upper"`

### 5.5 Collision detection

Before writing, the skill checks whether the proposed key already exists in the bib. If so:

- If the existing entry's DOI matches the new entry's DOI: this is a duplicate. Run duplicate-handling flow (section 9).
- If the DOIs differ: warn the user. Suggest an alternative key (typically appending a suffix). Require user choice.

---

## 6. Field Formatting

### 6.1 Date field

Use BibLaTeX `date` field exclusively. Never `year` or `month` separately.

Format depends on what Crossref provides:

- Year only: `date = {2020}`
- Year-month: `date = {2019-01}`
- Full date: `date = {2019-01-15}`

The skill writes the most precise form Crossref provides; it does not truncate.

### 6.2 Title protection

Titles, journals, booktitles, and series are wrapped in double braces to protect APA capitalization through BibTeX processing:

```
title = {{The Unity and Diversity of Executive Functions}}
journal = {{Cognitive Psychology}}
```

Configurable via `title_protection`: `"double_brace"` (default), `"single_brace"`, `"none"`.

### 6.3 Numeric ranges

Page ranges and any other numeric ranges use en dash (`–`, U+2013), never hyphen, never LaTeX double-hyphen:

```
pages = {49–100}
```

ISSN values use hyphens (not ranges; the hyphen is part of the format):

```
issn = {0010-0285 (print), 1095-5623 (electronic)}
```

### 6.4 Author names

Format: `Family, Given` with full given names where known. Multiple authors joined by ` and `:

```
author = {Friedman, Naomi P. and Miyake, Akira}
```

Initials only used when the full given name is genuinely unknown. The skill warns when entries use initials, suggesting the user verify.

Compound family names (`Marrero Fernández`) and given names with multiple parts (`Pedro D.`) are preserved as-is. Hyphenated names (`Anne-Marie`) are preserved.

### 6.5 ISSN format

When Crossref provides ISSN type information, the type label is always included:

```
issn = {0010-0285 (print), 1095-5623 (electronic)}   % both types known
issn = {0262-8856 (print)}                            % only print known
issn = {1872-8138 (electronic)}                       % only electronic known
```

When only a raw ISSN list is available (no type info from Crossref):

```
issn = {0010-0285}
```

Configurable via `issn_format`. Default: `"combined"` (the format above).

### 6.6 Journal and publisher names

Journal names are stored fully expanded, never abbreviated unless the abbreviation is part of the actual title:

- ✅ `Communications of the ACM`
- ✅ `IEEE Transactions on Computing`
- ✅ `Journal of Experimental Psychology: General`
- ❌ `J. Exp. Psychol.`
- ❌ `Comm. ACM`

When Crossref returns an abbreviated form, the skill flags it for user review and offers to expand. The user can confirm the expansion or provide their own.

The same rule applies to publisher names.

### 6.7 Abstract handling

When a publisher BibTeX snippet contains an `abstract` field, that value is used as-is — it takes precedence over any abstract returned by Crossref. The publisher is the authoritative source for its own abstract text.

Abstracts from Crossref often contain HTML/XML tags (`<jats:p>`, `<i>`, etc.). The skill:

- Strips all HTML and XML tags.
- Normalizes whitespace: collapses runs of spaces, replaces newlines and paragraph breaks with single spaces.
- Passes through Unicode entities (`&amp;` → `&`, etc.).
- Replaces `%` characters with the word `percent` (BibTeX comment character).

Resulting abstract is a single-line plain UTF-8 string. If the cleaned result is empty (e.g., the raw value was only JATS tags with no visible text), the abstract field is omitted rather than stored as an empty placeholder.

### 6.8 Empty placeholders for missing required fields

If a required field for the entry type is missing (per the entry type table, section 8), the field is included with an empty value:

```
volume = {},
```

Optional and not-used fields are omitted entirely when missing — no placeholders.

The skill emits a warning listing missing required fields so the user knows what to fill in.

---

## 7. Field Ordering

### 7.1 Per-entry-type canonical order

Field order is fixed per entry type. Principle: identity → publication context → identifiers → annotation → file.

#### `@article`

```
author, title, journal, date, volume, number, pages, issn, doi, url, abstract, file
```

#### `@book`

```
author, editor, title, edition, date, publisher, address, volume, series, isbn, doi, url, abstract, file
```

(Use `editor` only when there's no author, e.g., edited volumes.)

#### `@booklet`

```
author, title, howpublished, address, date, abstract, file
```

#### `@incollection`

```
author, title, booktitle, editor, edition, date, publisher, address, volume, number, pages, series, chapter, isbn, doi, url, abstract, file
```

#### `@inbook`

```
author, title, booktitle, chapter, pages, publisher, address, edition, date, volume, series, isbn, doi, url, abstract, file
```

(Use `@inbook` for a chapter or section in a book by the same author(s); `@incollection` for a contribution to an edited volume.)

#### `@inproceedings`

```
author, title, booktitle, editor, date, publisher, address, pages, series, volume, eventtitle, eventdate, venue, doi, url, isbn, abstract, file
```

#### `@proceedings`

```
editor, title, date, publisher, address, series, volume, eventtitle, eventdate, venue, isbn, doi, url, abstract, file
```

#### `@manual`

```
author, organization, title, edition, date, address, url, abstract, file
```

#### `@thesis`

```
author, title, type, institution, date, address, doi, url, abstract, file
```

(`type` is `"phdthesis"`, `"mastersthesis"`, etc.; BibLaTeX's unified `@thesis` with `type` field is preferred over BibTeX's separate `@phdthesis` and `@mastersthesis`.)

#### `@report`

```
author, title, type, institution, date, address, number, doi, url, abstract, file
```

#### `@misc`

```
author, title, howpublished, date, doi, url, abstract, file
```

#### `@unpublished`

```
author, title, date, note, abstract, file
```

#### `@online` (for preprints, web sources)

```
author, title, date, url, urldate, eprint, eprinttype, eprintclass, version, doi, abstract, file
```

### 7.2 Entries are sorted by citation key

Within the bib file, entries are sorted alphabetically by citation key. The skill maintains this sort order on insert.

### 7.3 Indentation and alignment

Field lines are indented with two spaces. The `=` signs within a single entry are aligned (each field's `=` at the same column as the longest field name in that entry). Example:

```
@article{doi_10.1037_dev0000075,
  author = {Friedman, Naomi P. and Miyake, Akira and ...},
  title  = {{Stability and Change in Executive Function Abilities ...}},
  ...
}
```

---

## 8. Entry Types Reference

The full table of supported entry types with required (R), optional (O), and not-used (N) field designations. This table is also published as `ENTRY_TYPES.md` for user reference.

Fields are listed alphabetically across columns.

| Entry Type | Description | abstract | address | author | booktitle | chapter | date | doi | edition | editor | eprint | eprintclass | eprinttype | eventdate | eventtitle | file | howpublished | institution | isbn | issn | journal | note | number | organization | pages | publisher | series | title | type | url | urldate | venue | version | volume |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `@article` | Article in a journal | O | N | R | N | N | R | O | N | N | N | N | N | N | N | O | N | N | N | O | R | N | O | N | O | N | N | R | N | O | N | N | N | R |
| `@book` | A book with publisher | O | O | R | N | N | R | O | O | O | N | N | N | N | N | O | N | N | O | N | N | N | N | N | N | R | O | R | N | O | N | N | N | O |
| `@booklet` | Printed work without a publisher | O | O | O | N | N | R | N | N | N | N | N | N | N | N | O | O | N | N | N | N | N | N | N | N | N | N | R | N | N | N | N | N | N |
| `@incollection` | Contribution to an edited collection | O | O | R | R | O | R | O | O | R | N | N | N | N | N | O | N | N | O | N | N | N | O | N | O | R | O | R | N | O | N | N | N | O |
| `@inbook` | Part of a book by same author | O | O | R | R | O | R | O | O | N | N | N | N | N | N | O | N | N | O | N | N | N | N | N | O | R | O | R | N | O | N | N | N | O |
| `@inproceedings` | Article in conference proceedings | O | O | R | R | N | R | O | N | O | N | N | N | O | O | O | N | N | O | N | N | N | N | N | O | O | O | R | N | O | N | O | N | O |
| `@proceedings` | Conference proceedings volume | O | O | N | N | N | R | O | N | R | N | N | N | O | O | O | N | N | O | N | N | N | N | N | N | O | O | R | N | O | N | O | N | O |
| `@manual` | Technical documentation | O | O | O | N | N | R | N | O | N | N | N | N | N | N | O | N | N | N | N | N | N | N | O | N | N | N | R | N | O | N | N | N | N |
| `@thesis` | A thesis or dissertation | O | O | R | N | N | R | O | N | N | N | N | N | N | N | O | N | R | N | N | N | N | N | N | N | N | N | R | R | O | N | N | N | N |
| `@report` | A technical or research report | O | O | R | N | N | R | O | N | N | N | N | N | N | N | O | N | R | N | N | N | N | O | N | N | N | N | R | R | O | N | N | N | N |
| `@misc` | Miscellaneous | O | N | O | N | N | O | O | N | N | N | N | N | N | N | O | O | N | N | N | N | N | N | N | N | N | N | R | N | O | N | N | N | N |
| `@unpublished` | Unpublished work | O | N | R | N | N | R | N | N | N | N | N | N | N | N | O | N | N | N | N | N | R | N | N | N | N | N | R | N | N | N | N | N | N |
| `@online` | Online resource or preprint | O | N | R | N | N | R | O | N | N | O | O | O | N | N | O | N | N | N | N | N | N | N | N | N | N | N | R | N | O | O | N | O | N |

The `@online` entry type is BibLaTeX-specific and is the recommended type for preprints (arXiv, bioRxiv, SSRN, etc.). For preprints, set `eprint` to the identifier, `eprinttype` to the source (e.g., `"arxiv"`), and `eprintclass` to the subject area when relevant.

### 8.1 Entry-type detection from Crossref

Crossref's `type` field maps to BibLaTeX entry types as follows:

| Crossref type | BibLaTeX entry |
|---|---|
| `journal-article` | `@article` |
| `book` | `@book` |
| `book-chapter` | `@incollection` (when there's an editor) or `@inbook` (when same author as book) |
| `proceedings-article` | `@inproceedings` |
| `proceedings` | `@proceedings` |
| `dissertation` | `@thesis` |
| `report` | `@report` |
| `posted-content` | `@online` (preprints) |
| `monograph` | `@book` |
| `reference-entry` | `@incollection` |
| Other / unknown | Prompt user to disambiguate |

When the type is ambiguous (e.g., `book-chapter` could be either `@incollection` or `@inbook`), the skill prompts the user to choose.

---

## 9. Internal Consistency

### 9.1 Bib as canonical source

The existing bib file is treated as a canonical source for data that should be consistent across entries. Specifically:

- **Journal name spelling and ISSN.** Two entries with the same journal must have identical `journal` and `issn` fields.
- **Publisher name.** Two entries from the same publisher should have identical `publisher` fields.
- **Author name form.** When an author already appears in the bib, their name should match the existing form.

When the skill builds a new entry and detects a conflict with the existing bib:

1. **Journal/publisher mismatch:** The skill flags the conflict and asks how to resolve. Options: use existing form for new entry, update both to new form (requires the user to override the lock on existing entries), or accept divergence (rare; only if they are genuinely different journal sections, etc.).

2. **Author name mismatch:** The skill flags the conflict but does not auto-resolve. Author name variants are sometimes legitimate (married names, transliterations). The user is shown both forms and asked which to use for the new entry.

### 9.2 Lookup chain for ISSN

When the skill needs an ISSN for the new entry's journal, it consults sources in this order:

1. Existing bib entries for the same journal name.
2. Crossref response.
3. issn.org (best-effort scrape; may be unavailable).
4. Write what's available; flag missing print/electronic distinction.

Step 1 wins even if Crossref returns different ISSNs, on the assumption that the user has already verified the ISSN in the bib.

### 9.3 Forward-only batch state

When processing multiple inputs sequentially, fixes the user makes during review propagate forward to subsequent entries (subsequent entries see the updated bib state). They do not retroactively trigger re-review of already-committed entries.

If a backward inconsistency is created (a fix to entry N would have changed entry N-1's behavior), the skill surfaces this **immediately when entry N is processed**, not at the end of the batch.

### 9.4 Locking rule

Once an entry exists in the bib file, the skill does not modify any of its fields without explicit user request. This applies to all checks: even when internal consistency would prefer the existing entry change, the skill flags the conflict and asks rather than acting.

This rule has one narrow exception: re-sorting on insert. When a new entry is inserted, surrounding entries' positions in the file may change to maintain alphabetical sort. Their *contents* are never altered.

---

## 10. Lookups

### 10.1 Crossref

Primary metadata source. Endpoint: `https://api.crossref.org/works/{doi}`.

**Polite pool:** Configurable via `crossref_email`. When set, the skill includes `?mailto=<email>` in requests, joining Crossref's polite pool for better rate limits and reliability. When unset, requests are anonymous.

**Timeout:** Configurable via `crossref_timeout_seconds` (default 10). On timeout, the skill retries once, then falls back to user-prompted input.

**Cache:** Crossref responses are cached locally (per-DOI, in `~/.cache/bibtex-curator/crossref/`) for 30 days. This avoids redundant API calls during development and re-imports.

### 10.2 Secondary lookup

When Crossref returns a response that the skill judges incomplete (missing one or more required fields, or with suspect values like all-uppercase titles), it performs a secondary lookup against Semantic Scholar or OpenAlex (configurable via `secondary_source`).

The skill presents both Crossref and secondary results to the user, highlights differences, and asks which to use or how to merge.

This step is configurable via `secondary_lookup`:

- `"on_incomplete"` (default): trigger only when Crossref data appears incomplete.
- `"always"`: always do a secondary lookup for cross-validation.
- `"never"`: skip; use Crossref output as-is.

### 10.3 ISSN lookup

issn.org does not have a clean public API. The skill attempts a polite scrape of the journal's portal page when needed (after the bib and Crossref are exhausted). Scraping is best-effort:

- 5-second timeout.
- No retry.
- On failure, the skill writes whatever ISSN information is available and flags missing print/electronic distinction for user review.

### 10.4 PDF metadata extraction

When given a PDF, the skill tries in order:

1. **PDF metadata (XMP).** `pdfplumber` exposes embedded XMP metadata when present. Often clean but frequently missing.
2. **First-page text scan for `doi.org/...` or `DOI: ...` patterns.** Highly reliable for journal articles.
3. **First-page text scan for likely title.** Uses heuristics (largest text, first non-trivial line) to guess title, then searches Crossref.
4. **Ask the user.** If all else fails, prompts for DOI or title.

The skill reports which strategy succeeded so the user knows the data's provenance.

---

## 11. Configuration

### 11.1 Location

The skill reads `config.toml` from the skill directory. There is exactly one config file per skill installation. A `config.example.toml` ships with the skill, fully annotated, as a starting template.

### 11.2 Schema

```toml
# === Identity / API ===

# Email for Crossref polite pool. Optional but recommended.
# When set, requests are added to Crossref's polite pool with better rate
# limits. The email is used only for Crossref to contact you if your
# requests cause issues; it is not added to any list.
# Set to empty string to use the anonymous pool.
crossref_email = ""

# === Field formatting ===

# Date field convention.
# Options: "date" (BibLaTeX), "year" (classic BibTeX)
date_field = "date"

# Title protection.
# Options: "double_brace" (default, preserves APA caps), "single_brace", "none"
title_protection = "double_brace"

# Range separator for pages and other numeric ranges.
# Options: "endash" (default, –), "hyphen" (-), "latex_double" (--)
range_separator = "endash"

# Author name order.
# Options: "family_given" (default), "given_family"
author_name_order = "family_given"

# ISSN format.
# Options: "combined" (default, print/electronic labels when type info available),
#          "print_only", "online_only", "crossref_default"
issn_format = "combined"

# Unicode handling.
# Options: "utf8" (default, no LaTeX escapes), "latex_escape", "xetex_safe"
unicode_mode = "utf8"

# === Title casing ===

# Whether to apply title casing via the apa-title-case skill.
# Options: "apply" (default), "preserve_input"
title_case = "apply"

# Path to the apa-title-case skill (for module import).
# Defaults to sibling skill in same parent directory.
apa_title_case_path = "../apa-title-case"

# === Citation keys ===

# Citation key style.
# Options: "doi_prefix" (default, doi_10.xxxx_yyyy), "doi_only",
#          "author_year", "author_year_word"
key_style = "doi_prefix"

# Fallback when no DOI.
# Options: "isbn_prefix" (default), "hash", "author_year", "uuid"
key_fallback = "isbn_prefix"

# Key case.
# Options: "lower" (default), "preserve", "upper"
key_case = "lower"

# === Bibliography behavior ===

# Sort order within the bib file.
# Options: "key" (default, alphabetical by citation key), "author_year",
#          "append_only", "type_then_key"
sort_order = "key"

# Field ordering style.
# Options: "semantic_per_type" (default), "alphabetical", "bibtex_traditional"
field_order_style = "semantic_per_type"

# Placeholder for missing required fields.
# Options: "empty_braces" (default, {}), "todo" ({TODO}), "omit_with_warning"
placeholder_style = "empty_braces"

# Default to dry-run preview before writing changes.
# Options: true (default), false
dry_run_default = true

# Tag value for entries pending PDF acquisition.
# Set to empty string to disable the find-pdf tagging behavior.
find_pdf_tag = "find-pdf"

# === Lookups ===

# Secondary lookup behavior.
# Options: "on_incomplete" (default), "always", "never"
secondary_lookup = "on_incomplete"

# Secondary lookup source.
# Options: "semantic_scholar" (default), "openalex"
secondary_source = "semantic_scholar"

# Crossref timeout in seconds.
crossref_timeout_seconds = 10

# Lookup retry count on transient errors.
lookup_retry_count = 2

# Cache directory for API responses.
# Defaults to ~/.cache/bibtex-curator/
cache_dir = ""

# Cache TTL in days.
cache_ttl_days = 30

# === File handling ===

# PDF naming convention.
# Options: "key_based" (default, <key>.pdf), "original", "key_plus_original"
pdf_naming = "key_based"

# Behavior when PDF target filename collides.
# Options: "hash_compare" (default), "always_overwrite", "always_skip", "ask"
pdf_collision_handling = "hash_compare"

# Format for the file field.
# Options: "jabref" (default, :filename.pdf:PDF), "path_only",
#          "bibdesk", "zotero"
file_field_format = "jabref"

# === Special handling ===

# How to treat % characters in abstracts (BibTeX comment character).
# Options: "replace_with_word" (default, % → percent), "escape" (\%), "omit"
percent_handling = "replace_with_word"

# Entry type to use for preprints.
# Options: "online_with_eprint" (default), "misc", "unpublished", "article"
preprint_entry_type = "online_with_eprint"
```

### 11.3 Validation

On load, the skill validates all string-enum values against allowed sets, all integer values for sane ranges, and all path values for existence (when applicable). Validation failure produces a clear error naming the offending key and a list of valid values; the skill does not silently fall back to defaults.

### 11.4 Defaults

The defaults in `config.example.toml` reflect the original author's preferences. Users who want different conventions edit their `config.toml` or copy from the bundled `examples/` directory.

---

## 12. Module API

### 12.1 Public functions

```python
def add_entry(
    input_data: PDFInput | BibSnippetInput | CitationInput,
    bib_path: Path,
    *,
    config: Config | None = None,
    dry_run: bool | None = None,
) -> AddEntryResult:
    """Add a new entry to a .bib file from one of three input modes."""


def load_config(path: Path | None = None) -> Config:
    """Load configuration from path or default location."""


def validate_bib(bib_path: Path, *, config: Config | None = None) -> ValidationReport:
    """Read-only check of a bib file for consistency. Used by linter (deferred)."""
```

### 12.2 Input types

```python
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
    additional_hints: str | None = None  # free-form for disambiguation
```

### 12.3 Return types

```python
@dataclass(frozen=True)
class AddEntryResult:
    entry: BibEntry
    citation_key: str
    bib_path: Path
    pdf_destination: Path | None
    warnings: list[str]
    sources_used: list[str]   # e.g., ["crossref", "issn_from_existing_bib"]
    written: bool             # False if dry-run not approved
```

### 12.4 CLI entry point

The skill provides a CLI:

```bash
python -m bibtex_curator add --pdf /path/to/paper.pdf --bib /path/to/refs.bib
python -m bibtex_curator add --snippet 'paste @article{...}' --bib refs.bib
python -m bibtex_curator add --title "Executive Functions" --author "Diamond" --bib refs.bib
python -m bibtex_curator validate --bib refs.bib   # deferred, but stub in v1
```

CLI flags:

- `--pdf PATH` — Mode A input.
- `--snippet TEXT` or `--snippet-file PATH` — Mode B input.
- `--title TEXT`, `--author TEXT`, `--year INT` — Mode C input.
- `--bib PATH` — target bib file (required if multiple .bib files in workspace).
- `--config PATH` — config override.
- `--no-dry-run` — skip review, write immediately.
- `--yes` — auto-approve all prompts (use with caution).

### 12.5 Errors

Typed exceptions for specific failure modes:

- `ConfigError` — config invalid or missing.
- `LookupError` — Crossref / secondary lookup failed (after retries).
- `BibFileError` — bib file unreadable or unparseable.
- `PDFError` — PDF cannot be opened or DOI cannot be extracted.
- `DependencyError` — required Python dependency not installed.
- `DuplicateError` — proposed entry duplicates an existing one (when not running interactively).

Exceptions include actionable messages.

---

## 13. Algorithm

The high-level flow for adding an entry:

1. **Parse input.** Determine mode (A, B, or C). Extract initial DOI / title / author hints.

2. **Determine target bib file.** Use explicit path or discover per section 4.2.

3. **Load existing bib.** Parse all entries. Build internal indices: by DOI, by citation key, by journal name, by author name, by publisher.

4. **Initial metadata gathering.**
   - Mode A: Extract DOI from PDF; query Crossref.
   - Mode B: Parse snippet; query Crossref to validate; merge.
   - Mode C: Search Crossref by title; user disambiguation.

5. **Type detection.** Map Crossref type to BibLaTeX entry type. Prompt user if ambiguous.

6. **Build proposed entry.** Apply formatting rules (section 6), title casing (section 6.2 + apa-title-case), citation key generation (section 5).

7. **Internal consistency checks.** For journal, ISSN, publisher, author names: check against existing bib indices. Collect conflicts.

8. **Duplicate check.** If DOI matches an existing entry, run duplicate flow.

9. **Key collision check.** If citation key matches an existing entry but DOIs differ, run collision flow.

10. **Required field check.** Determine missing required fields per entry type table. Add empty placeholders; collect warnings.

11. **Secondary lookup (if configured).** Cross-validate against Semantic Scholar or OpenAlex. Present differences to user.

12. **Dry-run review (if enabled).** Present proposed entry, warnings, source attribution. Wait for approval or modification request.

13. **Write entry.** Insert into bib file at correct sorted position. Maintain LF line endings, UTF-8 encoding, trailing newline.

14. **Copy PDF (if any).** Hash-compare on collision per section 4.3.

15. **Return result.** Report citation key, file paths, sources used, any post-write warnings.

---

## 14. External Service Usage

### 14.1 Crossref

- **Anonymous pool:** Used when `crossref_email` is empty. Subject to higher latency and lower rate limits.
- **Polite pool:** Used when `crossref_email` is set. Adds `mailto` parameter to requests.
- **Caching:** All responses cached locally for `cache_ttl_days` (default 30 days).
- **Usage policy:** Crossref's REST API is free and provided under the terms documented at https://www.crossref.org/services/metadata-retrieval/. The skill's README cites this and notes that Crossref metadata is generally available under CC0 with attribution conventions.
- **Rate limits:** The skill respects HTTP 429 responses with exponential backoff. It does not bulk-scrape.

### 14.2 Semantic Scholar / OpenAlex

- Used as configured for secondary lookup.
- Both are free. OpenAlex has no API key requirement. Semantic Scholar requires no key for low-volume use.
- Same caching strategy as Crossref.

### 14.3 issn.org

- Best-effort HTML scrape; not officially supported.
- 5-second timeout, no retry.
- Skill degrades gracefully when this is unavailable.

---

## 15. Dependencies

### 15.1 Runtime

- **Python 3.11+** — `tomllib` for config; modern type hints.
- **`httpx`** — HTTP client for Crossref, Semantic Scholar, OpenAlex, issn.org. Modern, supports both sync and async (sync used in v1).
- **`pdfplumber`** — PDF text and metadata extraction. Most reliable open-source option for academic PDFs.
- **`apa-title-case`** skill (sibling skill in the repo) — imported as a module.

### 15.2 Test

- `pytest` — test runner.
- `pytest-cov` — coverage.
- `respx` — `httpx` mock library for testing API interactions without network.

### 15.3 Dependency check

On import or CLI invocation, the skill verifies Python ≥ 3.11 and that `httpx` and `pdfplumber` are importable. Missing dependencies raise `DependencyError` with the exact pip install command.

### 15.4 `requirements.txt`

```
# Runtime
httpx>=0.25
pdfplumber>=0.10

# Test
pytest>=7.0
pytest-cov>=4.0
respx>=0.20
```

### 15.5 Runtime environment design

See also section 15.1 for the list of runtime dependencies.

#### Shared venv at `~/.claude/skills/.venv/`

Rather than per-skill virtual environments, a single venv at `~/.claude/skills/.venv/` serves all skills installed in that directory. Each skill's `requirements.txt` remains its own declaration of runtime needs; the shared venv is the union of those installs.

**Why a shared venv?** Simplicity. These skills are small, single-user tools with low risk of dependency conflicts. A shared venv means one place to maintain, one Python version to track, and one `pip install` command during setup.

**Python version:** The venv's interpreter is frozen at creation time. The repo's `.python-version` file (managed by pyenv) is consulted only when running `python -m venv ~/.claude/skills/.venv` from the repo root. To upgrade the venv's Python version, delete the directory and recreate it. The SPEC requires Python 3.11+.

#### Wrapper script (`run.sh`)

Each skill ships a `run.sh` wrapper that handles interpreter resolution and `PYTHONPATH` setup, so callers need not know where the venv lives or which Python to use.

**Why a wrapper rather than PATH activation?** Portability. Claude Code spawns shell commands without inheriting an activated venv from the user's interactive shell. A wrapper script that resolves its own interpreter path works correctly regardless of what the user has activated.

**Why `PYTHONPATH` includes `apa-title-case/scripts`?** The `bibtex_curator` package imports `from title_case import ...` at runtime. Adding the sibling skill's `scripts/` directory to `PYTHONPATH` makes that import work without installing either package in the venv — keeping the install step minimal and the skills independently editable.

#### New-user setup

```bash
# From the claude-skills repo root:

# 1. Create the shared venv
python -m venv ~/.claude/skills/.venv
~/.claude/skills/.venv/bin/pip install httpx pdfplumber

# 2. Symlink both skills
ln -s "$(pwd)/skills/apa-title-case" ~/.claude/skills/apa-title-case
ln -s "$(pwd)/skills/bibtex-curator" ~/.claude/skills/bibtex-curator

# 3. Copy default configs
cp skills/bibtex-curator/config.example.toml skills/bibtex-curator/config.toml
cp skills/apa-title-case/config.example.toml skills/apa-title-case/config.toml

# 4. Verify
~/.claude/skills/.venv/bin/python -c "import httpx, pdfplumber; print('OK')"
~/.claude/skills/bibtex-curator/run.sh --help
```

---

## 16. Testing Requirements

Tests live in `tests/` and use `pytest`. All tests must pass before any commit that changes core behavior.

### 16.1 Test categories

**Unit tests:**

- `test_config.py` — config loading, validation, defaults.
- `test_keygen.py` — citation key generation across all styles and fallbacks; sanitization edge cases.
- `test_normalize.py` — author name parsing, LaTeX-to-UTF-8 conversion, abstract HTML stripping, percent handling.
- `test_bib_io.py` — read/write, field ordering, indentation, sort order maintenance, encoding.
- `test_consistency.py` — internal consistency checks for journals, ISSNs, publishers, authors.
- `test_pdf_metadata.py` — DOI extraction strategies (XMP, text scan, fallback).
- `test_field_formatting.py` — date format, ISSN format, range separator, title protection.

**Integration tests (with mocked HTTP):**

- `test_crossref.py` — Crossref response parsing for various entry types; polite pool behavior.
- `test_secondary_lookup.py` — Semantic Scholar and OpenAlex parsing and reconciliation.
- `test_add_article.py` — Mode A end-to-end with fixture PDF and mocked Crossref.
- `test_add_snippet.py` — Mode B end-to-end with sample publisher BibTeX.
- `test_add_citation.py` — Mode C end-to-end with mocked Crossref title search.
- `test_duplicate_handling.py` — duplicate by DOI and key collision flows.

### 16.2 Fixtures

`tests/fixtures/` contains:

- `crossref_responses/` — snapshotted JSON responses for ~10 representative DOIs across entry types (article, book chapter, proceedings, preprint, etc.).
- `pdfs/` — small synthetic PDFs with known DOIs (generated, not real publisher PDFs to avoid copyright issues).
- `bib_files/` — sample bib files in various states (empty, single entry, multiple entries with cross-references, malformed).
- `snippets/` — sample publisher BibTeX snippets in messy real-world formats.

### 16.3 Coverage target

90%+ on core modules (`bib_io.py`, `keygen.py`, `normalize.py`, `consistency.py`). Lower acceptable on CLI argument handling and error message formatting. Higher required on the citation key generator (it's destructive if buggy).

---

## 17. Documentation

### 17.1 SKILL.md

Loaded into Claude's context when the skill activates. Brief description of:

- When to invoke (user drops PDF, provides bib snippet, asks to add a citation).
- How to invoke (the CLI form Claude will run).
- Output format expectations.
- Reference to README and CONFIGURATION.md for details.

Target: under 500 words.

### 17.2 README.md

GitHub-facing landing page:

- What the skill does in 2-3 sentences.
- Quick example of each input mode.
- Installation steps.
- Brief note about JabRef integration philosophy ("works alongside JabRef, not replacing it").
- Crossref usage policy note.
- Link to CONFIGURATION.md and ENTRY_TYPES.md.

### 17.3 CONFIGURATION.md

Reference for every config option: name, type, default, allowed values, description, common alternative configurations.

### 17.4 ENTRY_TYPES.md

Standalone copy of the entry types table from section 8, with examples of each type and notes on field semantics.

### 17.5 Inline code documentation

Every public function has a docstring with type hints. Internal modules have module-level docstrings explaining purpose. No requirement on internal-function docstrings; let the code speak.

---

## 18. Build Order

When building this skill from scratch:

1. **Repo scaffolding.** Directory structure, empty `__init__.py`, `requirements.txt`, stub `SKILL.md`.

2. **Config module.** TOML loading, validation, dataclass definitions.

3. **Bib I/O.** Read/parse existing bib files, write new entries with correct formatting. This is foundational; everything else depends on it.

4. **Citation key generation.** All styles and fallbacks. Sanitization.

5. **Normalization.** Author name parsing, LaTeX-to-UTF-8, abstract handling, title protection.

6. **PDF metadata extraction.** XMP, text scanning, fallback chain.

7. **Crossref client.** API wrapper, response parsing, type mapping, caching.

8. **Internal consistency module.** Build indices from existing bib; detect conflicts.

9. **Secondary lookup clients.** Semantic Scholar, OpenAlex.

10. **ISSN handling.** Bib-as-canonical-source logic; issn.org scrape.

11. **APA title case integration.** Import the sibling skill; wire it into normalization.

12. **Main orchestration.** `add_entry()` function tying everything together.

13. **CLI entry point.** Argument parsing, mode dispatch, dry-run interaction.

14. **Tests.** Written alongside each module; integration tests at the end.

15. **`config.example.toml`** with full annotation.

16. **Examples directory.**

17. **Documentation.** README, CONFIGURATION.md, ENTRY_TYPES.md.

### 18.1 Pause-and-confirm checkpoints

Claude Code should stop and ask before proceeding past these points:

- After step 2 (config schema): verify dataclasses match section 11.2.
- After step 3 (bib I/O): show output for a sample entry to verify formatting matches section 6 and section 7.
- After step 4 (key generation): run anchor cases — `10.1037/dev0000075` should produce `doi_10.1037_dev0000075`.
- After step 7 (Crossref): verify a real Crossref lookup against a known DOI produces correctly formatted output.
- After step 12 (orchestration): full end-to-end run on a fixture PDF before building the CLI.
- Before any decision the spec doesn't cover.

Commit at logical checkpoints — at minimum, after each numbered step, with descriptive messages.

---

## 19. Open Questions

None at v1 spec freeze. If implementation surfaces ambiguities, resolve by amending this document, not by improvising in code.

---

## 20. Future Enhancements (Not v1)

- **Validate / lint mode.** Read-only pass over the entire bib file checking for consistency violations and convention drift.
- **Bulk migration.** Update legacy entries to current conventions with diff review.
- **`find-pdf` resolution.** Drop a PDF onto an existing entry; skill removes the tag and adds the file field.
- **Entry update.** Re-fetch metadata for an existing entry (overrides locking on user request).
- **JabRef "Push to External Application" integration.** Documentation and example configuration for using the CLI as a JabRef external command.
- **Statistics and reports.** Summary of bib file: entry counts, journal distribution, year range, missing-field reports.
- **Additional input modes.** ORCID lookup; ROR for institutional metadata; ISBN-only book lookup.

---

## 21. Changelog

- **2026-04-29:** Initial v1 draft.
