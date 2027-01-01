"""
Discovery of the root of a project and of the configuration of a tool.

Classes
-------
NamedPlace
    Folder and configuration file bound by the place option.
Location
    Configuration found for a tool: its file, and its table when the file is `pyproject.toml`.
Discovery
    Root of a command and the configuration that it reads.

Functions
---------
discover(tool, *, root, config, places, start, cwd, environ, files)
    Resolve the root of a command and locate the configuration of the tool.
"""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Literal, Mapping, Sequence

from hodegos.errors import DiscoveryError, ErrorCode
from hodegos.file_system import FileSystem, LocalFileSystem
from hodegos.tool import Tool

PYPROJECT = "pyproject.toml"
"""Name of the file of a Python project, whose table `[tool.<name>]` may hold a configuration."""

CONFIG_FOLDERS = (".config", "config")
"""Subfolders holding the file of a tool, searched after the folder itself and in this order."""


@dataclass(frozen=True)
class NamedPlace:
    """
    Folder and configuration file bound by the place option.

    Attributes
    ----------
    folder : Path
        Folder that the file configures, relative to the current folder.
    file : Path
        File outside the places of the folder, relative to the current folder.
    """

    folder: Path
    file: Path


@dataclass(frozen=True)
class Location:
    """
    Configuration found for a tool.

    Attributes
    ----------
    path : Path
        File holding the configuration.
    table : Mapping[str, Any] | None
        Content of the table `[tool.<name>]` when `path` is a `pyproject.toml`, else None: the tool
        parses any other file itself.
    origin : str
        Source of the file: `place`, `named-place` or `option`.
    """

    path: Path
    table: Mapping[str, Any] | None = field(default=None)
    origin: Literal["place", "named-place", "option"] = "place"


@dataclass(frozen=True)
class Discovery:
    """
    Root of a command and the configuration that it reads.

    Attributes
    ----------
    root : Path
        Absolute root of the command.
    configuration : Location | None
        Configuration of the tool, or None when no place holds one; the tool then decides whether
        to run on its defaults or to stop.
    stack : tuple[Location, ...]
        Configurations from the root to the start, in that order. Empty without stacking.
    """

    root: Path
    configuration: Location | None
    stack: tuple[Location, ...] = ()


@dataclass(frozen=True)
class _Search:
    """Root candidates and the configurations below it, collected from the start upward."""

    root: Path
    candidates: list[Location]
    overlays: list[Location]


# The keyword arguments mirror the options of a command, so their count follows the command.
def discover(  # pylint: disable=too-many-arguments
    tool: Tool,
    *,
    root: Path | None = None,
    config: Path | None = None,
    places: Sequence[NamedPlace] = (),
    start: Path | None = None,
    cwd: Path | None = None,
    environ: Mapping[str, str] | None = None,
    files: FileSystem | None = None,
) -> Discovery:
    """
    Resolve the root of a command and locate the configuration of the tool.

    The root is the first answer of:

    1. `root`, the value of the root option;
    2. the variable `<NAME>_ROOT`, when set and not empty;
    3. the nearest folder, from `start` upward, holding a configuration of the tool in one of its
       places; for a stacked tool, the nearest folder whose configuration passes the boundary test
       of the tool, else the outermost folder holding a configuration;
    4. the current folder.

    For a tool with a boundary test, a root given by the option or by the variable may not lie
    above a boundary folder that holds the start: the discovery stops instead of reading the
    boundary configuration as an overlay of a root above it.

    The configuration is the file named by `config`, else the single place of the root holding
    one. The places of a folder are the file `<name>.<extension>`, the same file in `.config/`, the
    same file in `config/`, and the table `[tool.<name>]` of `pyproject.toml` for a tool that reads
    it. The place option adds one place to each folder that it names.

    Parameters
    ----------
    tool : Tool
        Convention of the tool.
    root : Path, optional
        Value of the root option, relative to the current folder.
    config : Path, optional
        Value of the configuration option, relative to the current folder.
    places : Sequence[NamedPlace], optional
        Bindings of folders to files, exclusive with the configuration option.
    start : Path, optional
        Folder where the search of the root begins, relative to the current folder, such as the
        folder of a source file. Default: the current folder. The start bounds the stack:
        `root`, `config`, `places` and the variable keep resolving against the current folder.
        The current folder also stays the root when the search finds none.
    cwd : Path, optional
        Current folder. Default: the working folder of the process.
    environ : Mapping[str, str], optional
        Environment variables. Default: `os.environ`.
    files : FileSystem, optional
        Port through which every file is read. Default: `LocalFileSystem()`, the local file
        system.

    Returns
    -------
    Discovery
        Root, configuration and stack. Every path is absolute and normalized lexically, without
        resolving symbolic links.

    Raises
    ------
    DiscoveryError
        With the code `invalid-request` for invalid bindings or both options, `missing-config`
        for an absent file of either option, `competing-places` for competing configurations of
        one folder, `invalid-pyproject` for a file that does not parse, and `crossed-boundary`
        when a given root lies above a boundary folder that holds the start.
    """
    if config is not None and places:
        raise DiscoveryError(ErrorCode.INVALID_REQUEST, "give either config or places")
    current = _normalize(cwd if cwd is not None else Path.cwd())
    reader = LocalFileSystem() if files is None else files
    begin = current if start is None else _normalize(current / start)
    search = _search(
        tool,
        current,
        begin,
        _given_root(tool, root, current, os.environ if environ is None else environ),
        reader,
        places=places,
        override=config is not None,
    )
    configuration = None
    if config is not None:
        configuration = _option(_normalize(current / config), reader)
    elif search.candidates:
        configuration = _single(tool, search.candidates)
    return Discovery(search.root, configuration, _stack(tool, configuration, search.overlays))


