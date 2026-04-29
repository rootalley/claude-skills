"""Tokenizer for the apa-title-case skill.

Splits text into WORD, SPACE, and PUNCT tokens while preserving all characters
so that detokenize(tokenize(s)) == s for any input.

A WORD token is: one or more Unicode letters/digits, optionally followed by
groups of (hyphen or apostrophe) + letters/digits. This keeps hyphenated
compounds ("state-of-the-art", "COVID-19") and contractions ("don't") as
single tokens. Em/en dashes are PUNCT, not hyphens.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum, auto


class TokenKind(Enum):
    WORD = auto()
    SPACE = auto()
    PUNCT = auto()


@dataclass(slots=True)
class Token:
    text: str
    kind: TokenKind

    @property
    def is_word(self) -> bool:
        return self.kind is TokenKind.WORD

    @property
    def is_space(self) -> bool:
        return self.kind is TokenKind.SPACE

    @property
    def is_punct(self) -> bool:
        return self.kind is TokenKind.PUNCT


# Unicode letter-or-digit, excluding underscore
_WC = r"[^\W_]"
# Word: one or more word chars, optionally followed by (hyphen|apostrophe) + word chars.
# Apostrophe covers both straight (U+0027) and curly right (U+2019).
_WORD_PAT = rf"(?:{_WC}+(?:[-’']{_WC}+)*)"

_TOKEN_RE = re.compile(
    rf"(?P<word>{_WORD_PAT})|(?P<space>\s+)|(?P<punct>.)",
    re.UNICODE | re.DOTALL,
)

# Punctuation that triggers "capitalize next word" logic.
SENTENCE_ENDING_PUNCT = frozenset(".!?")
CLAUSE_PUNCT = frozenset({":", "—", "–"})  # colon, em dash, en dash
TRIGGER_PUNCT = SENTENCE_ENDING_PUNCT | CLAUSE_PUNCT


def tokenize(text: str) -> list[Token]:
    """Split *text* into a list of Token objects."""
    result: list[Token] = []
    for m in _TOKEN_RE.finditer(text):
        kind_name = m.lastgroup
        raw = m.group()
        if kind_name == "word":
            result.append(Token(raw, TokenKind.WORD))
        elif kind_name == "space":
            result.append(Token(raw, TokenKind.SPACE))
        else:
            result.append(Token(raw, TokenKind.PUNCT))
    return result


def detokenize(tokens: list[Token]) -> str:
    """Reconstruct the original string from tokens."""
    return "".join(t.text for t in tokens)
