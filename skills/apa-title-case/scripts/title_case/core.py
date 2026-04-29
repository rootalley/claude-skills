"""Top-level title_case() function and TitleCaseResult (§7 of SPEC.md)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .caser import apply_apa, apply_sentence_case, apply_title_case_style
from .config import Config, load_config
from .position import build_force_flags
from .preserve_case import PreserveCaseSet, _load_with_warnings
from .tokenizer import Token, TokenKind, detokenize, tokenize


@dataclass(frozen=True)
class TitleCaseResult:
    text: str             # the cased output
    warnings: list[str]   # non-fatal issues encountered
    transformed: bool     # False when input was returned unchanged


def title_case(
    text: str,
    *,
    language: str = "en",
    config: Config | None = None,
) -> TitleCaseResult:
    """Convert *text* to title case according to configured rules.

    Args:
        text:     Input string.
        language: ISO 639-1 language code. Returned unchanged if not in
                  config's title_case_languages.
        config:   Optional Config; loads from default path if None.
    """
    cfg = config if config is not None else load_config()

    # 1. Language gate.
    if language not in cfg.title_case_languages:
        return TitleCaseResult(text=text, warnings=[], transformed=False)

    # 2. Style gate.
    if cfg.title_case_style == "as_provided":
        return TitleCaseResult(text=text, warnings=[], transformed=False)

    # 3. Load preserve-case (warnings collected, not emitted to stderr yet).
    pset, pc_warns = _load_with_warnings(cfg.preserve_case_file, cfg.preserve_case_user_file)
    all_warnings: list[str] = list(pc_warns)

    # 4. Tokenize.
    tokens = tokenize(text)

    # 5. Multi-word preserve-case scan.
    tokens, preserved_indices = _apply_multiword_preserve(tokens, pset)

    # 6. Position flags.
    force_flags = build_force_flags(
        tokens, capitalize_after_colon=cfg.capitalize_after_colon
    )

    # 7. Per-token processing.
    result_tokens: list[Token] = []
    for i, tok in enumerate(tokens):
        if tok.kind is not TokenKind.WORD or i in preserved_indices:
            result_tokens.append(tok)
            continue

        is_force = force_flags[i]

        if cfg.title_case_style == "apa":
            cased, warns = apply_apa(
                tok.text,
                is_force=is_force,
                threshold=cfg.major_word_length_threshold,
                preserve_entries=pset.entries,
                hyphen_mode=cfg.hyphenated_word_capitalization,
                warn_mixed_case=cfg.warn_on_unknown_mixed_case,
            )
        elif cfg.title_case_style == "title_case":
            cased, warns = apply_title_case_style(
                tok.text,
                preserve_entries=pset.entries,
                warn_mixed_case=cfg.warn_on_unknown_mixed_case,
            )
        elif cfg.title_case_style == "sentence_case":
            cased, warns = apply_sentence_case(
                tok.text,
                is_force=is_force,
                preserve_entries=pset.entries,
            )
        else:
            cased, warns = tok.text, []

        all_warnings.extend(warns)
        result_tokens.append(Token(cased, tok.kind))

    return TitleCaseResult(
        text=detokenize(result_tokens),
        warnings=all_warnings,
        transformed=True,
    )


# ── multi-word preserve-case scan ────────────────────────────────────────────


def _apply_multiword_preserve(
    tokens: list[Token],
    pset: PreserveCaseSet,
) -> tuple[list[Token], set[int]]:
    """Substitute multi-word preserve-case phrases; return (tokens, preserved_indices)."""
    if not pset.multi_word_entries:
        return tokens, set()

    # Sort longest entries first to prefer longer matches.
    multi = sorted(
        [(entry, entry.lower().split()) for entry in pset.multi_word_entries],
        key=lambda x: len(x[1]),
        reverse=True,
    )

    word_indices = [i for i, t in enumerate(tokens) if t.kind is TokenKind.WORD]
    result = list(tokens)
    matched: set[int] = set()

    for canonical, words_lower in multi:
        n = len(words_lower)
        for start in range(len(word_indices) - n + 1):
            indices = word_indices[start : start + n]

            if any(idx in matched for idx in indices):
                continue

            # Only whitespace may separate consecutive word tokens in the match.
            if not _only_spaces_between(result, indices):
                continue

            if all(
                result[indices[j]].text.lower() == words_lower[j] for j in range(n)
            ):
                canonical_words = canonical.split()
                for j, idx in enumerate(indices):
                    result[idx] = Token(canonical_words[j], TokenKind.WORD)
                matched.update(indices)

    return result, matched


def _only_spaces_between(tokens: list[Token], indices: list[int]) -> bool:
    """Return True if only SPACE tokens appear between each pair of indices."""
    for k in range(len(indices) - 1):
        for j in range(indices[k] + 1, indices[k + 1]):
            if tokens[j].kind is not TokenKind.SPACE:
                return False
    return True