def _option(path: Path, files: FileSystem) -> Location:
    """Return the configuration named by the configuration option."""
    if not files.is_file(path):
        raise DiscoveryError(
            ErrorCode.MISSING_CONFIG, f"no configuration file at {path}, named by option"
        )
    return Location(path, origin="option")


def _stack(
    tool: Tool, configuration: Location | None, overlays: list[Location]
) -> tuple[Location, ...]:
    """Order the configurations already found, starting with the selected root file."""
    if not tool.stacked:
        return ()
    entries = [configuration] if configuration is not None else []
    entries.extend(reversed(overlays))
    return tuple(entries)


def _named_places(
    tool: Tool, current: Path, places: Sequence[NamedPlace], files: FileSystem
) -> dict[Path, Location]:
    """Validate every binding before the search and index it by the identity of its folder."""
    named: dict[Path, Location] = {}
    for place in places:
        folder = _normalize(current / place.folder)
        path = _normalize(current / place.file)
        key = _real_path(files, folder)
        if key in named:
            raise DiscoveryError(ErrorCode.INVALID_REQUEST, f"two named places for {folder}")
        if path.name == PYPROJECT or path.suffix[1:] not in tool.extensions:
            raise DiscoveryError(
                ErrorCode.INVALID_REQUEST, f"invalid named file for {tool.name}: {path}"
            )
        if path.name in tool.file_names and _real_path(files, path.parent) in {
            _real_path(files, base) for base in _bases(folder)
        }:
            raise DiscoveryError(
                ErrorCode.INVALID_REQUEST, f"{path} is already a place of {folder}"
            )
        named[key] = Location(path, origin="named-place")
    for location in named.values():
        if not files.is_file(location.path):
            raise DiscoveryError(
                ErrorCode.MISSING_CONFIG,
                f"no configuration file at {location.path}, named by place",
            )
    return named


def _single(tool: Tool, found: list[Location]) -> Location:
    """Select the sole configuration of an occupied folder."""
    if len(found) > 1:
        raise DiscoveryError(
            ErrorCode.COMPETING_PLACES,
            f"two places hold a configuration of {tool.name}: "
            + " and ".join(str(location.path) for location in found)
            + "; keep one",
        )
    return found[0]


def _given_root(
    tool: Tool, root: Path | None, current: Path, variables: Mapping[str, str]
) -> Path | None:
    """Return the root named by the option or by the variable, resolved against `current`."""
    if root is not None:
        return _normalize(current / root)
    variable = variables.get(tool.variable, "")
    return _normalize(current / variable) if variable else None


