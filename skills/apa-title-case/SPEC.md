# APA Title Case — Specification

**Status:** Draft v1
**Last updated:** 2026-04-29

This document specifies the design and behavior of the `apa-title-case` skill. It is the source of truth for implementation. When the spec and the code disagree, update one or the other deliberately — don't let them drift.

---

## 1. Purpose

Convert a string of text (a title, heading, or similar short text fragment) to APA-style title case, with configurable rules for edge cases. The skill is usable both:

- **Interactively via Claude.** A user asks Claude to "title-case this" or invokes the skill explicitly, and Claude returns the cased string.
- **Programmatically as a Python module.** Importable as `from title_case import title_case` for use by other skills (notably `bibtex-curator`) and external code.

The skill is intentionally narrow: it only handles title casing. It does not rewrite, summarize, translate, or otherwise modify the meaning of the text.

---

## 2. Scope

### In scope

- APA 7th edition title case rules, with documented deviations.
- Acronym and initialism preservation via a user-maintained allowlist.
- Hyphenated word handling with configurable behavior.
- Language-aware operation: only English titles are transformed by default; other languages pass through unchanged.
- Configuration via a TOML file at the skill location.
- Importable Python module API.

### Out of scope

- Sentence case conversion (may be added later as a separate mode).
- Title case for languages other than English (the skill recognizes non-English input and leaves it alone, but does not implement French/German/Spanish/etc. capitalization rules).
- Automatic acronym detection (the skill consults an allowlist; it does not infer acronyms from context).
- Spell-checking, grammar correction, or content modification beyond casing.

---

## 3. Capitalization Rules

The skill implements APA 7th edition title case with one documented deviation. All rules are configurable; this section describes the **default behavior**.

### 3.1 Words always capitalized

- The first word of the title.
- The first word after a colon, em dash, en dash, or end-of-sentence punctuation (`.`, `!`, `?`).
- All "major" words (see 3.2).
- All words of four or more letters, regardless of part of speech.
- Proper nouns, regardless of length.

### 3.2 Major vs. minor words

**Major words** (always capitalized): nouns, verbs (including linking verbs like "is," "are," "be"), adjectives, adverbs, pronouns, and subordinating conjunctions (e.g., "because," "although," "if," "since").

