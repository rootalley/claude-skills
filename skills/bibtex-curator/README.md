# bibtex-curator

A Claude skill that automates the most tedious part of maintaining a BibLaTeX bibliography: adding new entries with correct metadata, consistent formatting, and APA title casing, starting from a PDF, a publisher BibTeX snippet, or a natural-language citation. It works _alongside_ JabRef rather than replacing it — JabRef remains the canonical UI for browsing, groups, and export.

## Quick start

```bash
# Install dependencies
pip install -r requirements.txt

# Copy and edit config
cp config.example.toml config.toml
# (edit crossref_email to join Crossref's polite pool)

# Add from PDF
python -m bibtex_curator add --pdf paper.pdf --bib refs.bib

# Add from publisher snippet
python -m bibtex_curator add --snippet '@article{...}' --bib refs.bib

# Add by title search
python -m bibtex_curator add --title "Executive Functions" --author "Diamond" --bib refs.bib

# Validate consistency
python -m bibtex_curator validate --bib refs.bib
```

Run from `skills/bibtex-curator/scripts/` or add that directory to `PYTHONPATH`.

## Input modes

### Mode A — PDF

Extracts a DOI from the PDF (XMP metadata, then text scan), queries Crossref, and builds a fully formatted entry. If the PDF has no DOI, provide one with `--doi`.

```bash
python -m bibtex_curator add --pdf ~/Downloads/miyake2000.pdf --bib refs.bib
python -m bibtex_curator add --pdf scan.pdf --doi 10.1037/0000000.0 --bib refs.bib
```

### Mode B — Publisher BibTeX snippet

Parses the snippet, normalises formatting, and enriches from Crossref when a DOI is present. Useful after exporting from Google Scholar, a publisher site, or a database.

```bash
python -m bibtex_curator add --snippet '@article{miyake2000, ...}' --bib refs.bib
python -m bibtex_curator add --snippet-file download.bib --bib refs.bib
```

### Mode C — Author / title search

Searches Crossref by title (plus optional author and year hints) and uses the top result.

```bash
python -m bibtex_curator add \
  --title "The Unity and Diversity of Executive Functions" \
  --author "Miyake" \
  --year 2000 \
  --bib refs.bib
```

## Dry-run and approval

By default (`dry_run_default = true`) the skill shows the proposed entry and collects any warnings before writing. Review the output in the conversation and respond "yes" or "looks good" to approve.

To skip the review step:

```bash
python -m bibtex_curator add --no-dry-run ...
```

## What the skill does

1. Looks up metadata on Crossref (primary) and optionally Semantic Scholar or OpenAlex (secondary).
2. Applies APA title casing via the sibling `apa-title-case` skill.
3. Generates a citation key (default: `doi_<sanitized_doi>`).
4. Checks internal consistency against existing bib entries (journal name spelling, ISSN, publisher, author name variants).
5. Detects duplicate DOIs and key collisions.
6. Adds `TODO` placeholders for any missing required fields (and flags them as warnings).
7. On approval: inserts the entry at the correct sorted position and copies the PDF.

## JabRef integration

The skill does not touch JabRef's group metadata (`@comment{jabref-meta:...}` blocks) — they are preserved verbatim on every write. The typical workflow is:

1. Run the skill to add new entries (terminal or Claude conversation).
2. Open JabRef to tag the entries, assign to groups, and export project bibs.

The skill respects the same UTF-8 / LF line-ending conventions that JabRef uses.

## Crossref usage policy

The skill queries Crossref's public REST API. Crossref metadata is generally available under CC0 with attribution conventions. The skill respects HTTP 429 rate-limit responses and does not bulk-scrape. Set `crossref_email` in `config.toml` to join Crossref's polite pool for higher rate limits.

## Configuration

See [CONFIGURATION.md](CONFIGURATION.md) for a full reference of every option.

## Entry types

See [ENTRY_TYPES.md](ENTRY_TYPES.md) for the supported BibLaTeX entry types and their required/optional fields.
