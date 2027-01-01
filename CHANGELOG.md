# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/), and this project adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.2.0] - 2027-01-01

### Added

- Each configuration and stack entry gives its configured folder in `folder`. Python exposes the root configuration as a `Location`. TypeScript exposes its path, folder and origin on the outcome.
- The outcome gives the rule that selected the root in `root_origin` in Python and `rootOrigin` in TypeScript. The configuration option leaves that origin unchanged.
- The place option `places` binds a configuration file to a folder for one invocation, in Python and in TypeScript. The origin of each configuration is `place`, `named-place` or `option`.
- The stack of a stacked tool lists the configurations from the root to the start. The configuration of the root comes first when present.
- The boundary test of a stacked tool, in Python and in TypeScript: the field `boundary` of `Tool`. The search of the root stops at the nearest folder whose configuration passes the test, so a nested project resolves to the same root inside a larger workspace and in a copy of its own.
- The error code `crossed-boundary`: a root given by the option or by the variable `<NAME>_ROOT` lies above a boundary folder that holds the start.
- Conformance cases for the boundaries, with the request field `boundary`.
- The optional method of the port that returns a real path: `real_path` in Python, `realPath` in TypeScript. Both adapters of the local file system supply the method. The check of `crossed-boundary` compares the real paths of the given root and of the start, so that a root spelled through a symbolic link raises the error too. A port without the method compares the paths as spelled. Conformance cases with symbolic links use the case field `links`.

### Changed

- **Breaking.** The type `Location` now requires `folder`. The type `Discovery` requires the origin of the root and, in TypeScript, the nullable `folder` field. The Python constructors take the new fields immediately after `path` and `root`, respectively.
- **Breaking.** For a stacked tool, competing files below the root now raise `competing-places`. The configuration option replaces competing files at the root only.

### Fixed

- The discovery now raises `invalid-request` when one file configures two folders. The message names the file and both folders. The discovery compares real paths when the port supplies them.
- The boundary test skips competing files, and the Node adapter resolves symbolic links in the existing prefix of a path with a missing suffix.

## [0.1.0] - 2026-12-07

### Added

- The discovery of the root of a project and of the configuration file of a tool, in Python and in TypeScript, with the conformance cases that both implementations run.
- The declaration `hodegos.yml`, format `hodegos:configuration@1`, by which a project adds folders to the places searched.
- The option `start` of `discover`, in Python and in TypeScript: the search of the root begins in the folder named by `start`. The root option, the configuration option and the variable `<NAME>_ROOT` keep resolving against the current folder. The current folder also stays the root when the search finds none.
- The port `FileSystem` of the Python package, with its default `LocalFileSystem`, taken by `discover` as the argument `files`. A discovery reaches every path through the port.
- A second run of each conformance case, on a tree served from memory through the port.
- Each release attaches the tarball `hodegos-discovery-<version>.tgz` of the TypeScript package `@hodegos/discovery`, and stamps the version of the release in its `package.json`.

### Changed

- **Breaking:** the subfolder `config/` is a place of the configuration of a tool, searched after `.config/` and before the table of `pyproject.toml`. Therefore, a folder holding `config/<name>.<extension>` is a root of the tool, and that file competes with the other places.

### Removed

- **Breaking:** the declaration `hodegos.yml` and its format `hodegos:configuration@1`. The schema `specs/schemas/configuration.schema.json` and the error codes `invalid-declaration` and `competing-declarations` are removed with the declaration. A configuration outside the places of a folder is named by the configuration option of the tool.
- **Breaking:** the module `hodegos.declaration`. The constant `DOT_CONFIG` of `hodegos.discovery` is replaced by `CONFIG_FOLDERS`.
- **Breaking:** the TypeScript exports `DECLARATION_PLACES` and `FORMAT`. The export `DOT_CONFIG` is replaced by `CONFIG_FOLDERS`.
- **Breaking:** the runtime dependency of the Python package on PyYAML, and of the TypeScript package on `yaml`. PyYAML and `yaml` now serve the tests only.
