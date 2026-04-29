# apa-title-case

Converts text to APA 7th edition title case. Available interactively (ask Claude) or as a Python module.

## When to use this skill

Use when the user asks to:
- "Title-case this heading / title / reference"
- Apply APA, MLA, Chicago, or similar academic title case (APA rules are used)
- Fix capitalization in a bibliography or citation title

Do **not** use for sentence-level rewriting, grammar correction, or non-title text.

## Interactive usage

Just pass the text through the Python CLI and return the result:

```bash
cd skills/apa-title-case/scripts
python -m title_case "the quick brown fox jumps over the lazy dog"
# → The Quick Brown Fox Jumps Over the Lazy Dog
```

For a non-English title, pass `--language` to leave it unchanged:

```bash
python -m title_case --language fr "le petit prince"
# → le petit prince  (French: pass-through)
```

## Python API

```python
from title_case import title_case, load_config

cfg = load_config()                          # loads config.toml next to the package
result = title_case("hello world", config=cfg)
print(result.text)       # → Hello World
print(result.warnings)   # list[str] — mixed-case tokens not in allowlist
```

`load_config(path=None)` — pass an explicit `Path` to override the default location.

`title_case(text, *, language="en", config=None)` — `config=None` auto-loads defaults.

## Key rules (APA 7th edition)

- **Always capitalize:** first word, first word after `: — – . ! ?`, words ≥ 4 letters, preserve-case entries.
- **Always lowercase (unless first/post-trigger):** articles (a, an, the), short prepositions (≤ 3 letters: at, by, for, in, of, off, on, out, per, to, up, via, vs), coordinating conjunctions (and, as, but, for, nor, or, so, yet).
- **Hyphenated words:** each segment evaluated independently by default (`both_segments`). "Co-Author", "State-of-the-Art", "Long-Term".
- **Preserve-case allowlist** (`preserve_case.txt`): acronyms and proper nouns (iPhone, BibTeX, NASA) are output exactly as listed, case-insensitively matched.

## Style overrides

| `--style` flag | Behavior |
|---|---|
| `apa` | APA 7th edition (default) |
| `title_case` | Capitalize every word |
| `sentence_case` | First word + preserve-case entries only |
| `as_provided` | Pass through unchanged |

## Configuration

Default config location: `skills/apa-title-case/config.toml` (copy from `config.example.toml`).

Key options: `hyphenated_word_capitalization`, `major_word_length_threshold`, `capitalize_after_colon`, `preserve_case_user_file`. See `CONFIGURATION.md` for full reference.

## Warnings

Tokens with mixed case not found in the preserve-case allowlist generate warnings (e.g., a brand name Claude hasn't seen). Warnings appear in `result.warnings`; the CLI prints them to stderr with `--show-warnings`.
