// Discovery of the root of a project and of the configuration of a tool, as the specification of
// Hodegos states it and as the Python implementation performs it, without the table of
// `pyproject.toml`.

import { DiscoveryError } from "./errors.js";
import type { FileSystem } from "./file-system.js";
import { join, normalize, resolvePath, selfAndParents } from "./paths.js";
import { checkTool, fileNames, rootVariable, type Tool } from "./tool.js";

/** Subfolders holding the file of a tool, searched after the folder itself and in this order. */
export const CONFIG_FOLDERS: readonly string[] = [".config", "config"];

/** Declaration of a named place by a folder and its configuration file, relative to the current folder. */
export interface NamedPlace {
  readonly folder: string;
  readonly file: string;
}

/** File of a configuration, the folder it configures and the source of its selection. */
export interface Location {
  readonly path: string;
  readonly folder: string;
  readonly origin: "place" | "named-place" | "option";
}

/** The values of one invocation of a tool. */
export interface Invocation {
  /** Current folder, absolute. */
  readonly cwd: string;
  /**
   * Folder where the search of the root begins, relative to the current folder, such as the folder
   * of a source file; the current folder by default. The start bounds the stack. The root option,
   * the configuration option, the place option and the variable resolve against the current folder.
   * The current folder also stays the root when the search finds none.
   */
  readonly start?: string | null;
  /** Value of the root option, relative to the current folder. */
  readonly root?: string | null;
  /** Value of the configuration option, relative to the current folder. */
  readonly config?: string | null;
  /** Named places declared by folder and file pairs, exclusive with the configuration option. */
  readonly places?: readonly NamedPlace[];
  /** Environment variables; none by default. */
  readonly environ?: Readonly<Record<string, string | undefined>>;
}

/** Rule that selected the root, independently of the configuration option. */
export type RootOrigin =
  | "root-option"
  | "root-variable"
  | "boundary-folder"
  | "outermost-folder"
  | "nearest-folder"
  | "current-folder";

/** Root of a command and the file of the configuration that it reads, or null without one. */
export interface Discovery {
  readonly root: string;
  readonly rootOrigin: RootOrigin;
  readonly configuration: string | null;
  readonly folder: string | null;
  readonly origin: Location["origin"] | null;
  /** Configurations from the root to the start, in that order. Empty without stacking. */
  readonly stack: readonly Location[];
}

/** Named bindings and the folders of files visited in one discovery. */
interface Places {
  readonly named: ReadonlyMap<string, string>;
  readonly owners: Map<string, string>;
}

/** Root candidates and configurations below the root, collected from the start upward. */
interface Search {
  readonly root: string;
  readonly rootOrigin: RootOrigin;
  readonly candidates: Location[];
  readonly overlays: Location[];
}

/**
 * Resolve the root of a command and locate the configuration of the tool.
 *
 * The root is the first answer of: the root option; the variable `<NAME>_ROOT` when set and not
 * empty; the nearest folder, from the start upward, holding a configuration in one of its places,
 * or, for a stacked tool, the nearest folder whose file passes the boundary test of the tool, else
 * the outermost folder holding a configuration; the current folder. For a tool with a boundary
 * test, a given root above a boundary folder that holds the start is a `crossed-boundary`. The
 * configuration is the file named by the configuration option, else the single place of the root
 * holding one. The place option adds one place to each folder that it names. Every file is read
 * through `files`.
 */
