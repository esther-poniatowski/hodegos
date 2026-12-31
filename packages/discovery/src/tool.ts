// Convention of one tool: its name, the extensions of its file, and how it searches its root. The
// table of `pyproject.toml` is a place of Python tools only, so this implementation does not read
// it.

import { DiscoveryError } from "./errors.js";
import type { FileSystem } from "./file-system.js";

const TOOL_NAME = /^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$/;
const EXTENSION = /^[a-z0-9]+$/;

/** Convention of one tool, fixed by the tool and passed to every discovery. */
export interface Tool {
  /** Name of the tool, which names its file `<name>.<extension>` and its variable `<NAME>_ROOT`. */
  readonly name: string;
  /** Extensions admitted for the file, without their dot, such as `["yml"]`. */
  readonly extensions: readonly string[];
  /** Whether the tool stacks one file per folder, so that its root is the outermost folder. */
  readonly stacked?: boolean;
  /**
   * Test of a stacked tool that marks a configuration file as the root of its own workspace: the
   * search of the root stops at the nearest folder holding a file for which the test holds. The
   * test reads the file through the port that it receives, so that Hodegos parses no file of the
   * tool.
   */
  readonly boundary?: (configuration: string, files: FileSystem) => Promise<boolean>;
}

/** Reject a tool whose name or extensions depart from their form. */
export function checkTool(tool: Tool): void {
  if (!TOOL_NAME.test(tool.name)) {
    throw new DiscoveryError(
      "invalid-request",
      `tool name ${JSON.stringify(tool.name)}: write lowercase letters and digits, words joined by single hyphens`,
    );
  }
  if (tool.extensions.length === 0) {
    throw new DiscoveryError("invalid-request", `tool ${tool.name}: admit at least one extension`);
  }
  for (const extension of tool.extensions) {
    if (!EXTENSION.test(extension)) {
      throw new DiscoveryError(
        "invalid-request",
        `extension ${JSON.stringify(extension)} of tool ${tool.name}: write lowercase letters and digits, without the dot`,
      );
    }
  }
  if (tool.boundary !== undefined && tool.stacked !== true) {
    throw new DiscoveryError(
      "invalid-request",
      `tool ${tool.name}: declare a boundary test for a stacked tool only, since the search of a tool that is not stacked already stops at the nearest folder`,
    );
  }
}

/** Return the name of the environment variable that names the root of the tool. */
export function rootVariable(tool: Tool): string {
  return `${tool.name.toUpperCase().replace(/-/g, "_")}_ROOT`;
}

/** Return the names of the configuration file, one per extension, in the order of the extensions. */
export function fileNames(tool: Tool): string[] {
  return tool.extensions.map((extension) => `${tool.name}.${extension}`);
}
