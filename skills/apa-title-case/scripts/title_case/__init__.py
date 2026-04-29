import sys

from .exceptions import DependencyError

if sys.version_info < (3, 11):
    raise DependencyError(
        f"apa-title-case requires Python 3.11 or later; "
        f"running {sys.version_info.major}.{sys.version_info.minor}"
    )
