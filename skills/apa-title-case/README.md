# apa-title-case

APA 7th edition title case for Claude and Python.

- **Interactive** — ask Claude to title-case a string; Claude calls the CLI and returns the result.
- **Importable** — `from title_case import title_case` for use in other skills or scripts.

---

## Quick start

```bash
# 1. Create the shared runtime venv (one-time, from the claude-skills repo root)
python -m venv ~/.claude/skills/.venv

# 2. Symlink the skill into ~/.claude/skills/
ln -s "$(pwd)/skills/apa-title-case" ~/.claude/skills/apa-title-case

# 3. Copy default config
cp skills/apa-title-case/config.example.toml skills/apa-title-case/config.toml

# 4. Run
~/.claude/skills/apa-title-case/run.sh "the effects of caffeine on short-term memory"
# → The Effects of Caffeine on Short-Term Memory
```

```bash
echo "iPhone: a case study" | ~/.claude/skills/apa-title-case/run.sh
# → iPhone: A Case Study
```

The `run.sh` wrapper resolves the shared venv automatically — no shell activation needed.

---

## Installation

Requires **Python 3.11+** and no third-party runtime packages (stdlib only). The shared venv at `~/.claude/skills/.venv/` is created once for all skills in the repo.

---

## Rules

APA 7th edition title case with one deviation (hyphenated words):

| Category | Example input | Output |
|---|---|---|
| First word | `the quick fox` | `The quick fox` |
| Post-colon | `memory: a review` | `Memory: A Review` |
| ≥ 4 letters (major) | `over the lazy dog` | `Over the Lazy Dog` |
| Articles | `a an the` | lowercased (unless first) |
| Short prepositions | `of in to via vs` | lowercased (unless first) |
| Coordinating conjunctions | `and but or` | lowercased (unless first) |
| Hyphenated — default | `co-author` | `Co-Author` (both segments) |
| Hyphenated — strict APA | `co-author` | `Co-author` (first only) |
| Preserve-case entry | `iphone` | `iPhone` |
| Non-English | `le petit prince` | `le petit prince` (pass-through) |

---

## Configuration

Copy `config.example.toml` to `config.toml` in the skill directory and edit as needed. See [CONFIGURATION.md](CONFIGURATION.md) for all options.

Preset configs are in `examples/`:

| File | Use case |
|---|---|
| `examples/apa.toml` | Default APA rules |
| `examples/strict-apa.toml` | APA with `first_only` hyphenation |

---

## Preserve-case allowlist

`preserve_case.txt` ships with ~220 entries (acronyms, brand names, initialisms). Entries are matched case-insensitively and output exactly as written in the file.

To add your own entries without editing the bundled file, set `preserve_case_user_file` in your `config.toml` to point to a personal supplement file.

---

## CLI reference

```
~/.claude/skills/apa-title-case/run.sh [--config PATH] [--language CODE]
                                       [--style STYLE] [--show-warnings] [text]
```

| Option | Default | Description |
|---|---|---|
| `text` | (stdin) | Text to convert |
| `--config PATH` | auto-detect | Override config file location |
| `--language CODE` | `en` | ISO 639-1 code; non-English passes through |
| `--style STYLE` | from config | `apa`, `title_case`, `sentence_case`, `as_provided` |
| `--show-warnings` | off | Print mixed-case warnings to stderr |

---

## Python API

```python
from title_case import title_case, load_config, TitleCaseResult

cfg  = load_config()                        # auto-detect config.toml
cfg  = load_config(Path("/my/config.toml")) # explicit path

result: TitleCaseResult = title_case("hello world", config=cfg)
result.text        # "Hello World"
result.warnings    # []
result.transformed # True
```

---

## Testing

```bash
cd skills/apa-title-case
~/.claude/skills/.venv/bin/python -m pytest tests/ -v
```

193 tests covering: core casing, hyphenation, preserve-case, position logic, config loading, CLI, and APA anchor cases from the spec.
