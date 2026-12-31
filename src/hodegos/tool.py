"""
Convention of one tool: its name, the extensions of its file, and the places that it reads.

Classes
-------
Tool
    Convention of one tool, fixed by the tool and passed to every discovery.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Callable

from hodegos.errors import DiscoveryError, ErrorCode

if TYPE_CHECKING:
    from hodegos.discovery import Location
    from hodegos.file_system import FileSystem

TOOL_NAME = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$")
"""Form of a tool name: lowercase letters and digits, words joined by single hyphens."""

EXTENSION = re.compile(r"^[a-z0-9]+$")
"""Form of an extension, written without its dot."""


@dataclass(frozen=True)
class Tool:
    """
    Convention of one tool.

    Attributes
    ----------
    name : str
        Name of the tool, which names its file `<name>.<extension>` and its variable
        `<NAME>_ROOT`.
    extensions : tuple[str, ...]
        Extensions admitted for the file, without their dot, such as `("yml",)`.
    pyproject : bool
        Whether the table `[tool.<name>]` of `pyproject.toml` is a place of the configuration.
    stacked : bool
        Whether the tool stacks one file per folder, so that the search of the root takes the
        outermost folder holding a configuration instead of the nearest.
    boundary : Callable[[Location, FileSystem], bool] | None
        Test of a stacked tool that marks a configuration as the root of its own workspace. The
        search of the root stops at the nearest folder holding a configuration for which the test
        holds. The test reads the configuration through the port that it receives, so that Hodegos
        parses no file of the tool. None for a tool without boundaries.

    Raises
    ------
    DiscoveryError
        With the code `invalid-request`, when the name or an extension departs from its form, or
        when a tool that is not stacked declares a boundary test.

    Examples
    --------
    >>> Tool("lab", ("yml",)).variable
    'LAB_ROOT'
    >>> Tool("probe-tool", ("toml",)).variable
    'PROBE_TOOL_ROOT'
    """

    name: str
    extensions: tuple[str, ...]
    pyproject: bool = False
    stacked: bool = False
    boundary: Callable[[Location, FileSystem], bool] | None = None

    def __post_init__(self) -> None:
        if not TOOL_NAME.match(self.name):
            raise DiscoveryError(
                ErrorCode.INVALID_REQUEST,
                f"tool name {self.name!r}: write lowercase letters and digits, "
                "words joined by single hyphens",
            )
        if not self.extensions:
            raise DiscoveryError(
                ErrorCode.INVALID_REQUEST, f"tool {self.name}: admit at least one extension"
            )
        for extension in self.extensions:
            if not EXTENSION.match(extension):
                raise DiscoveryError(
                    ErrorCode.INVALID_REQUEST,
                    f"extension {extension!r} of tool {self.name}: write lowercase letters and "
                    "digits, without the dot",
                )
        if self.boundary is not None and not self.stacked:
            raise DiscoveryError(
                ErrorCode.INVALID_REQUEST,
                f"tool {self.name}: declare a boundary test for a stacked tool only, since the "
                "search of a tool that is not stacked already stops at the nearest folder",
            )

    @property
    def variable(self) -> str:
        """Name of the environment variable that names the root."""
        return self.name.upper().replace("-", "_") + "_ROOT"

    @property
    def file_names(self) -> tuple[str, ...]:
        """Names of the configuration file, one per extension, in the order of the extensions."""
        return tuple(f"{self.name}.{extension}" for extension in self.extensions)
