// Adapter of the file system of Node, the only module of the package that imports Node.

import { readFile, realpath, stat } from "node:fs/promises";

import type { FileSystem } from "./file-system.js";
import { join, resolvePath } from "./paths.js";

/** File system of the local host, read through Node. */
export const nodeFileSystem: FileSystem = {
  async isFile(path: string): Promise<boolean> {
    try {
      return (await stat(path)).isFile();
    } catch {
      return false;
    }
  },
  async readText(path: string): Promise<string> {
    return readFile(path, "utf8");
  },
  async realPath(path: string): Promise<string> {
    // Resolve the longest existing prefix, as the Python adapter does.
    let prefix = path;
    const suffix: string[] = [];
    while (true) {
      try {
        const resolved = await realpath(prefix);
        return suffix.reduceRight(join, resolved);
      } catch (error) {
        const missing = error instanceof Error && "code" in error && error.code === "ENOENT";
        if (prefix === "/" || !missing) return path;
        suffix.push(prefix.slice(prefix.lastIndexOf("/") + 1));
        prefix = resolvePath(prefix, "..");
      }
    }
  },
};
