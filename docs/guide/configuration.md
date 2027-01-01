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
- Use the option `places` to declare a named place for a folder. Each pair binds a folder to a file. Both paths resolve against the current folder. The search checks the named place after the ordinary places of that folder.

A request with both options fails with `invalid-request`. The [root search](../specification.md#^root) gives the root option precedence over the environment variable and the search from the start.

## Bind a file to the workspace

The workspace root has no configuration at any of the [ordinary places](../specification.md#^places). The example assumes that `PROBE_ROOT` is unset. The file in `docs` adds settings for the documents in that folder.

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

The root is `project`. The search reaches no boundary. The origin of the root is `outermost-folder`. The first entry of the stack is `settings/main.yml` (`named-place`). The workspace file configures `project`. The last entry is `project/docs/probe.yml` (`place`). The overlay configures `project/docs`. Each entry gives its folder in `folder`. A tool without stacking receives an empty stack.

- In Python, `found.root_origin` gives the origin of the root. The field `found.configuration` holds a `Location` or `None`. The fields `path`, `folder` and `origin` give the file, its folder and the origin of the file.
- In TypeScript, `found.rootOrigin` gives the origin of the root. The fields `found.configuration`, `found.folder` and `found.origin` give the file, its folder and the origin of the file. All three are `null` without a configuration.

The configuration option gives the origin `option` to the file and leaves the origin of the root unchanged.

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

| Contents of `project/nested/probe.yml` | Root | Origin of the root | Stack in order |
| --- | --- | --- | --- |
| `root = true` | `project/nested` | `boundary-folder` | `project/nested/probe.yml` |
| No boundary mark | `project` | `outermost-folder` | `settings/main.yml`, `project/nested/probe.yml` |

The boundary excludes the workspace file from the first stack. Without a boundary, the nested file adds settings to the workspace configuration.

## Diagnose a failed discovery

| Error | Check |
| --- | --- |
| `missing-config` | Check that every named file is a regular file, even for a folder outside the search. |
| `invalid-request` | Check whether one file configures two visited folders. Check the options, the file suffix and the [restrictions on named places](../specification.md#^named-places). |
| `competing-places` | Keep one configuration for the folder served by the competing files. |
| `crossed-boundary` | Check whether the root option or the root variable selects a folder above a boundary. |
| `invalid-pyproject` | For a Python tool that reads `pyproject.toml`, check the TOML syntax. |
