---
classification: null
created: '2026-12-25T12:51:37.461+01:00'
id: ee0d4feb-841a-4169-b144-d181570e8217
status: accepted
type: dec
updated: '2026-12-25T12:55:53.566+01:00'
version: 1.0.0
---

# CLI and TUI Libraries: System.CommandLine, Terminal.Gui 2.6 and Spectre.Console

## Context and Problem Statement

GraphMgr gets a command-line interface (CLI) and an interactive terminal user interface (TUI) next to the REST API and the MCP server. Like these, the CLI and the TUI are thin, logic-free wrappers over the core library, which is the single write path (DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b, DEC ad34e8d1-ba76-4176-affc-31f843d94961). The implementation language is C# / .NET 10 (DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff). This decision selects the .NET libraries for three separate concerns: command-line parsing and command dispatch, the interactive full-screen TUI, and rich (formatted) console output.

The owner already built a TUI with Terminal.Gui v2: ReceiptManager (now the private repository `dfch/biz.dfch.Accounting.ReceiptManager`, .NET 8) uses the pre-release build `2.0.0-v2-develop.2203` with TerminalGuiDesigner (`*.Designer.cs` partial classes), `Microsoft.Extensions.Hosting` and dependency injection.

## Decision Drivers

- One .NET 10 toolchain; no Native AOT (AGENTS.md "Architecture"), so reflection and trimming limits do not decide.
- Maturity and maintenance: a stable (non-pre-release) version that can be pinned under central package management and NuGet lock files.
- The owner's existing experience with Terminal.Gui v2 and TerminalGuiDesigner (ReceiptManager).
- Separation of concerns: parsing, interactive UI and output formatting are different problems; a library for one concern should not dictate the others.
- Scriptable CLI output (for example JSON) next to human-readable output.

## Considered Options

Parsing: System.CommandLine (Microsoft), Spectre.Console.Cli, ConsoleAppFramework (Cysharp). Interactive TUI: Terminal.Gui v2, Consolonia (Avalonia in the terminal), RazorConsole, own code over System.Console. Rich output: Spectre.Console, plain `Console` output only. The pros and cons are below.

## Decision Outcome

GraphMgr uses System.CommandLine for command-line parsing and command dispatch, Terminal.Gui 2.6 on .NET 10 for the interactive TUI, and Spectre.Console (the output package, not Spectre.Console.Cli) for rich CLI output such as tables, trees, panels and progress. System.CommandLine is Microsoft's parser (the `dotnet` CLI uses it) and stable (3.0.1); Terminal.Gui is the only mature full-screen .NET TUI toolkit, stable since v2.0.0 (2026-04-28), targets `net10.0` in 2.6.0, and the owner knows it from ReceiptManager; Spectre.Console fills the gap that System.CommandLine leaves, because System.CommandLine renders nothing.

### Consequences

