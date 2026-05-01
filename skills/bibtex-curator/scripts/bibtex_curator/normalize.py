"""Normalization: author names, LaTeX→UTF-8, abstract HTML stripping (§4.4, §6)."""

from __future__ import annotations

import html
import re
from typing import NamedTuple

# ---------------------------------------------------------------------------
# LaTeX-to-UTF-8 character map (common accents and special characters)
# ---------------------------------------------------------------------------

# Two-char sequences: \<cmd>{<char>} or \<cmd><char>
_LATEX_ACCENT_MAP: dict[str, str] = {
    # Grave
    r"\`a": "à", r"\`e": "è", r"\`i": "ì", r"\`o": "ò", r"\`u": "ù",
    r"\`A": "À", r"\`E": "È", r"\`I": "Ì", r"\`O": "Ò", r"\`U": "Ù",
    # Acute
    r"\'a": "á", r"\'e": "é", r"\'i": "í", r"\'o": "ó", r"\'u": "ú", r"\'y": "ý",
    r"\'A": "Á", r"\'E": "É", r"\'I": "Í", r"\'O": "Ó", r"\'U": "Ú", r"\'Y": "Ý",
    r"\'c": "ć", r"\'C": "Ć", r"\'n": "ń", r"\'N": "Ń", r"\'s": "ś", r"\'S": "Ś",
    r"\'z": "ź", r"\'Z": "Ź",
    # Circumflex
    r"\^a": "â", r"\^e": "ê", r"\^i": "î", r"\^o": "ô", r"\^u": "û",
    r"\^A": "Â", r"\^E": "Ê", r"\^I": "Î", r"\^O": "Ô", r"\^U": "Û",
    # Umlaut / diaeresis
    r'\"a': "ä", r'\"e': "ë", r'\"i': "ï", r'\"o': "ö", r'\"u': "ü", r'\"y': "ÿ",
    r'\"A': "Ä", r'\"E': "Ë", r'\"I': "Ï", r'\"O': "Ö", r'\"U': "Ü",
    # Tilde
    r"\~a": "ã", r"\~n": "ñ", r"\~o": "õ",
    r"\~A": "Ã", r"\~N": "Ñ", r"\~O": "Õ",
    # Cedilla
    r"\,c": "ç", r"\,C": "Ç",
    r"\cc": "ç", r"\cC": "Ç",
    # Caron (háček)
    r"\vc": "č", r"\vC": "Č", r"\vs": "š", r"\vS": "Š", r"\vz": "ž", r"\vZ": "Ž",
    r"\vr": "ř", r"\vR": "Ř", r"\vd": "ď", r"\vD": "Ď", r"\vt": "ť", r"\vT": "Ť",
    # Macron
    r"\=a": "ā", r"\=e": "ē", r"\=i": "ī", r"\=o": "ō", r"\=u": "ū",
    r"\=A": "Ā", r"\=E": "Ē", r"\=I": "Ī", r"\=O": "Ō", r"\=U": "Ū",
    # Dot above
    r"\.c": "ċ", r"\.e": "ė", r"\.g": "ġ", r"\.z": "ż",
    r"\.C": "Ċ", r"\.E": "Ė", r"\.G": "Ġ", r"\.Z": "Ż",
    # Ring above
    r"\aa": "å", r"\AA": "Å",
    # Stroke
    r"\o": "ø", r"\O": "Ø", r"\l": "ł", r"\L": "Ł",
    # Ligatures / special
    r"\ss": "ß",
    r"\ae": "æ", r"\AE": "Æ",
    r"\oe": "œ", r"\OE": "Œ",
    # Dashes / special punctuation
    r"\textendash": "–", r"\textemdash": "—",
    r"\textquoteleft": "'", r"\textquoteright": "'",
    r"\textquotedblleft": "“", r"\textquotedblright": "”",
    r"\ldots": "…",
}

# Braced forms: \accent{X} → replace with unicode
# e.g. \'{e} → é, \"u → ü
# Pattern: \ + one-or-two non-alpha + { + char(s) + }
_LATEX_BRACED_RE = re.compile(
    r"\\([`'^\"~,.=v]|[a-zA-Z]{1,2})\{([^}]{1,6})\}"
)
# Pattern: \ + one non-alpha + single char (no braces)
_LATEX_UNBRACED_RE = re.compile(r"\\([`'^\"~,.=]|[a-zA-Z]{1,2})([a-zA-Z])")

# HTML/XML tag pattern
_HTML_TAG_RE = re.compile(r"<[^>]+>")
# Collapse whitespace
_WHITESPACE_RE = re.compile(r"[ \t]+")
_NEWLINE_RE = re.compile(r"\s*[\n\r]+\s*")


# ---------------------------------------------------------------------------
# Public: LaTeX → UTF-8
# ---------------------------------------------------------------------------


