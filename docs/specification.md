---
tags: []
index: "[Hodegos documentation](docs/_index.md)"
aliases:
  - Discovery specification
---
# Discovery specification

> [!QUESTION] Goal: which root does a command of a tool take, and which configuration file does it read?

Both implementations of Hodegos follow this specification, and run its [conformance cases](../specs/cases/discovery.yml). A case states the expected outcome of one request, and an error is stated by its code. The [discovery contract](adr/discovery-contract.md) records why each rule holds.

## The convention of a tool

A tool fixes three values once, in its own code, and a stacked tool fixes a fourth value. ^tool

- **Name.** The name holds lowercase letters and digits, with words joined by single hyphens, such as `anagraphe` or `probe-tool`. The configuration file is named `<name>.<extension>`, and the variable of the root is `<NAME>_ROOT`, with each hyphen written as an underscore.
- **Extensions.** The tool admits at least one extension, written without its dot, such as `yml` or `toml`. Hodegos fixes no default extension.
- **Stacking.** A tool that stacks one configuration file per folder, such as Ktisma, is declared stacked.
- **Boundary.** A stacked tool optionally gives a boundary test. The test receives a configuration found by the search, together with the port of the files. The test answers whether that configuration opens a workspace of its own. The test reads the file through the port, so Hodegos parses no file of the tool.

A Python tool also declares whether the table `[tool.<name>]` of `pyproject.toml` is a place of its configuration. The TypeScript implementation does not read `pyproject.toml`, since `pyproject.toml` configures Python tools only.

A name or an extension of another form is an `invalid-request`, and so is a boundary test given by a tool that is not stacked.

## The places of a folder

A place is a position in the search for a configuration. The tool fixes the ordinary places of each folder. The discovery checks them in this order: ^places

1. the file `<name>.<extension>` in the folder;
2. the same file in the subfolder `.config/`;
3. the same file in the subfolder `config/`;
4. the table `[tool.<name>]` of `pyproject.toml`, for a Python tool that reads it.

Two places holding a configuration are an error, so the order fixes only the order of the places named by that error. A file place holds a configuration when its path names a regular file, and a folder bearing the name of the file holds none. Therefore, a subfolder `config/` holding only the files of other tools holds no configuration of the tool. The table of `pyproject.toml` holds a configuration when `pyproject.toml` holds the table. A `pyproject.toml` that does not parse is an `invalid-pyproject`.

A configuration outside those places may be named by either of two options. The configuration option selects a file for the root. The place option binds a file to a folder. ^other-folders

## Named places

A named place is an additional position in the search for a configuration. The place option declares each named place by a pair of paths. The pair binds a folder to a file. Both paths resolve against the current folder. No variable of the environment gives a named place. ^named-places

The discovery checks the named place after the ordinary places of its folder. The search and the check of `crossed-boundary` include named places. The discovery matches the folder by its real path when the port supplies one, and by its lexical path otherwise. The named file keeps its lexical path.

The fallback to the current folder reads only ordinary places when the start lies outside that folder. Then, a named place of the current folder contributes no configuration.

Each named file must be a regular file. If its path names no regular file, the discovery stops with `missing-config` even outside the search. A valid named place outside the search configures no root. Such a place raises no error.

Within one discovery, a file can configure only one folder. The discovery compares files by their real paths when the port supplies them, and by their lexical paths otherwise. The discovery compares the folders by their lexical paths. The discovery stops with `invalid-request` when it assigns one file to two folders. The message names the file and both folders. The rule covers the search, the check of `crossed-boundary` and the stack. A named file can lie at a place of a folder outside the search.

The discovery checks the named places before the search. At each visited folder, the discovery checks for competing places first. Then, the discovery checks whether the sole file already configures another folder. The boundary test follows both checks. The configuration option replaces competing places of the root. After the search, the discovery checks the option file against the overlays.

The request fails with `invalid-request` under any of these conditions:

- The same folder has two named places.
- The named file lies at an ordinary place of its folder.
- The named file has no extension admitted by the tool.
- The named file is called `pyproject.toml`.

## The root

The root of a command is the first answer of: ^root

1. the root option, resolved against the current folder;
2. the variable `<NAME>_ROOT`, resolved against the current folder, when it is set and not empty;
3. the folder found by the search from the start, including named places;
4. the current folder.

The start of the search is the current folder by default. The start may be another folder, such as the folder of a source file. A relative start resolves against the current folder. The start sets the lower end of the search and of the stack. The options and the root variable keep the current folder as their base. ^start

The search of step 3 runs upward from the start.

- **3a.** For a tool without stacking, the search takes the nearest folder holding a configuration.
- **3b.** For a stacked tool, the search takes the nearest boundary.
- **3c.** When a stacked tool meets no boundary, the search takes the outermost folder holding a configuration.

The outcome gives the origin of the root. The configuration option can replace the root file. The origin of the root stays the same.

