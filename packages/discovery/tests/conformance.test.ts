// Run the conformance cases of `specs/cases/discovery.yml` against the TypeScript implementation.
// Each case runs twice: on a real temporary folder through the Node adapter, and on a tree served
// from memory through the port, below a top absent from the disk. A case whose request reads
// `pyproject.toml` is skipped, since the table of `pyproject.toml` is a place of Python tools only.

import { access, mkdir, mkdtemp, realpath, rm, symlink, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { dirname, join, posix, relative } from "node:path";
import { fileURLToPath } from "node:url";
import { readFileSync } from "node:fs";

import { afterEach, describe, expect, it, vi } from "vitest";
import { parse } from "yaml";

import {
  discover,
  DiscoveryError,
  ERROR_CODES,
  type Discovery,
  type FileSystem,
  type NamedPlace,
  type Location,
} from "../src/index.js";
import { nodeFileSystem } from "../src/node.js";

interface Request {
  tool: string;
  extensions: string[];
  pyproject: boolean;
  stacked: boolean;
  cwd: string;
  start: string | null;
  root: string | null;
  config: string | null;
  places: NamedPlace[];
  environ: Record<string, string>;
  boundary: string | null;
}

interface Expect {
  error?: string;
  paths?: string[];
  root_origin?: Discovery["rootOrigin"];
  folder?: string | null;
  root?: string;
  configuration?: string | null;
  table?: unknown;
  origin?: Location["origin"] | null;
  stack?: Location[];
}

interface Case {
  name: string;
  description: string;
  tree: Record<string, string>;
  links?: Record<string, string>;
  lexical?: boolean;
  no_boundary_call?: boolean;
  request?: Partial<Request>;
  expect: Expect;
}

interface CasesDocument {
  defaults: { request: Request };
  cases: Case[];
}

const casesFile = fileURLToPath(new URL("../../../specs/cases/discovery.yml", import.meta.url));
const document = parse(readFileSync(casesFile, "utf8")) as CasesDocument;

/** Top of the trees served from memory, a folder absent from the disk. */
const memoryTop = "/hodegos-memory-top";

/** Adapter of the port serving the files of a tree held in memory; `links` maps link to target. */
function memoryFileSystem(
  top: string,
  tree: Record<string, string>,
  links: Record<string, string>,
): FileSystem {
  const files = new Map(Object.entries(tree).map(([path, text]) => [posix.join(top, path), text]));
  const targets = Object.entries(links).map(
    ([link, target]) => [posix.join(top, link), posix.join(top, target)] as const,
  );
  const real = (path: string): string => {
    for (const [link, target] of targets) {
      if (path === link || path.startsWith(`${link}/`)) return target + path.slice(link.length);
    }
    return path;
  };
  return {
    isFile(path: string): Promise<boolean> {
      return Promise.resolve(files.has(real(path)));
    },
    realPath(path: string): Promise<string> {
      return Promise.resolve(real(path));
    },
    readText(path: string): Promise<string> {
      const text = files.get(real(path));
      return text === undefined
        ? Promise.reject(new Error(`no file at ${path}`))
        : Promise.resolve(text);
    },
  };
}

async function absent(path: string): Promise<boolean> {
  try {
    await access(path);
    return false;
  } catch {
    return true;
  }
}

const tops: string[] = [];
afterEach(async () => {
  await Promise.all(tops.splice(0).map((top) => rm(top, { recursive: true, force: true })));
});

async function build(tree: Record<string, string>): Promise<string> {
  const top = await realpath(await mkdtemp(join(tmpdir(), "hodegos-")));
  tops.push(top);
  for (const [path, content] of Object.entries(tree)) {
    const target = join(top, path);
    await mkdir(dirname(target), { recursive: true });
    await writeFile(target, content, "utf8");
  }
  return top;
}

describe("conformance", () => {
  for (const testCase of document.cases) {
    const request: Request = { ...document.defaults.request, ...testCase.request };
    const run = request.pyproject ? it.skip : it;
    run.each(["local", "memory"])(`${testCase.name} [%s]`, async (reader) => {
      let top: string;
      let files: FileSystem;
      if (reader === "local") {
        top = await build(testCase.tree);
        await mkdir(join(top, request.cwd), { recursive: true });
        for (const [link, target] of Object.entries(testCase.links ?? {})) {
          await symlink(join(top, target), join(top, link), "dir");
        }
        files = nodeFileSystem;
      } else {
        top = memoryTop;
        expect(await absent(top)).toBe(true);
        files = memoryFileSystem(top, testCase.tree, testCase.links ?? {});
      }
      if (testCase.lexical === true) {
        const port = files;
        files = {
          isFile: (path) => port.isFile(path),
          readText: (path) => port.readText(path),
        };
      }
      const marker = request.boundary;
      const outcome = discover(
        {
          name: request.tool,
          extensions: request.extensions,
          stacked: request.stacked,
          ...(marker === null
            ? {}
            : {
                boundary: async (path: string, port: FileSystem) => {
                  if (testCase.no_boundary_call === true) {
                    throw new Error(`unexpected boundary test of ${path}`);
                  }
                  return (await port.readText(path)).includes(marker);
                },
              }),
        },
        {
          cwd: posix.join(top, request.cwd),
          start: request.start,
          root: request.root,
          config: request.config,
          places: request.places,
          environ: request.environ,
        },
        files,
      );
      if (testCase.expect.error !== undefined) {
        await expect(outcome).rejects.toBeInstanceOf(DiscoveryError);
        await expect(outcome).rejects.toMatchObject({ code: testCase.expect.error });
        for (const path of testCase.expect.paths ?? []) {
          await expect(outcome).rejects.toThrow(JSON.stringify(join(top, path)));
        }
        return;
      }
      const found = await outcome;
      if (request.stacked && found.configuration !== null) {
        expect(found.stack[0]).toEqual({
          path: found.configuration,
          folder: found.folder,
          origin: found.origin,
        });
      }
      expect({
        root: relative(top, found.root),
        root_origin: found.rootOrigin,
        folder: found.folder === null ? null : relative(top, found.folder),
        configuration: found.configuration === null ? null : relative(top, found.configuration),
        table: null,
        origin: found.origin,
        stack: found.stack.map(({ path, folder, origin }) => ({
          path: relative(top, path),
          folder: relative(top, folder),
          origin,
        })),
      }).toEqual(testCase.expect);
    });
  }

  it("reads each folder of a given root once", async () => {
    const top = await build({
      "project/probe.yml": "",
      "project/sub/probe.yml": "",
      "other.yml": "",
    });
    const root = join(top, "project");
    const files = { ...nodeFileSystem };
    const identity = vi.spyOn(files, "realPath");
    const probe = vi.spyOn(files, "isFile");
    const result = await discover(
      { name: "probe", extensions: ["yml"], stacked: true },
      {
        cwd: root,
        root: ".",
        start: "sub",
        places: [{ folder: "../other", file: "../other.yml" }],
      },
      files,
    );
    expect(result.stack.map(({ path }) => path)).toEqual([
      join(root, "probe.yml"),
      join(root, "sub/probe.yml"),
    ]);
    for (const folder of [root, join(root, "sub")]) {
      expect(identity.mock.calls.filter(([path]) => path === folder)).toHaveLength(1);
      for (const base of [folder, join(folder, ".config"), join(folder, "config")]) {
        const file = join(base, "probe.yml");
        expect(probe.mock.calls.filter(([path]) => path === file)).toHaveLength(1);
      }
    }
  });

  it("names every error code in a case", () => {
    const named = new Set(
      document.cases.flatMap((testCase) =>
        testCase.expect.error === undefined ? [] : [testCase.expect.error],
      ),
    );
    expect([...named].sort()).toEqual([...ERROR_CODES].sort());
  });
});