def latex_to_utf8(text: str) -> str:
    """Convert common LaTeX escape sequences to their UTF-8 equivalents.

    Handles both braced (``\\'{e}``) and unbraced (``\\'e``) forms.
    Inner ``{}`` groups used only for accent protection are stripped.
    """
    if "\\" not in text:
        return text

    # Braced form first: \accent{char} → unicode
    def _replace_braced(m: re.Match) -> str:
        cmd, chars = m.group(1), m.group(2)
        key_brace = f"\\{cmd}{{{chars}}}"
        # Try direct lookup first (for multi-char arguments like \ss{})
        if key_brace in _LATEX_ACCENT_MAP:
            return _LATEX_ACCENT_MAP[key_brace]
        # Try the unbraced form key
        for c in chars:
            key = f"\\{cmd}{c}"
            if key in _LATEX_ACCENT_MAP:
                return _LATEX_ACCENT_MAP[key] + chars[1:]
        # No match: return content without braces
        return chars

    text = _LATEX_BRACED_RE.sub(_replace_braced, text)

    # Unbraced form: \accent char → unicode
    def _replace_unbraced(m: re.Match) -> str:
        cmd, char = m.group(1), m.group(2)
        key = f"\\{cmd}{char}"
        return _LATEX_ACCENT_MAP.get(key, m.group(0))

    text = _LATEX_UNBRACED_RE.sub(_replace_unbraced, text)

    # Named commands with no argument
    for key, val in _LATEX_ACCENT_MAP.items():
        if not any(c.isalpha() for c in key[1:2]):
            continue  # skip accent commands already handled above
        # Match \cmd (word boundary)
        text = re.sub(re.escape(key) + r"\b", val, text)

    # Strip remaining bare {} groups (e.g., {{word}} protection braces)
    text = re.sub(r"\{([^{}]*)\}", r"\1", text)
    text = re.sub(r"\{([^{}]*)\}", r"\1", text)  # second pass for nested

    return text


# ---------------------------------------------------------------------------
# Public: Author name normalization
# ---------------------------------------------------------------------------


class Author(NamedTuple):
    family: str
    given: str


def parse_author_field(raw: str) -> list[Author]:
    """Parse a BibTeX author field into a list of Author(family, given) pairs.

    Handles ``Family, Given and Family2, Given2`` format.
    Names in ``Given Family`` order (no comma) are returned with empty given.
    """
    raw = latex_to_utf8(raw.strip())
    # Split on ' and ' (case-insensitive at word boundaries)
    parts = re.split(r"\s+and\s+", raw, flags=re.IGNORECASE)
    authors: list[Author] = []
    for part in parts:
        part = part.strip()
        if not part:
            continue
        if "," in part:
            comma_idx = part.index(",")
            family = part[:comma_idx].strip()
            given = part[comma_idx + 1 :].strip()
        else:
            # No comma: treat whole string as family name (no given)
            family = part
            given = ""
        authors.append(Author(family=family, given=given))
    return authors


def format_author_field(authors: list[Author]) -> str:
    """Render a list of Author objects back to BibTeX ``Family, Given`` format."""
    parts: list[str] = []
    for a in authors:
        if a.given:
            parts.append(f"{a.family}, {a.given}")
        else:
            parts.append(a.family)
    return " and ".join(parts)


# ---------------------------------------------------------------------------
# Public: Abstract cleaning (§6.7)
# ---------------------------------------------------------------------------


def clean_abstract(raw: str, percent_handling: str = "replace_with_word") -> str:
    """Normalize an abstract string for BibTeX storage.

    1. Decode HTML entities (``&amp;`` → ``&``).
    2. Strip all HTML/XML tags (``<jats:p>``, ``<i>``, etc.).
    3. Normalize whitespace: newlines and paragraph breaks → single space.
    4. Handle ``%`` per ``percent_handling`` config option.
    Returns a single-line plain UTF-8 string.
    """
    if not raw:
        return ""

    # Decode HTML entities first so &amp; → & before stripping tags
    text = html.unescape(raw)

    # Strip all HTML/XML tags
    text = _HTML_TAG_RE.sub(" ", text)

    # Collapse newlines → space
    text = _NEWLINE_RE.sub(" ", text)

    # Collapse runs of spaces
    text = _WHITESPACE_RE.sub(" ", text)

    text = text.strip()

    # Handle % (BibTeX comment character)
    if percent_handling == "replace_with_word":
        text = text.replace("%", "percent")
    elif percent_handling == "escape":
        text = text.replace("%", r"\%")
    elif percent_handling == "omit":
        text = text.replace("%", "")

    return text


# ---------------------------------------------------------------------------
# Public: ISSN normalization
# ---------------------------------------------------------------------------


def normalize_issn(raw: str) -> str:
    """Strip extraneous whitespace and normalize an ISSN string.

    Does not validate the check digit; just ensures clean formatting.
    """
    return raw.strip()


# ---------------------------------------------------------------------------
# Public: Page range normalization (§6.3)
# ---------------------------------------------------------------------------

_RANGE_HYPHEN_RE = re.compile(r"(\d)\s*-{1,2}\s*(\d)")


def normalize_pages(raw: str, range_separator: str = "endash") -> str:
    """Normalize a page range string to use the configured separator."""
    sep = {"endash": "–", "hyphen": "-", "latex_double": "--"}[range_separator]
    return _RANGE_HYPHEN_RE.sub(r"\1" + sep + r"\2", raw.strip())
