"""
Discovery of the root of a project and of the configuration of a tool.

Classes
-------
NamedPlace
    Declaration of a named place by a folder and its configuration file.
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

import json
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
    Declaration of a named place by a folder and its configuration file.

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
    folder : Path
        Folder configured by the file, as visited by the discovery.
    table : Mapping[str, Any] | None
        Content of the table `[tool.<name>]` when `path` is a `pyproject.toml`, else None: the tool
        parses any other file itself.
    origin : str
        Source of the file: `place`, `named-place` or `option`.
    """

    path: Path
    folder: Path
    table: Mapping[str, Any] | None = field(default=None)
    origin: Literal["place", "named-place", "option"] = "place"


RootOrigin = Literal[
    "root-option",
    "root-variable",
    "boundary-folder",
    "outermost-folder",
    "nearest-folder",
    "current-folder",
]


@dataclass(frozen=True)
class Discovery:
    """
    Root of a command and the configuration that it reads.

    Attributes
    ----------
    root : Path
        Absolute root of the command.
    root_origin : str
        Rule that selected the root, independently of the configuration option.
    configuration : Location | None
        Configuration of the tool, or None when no place holds one; the tool then decides whether
        to run on its defaults or to stop.
    stack : tuple[Location, ...]
        Configurations from the root to the start, in that order. Empty without stacking.
    """

    root: Path
    root_origin: RootOrigin
    configuration: Location | None
    stack: tuple[Location, ...] = ()


@dataclass
class _Places:
    """Named bindings and the folders of files visited in one discovery."""

    named: Mapping[Path, Path]
    override: bool
    owners: dict[Path, Path] = field(default_factory=dict)


@dataclass(frozen=True)
class _Search:
    """Root candidates and the configurations below it, collected from the start upward."""

    root: Path
    root_origin: RootOrigin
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
        Named places declared by folder and file pairs, exclusive with the configuration option.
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
        With the code `invalid-request` for invalid bindings, both options or a file configuring
        two folders, `missing-config` for an absent file of either option, `competing-places` for
        competing configurations of one folder, `invalid-pyproject` for a file that does not
        parse, and `crossed-boundary`
        when a given root lies above a boundary folder that holds the start.
    """
    if config is not None and places:
        raise DiscoveryError(ErrorCode.INVALID_REQUEST, "give either config or places")
    current = _normalize(cwd if cwd is not None else Path.cwd())
    reader = LocalFileSystem() if files is None else files
    begin = current if start is None else _normalize(current / start)
    bindings = _Places(_named_places(tool, current, places, reader), override=config is not None)
    given = _given_root(tool, root, current, os.environ if environ is None else environ)
    if given is None:
        search = _search(tool, current, begin, reader, bindings)
    else:
        search = _given_search(tool, begin, given, reader, bindings)
    configuration = None
    if config is not None:
        configuration = _option(_normalize(current / config), search.root, reader)
        _claim(configuration, reader, bindings.owners)
    elif search.candidates:
        configuration = _single(tool, search.candidates)
    return Discovery(
        search.root, search.root_origin, configuration, _stack(tool, configuration, search.overlays)
    )


def _option(path: Path, root: Path, files: FileSystem) -> Location:
    """Return the configuration named by the configuration option."""
    if not files.is_file(path):
        raise DiscoveryError(
            ErrorCode.MISSING_CONFIG, f"no configuration file at {path}, named by option"
        )
    return Location(path, root, origin="option")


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
) -> dict[Path, Path]:
    """Validate every binding before the search and index it by the identity of its folder."""
    named: dict[Path, Path] = {}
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
        named[key] = path
    for path in named.values():
        if not files.is_file(path):
            raise DiscoveryError(
                ErrorCode.MISSING_CONFIG,
                f"no configuration file at {path}, named by place",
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
) -> tuple[Path, RootOrigin] | None:
    """Return the given root and the source of its value."""
    if root is not None:
        return _normalize(current / root), "root-option"
    variable = variables.get(tool.variable, "")
    return (_normalize(current / variable), "root-variable") if variable else None


def _given_search(
    tool: Tool,
    begin: Path,
    given: tuple[Path, RootOrigin],
    files: FileSystem,
    places: _Places,
) -> _Search:
    """Check the path to a given root and retain its overlays."""
    root, origin = given
    identity = _real_path(files, root) if tool.stacked or places.named else root
    overlays = (
        _overlays(tool, root, begin, files, places, real_given=identity) if tool.stacked else []
    )
    candidates = [] if places.override else _locations(tool, root, files, places, identity)
    return _Search(root, origin, candidates, overlays)


def _search(
    tool: Tool,
    current: Path,
    begin: Path,
    files: FileSystem,
    places: _Places,
) -> _Search:
    """Resolve the root and retain its candidates separately from the overlays."""
    candidates: list[Location] = []
    overlays: list[Location] = []
    root: Path | None = None
    origin: RootOrigin = "outermost-folder" if tool.stacked else "nearest-folder"
    for folder in (begin, *begin.parents):
        identity = _real_path(files, folder) if places.named else folder
        found = _locations(tool, folder, files, places, identity)
        if not found:
            continue
        if candidates:
            overlays.append(_single(tool, candidates))
        root = folder
        candidates = found
        if not tool.stacked:
            break
        # An override can replace competing root files, but never competing overlays.
        if places.override and len(found) > 1:
            continue
        if _is_boundary(tool, _single(tool, found), files):
            origin = "boundary-folder"
            break
    if root is not None:
        return _Search(root, origin, candidates, overlays)
    # A fallback outside the search can only use ordinary places.
    if not places.override and not begin.is_relative_to(current):
        candidates = _locations(tool, current, files, places, None)
    return _Search(current, "current-folder", candidates, overlays)


def _overlays(  # pylint: disable=too-many-arguments
    tool: Tool,
    given: Path,
    begin: Path,
    files: FileSystem,
    places: _Places,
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
        found = _locations(tool, folder, files, places, real_folder)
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
    tool: Tool, folder: Path, files: FileSystem, places: _Places, identity: Path | None
) -> list[Location]:
    """Return every place of `folder` holding a configuration of the tool, in search order."""
    found = [
        Location(base / name, folder)
        for base in _bases(folder)
        for name in tool.file_names
        if files.is_file(base / name)
    ]
    if tool.pyproject:
        table = _pyproject_table(tool, folder / PYPROJECT, files)
        if table is not None:
            found.append(Location(folder / PYPROJECT, folder, table))
    named = places.named.get(identity) if identity is not None else None
    if named is not None:
        found.append(Location(named, folder, origin="named-place"))
    if len(found) == 1:
        _claim(found[0], files, places.owners)
    return found


def _claim(location: Location, files: FileSystem, owners: dict[Path, Path]) -> None:
    """Check that the file configures only one folder in this discovery."""
    path = _real_path(files, location.path)
    owner = owners.setdefault(path, location.folder)
    if owner != location.folder:
        file, first, second = (
            json.dumps(str(value), ensure_ascii=False) for value in (path, owner, location.folder)
        )
        raise DiscoveryError(
            ErrorCode.INVALID_REQUEST,
            f"the file {file} configures both {first} and {second}",
        )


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