export async function discover(
  tool: Tool,
  invocation: Invocation,
  files: FileSystem,
): Promise<Discovery> {
  checkTool(tool);
  const current = normalize(invocation.cwd);
  const begin = resolvePath(current, invocation.start ?? ".");
  const places = invocation.places ?? [];
  const config = invocation.config;
  if (config != null && places.length > 0) {
    throw new DiscoveryError("invalid-request", "give either config or places");
  }
  const named = await namedPlaces(tool, current, places, files);
  const variable = invocation.environ?.[rootVariable(tool)] ?? "";
  const given = invocation.root ?? (variable || null);
  const bindings: Places = { named, owners: new Map() };
  const search =
    given === null
      ? await searchedRoot(tool, current, begin, files, bindings, config != null)
      : await givenRoot(
          tool,
          resolvePath(current, given),
          invocation.root == null ? "root-variable" : "root-option",
          begin,
          files,
          bindings,
          config != null,
        );
  let configuration: Location | null;
  if (config != null) {
    const path = resolvePath(current, config);
    if (!(await files.isFile(path))) {
      throw new DiscoveryError(
        "missing-config",
        `no configuration file at ${path}, named by option`,
      );
    }
    configuration = { path, folder: search.root, origin: "option" };
    await claim(configuration, files, bindings.owners);
  } else {
    configuration = search.candidates.length > 0 ? single(tool, search.candidates) : null;
  }
  const stack: Location[] = [];
  if (tool.stacked === true) {
    if (configuration !== null) stack.push(configuration);
    for (const overlay of search.overlays.reverse()) stack.push(overlay);
  }
  return {
    root: search.root,
    rootOrigin: search.rootOrigin,
    configuration: configuration?.path ?? null,
    folder: configuration?.folder ?? null,
    origin: configuration?.origin ?? null,
    stack,
  };
}

/** Validate every binding before the search and index it by the identity of its folder. */
async function namedPlaces(
  tool: Tool,
  current: string,
  places: readonly NamedPlace[],
  files: FileSystem,
): Promise<Map<string, string>> {
  const named = new Map<string, string>();
  for (const place of places) {
    const folder = resolvePath(current, place.folder);
    const path = resolvePath(current, place.file);
    const key = await realPathOf(files, folder);
    if (named.has(key)) {
      throw new DiscoveryError("invalid-request", `two named places for ${folder}`);
    }
    const name = path.slice(path.lastIndexOf("/") + 1);
    const dot = name.lastIndexOf(".");
    if (name === "pyproject.toml" || dot <= 0 || !tool.extensions.includes(name.slice(dot + 1))) {
      throw new DiscoveryError("invalid-request", `invalid named file for ${tool.name}: ${path}`);
    }
    if (fileNames(tool).includes(name)) {
      const parent = await realPathOf(files, resolvePath(path, ".."));
      for (const base of bases(folder)) {
        if (parent === (await realPathOf(files, base))) {
          throw new DiscoveryError("invalid-request", `${path} is already a place of ${folder}`);
        }
      }
    }
    named.set(key, path);
  }
  for (const path of named.values()) {
    if (!(await files.isFile(path))) {
      throw new DiscoveryError(
        "missing-config",
        `no configuration file at ${path}, named by place`,
      );
    }
  }
  return named;
}

/** Select the sole configuration of an occupied folder. */
function single(tool: Tool, found: Location[]): Location {
  if (found.length > 1) {
    const paths = found.map(({ path }) => path);
    throw new DiscoveryError(
      "competing-places",
      `two places hold a configuration of ${tool.name}: ${paths.join(" and ")}; keep one`,
    );
  }
  const location = found[0];
  if (location === undefined) throw new Error("expected an occupied folder");
  return location;
}

/** Search upward for the nearest boundary or the outermost occupied folder. */
async function searchedRoot(
  tool: Tool,
  current: string,
  begin: string,
  files: FileSystem,
  places: Places,
  override: boolean,
): Promise<Search> {
  let root: string | null = null;
  let rootOrigin: RootOrigin = tool.stacked === true ? "outermost-folder" : "nearest-folder";
  let candidates: Location[] = [];
  const overlays: Location[] = [];
  for (const folder of selfAndParents(begin)) {
    const identity = places.named.size > 0 ? await realPathOf(files, folder) : folder;
    const found = await locations(tool, folder, files, places, identity);
    if (found.length === 0) continue;
    if (candidates.length > 0) overlays.push(single(tool, candidates));
    root = folder;
    candidates = found;
    if (tool.stacked !== true) break;
    // An override can replace competing root files, but never competing overlays.
    if (override && found.length > 1) continue;
    if (await isBoundary(tool, single(tool, found), files)) {
      rootOrigin = "boundary-folder";
      break;
    }
  }
  if (root !== null) return { root, rootOrigin, candidates, overlays };
  // A fallback outside the search can only use ordinary places.
  const containsStart = current === "/" || begin === current || begin.startsWith(`${current}/`);
  if (!override && !containsStart)
    candidates = await locations(tool, current, files, places, undefined);
  return { root: current, rootOrigin: "current-folder", candidates, overlays };
}

