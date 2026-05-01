"""Typed exceptions for bibtex_curator."""


class ConfigError(Exception):
    """Config file is invalid, missing, or contains an unsupported value."""


class LookupError(Exception):
    """Crossref or secondary lookup failed after all retries."""


class BibFileError(Exception):
    """Bib file cannot be opened, read, or parsed."""


class PDFError(Exception):
    """PDF cannot be opened or DOI cannot be extracted."""


class DependencyError(Exception):
    """A required Python dependency is not installed."""


class DuplicateError(Exception):
    """Proposed entry duplicates an existing entry in the bib file."""