- `root-option` names the root option of step 1.
- `root-variable` names the variable of step 2.
- `nearest-folder` names the folder of step 3a.
- `boundary-folder` names the folder of step 3b.
- `outermost-folder` names the folder of step 3c.
- `current-folder` names the current folder of step 4 when the search finds no configuration.

For a Python tool that reads `pyproject.toml`, the search reads the `pyproject.toml` of each folder searched. Therefore, an invalid `pyproject.toml` met by the search stops the search with its error.

The boundary test receives a configuration only when its folder has a single place holding one. A folder is a boundary when that configuration passes the test. The test receives the named file as a configuration of that folder when the folder has a named place. ^boundary

A boundary folder is the root of every start inside it. Therefore, a nested project resolves to the same root inside a larger workspace and in a copy of its own. The files of the tool above the boundary belong to another workspace.

A root named by the root option or by the variable does not cross a boundary. When the named root holds the start, and a boundary folder lies between the start and the named root, the discovery stops with the error `crossed-boundary`. The search of that check begins at the start, and stops below the named root. The check includes each named place on that path. The discovery accepts a named root that is itself the boundary folder, and a named root that does not hold the start. The named root holds the start when its folder on disk holds the folder of the start. Therefore, the check compares the real paths of both folders, with their symbolic links resolved, when the port supplies them. A root spelled through a symbolic link then holds every start that its folder holds. The outcome keeps the path as spelled. The boundary test reads the configurations at the places of each folder, so the file of the configuration option takes no part in it. ^crossed-boundary

## The configuration

The configuration of a command is: ^configuration

1. the file named by the configuration option, resolved against the current folder; an option naming no file is a `missing-config`;
2. otherwise, the single place of the root holding a configuration; two places holding one are `competing-places`.

The configuration option and the place option are exclusive. A request with both options fails with `invalid-request`.

When no place holds a configuration, the outcome names none. Then, the tool decides whether to run on its defaults or to stop. For the table of `pyproject.toml`, the outcome carries the content of the table. For any other place, the tool parses the file itself.

## The outcome

The outcome gives the root and its configuration, if present. Each configuration names its folder and the origin of its file. ^origin

- The origin `place` identifies an ordinary place of a folder. The configuration serves that folder, including when the file lies in `.config/` or `config/`.
- The origin `named-place` identifies the named place that supplied the file. The file configures the named folder. When a link gives that folder another path, the outcome gives the path of the visited folder.
- The origin `option` names the file selected by the configuration option. The configuration serves the root.

The stack lists the configurations from the root to the start, in that order. Each entry gives the folder for its configuration. Each folder contributes its configuration if present. The configuration of the outcome comes first when present. The first entry is the file named by the configuration option when the command gives that option. ^stack

When the root does not hold the start, the stack contains only the configuration of the outcome, if present. Two places holding a configuration in one folder of the stack are `competing-places`. The configuration option replaces even competing places of the root. Competing places below the root remain an error.

The stack is empty for a tool without stacking. The configuration of the outcome still names its folder. For a stacked tool, the stack comes from the search of the root. The search runs upward from the start to a given root when that root holds the start. The search must visit each folder only once.

## The files

Each implementation reads files through a port that answers two questions: whether a path names a regular file, and which text a file holds, decoded as UTF-8. ^files

The port may also return the real path of a file or folder. The discovery compares real paths in three cases.

- The check of [`^crossed-boundary`](#^crossed-boundary) compares the given root with the start.
- The search compares the named folder with each visited folder.
- The rule of one folder per file compares the files of two folders.

Both local adapters resolve the existing prefix of a path and keep any missing suffix. A port without the method compares paths as spelled.

A path that cannot be reached names no regular file. A discovery reaches every path through the port. The discovery checks every named file before the search. The port also checks each ordinary file place and the file named by the configuration option. The discovery reads the text of `pyproject.toml` only. Therefore, a tool can read a configuration inside a state served from memory or from Git, without copying the state to disk.

- **Python.** `discover` takes the port as its optional argument `files`, and reads the local file system by default.
- **TypeScript.** `discover` takes the port as its third argument. The entry `@hodegos/discovery/node` supplies the adapter of Node, and a plugin of Obsidian supplies an adapter of its vault.

Only `pyproject.toml` needs the text of a file, so the TypeScript implementation never asks its port for a text. The TypeScript port keeps that question anyway, so that both ports have one shape. Each implementation runs the conformance cases twice: on the local file system, and on a tree served from memory through the port.

## Paths

Every path of an outcome is absolute and normalized lexically. The normalization drops the empty and `.` segments, and each `..` segment removes the segment before it. Both implementations leave symbolic links unresolved, so that they name the same folders. ^paths

## Versions

The contract of Hodegos consists of the places, the rules of the root and of the configuration, the codes of the errors, and the public interface of each package. The conformance cases state the rules of that contract. A breaking change alters the expected outcome of a case, or removes or changes incompatibly a member of a public interface. The changelog records each breaking change. ^versions
