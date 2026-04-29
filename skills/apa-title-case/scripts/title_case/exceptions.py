"""Typed exceptions for the apa-title-case skill."""


class ConfigError(Exception):
    """Config file is missing, malformed, or fails validation."""


class PreserveCaseFileError(Exception):
    """Preserve-case file is missing or unreadable."""


class DependencyError(Exception):
    """Required Python dependency is not installed or version is too old."""
