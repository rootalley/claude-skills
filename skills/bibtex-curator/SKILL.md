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
# Mode A — PDF
~/.claude/skills/bibtex-curator/run.sh add --pdf /path/to/paper.pdf --bib /path/to/refs.bib

# Mode B — Publisher snippet (inline or from file)
~/.claude/skills/bibtex-curator/run.sh add --snippet '@article{...}' --bib refs.bib
~/.claude/skills/bibtex-curator/run.sh add --snippet-file snippet.bib --bib refs.bib

# Mode C — Author/title
~/.claude/skills/bibtex-curator/run.sh add --title "Executive Functions" --author "Diamond" --bib refs.bib

# Validate (stub in v1)
~/.claude/skills/bibtex-curator/run.sh validate --bib refs.bib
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

## Setup (one-time)

Create the shared venv and install runtime dependencies:

```bash
# From the claude-skills repo root
python -m venv ~/.claude/skills/.venv
~/.claude/skills/.venv/bin/pip install httpx pdfplumber

# Symlink both skills into ~/.claude/skills/
ln -s "$(pwd)/skills/apa-title-case" ~/.claude/skills/apa-title-case
ln -s "$(pwd)/skills/bibtex-curator" ~/.claude/skills/bibtex-curator

# Copy the default config
cp skills/bibtex-curator/config.example.toml skills/bibtex-curator/config.toml
cp skills/apa-title-case/config.example.toml skills/apa-title-case/config.toml
```

The wrapper script (`run.sh`) resolves the venv automatically — no shell activation needed.