- Packages (versions as of 2026-12-25; check again at implementation start): `System.CommandLine` 3.0.1, `Terminal.Gui` 2.6.0, `Spectre.Console` 0.57.2. Each gets a `PackageVersion` in `Directory.Packages.props`; no pre-release or `-develop` build is pinned.
- `Terminal.Gui` 2.6.0 depends on `Microsoft.Extensions.Configuration*`, `Microsoft.Extensions.Options` and `Microsoft.Extensions.Logging.Abstractions` 11.0.0. If the core or another project uses other versions of these packages, central package management must align them.
- Spectre.Console.Cli is not used; System.CommandLine is the only parser. Commands that print for scripts offer a machine-readable form (for example `--json`); Spectre.Console formats only the human-readable form.
- The CLI and the TUI are wrappers like REST and MCP: they contain no domain logic and call the core library only. Project, namespace and assembly prefixes (for example `Biz.Dfch.GraphMgr.Cli*`, `Biz.Dfch.GraphMgr.Tui*`) and the matching layer rules in `tests/Biz.Dfch.GraphMgr.Architecture.Tests` are added with the first such project.
- A TUI or CLI that loads the core library in-process is the writing process for its data directory (DEC ad34e8d1-ba76-4176-affc-31f843d94961); how a second writer is prevented is open in [issue #31](https://github.com/dfch/biz.dfch.GraphMgr/issues/31).
- ReceiptManager's code targets a pre-GA v2 build and is a pattern, not code to copy; the v2 API changed up to GA. Designer-generated `*.Designer.cs` files may need formatting and analyzer exceptions for the `format-dotnet` gate.

### Confirmation

Owner decision of 2026-12-25. At implementation, the first CLI/TUI feature confirms the package versions, the alignment of the `Microsoft.Extensions.*` versions, and that TerminalGuiDesigner works with the pinned Terminal.Gui version.

## Roles and Responsibilities

### Accountable

The project owner, who decided this on 2026-12-25.

### Responsible

- The GraphMgr development team (the CLI and TUI implementation).

### Consulted

### Informed

- All future maintainers of the GraphMgr CLI, TUI and specification documents.

## Tags

- cli
- tui
- dotnet
- libraries

## Source

Owner decision of 2026-12-25 in the design discussion on TUI and CLI libraries for C# / .NET 10, after a review of the Terminal.Gui release status and of the ReceiptManager TUI.

## Related Artifacts

### Decisions

- DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff: Implementation Language: C# / .NET 10
- DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b: Overall Approach: Bespoke System Following the specmgr Pattern
- DEC ad34e8d1-ba76-4176-affc-31f843d94961: Write Concurrency: Single Writer

## Pros and Cons

### Option 1: System.CommandLine for parsing (chosen)

Pros: from Microsoft, used by the `dotnet` CLI; stable (2.0 GA with .NET 10, now 3.0.1); generated help, tab completion, response files, POSIX-style options; trimming- and AOT-friendly. Cons: more code per command than an attribute- or signature-based parser; renders no rich output.

### Option 2: Spectre.Console.Cli for parsing

Pros: a settings class per command with attributes; integrates with Spectre.Console output. Cons: still 0.x for stable releases (0.57.2; 1.0.0 in alpha); no benefit over System.CommandLine for GraphMgr beyond style.

### Option 3: ConsoleAppFramework for parsing

Pros: closest to Python Typer (method parameters become options); source-generated, no reflection. Cons: smaller community; a third-party parser where Microsoft's is available.

### Option 4: Terminal.Gui 2.6 for the TUI (chosen)

Pros: the only mature full-screen .NET TUI toolkit (windows, menus, dialogs, TreeView, TableView, mouse, themes); MIT; stable since v2.0.0 (2026-04-28), frequent releases (2.6.0 on 2026-11-21), active (`tui-cs/Terminal.Gui`); targets `net10.0`; TerminalGuiDesigner supports 2.6.0; the owner's experience from ReceiptManager. Cons: depends on `Microsoft.Extensions.*` 11.0.0; the v2 API changed much up to GA; designer files are large generated code.

### Option 5: Consolonia, RazorConsole or own code for the TUI

Pros: Consolonia brings XAML and MVVM (Avalonia); RazorConsole brings Razor components; own code has no dependency. Cons: Consolonia is younger with a smaller community; RazorConsole is experimental; own code means building focus, layout and widgets.

### Option 6: Spectre.Console for rich output (chosen)

Pros: tables, trees, panels, colours, progress and prompts for the human-readable CLI output (the .NET counterpart of Python Rich); independent of the parser. Cons: stable releases are 0.x; one more dependency.

### Option 7: Plain console output only

Pros: no dependency. Cons: tables, trees and progress must be written by hand.

## More Information

### Not decided here

- Whether the CLI and the TUI are one executable (for example a `tui` command) or two.
- Whether the TUI and CLI use the core library in-process or talk to the REST API (see issue #31).
- Repository layout: the wrappers stay in this repository for now (AGENTS.md: the REST and MCP wrappers "may live in another repository").

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2026-12-25 13:00:00.000+01:00 - Accepted

Accepted by the owner on 2026-12-25. This DEC supersedes no DEC.

### 2026-12-25 12:00:00.000+01:00 - Created

Drafted from the owner decision of 2026-12-25 (System.CommandLine for parsing, Terminal.Gui 2.6 with .NET 10 for the TUI, Spectre.Console for rich output).
