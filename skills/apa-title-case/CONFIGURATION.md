# Configuration Reference

All options are set in a TOML file. Copy `config.example.toml` to `config.toml` and edit as needed. Pass `--config PATH` on the CLI or `load_config(path)` in Python to use a non-default location.

---

## `title_case_style`

**Type:** string  
**Default:** `"apa"`  
**Options:** `"apa"`, `"title_case"`, `"sentence_case"`, `"as_provided"`

Controls the overall casing algorithm.

| Value | Behavior |
|---|---|
| `"apa"` | APA 7th edition rules (see SPEC.md §3) |
| `"title_case"` | Capitalize every word unconditionally |
| `"sentence_case"` | Capitalize first word and preserve-case entries only |
| `"as_provided"` | Return text unchanged |

The CLI `--style` flag overrides this setting for a single invocation.

---

## `hyphenated_word_capitalization`

**Type:** string  
**Default:** `"both_segments"`  
**Options:** `"both_segments"`, `"first_only"`, `"preserve_input"`

Controls how hyphenated words are handled when they appear in a capitalizable position.

| Value | `co-author` (mid-title) | `state-of-the-art` (mid-title) |
|---|---|---|
| `"both_segments"` | `Co-Author` | `State-of-the-Art` |
| `"first_only"` | `Co-author` | `State-of-the-art` |
| `"preserve_input"` | unchanged | unchanged |

**`"both_segments"`** (default, Steven's preference): each segment is evaluated independently by APA rules — minor-word segments (of, the, a, …) stay lowercase, all others are capitalized. This is not strictly APA but produces more readable output for most compound terms.

**`"first_only"`** (strict APA): only the first segment is treated as being in a capitalizable position. Subsequent segments follow APA rules as if they appeared mid-title — meaning minor words are lowercase, but major words are still capitalized. See APA 7th ed. §6.17.

**`"preserve_input"`**: hyphenated words are returned exactly as written in the input.

---

## `title_case_languages`

**Type:** array of strings  
**Default:** `["en"]`  
**Values:** ISO 639-1 language codes

Only titles with a matching language code are transformed. All other languages pass through unchanged. The `--language` CLI flag specifies the language of a given input.

Note: only English APA rules are implemented. Adding other language codes applies English rules to those languages, which is usually wrong.

---

## `preserve_case_file`

**Type:** string (file path)  
**Default:** `"preserve_case.txt"`

Path to the bundled preserve-case allowlist. Relative paths are resolved from the config file's directory. This file ships with ~220 entries covering common acronyms, initialisms, and brand names.

Entries are matched case-insensitively. The output uses the casing written in the file exactly. See `preserve_case.txt` for the format (one entry per line, `#` comments, blank lines ignored).

---

## `preserve_case_user_file`

**Type:** string (file path) or `""`  
**Default:** `""`  
**Default:** disabled

Path to a personal supplement file. Entries here are merged with the main file at runtime. If a word appears in both files, the user file wins.

Set to `""` (empty string) to disable. Create the file yourself when needed — format is identical to `preserve_case.txt`.

---

## `major_word_length_threshold`

**Type:** integer ≥ 1  
**Default:** `4`

Words with this many characters or more are always capitalized, regardless of part of speech. APA 7th edition uses 4. Some other style guides use 5.

Note: this threshold applies *after* the minor-word check. A word in `MINOR_WORDS` is still only minor if its length is strictly less than this threshold.

---

## `capitalize_after_colon`

**Type:** boolean  
**Default:** `true`

Whether to capitalize the first word after a colon.

APA 7th edition requires this. Some other styles capitalize after a colon only when the colon introduces an independent clause.

---

## `warn_on_unknown_mixed_case`

**Type:** boolean  
**Default:** `true`

Whether to emit a warning when a word token has mixed case (e.g., `myBrand`) but is not in the preserve-case allowlist.

Warnings appear in `TitleCaseResult.warnings` (Python API) and on stderr when `--show-warnings` is passed (CLI). They are always non-fatal.

Standard mixed-case patterns are **not** flagged: all-lowercase (`hello`), all-uppercase (`NASA`, handled by allowlist), and first-letter-uppercase-rest-lowercase (`Hello`).
