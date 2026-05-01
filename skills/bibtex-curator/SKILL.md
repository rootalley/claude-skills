# bibtex-curator

Adds a single entry to a `.bib` file from a PDF, a publisher BibTeX snippet, or a natural-language citation. Handles Crossref lookup, APA title casing, citation key generation, internal consistency checks, and dry-run review.

## When to use this skill

Use when the user:
- Drops a PDF and wants it added to their bibliography.
- Pastes a publisher BibTeX snippet to be cleaned up and appended.
- Mentions a paper by author/title/year and wants an entry created.

Do **not** use for browsing, group management, or bulk editing. JabRef handles those.

## How to invoke

```bash
cd skills/bibtex-curator/scripts

# Mode A — PDF
python -m bibtex_curator add --pdf /path/to/paper.pdf --bib /path/to/refs.bib

# Mode B — Publisher snippet
python -m bibtex_curator add --snippet '@article{...}' --bib refs.bib
python -m bibtex_curator add --snippet-file snippet.bib --bib refs.bib

# Mode C — Author/title
python -m bibtex_curator add --title "Executive Functions" --author "Diamond" --bib refs.bib

# Validate (stub in v1)
python -m bibtex_curator validate --bib refs.bib
```

## Dry-run behavior

By default (`dry_run_default = true` in config), the skill shows the proposed entry and any warnings, then waits for approval before writing. Respond with "yes" / "looks good" to approve, or describe changes to make.

## Output

On completion the skill reports:
- The citation key assigned.
- The filename the PDF was saved as (or "no PDF").
- Sources used (e.g., "Crossref + ISSN from existing bib entry").
- Any warnings (missing fields, consistency conflicts, etc.).

## Configuration

Copy `config.example.toml` to `config.toml` in the skill directory and edit. See `CONFIGURATION.md` for all options.
