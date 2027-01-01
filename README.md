# hodegos

![Maintenance](https://img.shields.io/maintenance/yes/2026)
[![Python](https://img.shields.io/badge/python-%E2%89%A53.12-blue)](https://www.python.org/)
[![License: GPL](https://img.shields.io/badge/License-GPL--3.0-yellow.svg)](https://opensource.org/licenses/GPL-3.0)

Finds the root of a project and the configuration file of a tool, in Python and in TypeScript.

---

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Quick Start](#quick-start)
- [Documentation](#documentation)
- [Contributing](#contributing)
- [Acknowledgments](#acknowledgments)
- [License](#license)

## Overview

A tool may run outside the folder of its input document. Hodegos lets Python and TypeScript tools find the project root and configuration from the document's folder. A nested project can keep its own settings within a larger workspace.

## Features

- Find a configuration from the folder of a source file.
- Keep a workspace configuration in a separate folder.
- Find shared settings and local overrides in the order the tool reads them.

## Quick Start

Put `probe.yml` in the project folder and run this example from a subfolder. Leave `PROBE_ROOT` unset and keep `probe.yml` as the only configuration on the search path.

```python
from hodegos import Tool, discover

found = discover(Tool("probe", ("yml",)))
print(found.root)
print(found.configuration.path if found.configuration else None)
```

The first line will give the project folder. The second will give the path to `probe.yml`.

## Documentation

| Guide | Content |
| ----- | ------- |
| [Installation](docs/guide/installation.md) | Set up the Python or TypeScript package |
| [Usage](docs/guide/usage.md) | Find the configuration for a document |
| [Configuration](docs/guide/configuration.md) | Choose files for a workspace and its nested projects |

The [documentation index](docs/_index.md) also links to the specification and the design decisions. Hodegos is in pre-alpha. The [conformance cases](specs/cases/discovery.yml) cover both packages.

---

## Contributing

Contributions follow the [contribution guidelines](CONTRIBUTING.md).

---

## Acknowledgments

The [citation metadata](CITATION.cff) identifies the author and the version to cite.

---

## License

This project is licensed under the terms of the [GNU General Public License v3.0](LICENSE).
