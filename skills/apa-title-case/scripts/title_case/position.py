# -*- coding: utf-8 -*-
"""Position-aware force-capitalize logic (SS8.5 of SPEC.md).

A word is force-capitalized when it occupies one of these positions:
- First word: the first non-whitespace, non-punctuation token in the input.
- Post-trigger: the immediately preceding non-whitespace token is in
  TRIGGER_PUNCT (colon respects the capitalize_after_colon config flag).

Exception: a word immediately following an opening bracket or quote is never
force-capitalized, even if it is the first word.
"""

from __future__ import annotations

from .tokenizer import Token, TokenKind, TRIGGER_PUNCT

# Opening delimiters that suppress the force-capitalize rule.
# Includes straight quotes, curly left-double (U+201C), curly left-single (U+2018).
OPENING_DELIMITERS: frozenset[str] = frozenset([
    "(", "[", "{",
    "\x22",       # straight double quote "
    "\x27",       # straight single quote '
    "“",     # LEFT DOUBLE QUOTATION MARK
    "‘",     # LEFT SINGLE QUOTATION MARK
])


def build_force_flags(
    tokens: list[Token],
    *,
    capitalize_after_colon: bool = True,
) -> list[bool]:
    """Return a parallel bool list: True means the word at that index is force-capitalized.

    Non-word tokens always get False.
    """
    active_triggers = set(TRIGGER_PUNCT)
    if not capitalize_after_colon:
        active_triggers.discard(":")

    flags = [False] * len(tokens)
    first_word_seen = False

    for i, tok in enumerate(tokens):
        if tok.kind is not TokenKind.WORD:
            continue

        prev_nws = _prev_nonspace(tokens, i)

        # Opening delimiter immediately before: never force-capitalize.
        if prev_nws is not None and prev_nws.text in OPENING_DELIMITERS:
            first_word_seen = True
            continue

        # First word in the title.
        if not first_word_seen:
            flags[i] = True
            first_word_seen = True
            continue

        # Word following a trigger-punctuation mark.
        if (
            prev_nws is not None
            and prev_nws.kind is TokenKind.PUNCT
            and prev_nws.text in active_triggers
        ):
            flags[i] = True

    return flags


def _prev_nonspace(tokens: list[Token], idx: int) -> Token | None:
    for j in range(idx - 1, -1, -1):
        if tokens[j].kind is not TokenKind.SPACE:
            return tokens[j]
    return None
