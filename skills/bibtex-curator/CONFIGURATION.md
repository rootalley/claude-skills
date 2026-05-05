# Configuration reference

Copy `config.example.toml` to `config.toml` in the skill directory and edit. All keys are optional; built-in defaults are shown below.

---

## Identity / API

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `crossref_email` | string | `""` | Email for Crossref polite pool. Recommended. Leave empty for anonymous pool. |

---

## Field formatting

| Key | Type | Default | Allowed values | Description |
|-----|------|---------|----------------|-------------|
| `date_field` | string | `"date"` | `"date"`, `"year"` | BibLaTeX `date` field vs. classic `year`. |
| `title_protection` | string | `"double_brace"` | `"double_brace"`, `"single_brace"`, `"none"` | Brace-wrapping for title fields to preserve capitalisation. |
| `range_separator` | string | `"endash"` | `"endash"`, `"hyphen"`, `"latex_double"` | Page range separator: `–`, `-`, or `--`. |
| `author_name_order` | string | `"family_given"` | `"family_given"`, `"given_family"` | Author name format in output. |
| `issn_format` | string | `"combined"` | `"combined"`, `"print_only"`, `"online_only"`, `"crossref_default"` | How to format ISSN. `"combined"` includes `(print)` / `(electronic)` labels whenever Crossref provides type info. |
| `unicode_mode` | string | `"utf8"` | `"utf8"`, `"latex_escape"`, `"xetex_safe"` | Character encoding strategy for output. |

---

## Title casing

| Key | Type | Default | Allowed values | Description |
|-----|------|---------|----------------|-------------|
| `title_case` | string | `"apply"` | `"apply"`, `"preserve_input"` | Whether to apply APA title casing. |
| `apa_title_case_path` | path | `"../apa-title-case"` | any path | Path to the sibling `apa-title-case` skill, relative to the skill directory. |

---

## Citation keys

| Key | Type | Default | Allowed values | Description |
|-----|------|---------|----------------|-------------|
| `key_style` | string | `"doi_prefix"` | `"doi_prefix"`, `"doi_only"`, `"author_year"`, `"author_year_word"` | How to generate citation keys when a DOI is available. |
| `key_fallback` | string | `"isbn_prefix"` | `"isbn_prefix"`, `"hash"`, `"author_year"`, `"uuid"` | Fallback key strategy when no DOI is present. |
| `key_case` | string | `"lower"` | `"lower"`, `"preserve"`, `"upper"` | Case transformation applied to generated keys. |

---

## Bibliography behaviour

| Key | Type | Default | Allowed values | Description |
|-----|------|---------|----------------|-------------|
| `sort_order` | string | `"key"` | `"key"`, `"author_year"`, `"append_only"`, `"type_then_key"` | Sort order within the bib file. |
| `field_order_style` | string | `"semantic_per_type"` | `"semantic_per_type"`, `"alphabetical"`, `"bibtex_traditional"` | Field ordering within each entry. |
| `placeholder_style` | string | `"todo"` | `"todo"`, `"empty_braces"`, `"omit_with_warning"` | How to handle missing required fields. |
| `dry_run_default` | bool | `true` | `true`, `false` | Whether to preview and ask for approval before writing. |
| `find_pdf_tag` | string | `"find-pdf"` | any string or `""` | `keywords` tag written for entries with no PDF yet; set empty to disable. |

---

## Lookups

| Key | Type | Default | Allowed values | Description |
|-----|------|---------|----------------|-------------|
| `secondary_lookup` | string | `"on_incomplete"` | `"on_incomplete"`, `"always"`, `"never"` | When to cross-validate with Semantic Scholar or OpenAlex. |
| `secondary_source` | string | `"semantic_scholar"` | `"semantic_scholar"`, `"openalex"` | Source for secondary lookup. |
| `crossref_timeout_seconds` | int | `10` | any positive int | HTTP timeout for Crossref requests. |
| `lookup_retry_count` | int | `2` | `0`–`5` | Retries on transient network errors (not for 404). |
| `cache_dir` | path | `""` | any path or `""` | Cache directory for API responses. Empty → `~/.cache/bibtex-curator/`. |
| `cache_ttl_days` | int | `30` | any positive int | How long to keep cached responses before re-fetching. |

---

## File handling

| Key | Type | Default | Allowed values | Description |
|-----|------|---------|----------------|-------------|
| `pdf_naming` | string | `"key_based"` | `"key_based"`, `"original"`, `"key_plus_original"` | How to name the PDF when copying to the bib directory. |
| `pdf_collision_handling` | string | `"hash_compare"` | `"hash_compare"`, `"always_overwrite"`, `"always_skip"`, `"ask"` | What to do when the target PDF filename already exists. |
| `file_field_format` | string | `"jabref"` | `"jabref"`, `"path_only"`, `"bibdesk"`, `"zotero"` | Format for the `file` field in bib entries. |

---

## Special handling

| Key | Type | Default | Allowed values | Description |
|-----|------|---------|----------------|-------------|
| `percent_handling` | string | `"replace_with_word"` | `"replace_with_word"`, `"escape"`, `"omit"` | How to handle `%` characters in abstracts. |
| `preprint_entry_type` | string | `"online_with_eprint"` | `"online_with_eprint"`, `"misc"`, `"unpublished"`, `"article"` | Entry type used for preprints (arXiv, bioRxiv, SSRN, etc.). |

---

## Common alternative configurations

### Classic BibTeX compatibility

```toml
date_field = "year"
range_separator = "latex_double"
title_protection = "single_brace"
title_case = "preserve_input"
```

See `examples/config-bibtex-classic.toml`.

### Author-year citation keys

```toml
key_style = "author_year_word"
key_fallback = "author_year"
```

See `examples/config-author-year-keys.toml`.

### No secondary lookup (faster, offline-friendly)

```toml
secondary_lookup = "never"
```

### Always write without confirmation

```toml
dry_run_default = false
```
