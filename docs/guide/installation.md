---
tags:
  - guide
index: "[Hodegos guides](docs/guide/_index.md)"
aliases:
  - Installation
---
# Installation

Hodegos ships as the Python package `hodegos` and the TypeScript package `@hodegos/discovery`. The [release assets](https://github.com/esther-poniatowski/hodegos/releases) include both packages. Download the file for the chosen package into the working folder before running the corresponding command.

The examples in the [usage guide](usage.md) and the [configuration guide](configuration.md) require Hodegos 0.2.0 or later. A source checkout with the same features also works.

## Python

Python 3.12 or later is required. In the environment of the project, install the wheel from the chosen release.

```sh
python -m pip install ./hodegos-*.whl
```

For a source checkout, run `python -m pip install -e .` from the repository root. The command `python -c "from hodegos import discover"` checks the import.

## TypeScript

For a project running on Node, use Node 22 or later. Install the tarball from the chosen release in the project that uses the package.

```sh
npm install ./hodegos-discovery-*.tgz
```

For a source checkout, run `npm ci` and then `npm pack` in `packages/discovery`. The pack command builds the package and prints the name of the tarball. From the project that uses the package, run `npm install` with the path to that tarball.

The main entry exports `discover`. The Node adapter has its own entry, `@hodegos/discovery/node`.