/** Check the path up to a given root and retain its overlays. */
async function givenRoot(
  tool: Tool,
  root: string,
  rootOrigin: "root-option" | "root-variable",
  begin: string,
  files: FileSystem,
  places: Places,
  override: boolean,
): Promise<Search> {
  const identity =
    tool.stacked === true || places.named.size > 0 ? await realPathOf(files, root) : root;
  const overlays =
    tool.stacked === true ? await collectOverlays(tool, root, identity, begin, files, places) : [];
  const candidates = override ? [] : await locations(tool, root, files, places, identity);
  return { root, rootOrigin, candidates, overlays };
}

/** Check containment and reject a boundary below the given root. */
async function collectOverlays(
  tool: Tool,
  root: string,
  identity: string,
  begin: string,
  files: FileSystem,
  places: Places,
): Promise<Location[]> {
  const realBegin = begin === root ? identity : await realPathOf(files, begin);
  const folders = selfAndParents(realBegin);
  if (!folders.includes(identity)) return [];
  const overlays: Location[] = [];
  let folder = begin;
  for (const realFolder of folders) {
    if (realFolder === identity) break;
    if (
      folder !== realFolder &&
      folder !== begin &&
      (await realPathOf(files, folder)) !== realFolder
    ) {
      folder = realFolder;
    }
    const found = await locations(tool, folder, files, places, realFolder);
    if (found.length > 0) {
      const location = single(tool, found);
      if (await isBoundary(tool, location, files)) {
        throw new DiscoveryError(
          "crossed-boundary",
          `the root ${root}, given by option or by ${rootVariable(tool)}, lies above the boundary of ${tool.name} at ${folder}; give that folder as the root instead`,
        );
      }
      overlays.push(location);
    }
    folder = resolvePath(folder, "..");
  }
  return overlays;
}

/** Return the real path of `path` through the optional method `realPath` of the port. */
async function realPathOf(files: FileSystem, path: string): Promise<string> {
  return files.realPath === undefined ? path : files.realPath(path);
}

/** Test the sole configuration of a folder for a boundary. */
async function isBoundary(tool: Tool, location: Location, files: FileSystem): Promise<boolean> {
  return tool.boundary === undefined ? false : tool.boundary(location.path, files);
}

/** Return the folders of ordinary file places in search order. */
function bases(folder: string): string[] {
  return [folder, ...CONFIG_FOLDERS.map((subfolder) => join(folder, subfolder))];
}

/** Return every place of the folder holding a configuration in search order. */
async function locations(
  tool: Tool,
  folder: string,
  files: FileSystem,
  places: Places,
  identity: string | undefined,
): Promise<Location[]> {
  const found: Location[] = [];
  for (const base of bases(folder)) {
    for (const name of fileNames(tool)) {
      const path = join(base, name);
      if (await files.isFile(path)) found.push({ path, folder, origin: "place" });
    }
  }
  const named = identity === undefined ? undefined : places.named.get(identity);
  if (named !== undefined) found.push({ path: named, folder, origin: "named-place" });
  const [only] = found;
  if (found.length === 1 && only !== undefined) await claim(only, files, places.owners);
  return found;
}

/** Check that the file configures only one folder in this discovery. */
async function claim(
  location: Location,
  files: FileSystem,
  owners: Map<string, string>,
): Promise<void> {
  const path = await realPathOf(files, location.path);
  const owner = owners.get(path);
  if (owner === undefined) {
    owners.set(path, location.folder);
  } else if (owner !== location.folder) {
    const [file, first, second] = [path, owner, location.folder].map((value) =>
      JSON.stringify(value),
    );
    throw new DiscoveryError(
      "invalid-request",
      `the file ${file} configures both ${first} and ${second}`,
    );
  }
}
