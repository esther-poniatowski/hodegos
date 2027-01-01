"""
Run the conformance cases of `specs/cases/discovery.yml` against the Python implementation.

Each case runs twice. The first run reads a temporary folder through the default local file
system. The second run serves the tree from memory through the port `FileSystem`, below a top absent
from the disk.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable
from unittest.mock import call, patch

import pytest
import yaml

from hodegos import (
    Discovery,
    DiscoveryError,
    ErrorCode,
    FileSystem,
    LocalFileSystem,
    Location,
    NamedPlace,
    Tool,
    discover,
)

CASES_FILE = Path(__file__).resolve().parents[1] / "specs" / "cases" / "discovery.yml"
DOCUMENT: dict[str, Any] = yaml.safe_load(CASES_FILE.read_text(encoding="utf-8"))
DEFAULT_REQUEST: dict[str, Any] = DOCUMENT["defaults"]["request"]
CASES: list[dict[str, Any]] = DOCUMENT["cases"]

MEMORY_TOP = Path("/hodegos-memory-top")
"""Top of the trees served from memory, a folder absent from the disk."""


class MemoryFileSystem:
    """Adapter of the port `FileSystem` serving the files of a tree held in memory.

    `links` maps the path of each symbolic link to the path of its target folder.
    """

    def __init__(self, files: dict[Path, str], links: dict[Path, Path]) -> None:
        self.files = files
        self.links = links

    def is_file(self, path: Path) -> bool:
        """Return whether the tree holds a file at `path`."""
        return self.real_path(path) in self.files

    def read_text(self, path: Path) -> str:
        """Return the content of the file at `path`, or raise as a missing file does."""
        real = self.real_path(path)
        if real not in self.files:
            raise FileNotFoundError(path)
        return self.files[real]

    def real_path(self, path: Path) -> Path:
        """Return `path` with a link of the tree replaced by its target."""
        for link, target in self.links.items():
            if path == link or link in path.parents:
                return target / path.relative_to(link)
        return path


class LexicalFileSystem:
    """Expose the two required operations of a port without its optional real-path method."""

    def __init__(self, files: FileSystem) -> None:
        self.files = files

    def is_file(self, path: Path) -> bool:
        """Check the file through the underlying port."""
        return self.files.is_file(path)

    def read_text(self, path: Path) -> str:
        """Read the file through the underlying port."""
        return self.files.read_text(path)


def _build(top: Path, tree: dict[str, str]) -> None:
    """Write each file of the tree below the top."""
    for relative, content in tree.items():
        path = top / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


def _relative(top: Path, path: Path) -> str:
    """Return a path of the outcome relative to the top, as the cases write it."""
    return path.relative_to(top).as_posix()


def _optional_path(value: str | None) -> Path | None:
    """Return the path of an optional value of the request."""
    return None if value is None else Path(value)


def _boundary(
    marker: str | None, *, forbidden: bool
) -> Callable[[Location, FileSystem], bool] | None:
    """Return the boundary test of a case: the file of a configuration contains `marker`."""
    if marker is None:
        return None

    def test(location: Location, files: FileSystem) -> bool:
        if forbidden:
            pytest.fail(f"unexpected boundary test of {location.path}")
        return marker in files.read_text(location.path)

    return test


@pytest.mark.parametrize("reader", ["local", "memory"])
@pytest.mark.parametrize("case", CASES, ids=[case["name"] for case in CASES])
def test_case(case: dict[str, Any], reader: str, tmp_path: Path) -> None:
    """The outcome of the request equals the expected outcome of the case, for each reader."""
    request = {**DEFAULT_REQUEST, **case.get("request", {})}
    expect = case["expect"]
    files: FileSystem | None
    if reader == "local":
        top = tmp_path.resolve()
        _build(top, case["tree"])
        (top / request["cwd"]).mkdir(parents=True, exist_ok=True)
        for link, target in case.get("links", {}).items():
            (top / link).symlink_to(top / target, target_is_directory=True)
        files = None
    else:
        top = MEMORY_TOP
        assert not top.exists()
        files = MemoryFileSystem(
            {top / relative: content for relative, content in case["tree"].items()},
            {top / link: top / target for link, target in case.get("links", {}).items()},
        )

    if case.get("lexical"):
        files = LexicalFileSystem(files if files is not None else LocalFileSystem())

    def run() -> Discovery:
        tool = Tool(
            request["tool"],
            tuple(request["extensions"]),
            pyproject=request["pyproject"],
            stacked=request["stacked"],
            boundary=_boundary(request["boundary"], forbidden=case.get("no_boundary_call", False)),
        )
        return discover(
            tool,
            root=_optional_path(request["root"]),
            config=_optional_path(request["config"]),
            places=[
                NamedPlace(Path(place["folder"]), Path(place["file"]))
                for place in request["places"]
            ],
            start=_optional_path(request["start"]),
            cwd=top / request["cwd"],
            environ=request["environ"],
            files=files,
        )

    if "error" in expect:
        with pytest.raises(DiscoveryError) as caught:
            run()
        assert caught.value.code.value == expect["error"]
        for path in expect.get("paths", []):
            assert json.dumps(str(top / path), ensure_ascii=False) in str(caught.value)
        return
    outcome = run()
    configuration = outcome.configuration
    if request["stacked"] and configuration is not None:
        assert outcome.stack[0] == configuration
    assert {
        "root": _relative(top, outcome.root),
        "root_origin": outcome.root_origin,
        "folder": None if configuration is None else _relative(top, configuration.folder),
        "configuration": None if configuration is None else _relative(top, configuration.path),
        "table": None if configuration is None else configuration.table,
        "origin": None if configuration is None else configuration.origin,
        "stack": [
            {
                "path": _relative(top, entry.path),
                "folder": _relative(top, entry.folder),
                "origin": entry.origin,
            }
            for entry in outcome.stack
        ],
    } == expect


def test_given_root_reads_each_folder_once(tmp_path: Path) -> None:
    """The given root and its overlay each need one identity and one set of file probes."""
    top = tmp_path.resolve()
    _build(top, {"project/probe.yml": "", "project/sub/probe.yml": "", "other.yml": ""})
    root = top / "project"
    files = LocalFileSystem()
    with (
        patch.object(files, "real_path", wraps=files.real_path) as real_path,
        patch.object(files, "is_file", wraps=files.is_file) as is_file,
    ):
        result = discover(
            Tool("probe", ("yml",), stacked=True),
            cwd=root,
            root=Path("."),
            start=Path("sub"),
            places=[NamedPlace(Path("../other"), Path("../other.yml"))],
            files=files,
        )
    assert [entry.path for entry in result.stack] == [root / "probe.yml", root / "sub/probe.yml"]
    for folder in (root, root / "sub"):
        assert real_path.call_args_list.count(call(folder)) == 1
        for base in (folder, folder / ".config", folder / "config"):
            assert is_file.call_args_list.count(call(base / "probe.yml")) == 1


def test_every_error_code_has_a_case() -> None:
    """Each kind of failure is exercised by at least one case, so that no code goes untested."""
    expected = {case["expect"]["error"] for case in CASES if "error" in case["expect"]}
    assert expected == {code.value for code in ErrorCode}