**Minor words** (lowercased when three letters or fewer, unless they're the first word or follow specific punctuation):

- **Articles:** a, an, the
- **Short prepositions** (3 letters or fewer): at, by, for, in, of, off, on, out, per, to, up, via
- **Coordinating conjunctions** (3 letters or fewer): and, as, but, for, nor, or, so, yet

The "for" appears in both prepositions and coordinating conjunctions; treat it as minor in either role.

### 3.3 Hyphenated words

When a hyphenated compound appears in a position that would otherwise be capitalized, the default behavior is to **capitalize both segments**. This is a deviation from strict APA (which capitalizes only the first segment of certain compounds) and is configurable.

Examples (default behavior):

- "Self-Regulation" — both segments capitalized
- "Problem-Solving" — both segments capitalized
- "State-of-the-Art" at start of title — first segment capitalized, internal minor-word segments ("of", "the") lowercased per minor-word rules; trailing "Art" capitalized as a non-minor word
- "Co-Author" mid-title — both segments capitalized ("co" is not in the minor-word list; "author" is ≥4 letters)
- "Re-Evaluation" — both segments capitalized when the word is in a capitalized position

The rule applies per-segment: each segment of a hyphenated word is evaluated independently by standard APA rules (minor words below the length threshold stay lowercase; all other segments capitalize). The "both_segments" label reflects the common case of two major-word segments; minor-word segments are never forced to capitalize. The skill does not POS-tag segments to distinguish prefixes ("co-") from standalone words — any segment not in the minor-word list is treated as capitalizable.

### 3.4 Acronyms and initialisms

Words appearing in `preserve_case.txt` (or the user-supplemental `preserve_case_user.txt`) are preserved exactly as written, regardless of position. See section 6 for file format.

### 3.5 Words with internal capitalization

Words with mixed case as input (e.g., "iPhone," "macOS," "LaTeX," "BibTeX") are preserved as-is when they appear in the preserve-case allowlist. If they are not in the allowlist, default behavior is to apply standard casing rules to them, which may produce incorrect output. The skill emits a warning when it encounters input words with mixed case that are not in the allowlist.

### 3.6 Punctuation handling

- Punctuation attached to words does not affect the casing rule for the word.
- The first word after `:` (colon), `—` (em dash), `–` (en dash), `.`, `!`, or `?` is capitalized regardless of whether it would be a minor word.
- Words inside parentheses follow the same rules as if they were part of the main title; a parenthetical does not reset "first word" status.
- Quoted phrases inside a title (single or double quotes) follow standard rules. The first word of a quoted phrase is **not** automatically capitalized.

### 3.7 Numbers and alphanumeric tokens

- Pure numbers (e.g., "2026," "100") pass through unchanged.
- Alphanumeric tokens (e.g., "COVID-19," "GPT-4," "v2.0") are treated as single tokens. If the token is in the preserve-case allowlist, it is preserved as written. Otherwise, the alphabetic portion is subject to normal casing rules.

### 3.8 Apostrophes and possessives

- Possessives (`'s`, `s'`) do not get separately capitalized: "Newton's Laws" not "Newton'S Laws."
- Contractions (`don't`, `won't`) treat the whole token as one word.
- Curly apostrophes (`'`, U+2019) are treated identically to straight apostrophes (`'`).

---

## 4. Language Awareness

### 4.1 Default behavior

The skill applies title casing **only to English text**. The default value of the `title_case_languages` config option is `["en"]`.

### 4.2 Language detection

When the skill is invoked programmatically with no language hint, it assumes English. When invoked with a language hint (e.g., from the `langid` field of a BibTeX entry), it checks whether the hint is in `title_case_languages`. If not, the input is returned unchanged.

The skill does **not** perform language detection on the input string itself. Language must be supplied externally or assumed to be the default.

### 4.3 Configuration

```toml
title_case_languages = ["en"]  # ISO 639-1 codes
```

To enable casing for additional languages, add their codes. Note that the rules implemented are English APA rules — adding "fr" does not implement French capitalization, it just applies English rules to French text, which is usually wrong. This option exists for users who want to override the default for unusual cases.

---

## 5. Configuration

### 5.1 Config file location

The skill reads configuration from `config.toml` located in the skill directory. There is exactly one config file per skill installation. Users edit this file to override defaults.

A `config.example.toml` ships with the skill, fully annotated, as a template.

### 5.2 Config schema

```toml
# Title case style.
# Options:
#   "apa"           — APA 7th edition rules with skill's documented deviations
#   "title_case"    — Capitalize every word
#   "sentence_case" — Only first word and proper nouns
#   "as_provided"   — Pass through unchanged (no transformation)
title_case_style = "apa"

# How to handle hyphenated words in capitalized positions.
# Options:
#   "both_segments"   — Capitalize both/all segments (default; deviation from strict APA)
#   "first_only"      — Capitalize only the first segment (strict APA)
#   "preserve_input"  — Don't modify hyphenated words; keep as input
hyphenated_word_capitalization = "both_segments"

# Languages to apply title casing to. Other languages pass through unchanged.
# Use ISO 639-1 codes.
title_case_languages = ["en"]

# Path to the preserve-case file (acronyms and special-cased words).
# Relative paths are resolved relative to the skill directory.
preserve_case_file = "preserve_case.txt"

# Path to a user-supplemental preserve-case file. Entries here are merged with
# the main file at runtime. Use this for personal additions that shouldn't
# conflict with skill updates.
# Set to empty string to disable.
preserve_case_user_file = "preserve_case_user.txt"

# Length threshold for the "always capitalize words this long or longer" rule.
# APA 7 uses 4. Some style guides use 5.
major_word_length_threshold = 4

# Whether to capitalize the first word after a colon.
# APA 7: yes. Some other styles: only if it begins an independent clause.
capitalize_after_colon = true

# Whether to emit warnings when encountering mixed-case input words not in
# the preserve-case allowlist.
warn_on_unknown_mixed_case = true
```

### 5.3 Config validation

On load, the skill validates:

- `title_case_style` is one of the allowed values.
- `hyphenated_word_capitalization` is one of the allowed values.
- `title_case_languages` is a list of strings.
- `preserve_case_file` exists at the resolved path.
- `preserve_case_user_file` either is empty, or exists at the resolved path.
- `major_word_length_threshold` is a positive integer.

If validation fails, the skill exits with a clear error message naming the offending key and the problem. It does not silently fall back to defaults.

### 5.4 Defaults match Steven's preferences

The defaults shipped in `config.example.toml` reflect the original author's preferences:

- `title_case_style = "apa"`
- `hyphenated_word_capitalization = "both_segments"` (deviation from strict APA)
- `title_case_languages = ["en"]`
- `major_word_length_threshold = 4`
- `capitalize_after_colon = true`

Users who want strict APA can copy `examples/strict-apa.toml` over their `config.toml`.

---

## 6. The `preserve_case.txt` File

### 6.1 Format

Plain text, UTF-8, LF line endings, no BOM. One entry per line. Lines beginning with `#` are comments and ignored. Blank lines are ignored.

The file must be **alphabetized** (ASCII case-insensitive) for ease of manual scanning and editing. The skill enforces this on read: if entries are out of order, the skill emits a warning but still loads them. A separate utility command (TBD, not v1) can re-sort the file in place.

### 6.2 Entry semantics

Each entry is a single token to preserve as-written. Matching is **case-insensitive on input but case-preserving on output**: an input word matches an allowlist entry if their lowercased forms are equal, and the output uses the casing from the allowlist file.

Example: if `preserve_case.txt` contains `iPhone`, then inputs `iphone`, `IPHONE`, `IPhone`, and `iPhone` all produce output `iPhone`.

### 6.3 Multi-word entries

Entries containing spaces are matched as multi-word tokens. The skill scans the input for sequences matching multi-word entries before applying single-word rules.

Example: `New York Times` as an entry will preserve casing across all three words when the phrase appears in the input.

### 6.4 Hyphenated entries

Entries with hyphens are matched as a single token. `COVID-19` in the allowlist matches `covid-19` in input and outputs `COVID-19`.

### 6.5 Bundled `preserve_case.txt`

The skill ships with a starter file containing common acronyms across general usage and computer science. The list must be alphabetized. Initial contents:

```
ACID
ACL
AI
AJAX
AM
AMD
ANSI
API
APIs
ARM
ARP
ASCII
ATM
AWS
BASIC
BIOS
BSD
CD
CDN
CEO
CFO
CGI
CIA
CLI
CMS
CMYK
CNN
COBOL
COVID
COVID-19
CPU
CRM
CRT
CSS
CSV
CTO
DARPA
DDoS
DHCP
DIY
DLL
DMA
DNA
DNS
DOM
DOS
DPI
DRAM
DRM
DSL
DSP
DVD
EBCDIC
ECMAScript
ECC
EEPROM
EOF
EPROM
ERP
ESPN
ETF
EU
FAQ
FBI
FIFO
FPGA
FTP
GHz
GIF
GIS
GMT
GNU
GPS
GPT
GPU
GUI
HD
HDD
HDMI
HMAC
HTML
HTTP
HTTPS
IBM
ICANN
IDE
IEEE
IETF
IMAP
IO
IoT
IP
IPO
IPv4
IPv6
IRC
IRS
ISBN
ISO
ISP
ISSN
JPEG
JS
JSON
JVM
KB
LAN
LCD
LED
LGTM
LIFO
LLC
LLM
LSB
LTE
LaTeX
MAC
MB
MBA
MIDI
MIME
MIPS
MIT
ML
MMS
MP3
MP4
MPEG
MS
MSB
MSc
MTV
NaN
NASA
NATO
NBA
NBC
NDA
NFC
NFL
NFT
NGO
NHL
NIC
NLP
NPR
NSA
NSF
NYC
OAuth
OCR
OEM
OLED
OS
OSS
PCI
PDF
PDP
PHP
PIN
PNG
POP
POP3
POST
PPC
PRAM
PROM
PS
PSU
PWA
PhD
QA
QED
QR
RAID
RAM
RFC
RFID
RGB
RGBA
RISC
RNA
ROM
RPC
RPM
RSA
RSS
SaaS
SATA
SCSI
SDK
SEO
SHA
SIM
SLA
SMS
SMTP
SOAP
SOC
SQL
SQLite
SRAM
SSD
SSH
SSL
SUV
SVG
SVN
TB
TCP
TIFF
TLD
TLS
TNT
TPM
TSA
TTL
TV
UDP
UEFI
UI
UID
UK
UML
UPS
URI
URL
US
USA
USB
USD
USPS
UTC
UTF
UTF-8
UTF-16
UUID
UX
VGA
VLAN
VM
VOD
VPN
VR
WAN
WHO
WLAN
WPA
WWW
XML
XMPP
YAML
YouTube
ZIP
eBay
fMRI
iMac
iOS
iPad
iPhone
iPod
macOS
tvOS
watchOS
```

### 6.6 User-supplemental file

The `preserve_case_user.txt` file uses identical format. At runtime, both files are loaded and merged. If an entry appears in both files with different casing, the user file wins. The user file does not ship with the skill — users create it as needed.

The user file should also be alphabetized; the skill warns if it isn't.

### 6.7 Encoding edge cases

Entries may contain non-ASCII characters (e.g., `Łukasz`, `Café`). Unicode normalization form NFC is applied on load to ensure consistent matching.

---

## 7. Module API

### 7.1 Public functions

```python
def title_case(
    text: str,
    *,
    language: str = "en",
    config: Config | None = None,
) -> TitleCaseResult:
    """Convert text to title case according to the configured rules.

    Args:
        text: The input string.
        language: ISO 639-1 language code. If not in config's
            title_case_languages, text is returned unchanged.
        config: Optional Config object. If None, loads from default location.

    Returns:
        A TitleCaseResult with the cased text and any warnings.
    """


def load_config(path: Path | None = None) -> Config:
    """Load configuration from the given path or the default location."""


def load_preserve_case(
    main_path: Path,
    user_path: Path | None = None,
) -> PreserveCaseSet:
    """Load and merge preserve-case files."""
```

### 7.2 Return types

```python
@dataclass(frozen=True)
class TitleCaseResult:
    text: str                          # The cased output
    warnings: list[str]                # Non-fatal issues encountered
    transformed: bool                  # False if input was returned unchanged
                                       # (e.g., due to language filter)


@dataclass(frozen=True)
class Config:
    title_case_style: str
    hyphenated_word_capitalization: str
    title_case_languages: list[str]
    preserve_case_file: Path
    preserve_case_user_file: Path | None
    major_word_length_threshold: int
    capitalize_after_colon: bool
    warn_on_unknown_mixed_case: bool


@dataclass(frozen=True)
class PreserveCaseSet:
    entries: dict[str, str]            # Lowercase key → preserved-case value
    multi_word_entries: list[str]      # Phrases containing spaces
```

### 7.3 CLI entry point

The skill also provides a CLI for direct use:

```bash
python -m title_case "the quick brown fox"
# Output: The Quick Brown Fox

python -m title_case --language fr "le petit prince"
# Output: le petit prince  (unchanged, language not in title_case_languages)

python -m title_case --config /path/to/custom.toml "input text"
```

CLI flags:

- `--language CODE` — ISO 639-1 language code. Default: `en`.
- `--config PATH` — Override config file location.
- `--show-warnings` — Print warnings to stderr.
- `--style STYLE` — Override `title_case_style` for this invocation.

Reads stdin if no positional argument is provided.

### 7.4 Errors

The skill raises typed exceptions for specific failure modes:

- `ConfigError` — config file missing, malformed, or fails validation.
- `PreserveCaseFileError` — preserve-case file missing or unreadable.
- `DependencyError` — required Python dependency not installed.

Exceptions include actionable error messages naming the file or option involved.

---

## 8. Algorithm

This section describes the title-casing algorithm at a level sufficient for implementation. Tests in section 10 anchor specific behaviors.

### 8.1 Overall flow

1. **Language gate.** If `language` is not in `config.title_case_languages`, return input unchanged with `transformed=False`.
2. **Style dispatch.** If `title_case_style == "as_provided"`, return input unchanged with `transformed=False`. Other styles proceed.
3. **Tokenize.** Split input into tokens preserving whitespace and punctuation. Tokens include words, numbers, alphanumeric mixes, and punctuation. Whitespace is preserved in output.
4. **Multi-word preserve-case scan.** Search the token sequence for matches against multi-word entries in the preserve-case set. Mark matched ranges as "preserved" and substitute the canonical casing.
5. **Per-token processing.** For each non-preserved token:
   a. If the token matches a single-word preserve-case entry, substitute canonical casing.
   b. Otherwise, apply the style-specific casing rule (see 8.2).
6. **Position-aware capitalization.** After per-token rules, apply position rules: capitalize first word; capitalize first word after sentence-ending punctuation; capitalize after colon if config says so.
7. **Hyphenated word handling.** For tokens containing hyphens, apply `hyphenated_word_capitalization` rule.
8. **Warnings collection.** Collect warnings throughout (out-of-order preserve-case files, unknown mixed-case tokens) and return in result.

### 8.2 Style-specific casing

**APA style:**
- Capitalize all words ≥ `major_word_length_threshold` letters.
- Capitalize all major words (nouns, verbs, adjectives, adverbs, pronouns, subordinating conjunctions) regardless of length.
- Lowercase minor words (articles, short prepositions, coordinating conjunctions) when shorter than the threshold and not in a position-forced capitalize state.
- Determining part of speech: the skill uses a hardcoded list of minor words rather than a POS tagger. The minor word list is defined in code (see 8.3).

**Title case style:**
- Capitalize every word.
- No minor-word exceptions.

**Sentence case style:**
- Capitalize only the first word and words in the preserve-case allowlist.
- All other words lowercased.

### 8.3 Minor word lists

```python
ARTICLES = {"a", "an", "the"}

SHORT_PREPOSITIONS = {
    "at", "by", "for", "in", "of", "off", "on",
    "out", "per", "to", "up", "via", "vs",
}

COORDINATING_CONJUNCTIONS = {
    "and", "as", "but", "for", "nor", "or", "so", "yet",
}

MINOR_WORDS = ARTICLES | SHORT_PREPOSITIONS | COORDINATING_CONJUNCTIONS
```

These lists are not user-configurable in v1. If a user wants to treat additional words as minor, they can request it as a future enhancement.

### 8.4 Hyphenated word algorithm

Given a hyphenated token like `state-of-the-art`:

1. Split on hyphens into segments.
2. For each segment, determine whether it would be capitalized in isolation according to the configured style.
3. Apply `hyphenated_word_capitalization`:
   - `"both_segments"`: evaluate each segment independently by APA rules. Minor-word segments (below the length threshold and in the minor-word list) stay lowercase; all other segments capitalize. The first segment additionally inherits the token-level force-capitalize flag. Example: "state-of-the-art" → "State-of-the-Art" ("of"/"the" are minor; "art" is not).
   - `"first_only"`: capitalize only the first segment if it would be capitalized; lowercase the rest unless they are proper nouns (in the preserve-case list).
   - `"preserve_input"`: leave the token as input.
4. Reassemble with hyphens.

Note: when the entire hyphenated token is the first word of the title, the first segment is forced-capitalized regardless. The rule then applies to the remaining segments.

### 8.5 First-word logic

A token is considered the "first word" if:

- It is the first non-whitespace, non-punctuation token in the input, OR
- The previous non-whitespace token is one of: `:`, `—`, `–`, `.`, `!`, `?`

(Note: the colon trigger depends on `capitalize_after_colon`.)

A token immediately following an opening parenthesis or quote is **not** automatically the first word.

---

## 9. Documentation Files

The skill ships with the following documentation:

- **SPEC.md** — this file. Design intent.
- **SKILL.md** — what Claude reads when the skill is loaded. Brief; describes when to use the skill and how to invoke it.
- **README.md** — GitHub-facing. What the skill is, install steps, basic usage, link to other docs.
- **CONFIGURATION.md** — every config option, default value, allowed values, examples.

### 9.1 SKILL.md contents

The SKILL.md is loaded into Claude's context when the skill activates. It should:

- State the skill's purpose in one sentence.
- List the trigger conditions (when Claude should invoke it).
- Describe the inputs and outputs.
- Reference the scripts directory and CLI invocation.
- Be concise — under 500 words is the target.

### 9.2 README.md contents

The README is the GitHub landing page. It should:

- Describe the skill in 2-3 sentences.
- Show a quick example (input → output).
- Document installation.
- Link to CONFIGURATION.md for the full config reference.
- Note dependencies and Python version requirement.
- Include the Crossref note? No — Crossref is not used by this skill.

---

## 10. Testing Requirements

Tests live in `tests/` and use `pytest`. All tests must pass before any commit that changes core behavior.

### 10.1 Test categories

**Unit tests:**

- `test_tokenize.py` — tokenization preserves whitespace and punctuation, handles edge cases (em dashes, ellipses, mixed quotes).
- `test_minor_words.py` — minor word identification, length thresholds.
- `test_hyphenation.py` — all three `hyphenated_word_capitalization` modes; multi-segment hyphenated words; hyphenated words at start of title.
- `test_preserve_case.py` — single-word matches, multi-word matches, case-insensitive matching with case-preserving output, file format parsing, alphabetization warnings.
- `test_position.py` — first word, post-colon, post-punctuation, parentheses behavior.
- `test_language.py` — language gating, default language behavior, unrecognized language codes.
- `test_config.py` — config loading, validation, error messages on invalid config.

**Integration tests:**

- `test_end_to_end.py` — full input strings to expected outputs across the four styles.
- `test_module_api.py` — `title_case()` function called as documented; return types match spec.
- `test_cli.py` — CLI invocation with various flag combinations.

### 10.2 Fixture files

`tests/fixtures/` contains:

- `titles_input.txt` — 100+ test inputs covering common cases and edge cases.
- `titles_expected_apa.txt` — expected outputs for APA style.
- `titles_expected_title_case.txt` — expected outputs for title case style.
- `titles_expected_sentence.txt` — expected outputs for sentence case style.
- `preserve_case_test.txt` — test allowlist with known entries.

The input/expected files are aligned line-by-line. Tests read both files and compare line N of input to line N of expected.

### 10.3 Specific test cases that must pass

These are anchor cases that verify the spec's documented behavior:

| Input | Expected (APA, both_segments) |
|-------|-------------------------------|
| `the quick brown fox jumps over the lazy dog` | `The Quick Brown Fox Jumps Over the Lazy Dog` |
| `a state-of-the-art method for bibtex reference file management` | `A State-of-the-Art Method for BibTeX Reference File Management` |
| `self-regulation in early childhood` | `Self-Regulation in Early Childhood` |
| `the role of dna in genetic disorders` | `The Role of DNA in Genetic Disorders` |
| `effects of covid-19 on remote work` | `Effects of COVID-19 on Remote Work` |
| `iphone vs android: a comparison` | `iPhone vs Android: A Comparison` |
| `learning latex for academic writing` | `Learning LaTeX for Academic Writing` |
| `the unity and diversity of executive functions` | `The Unity and Diversity of Executive Functions` |
| `co-author of the paper` | `Co-Author of the Paper` (first word forces caps; "author" ≥4 letters → capitalized) |
| `the co-author of the paper` | `The Co-Author of the Paper` ("co" not in minor-word list → capitalized mid-title) |
| `where the wild things are` | `Where the Wild Things Are` |
| `to be or not to be` | `To Be or Not to Be` (first "To" capitalized as first word; "to" lowercase mid-title) |

| Input | Expected (Strict APA, first_only) |
|-------|-----------------------------------|
| `a state-of-the-art method` | `A State-of-the-art Method` |
| `self-regulation in early childhood` | `Self-regulation in Early Childhood` |

### 10.4 Coverage target

Aim for 90%+ line coverage on `scripts/title_case.py`. Lower coverage is acceptable for CLI argument parsing and error message formatting; higher coverage required for the casing algorithm itself.

---

## 11. Dependencies

### 11.1 Runtime dependencies

- **Python 3.11+** — uses `tomllib` (built-in 3.11+), modern type hints.
- **Standard library only** for core functionality. No third-party dependencies for the casing logic.

### 11.2 Test dependencies

- `pytest` — test runner.
- `pytest-cov` — coverage reporting.

### 11.3 Dependency check

On import or CLI invocation, the skill verifies Python version ≥ 3.11. If not, it raises `DependencyError` with a clear message naming the required version.

The skill does not currently have any third-party runtime dependencies, but if added later, the import-time check should test for them and fail with an actionable message pointing to `requirements.txt`.

### 11.4 `requirements.txt`

```
# Runtime: none

# Test
pytest>=7.0
pytest-cov>=4.0
```

### 11.5 Runtime environment design

#### Dual invocation modes

This skill is designed for two complementary uses:

1. **Direct CLI invocation** via `run.sh` — for ad-hoc title-casing of figure captions, presentation headings, or any standalone string without opening a conversation.
2. **Python module import** by other skills — notably `bibtex-curator`, which imports `from title_case import title_case` to apply APA casing to bibliography titles.

Both modes are served by the same `run.sh` wrapper, which sets up `PYTHONPATH` correctly so that neither use case requires the package to be installed in the venv.

#### Shared venv at `~/.claude/skills/.venv/`

This skill has no third-party runtime dependencies (stdlib only), but it uses the same shared venv as its sibling skills for interpreter consistency. The venv's Python version is frozen at creation time; the repo's `.python-version` file is consulted only when running `python -m venv ~/.claude/skills/.venv` from the repo root. The SPEC requires Python 3.11+.

**Why a shared venv?** Simplicity. A single venv for all skills in `~/.claude/skills/` means one place to maintain and one Python version to track.

#### Wrapper script (`run.sh`)

The wrapper resolves `$SKILLS_ROOT/.venv/bin/python` relative to its own location, sets `PYTHONPATH` to include `scripts/`, and execs Python with `-m title_case`. This makes the invocation portable regardless of which venv or Python the user has activated in their shell.

#### New-user setup

```bash
# From the claude-skills repo root:

# 1. Create the shared venv (no pip installs needed for this skill alone)
python -m venv ~/.claude/skills/.venv

# 2. Symlink the skill
ln -s "$(pwd)/skills/apa-title-case" ~/.claude/skills/apa-title-case

# 3. Copy default config
cp skills/apa-title-case/config.example.toml skills/apa-title-case/config.toml

# 4. Verify
~/.claude/skills/apa-title-case/run.sh "the quick brown fox"
# → The Quick Brown Fox
```

---

## 12. Build Order

When building this skill from scratch, the recommended sequence is:

1. **Repo scaffolding.** Create directory, empty `__init__.py`, basic `requirements.txt`.
2. **Config module** (`scripts/config.py`). TOML loading, validation, dataclass definitions. Tests for config loading.
3. **Preserve-case loader** (`scripts/preserve_case.py`). File parsing, alphabetization check, merging user file. Tests for file format edge cases.
4. **Tokenizer** (within `scripts/title_case.py` or split). Preserves whitespace and punctuation. Unit tests.
5. **Minor word identification.** Hardcoded lists, lookup logic. Unit tests.
6. **Position logic.** First-word, post-colon, post-punctuation. Unit tests.
7. **Hyphenation handler.** All three modes. Unit tests.
8. **Style dispatchers.** APA, title_case, sentence_case, as_provided. Unit tests for each.
9. **Top-level `title_case()` function.** Wires everything together. Integration tests.
10. **CLI entry point** (`__main__.py`). Argument parsing, stdin handling. CLI tests.
11. **`config.example.toml`** — fully annotated.
12. **`preserve_case.txt`** — bundled file with the alphabetized list from section 6.5.
13. **Examples** — `apa.toml`, `strict-apa.toml`.
14. **Documentation.** `SKILL.md`, `README.md`, `CONFIGURATION.md`.
15. **Final integration test.** Run all fixtures, verify all anchor cases.

Commit at logical checkpoints (after config module, after tokenizer + tests, after first complete style, etc.) — not one commit at the end.

### 12.1 Pause-and-confirm checkpoints

Claude Code should stop and ask before proceeding past these points:

- After step 2: confirm config schema is correct before building on it.
- After step 7: confirm hyphenation behavior on a few real examples.
- After step 9: run the anchor cases from 10.3 and confirm output matches before continuing to CLI / docs.
- Before any decision the spec doesn't cover.

---

## 13. Future Enhancements (Not v1)

These are explicitly out of scope for v1 but are worth noting for design continuity:

- **Sentence case as a primary mode** with proper handling of proper nouns (currently relies on preserve-case allowlist).
- **A `sort-preserve-case` utility** that re-alphabetizes the file in place.
- **POS-tagger integration** for more accurate minor-word identification (currently hardcoded list).
- **Per-language rule sets** for actual French, German, Spanish title casing.
- **A "lint" mode** that takes a string and reports what would change without making changes.
- **An interactive "explain" mode** for educational use, showing why each word was cased the way it was.

---

## 14. Open Questions

None at time of v1 spec freeze. Update this section if implementation surfaces ambiguities not covered above; resolve them by amending the spec, not by improvising in code.

---

## 15. Changelog

- **2026-04-29:** Initial draft.
