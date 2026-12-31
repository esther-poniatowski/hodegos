// Discovery of the root of a project and of the configuration of a tool, as the specification of
// Hodegos states it and as the Python implementation performs it, without the table of
// `pyproject.toml`.

import { DiscoveryError } from "./errors.js";
import type { FileSystem } from "./file-system.js";
import { join, normalize, resolvePath, selfAndParents } from "./paths.js";
import { checkTool, fileNames, rootVariable, type Tool } from "./tool.js";

/** Subfolders holding the file of a tool, searched after the folder itself and in this order. */
export const CONFIG_FOLDERS: readonly string[] = [".config", "config"];

/** The values of one invocation of a tool. */
export interface Invocation {
  /** Current folder, absolute. */
  readonly cwd: string;
  /**
   * Folder where the search of the root begins, relative to the current folder, such as the folder
   * of a source file; the current folder by default. The start changes the search only: the root
   * option, the configuration option and the variable keep resolving against the current folder.
   * The current folder also stays the root when the search finds none.
   */
  readonly start?: string | null;
  /** Value of the root option, relative to the current folder. */
  readonly root?: string | null;
  /** Value of the configuration option, relative to the current folder. */
  readonly config?: string | null;
  /** Environment variables; none by default. */
  readonly environ?: Readonly<Record<string, string | undefined>>;
}

/** Root of a command and the file of the configuration that it reads, or null without one. */
export interface Discovery {
  readonly root: string;
  readonly configuration: string | null;
}

/**
 * Resolve the root of a command and locate the configuration of the tool.
 *
 * The root is the first answer of: the root option; the variable `<NAME>_ROOT` when set and not
 * empty; the nearest folder, from the start upward, holding a configuration in one of its places,
 * or, for a stacked tool, the nearest folder whose file passes the boundary test of the tool, else
 * the outermost folder holding a configuration; the current folder. For a tool with a boundary
 * test, a given root above a boundary folder that holds the start is a `crossed-boundary`. The
 * configuration is the
 * file named by the configuration option, else the single place of the root holding one. The places
 * of a folder are the file `<name>.<extension>`, the same file in `.config/`, and the same file in
 * `config/`. Every file is read through `files`.
 */
export async function discover(
  tool: Tool,
  invocation: Invocation,
  files: FileSystem,
): Promise<Discovery> {
  checkTool(tool);
  const current = normalize(invocation.cwd);
  const root = await resolveRoot(tool, invocation, current, files);
  const config = invocation.config;
  if (config !== undefined && config !== null) {
    const given = resolvePath(current, config);
    if (!(await files.isFile(given))) {
      throw new DiscoveryError(
        "missing-config",
        `no configuration file at ${given}, named by option`,
      );
    }
    return { root, configuration: given };
  }
  const found = await locations(tool, root, files);
  if (found.length > 1) {
    throw new DiscoveryError(
      "competing-places",
      `two places hold a configuration of ${tool.name}: ${found.join(" and ")}; keep one`,
    );
  }
  return { root, configuration: found[0] ?? null };
}

async function resolveRoot(
  tool: Tool,
  invocation: Invocation,
  current: string,
  files: FileSystem,
): Promise<string> {
  const start = invocation.start;
  const begin = start === undefined || start === null ? current : resolvePath(current, start);
  const option = invocation.root;
  const variable = invocation.environ?.[rootVariable(tool)] ?? "";
  const given =
    option !== undefined && option !== null
      ? resolvePath(current, option)
      : variable !== ""
        ? resolvePath(current, variable)
        : null;
  if (given !== null) {
    if (tool.boundary !== undefined) await checkGivenRoot(tool, given, begin, files);
    return given;
  }
  let outermost: string | null = null;
  for (const folder of selfAndParents(begin)) {
    const found = await locations(tool, folder, files);
    if (found.length > 0) {
      if (tool.stacked !== true || (await isBoundary(tool, found, files))) return folder;
      outermost = folder;
    }
  }
  return outermost ?? current;
}

/**
 * Stop when a boundary folder lies between `begin` and a given root strictly above it. The test
 * compares the real paths of both folders when the port supplies them, so that a root spelled
 * through a symbolic link holds the start that its folder holds on disk.
 */
async function checkGivenRoot(
  tool: Tool,
  given: string,
  begin: string,
  files: FileSystem,
): Promise<void> {
  const realGiven = await realPathOf(files, given);
  const folders = selfAndParents(await realPathOf(files, begin));
  if (!folders.includes(realGiven)) return;
  for (const folder of folders) {
    if (folder === realGiven) return;
    if (await isBoundary(tool, await locations(tool, folder, files), files)) {
      throw new DiscoveryError(
        "crossed-boundary",
        `the root ${given}, given by option or by ${rootVariable(tool)}, lies above the boundary of ${tool.name} at ${folder}; give that folder as the root instead`,
      );
    }
  }
}

/** Return the real path of `path` through the optional method `realPath` of the port. */
async function realPathOf(files: FileSystem, path: string): Promise<string> {
  return files.realPath === undefined ? path : files.realPath(path);
}

/** Return whether a file among `found` passes the boundary test of the tool. */
async function isBoundary(tool: Tool, found: string[], files: FileSystem): Promise<boolean> {
  const test = tool.boundary;
  if (test === undefined) return false;
  for (const path of found) {
    if (await test(path, files)) return true;
  }
  return false;
}

async function locations(tool: Tool, folder: string, files: FileSystem): Promise<string[]> {
  const bases = [folder, ...CONFIG_FOLDERS.map((subfolder) => join(folder, subfolder))];
  const found: string[] = [];
  for (const base of bases) {
    for (const name of fileNames(tool)) {
      const path = join(base, name);
      if (await files.isFile(path)) found.push(path);
    }
  }
  return found;
}
