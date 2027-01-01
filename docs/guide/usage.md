---
tags:
  - guide
index: "[Hodegos guides](docs/guide/_index.md)"
aliases:
  - Usage
---
# Usage

To find the configuration for a document, start the search in its folder. In this example, the current folder is `project`. The document is `project/docs/a.md` and the configuration is `project/config/probe.yml`.

## Find the configuration of a document

The tool `probe` accepts the extension `yml`. Leave `PROBE_ROOT` unset. Keep `project/config/probe.yml` as the only configuration on the search path. Both calls start in `docs` and give the absolute paths of `project` and `project/config/probe.yml`.

### Python

```python
from pathlib import Path
from hodegos import Tool, discover

source = Path("docs/a.md")
found = discover(Tool("probe", ("yml",)), start=source.parent)
print(found.root, found.root_origin)
if found.configuration is not None:
    print(found.configuration.path, found.configuration.folder, found.configuration.origin)
```

The Python tool may also declare `pyproject=True` to read the table `[tool.probe]` in `pyproject.toml`. When that table supplies the configuration, `found.configuration.table` holds its contents.

### TypeScript

```typescript
import { discover } from "@hodegos/discovery";
import { nodeFileSystem } from "@hodegos/discovery/node";

const found = await discover(
  { name: "probe", extensions: ["yml"] },
  { cwd: process.cwd(), start: "docs", environ: process.env },
  nodeFileSystem,
);
console.log(found.root, found.rootOrigin);
if (found.configuration !== null) {
  console.log(found.configuration, found.folder, found.origin);
}
```

Both calls report `nearest-folder` for the root and `place` for the file. The file lies in `project/config/` and configures `project`. The [root rule](../specification.md#^root) lists the six origins of the root.

The TypeScript call passes the current folder explicitly. The field `environ` supplies the environment variables, including `PROBE_ROOT` when set.

## Read a project from memory or Git

To search a snapshot, supply a file adapter that accepts absolute paths. The file test must return true only for regular files in the snapshot. The text reader must return the file contents as UTF-8.

- In Python, pass the adapter as `files` and the current folder of the snapshot as `cwd`. The methods are `is_file` and `read_text`.
- In TypeScript, pass the adapter as the third argument of `discover`. The methods are `isFile` and `readText` and return promises.

To resolve symbolic links, the adapter may also supply `real_path` in Python or `realPath` in TypeScript. The [file port](../specification.md#^files) specifies the three comparisons that use real paths.
