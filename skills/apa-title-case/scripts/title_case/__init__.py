import sys

from .exceptions import DependencyError

if sys.version_info < (3, 11):
    raise DependencyError(
        f"apa-title-case requires Python 3.11 or later; "
        f"running {sys.version_info.major}.{sys.version_info.minor}"
    )

from .config import Config, load_config
from .core import TitleCaseResult, title_case
from .preserve_case import PreserveCaseSet, load_preserve_case

__all__ = [
    "title_case",
    "load_config",
    "load_preserve_case",
    "TitleCaseResult",
    "Config",
    "PreserveCaseSet",
    "DependencyError",
]
