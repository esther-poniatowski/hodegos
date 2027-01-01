---
tags:
  - decision
status: accepted
created: 2026-11-19
revised: 2027-01-01
index: "[Architecture decisions](docs/adr/_index.md)"
aliases:
  - Discovery contract decision
---
# Discovery contract

> [!QUESTION] Goal: how do the tools find their root and their configuration file, and where may a project keep that file?

The [tool boundaries audit](https://github.com/esther-poniatowski/geonexus/blob/main/docs/_audits/tool-boundaries/fixed-conventions.md) of Geonexus found two defects:

- nine tools implement the discovery of a configuration file each with code of their own;
- every tool searches `config/tools/`, a folder fixed by the house of the tools, but none of them searches the places that the wider ecosystem accepts.

On 2026-11-18, the researcher decided three points:

- one small library discovers the configuration of every tool, with the same mechanisms in Python and in TypeScript;
- the library searches the accepted places and a path declared by the consumer, so that Geonexus keeps `config/tools/`;
- the library is named Hodegos.

On 2026-11-20, the researcher replaced the second point. The library searches the accepted places only, and `config/` becomes one of them. When a project keeps a configuration elsewhere, the project names the file with the configuration option of each tool. The [amendment of 2026-11-20](discovery-contract.md#^amendment-2026-11-20) records the decisions of that day.

The present record settles the remaining choices. The [discovery specification](../specification.md) states the result normatively.

## Decision

**Accepted places only.** The ordinary places of a folder are the four places listed by the [discovery specification](../specification.md#^places), `config/` among them. A configuration kept elsewhere is named by a named place or by the configuration option of the tool. Therefore, the location policy of a tool depends on no file of Hodegos shared with the other tools. ^accepted-places

**Location, not parsing.** Hodegos returns the root and the file of the configuration, and each tool parses its own format. For a stacked tool, Hodegos also returns the stack: the configuration of each folder from the root to the start. Hodegos returns the content of one place only, the table of `pyproject.toml`. Hodegos parses `pyproject.toml` anyway, since the presence of the table decides whether `pyproject.toml` is a place. ^location-only

**A convention fixed by the tool.** The name, the extensions and the stacking of a tool are values of the tool, passed to every discovery. Therefore, every extension comes from the tool, and Hodegos fixes none. ^tool-convention

**Two implementations on one set of cases.** The Python package and the TypeScript package run the same conformance cases. Both packages read files through a port of one shape. In TypeScript, a plugin of Obsidian supplies an adapter of its vault, and a separate entry supplies the adapter of Node. In Python, a tool supplies an adapter of a state served from memory or from Git, and the local file system is the default. ^two-implementations

**A start separate from the current folder.** The search of the root begins at a start chosen by the tool, the current folder by default. The root option, the configuration option and the variable `<NAME>_ROOT` keep resolving against the current folder. The current folder also stays the root when the search finds none. Therefore, a tool such as Ktisma can search from the folder of a source file, and resolve the values of its command line against the current folder. ^search-start

**A boundary decided by the tool.** A stacked tool optionally gives a boundary test. The search of the root stops at the nearest folder whose configuration passes the test. A root named by the option or by the variable above such a folder stops the discovery with the error `crossed-boundary`. Hodegos calls the test with the configuration found and the port of the files. Therefore, the tool parses its own file, and the decision `^location-only` holds. ^boundary-test

**Named places.** The place option binds a configuration file kept outside the places of a folder to that folder. The pair declares a named place. The search checks this position after the ordinary places of the folder. The search of the root and the boundary test include named places. The fallback to the current folder reads only ordinary places when the start lies outside that folder. The named folder is matched by its real path when the port supplies one. When a command gives both the place option and the configuration option, the discovery stops with the error `invalid-request`. A named place configures no root when its folder lies outside the path of the search, and the outcome names the origin of each configuration: a place, a named place or the configuration option. A named place is carried by the command line only, since a missing variable of the environment fails silently. Therefore, one invocation can reach a larger workspace and the projects nested in it, and each workspace reads its own file. ^named-places

**The folder of each configuration.** Each configuration of the outcome names the folder that it configures: the configuration of the root and each entry of the stack. A file or a table at a place of a folder configures that folder, a named file configures its named folder, and the file of the configuration option configures the root. The folder differs from the parent of the file at the places `.config/` and `config/`, and for a named file. Therefore, a stacked tool scopes each configuration without a copy of the rule of the places. ^configuration-folder

**The origin of the root.** The outcome names the step of the root rule that chose the root, with one value per step that the [discovery specification](../specification.md#^root) lists. Therefore, a tool reports the rule of its root to its user without a copy of the order of that rule. ^root-origin

**One folder per file.** Within one discovery, a file configures at most one folder. The discovery stops with the error `invalid-request` when it would read one file as the configuration of two folders, in the search, in the check of `crossed-boundary` or in the stack. The rule applies to the folders that the discovery visits, so a named file that is a place of a folder outside the search raises no error. ^one-folder-per-file

**Codes as the contract of errors.** Each error carries a code shared by both implementations, and the cases state an expected error by its code. The messages may differ. ^error-codes

**Lexical paths.** Both implementations normalize the paths of the outcome lexically and leave symbolic links unresolved. When the port supplies real paths, the discovery uses them for three comparisons. The check of `crossed-boundary` compares the given root with the start. The search matches each named folder with the folders it visits. The rule of one folder per file compares the files by their real paths and the folders by their lexical paths. ^lexical-paths

## Amendment of 2026-11-20

On 2026-11-20, the researcher took four decisions. The four decisions replace part of the decision of 2026-11-18: ^amendment-2026-11-20

1. **No declaration of the project.** The declaration `hodegos.yml` coupled the location policy of every tool to one shared file. An invalid declaration stopped every tool of a project, and a consumer had to learn a file of Hodegos. The declaration is removed, together with each artifact that served it only: its schema, its cases, and its error codes `invalid-declaration` and `competing-declarations`.
2. **`config/` is an accepted place.** The subfolder `config/` is searched after `.config/` and before the table of `pyproject.toml`. Two places holding a configuration remain `competing-places`.
3. **A port of the files in Python.** `discover` takes an optional reader of files, the local file system by default. Therefore, a tool reads a configuration inside a state served from memory or from Git, without copying the state to disk.
4. **A start of the search separate from the current folder**, in both implementations, as the decision [`^search-start`](discovery-contract.md#^search-start) states.

The amendment replaced two decisions of 2026-11-18. Their text, as the record stated it, follows.

**A declaration file of the project.** A project lists its extra folders once, in `hodegos.yml` at its root or in `.config/`. One line serves every tool, and the declaration is committed with the project. ^declaration-file

**YAML 1.1 for the declaration.** The TypeScript package parses the declaration as YAML 1.1, as PyYAML does, so that both implementations read the same values from a declaration. ^yaml-version

The amendment also revised three decisions. The decision `^tool-convention` no longer names an extra folder of the project. The decisions `^two-implementations` and `^lexical-paths` name a port in both packages, instead of a port of the TypeScript package only. On 2026-11-18, the record also required Geonexus to add `hodegos.yml`. That consequence was removed with the declaration.

## Amendment of 2026-12-31

On 2026-12-31, the researcher added the decision [`^boundary-test`](discovery-contract.md#^boundary-test). A project nested in a larger workspace, such as a Git submodule of a vault, holds a configuration of a stacked tool. Under the outermost rule, the folder of the vault became the root of every document of the project. Therefore, the project resolved to one root inside the vault and to another in a copy of its own. ^amendment-2026-12-31

## Amendment of 2027-01-01

On 2027-01-01, the researcher added the decision [`^named-places`](discovery-contract.md#^named-places). The vault of Geonexus keeps the file of Ktisma in `config/tools/`, and its editor runs Ktisma on every document of the vault and of its projects. The file named by the configuration option replaced the file of every root, so each document of a project read the file of the vault. This defect predates the amendment of 2026-12-31. The file of the vault lies outside every place of the vault, so the outermost rule already made the folder of each project a root. The root of a document of the vault was the current folder, since the folders above the document hold no file at their places. ^amendment-2027-01-01

The amendment also revised three decisions and one consequence. The decision `^accepted-places` names the named places beside the configuration option. The decision `^location-only` adds the stack of a stacked tool. The decision `^lexical-paths` names the two comparisons that use real paths. The consequence for Geonexus names the file of Ktisma by a named place.

After a review of the adoption of named places by Ktisma, the researcher added three decisions on 2027-01-01: [`^configuration-folder`](discovery-contract.md#^configuration-folder), [`^root-origin`](discovery-contract.md#^root-origin) and [`^one-folder-per-file`](discovery-contract.md#^one-folder-per-file). The review found three defects. First, one rule of Ktisma takes the first layer as the layer of its root, but the first entry of the stack is an overlay when a given root holds no configuration. Second, Ktisma repeats the order of the root rule to report the origin of its root, in a third discovery that receives neither the configuration option nor a named place. Third, a file at a place of a nested folder, named for an outer folder, is read as the configuration of both folders. ^amendment-2027-01-01-outcome

The review also corrected the account of the defect in the first paragraph of this amendment. Ktisma locates its file through Hodegos, and the editor of the vault runs Ktisma without the configuration option. Therefore, no document of the vault or of its projects reads the file in `config/tools/`. The defect arises once the editor passes the configuration option, the route that the researcher chose for the vault to keep its file in `config/tools/`.

The amendment also revised one consequence. The consequence for Ktisma names the folder of each stack entry and the origin of the root, and the consequence for Geonexus names the projects that must mark their own workspace first.

The review of the implementation clarified two decisions. The decision [`^named-places`](discovery-contract.md#^named-places) records the exception for the fallback to the current folder. The decision [`^lexical-paths`](discovery-contract.md#^lexical-paths) adds the comparison of files. A link to a parent folder can otherwise place the same file twice in the stack.

## Options compared

**Where a project keeps a configuration outside the places of a folder.** On 2026-11-18, the criteria were a declaration committed with the project, one declaration for every tool, and an equal reach from both languages. On 2026-11-20, the criteria became three:

- the location policy of a tool depends on no file of Hodegos shared with the other tools;
- a consumer learns no file of Hodegos;
- both languages reach the answer equally.

The criterion of a declaration committed with the project was dropped. The chosen option meets that criterion only for a project that moves its files into `config/`. Four options were weighed against the criteria of 2026-11-20.

- *The configuration option of each tool*, with `config/` among the accepted places, meets the three criteria. When a project moves its files into `config/`, the files stay committed with the project. When a project keeps its files in another folder, such as `config/tools/`, the project passes the configuration option at each invocation of each tool. That option is committed only where the invocations are.
- *A declaration file*, `hodegos.yml`, met the criteria of 2026-11-18, since one committed line served every tool. The declaration file lost on 2026-11-20 for three reasons. First, the declaration coupled the location policy of every tool to one shared file. Second, an invalid declaration stopped every tool of the project. Third, a consumer had to learn a file of Hodegos besides the file of its tool. A path of each tool in the declaration file served a configuration file named against the convention, and no tool needed it once Kataskeue named its file after itself. That option was removed with the declaration file.
- *An environment variable of each tool*, such as `<NAME>_CONFIG`, meets the three criteria. However, the variable stays outside the repository, so every shell, editor and continuous integration job must set it. When the variable is missing, the search falls back to the accepted places and reports no error.
- *A table of `pyproject.toml`* fails the third criterion, since the TypeScript package does not read `pyproject.toml`. Moreover, only a Python project holds a `pyproject.toml`.

The table of `pyproject.toml` stays an accepted place, although an invalid `pyproject.toml` stops every Python tool that reads it. That shared failure exists outside Hodegos already, since the build of a Python project reads the same `pyproject.toml`.

The declaration file would win again if three conditions held together:

- several tools of one project keep their files in one folder outside the accepted places, and the project cannot move the files;
- the invocations of those tools cannot carry the configuration option, as when an editor or a hook runs a tool without arguments;
- no variable can be set in the environment of those invocations.

In that case, the declaration file would be the only route that works, at the cost of a shared failure and of a file of Hodegos to learn.

**Where the search of the root begins.** A tool could pass the folder of a source file as the current folder instead of a start. However, the root option, the configuration option and the variable would resolve against the folder of the source file in that case, and the fallback root would become that folder. A separate start changes the search only.

**How the Python package reaches the files of a state.** A tool could copy the files of a state into a temporary folder before each discovery, as the record resolver of Anagraphe does. However, the copy must know the places of Hodegos in advance, and it writes to disk on each read. A port lets Hodegos ask for the places itself.

**How a nested project bounds the stack of a stacked tool.** Four criteria decide the question:

- a nested project resolves to the same root inside a larger workspace and in a copy of its own;
- the rule of the root stays in Hodegos;
- the boundary sits in the file that it governs;
- a misplaced root stops the tool with an error.

Five options were weighed against these criteria.

- *A boundary test of the tool* meets the four criteria. The tool states which content marks a root, and Hodegos stops the search there.
- *A marker file*, such as `.<name>-root`, keeps Hodegos to locations only. However, each root holds two files, and the marker can drift apart from the configuration that it bounds.
- *A search per folder in the tool* breaks the second criterion: the rule of the root would sit partly in Hodegos and partly in the tool.
- *A list of nested roots in the outer configuration* couples the outer workspace to each project, and a project missing from the list joins the outer workspace silently.
- *The nearest folder for every tool* turns every overlay of a stacked tool into a root.

The marker file would win if a tool could not read its configuration through the port, such as a tool whose format needs a parser absent from its host.

**Which folder a file named on the command line configures.** The question concerns an invocation that reaches several workspaces separated by boundary folders. Seven criteria decide it:

- modularity;
- separation of concerns;
- flexibility;
- extensibility;
- configurability;
- clarity: the tree and the invocation fix the root and the file of every command;
- robustness: every misconfiguration stops the tool with an error.

The researcher excluded breaking changes and the cost of migration from the criteria. Two independent reviews weighed eight options.

- *A named place* meets the seven criteria. The invocation states the folder together with its file, as Git takes the repository and the working tree from two options, `--git-dir` and `--work-tree`, in its [command reference](https://git-scm.com/docs/git). The stack returned by Hodegos keeps the rule of the places in one library, instead of a second search of the folders in each stacked tool.
- *The configuration option for every root*, the rule before the amendment, matches the [configuration of Ruff](https://docs.astral.sh/ruff/configuration/), where the settings of a file passed by `--config` "are used for _all_ analyzed files". That rule holds while every invocation reaches one workspace. Inside a vault, the file replaces the file of each nested project, and the root of a document of the vault is the current folder.
- *A launcher of the consumer* passes the configuration option, except under the folders of the projects. The launcher copies the layout of the projects into a script, and a new project outside its pattern reads the file of the vault silently.
- *A fallback file* configures a root only when no place of the root holds a configuration. A fallback of this kind is taken by cosmiconfig: under its global strategy, a global configuration folder is checked after the search reaches its stop folder, as stated in the [README of cosmiconfig](https://github.com/cosmiconfig/cosmiconfig). The fallback binds a file without a root. Therefore, the root of a document of the vault is still the current folder. Moreover, an overlay in a folder of the vault outside the projects makes that folder a root that holds a configuration, so the fallback is silently ignored.
- *A boundary that keeps its own file* against a file named outside its folder follows the rule of the [configuration files of Babel](https://babeljs.io/docs/config-files), where "a relative config only applies within a single package". That rule ignores a deliberate override of a nested project silently, and the root of a document of the vault is still the current folder.
- *A file that declares its own folder* follows ESLint. In the [configuration files of ESLint](https://eslint.org/docs/latest/use/configure/configuration-files), the key `basePath` applies a configuration object "to a specific subdirectory". The key requires a second test of the tool, and a file without the key configures the current folder silently.
- *A stub at an accepted place* points to the file kept in `config/tools/`, through a key of each tool, such as the key `extend` of Ruff. The stub alone serves the invocations that carry no option. However, each tool must parse a reference key, and the vault must keep a file outside `config/tools/`.
- *A declaration file*, `hodegos.yml`, still loses for the three reasons of 2026-11-20.

The configuration option for every root would win if every invocation reached one workspace. The fallback file would win if the current folder of every invocation were the outer root and no overlay existed above a document. The stub would win if the invocations of a tool could carry no option and the consumer admitted a file at an accepted place.

**How a tool learns the folder of a configuration.** The seven criteria of the question on the folder that a named file configures decide this question too. Two options were weighed.

- *The folder in the outcome* meets the seven criteria. Hodegos already knows the place at which it found each file.
- *The parent of the file, computed by the tool,* gives the wrong folder at the places `.config/` and `config/` and for a named file. A tool that corrects it must copy the rule of the places.

The parent of the file would win if every place of a folder were a file of that folder itself.

**How a tool learns the rule that chose its root.** Two options were weighed against the same criteria.

- *The origin of the root in the outcome* meets the seven criteria.
- *The order of the root rule repeated by the tool* breaks the criterion of separation of concerns, and the copy drifts from Hodegos. The copy of Ktisma runs a third discovery that receives neither the configuration option nor a named place. Under either option, that copy names a file that the command does not read.

The copy by the tool would win if the root rule were frozen and every input of a request reached the copy.

**How a discovery treats one file that configures two folders.** The same criteria decide. Four options were weighed.

- *An error of the discovery*, raised when the discovery reads one file for two folders, meets the seven criteria. The error fires only for a start from which the defect occurs.
- *An error of the request* would reject each named file that is an ordinary place of some folder. Every file called after its tool is a place of its own parent folder, so that rule rejects every such file. As a result, the vault of Geonexus could no longer bind its file in `config/tools/`.
- *A silent choice* of one of the two folders breaks the criterion of robustness.
- *A new error code* adds a code for a request that is invalid for one start. The code `invalid-request` already names an invalid request, and the decision `^error-codes` keeps the codes few.

The error of the request would win if no tool kept its named files under the names of its places.

**Whether Hodegos parses the configuration.** Parsing would give every tool one reader of YAML and TOML. However, each tool validates its own format with its own errors, so a parser in Hodegos would hold the formats of all the tools. The location stays the shared concern.

## Constraints that decide the form

- **The tools are written in Python and in TypeScript.** Kataskeue and Ekphrasis read configuration files, and Ekphrasis runs inside Obsidian, also on mobile, and a mobile host offers no module of Node.
- **The logic is short.** The [tool roles](https://github.com/esther-poniatowski/geonexus/blob/main/docs/_decisions/tool-roles.md) of Geonexus admit two implementations of a logic of a few hundred lines when one set of cases binds both.
- **Two competing places stop the tool.** The convention of the tools already reports two configuration files rather than choosing one silently, and Hodegos keeps that rule for every place.

## Consequences

- Each tool replaces its own discovery with a call to Hodegos, and deletes its constants of places.
- When a project keeps the files of its tools in another folder, the project moves each file into an accepted place, such as `config/`, or names each file with the configuration option of its tool. Geonexus keeps `config/tools/` and removes its `hodegos.yml`. The vault names the file of Ktisma by a named place of the vault folder, and the file of every other tool by its configuration option. Before the vault binds its file, each project of the vault whose file of Ktisma sets a key reserved to the root must mark its own workspace with `root = true`. Otherwise, the vault becomes the root of the documents of that project, and Ktisma stops their builds.
- The record resolver of Anagraphe reads states served from Git. Such a tool passes an adapter of the port to `discover`, instead of copying the state to disk.
- The section on the root and the configuration file of the command-line conventions of Keystone refers to this specification instead of restating the places.
- Ktisma gives a boundary test that reads the key `root` of its configuration file, so a nested project marks its own workspace with `root = true`.
- Ktisma spells the place option `--config-for DIR FILE`, with the folder as `DIR` and its file as `FILE`. The word `for` identifies the folder that the file configures. The option keeps each folder with its file. A command can repeat the option for distinct folders. Ktisma reads the stack returned by Hodegos, instead of searching the folders of the stack itself. Ktisma marks the layer of its root by the folder of each stack entry, and reports the origin of its root in `ktisma doctor` from the outcome.
- Hodegos takes the place option in the request of every tool. When the invocations of a tool reach one workspace, the tool need not offer the place option.
