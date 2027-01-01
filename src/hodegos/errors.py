"""
Errors of the discovery, each carrying the code that the conformance cases name.

Classes
-------
ErrorCode
    Kinds of failure of a discovery.
DiscoveryError
    Failure of a discovery, with its kind and an actionable message.
"""

from __future__ import annotations

from enum import Enum


class ErrorCode(str, Enum):
    """Kinds of failure of a discovery, shared with the TypeScript implementation."""

    INVALID_REQUEST = "invalid-request"
    """The tool or the request departs from the convention."""
    MISSING_CONFIG = "missing-config"
    """The configuration option or the place option names no regular file."""
    COMPETING_PLACES = "competing-places"
    """Two places of one folder hold a configuration of the tool."""
    INVALID_PYPROJECT = "invalid-pyproject"
    """A file `pyproject.toml` read for the table of the tool does not parse."""
    CROSSED_BOUNDARY = "crossed-boundary"
    """The root option or the variable names a folder above a boundary that holds the start."""


class DiscoveryError(ValueError):
    """
    Failure of a discovery.

    Attributes
    ----------
    code : ErrorCode
        Kind of the failure.
    """

    def __init__(self, code: ErrorCode, message: str) -> None:
        super().__init__(message)
        self.code = code