def _search(  # pylint: disable=too-many-arguments
    tool: Tool,
    current: Path,
    begin: Path,
    given: Path | None,
    files: FileSystem,
    *,
    places: Sequence[NamedPlace],
    override: bool,
) -> _Search:
    """Resolve the root and retain its candidates separately from the overlays."""
    named = _named_places(tool, current, places, files)
    candidates: list[Location] = []
    overlays: list[Location] = []
    if given is not None:
        identity = _real_path(files, given) if tool.stacked or named else given
        if tool.stacked:
            overlays = _overlays(tool, given, begin, files, named, real_given=identity)
        candidates = [] if override else _locations(tool, given, files, named.get(identity))
        return _Search(given, candidates, overlays)

    root: Path | None = None
    for folder in (begin, *begin.parents):
        place = named.get(_real_path(files, folder)) if named else None
        found = _locations(tool, folder, files, place)
        if not found:
            continue
        if candidates:
            overlays.append(_single(tool, candidates))
        root = folder
        candidates = found
        if not tool.stacked:
            break
        # An override can replace competing root files, but never competing overlays.
        if override and len(found) > 1:
            continue
        if _is_boundary(tool, _single(tool, found), files):
            break
    if root is not None:
        return _Search(root, candidates, overlays)
    # A fallback outside the search can only use ordinary places.
    if not override and not begin.is_relative_to(current):
        candidates = _locations(tool, current, files, None)
    return _Search(current, candidates, overlays)


def _overlays(  # pylint: disable=too-many-arguments
    tool: Tool,
    given: Path,
    begin: Path,
    files: FileSystem,
    named: Mapping[Path, Location],
    *,
    real_given: Path,
) -> list[Location]:
    """Collect configurations below a given root while checking for a crossed boundary."""
    real_begin = real_given if begin == given else _real_path(files, begin)
    if real_given not in real_begin.parents:
        return []
    overlays: list[Location] = []
    folder = begin
    for real_folder in (real_begin, *real_begin.parents):
        if real_folder == real_given:
            break
        if folder != real_folder and folder != begin and _real_path(files, folder) != real_folder:
            folder = real_folder
        found = _locations(tool, folder, files, named.get(real_folder))
        if found:
            location = _single(tool, found)
            if _is_boundary(tool, location, files):
                raise DiscoveryError(
                    ErrorCode.CROSSED_BOUNDARY,
                    f"the root {given}, given by option or by {tool.variable}, lies above the "
                    f"boundary of {tool.name} at {folder}; give that folder as the root instead",
                )
            overlays.append(location)
        folder = folder.parent
    return overlays


def _real_path(files: FileSystem, path: Path) -> Path:
    """Return the real path of `path` through the optional method `real_path` of the port."""
    resolve: Callable[[Path], Path] | None = getattr(files, "real_path", None)
    return path if resolve is None else resolve(path)


def _is_boundary(tool: Tool, location: Location, files: FileSystem) -> bool:
    """Test the sole configuration of a folder for a boundary."""
    return tool.boundary is not None and tool.boundary(location, files)


def _bases(folder: Path) -> list[Path]:
    """Return the folders of ordinary file places in search order."""
    return [folder, *(folder / subfolder for subfolder in CONFIG_FOLDERS)]


def _locations(
    tool: Tool, folder: Path, files: FileSystem, named: Location | None
) -> list[Location]:
    """Return every place of `folder` holding a configuration of the tool, in search order."""
    found = [
        Location(base / name)
        for base in _bases(folder)
        for name in tool.file_names
        if files.is_file(base / name)
    ]
    if tool.pyproject:
        table = _pyproject_table(tool, folder / PYPROJECT, files)
        if table is not None:
            found.append(Location(folder / PYPROJECT, table))
    if named is not None:
        found.append(named)
    return found


def _pyproject_table(tool: Tool, path: Path, files: FileSystem) -> Mapping[str, Any] | None:
    """Return the table `[tool.<name>]` of a `pyproject.toml`, or None when either is absent."""
    if not files.is_file(path):
        return None
    try:
        document = tomllib.loads(files.read_text(path))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise DiscoveryError(ErrorCode.INVALID_PYPROJECT, f"{path}: {error}") from error
    section = document.get("tool")
    if not isinstance(section, dict):
        return None
    table = section.get(tool.name)
    return table if isinstance(table, dict) else None


def _normalize(path: Path) -> Path:
    """Return `path` made absolute and normalized lexically, as both implementations do."""
    return Path(os.path.normpath(path.absolute()))
