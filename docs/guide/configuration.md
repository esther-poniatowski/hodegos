---
tags:
  - guide
index: "[Hodegos guides](docs/guide/_index.md)"
aliases:
  - Configuration
---
# Configuration

To keep separate settings for nested projects, bind the workspace file to the workspace folder. Each nested project can then use its own configuration.

## Choose a file for the root or a folder

- Use the option `config` to select the file for the root of the command. The file replaces the root configuration even when the search selects a nested project.
- Use the option `places` to bind a file to a particular folder. Each pair names the folder and the file relative to the current folder.

A request with both options fails with `invalid-request`. The [root search](../specification.md#^root) gives the root option precedence over the environment variable and the search from the start.

## Bind a file to the workspace

The workspace root has no configuration at any of the [standard places](../specification.md#^places). The example assumes that `PROBE_ROOT` is unset. The file in `docs` adds settings for the documents in that folder.

```text
settings/main.yml
project/docs/probe.yml
project/nested/probe.yml
```

In both examples, the current folder is `project` and the start is `docs`. The calls return absolute paths. The examples below show the results relative to the parent of `project`.

```python
from pathlib import Path
from hodegos import NamedPlace, Tool, discover

found = discover(
    Tool("probe", ("yml",), stacked=True),
    start=Path("docs"),
    places=[NamedPlace(Path("."), Path("../settings/main.yml"))],
)
```

```typescript
import { discover } from "@hodegos/discovery";
import { nodeFileSystem } from "@hodegos/discovery/node";

const found = await discover(
  { name: "probe", extensions: ["yml"], stacked: true },
  {
    cwd: process.cwd(),
    start: "docs",
    places: [{ folder: ".", file: "../settings/main.yml" }],
  },
  nodeFileSystem,
);
```

The root is `project`. The stack begins with `settings/main.yml` (`named-place`) and ends with `project/docs/probe.yml` (`place`). A tool without stacking receives an empty stack. In Python, `found.configuration` is a `Location` or `None`. In TypeScript, `found.configuration` is a path or `null`, and `found.origin` gives its origin. The configuration option gives the origin `option`.

## Find the boundary of a nested project

Set the start to `nested` in the preceding call. To let the nested project set its own root, add a boundary test to the tool. This example tests for a line equal to `root = true`. The test reads the file through the adapter.

In Python, replace the `Tool` argument of `discover` with this tool.

```python
def boundary(location, files):
    return "root = true" in files.read_text(location.path).splitlines()


tool = Tool("probe", ("yml",), stacked=True, boundary=boundary)
```

In TypeScript, replace the first argument of `discover` with this tool.

```typescript
import type { Tool } from "@hodegos/discovery";

const tool: Tool = {
  name: "probe",
  extensions: ["yml"],
  stacked: true,
  boundary: async (path, files) => (await files.readText(path)).split(/\r?\n/).includes("root = true"),
};
```

| Contents of `project/nested/probe.yml` | Root | Stack in order |
| --- | --- | --- |
| `root = true` | `project/nested` | `project/nested/probe.yml` |
| No boundary mark | `project` | `settings/main.yml`, `project/nested/probe.yml` |

The boundary excludes the workspace file from the first stack. Without a boundary, the nested file adds settings to the workspace configuration.

## Diagnose a failed discovery

| Error | Check |
| --- | --- |
| `missing-config` | Check that every named file is a regular file, even for a folder outside the search. |
| `invalid-request` | Check the options, the file extension and the [restrictions on named places](../specification.md#^named-places). |
| `competing-places` | Keep one configuration for the folder served by the competing files. |
| `crossed-boundary` | Check whether the root option or the root variable selects a folder above a boundary. |
| `invalid-pyproject` | For a Python tool that reads `pyproject.toml`, check the TOML syntax. |
