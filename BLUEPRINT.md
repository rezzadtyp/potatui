# Project Blueprint: Mouse-First TUI IDE (`blood-lang`)

> A lightweight, zero-bloat Terminal User Interface (TUI) IDE inspired by **Zed** (speed, minimal chrome, crisp command palette, and **Zed Extension Marketplace compatibility**) and **VS Code** (familiar layout, mouse-first ergonomics, intuitive panels), engineered from the ground up in **Blood (`blood-lang`)**.

---

## 1. Vision & Core Principles

1. **GUI Muscle Memory in the Terminal:** Full mouse support out of the box—click to place cursor, drag-select, double-click to select words, scroll wheels, clickable tabs, draggable split borders, and right-click context menus.
2. **Low-Spec Friendly:** Minimal idle RAM footprint, lazy-loaded subsystems, and strict memory budgeting for external processes (like Language Servers and WASM extensions).
3. **Zed Ecosystem Compatibility:** Install extensions directly from the **Zed Extension Marketplace** (`api.zed.dev/extensions`) or local dev directories (`extension.toml` + `extension.wasm`)—declarative TOML themes/grammars and sandboxed WebAssembly extensions with zero Node.js/Electron bloat.
4. **Zed-like Responsiveness:** Sub-16ms input-to-render frame times using retained/diffed terminal cell buffers and asynchronous I/O.
5. **Familiar Keybindings:** Standard CUA shortcuts (`Ctrl+C`, `Ctrl+V`, `Ctrl+Z`, `Ctrl+S`, `Ctrl+P`, `Ctrl+Shift+P`) instead of mandatory modal editing.

---

## 2. Why `blood-lang`?

Leveraging `blood-lang`'s core strengths maps directly to IDE architecture:

* **Algebraic Effects & Handlers:** Cleanly decouple core editor logic from side effects (filesystem I/O, PTY spawning, clipboard access, LSP JSON-RPC, WASM extension host capabilities, terminal rendering). This makes the core easy to test and swap backends later.
* **Memory Safety & Performance:** Predictable performance without heavy garbage collection pauses while keeping text manipulation safe.
* **Generational / Value Semantics:** Ideal for immutable snapshots, undo/redo history trees, and concurrent syntax highlighting.

---

## 3. High-Level Architecture

```text
+-------------------------------------------------------------------+
|                        UI / TUI Layer                             |
|  [ Tab Bar ] [ File Tree ] [ Editor Viewport ] [ Status / Toast ] |
|  [ Command Palette ] [ Extensions View ] [ Context Menu / Drawer ]|
+-------------------------------+-----------------------------------+
                                | Events (Mouse, Key, Resize)
                                v
+-------------------------------------------------------------------+
|                   Core Engine (Effectful)                         |
|  +------------------+  +------------------+  +-----------------+  |
|  |  Layout Manager  |  |  Command Router  |  |  Session State  |  |
|  +------------------+  +------------------+  +-----------------+  |
|  +------------------+  +------------------+  +-----------------+  |
|  |   Text Buffer    |  |   Undo / Redo    |  | Extension Mgr   |  |
|  |     (Rope)       |  |      (DAG)       |  | (Zed / TOML)    |  |
|  +------------------+  +------------------+  +-----------------+  |
+-------------------------------+-----------------------------------+
                                | Performs Effects
                                v
+-------------------------------------------------------------------+
|                  Effect Handlers / Backends                       |
|  [ Terminal / ANSI ]  [ Filesystem / Git ]  [ LSP Client ]        |
|  [ PTY / Shell ]      [ Zed Registry HTTP ] [ WASI Host (Lazy) ]  |
+-------------------------------------------------------------------+
```

---

## 4. Layout & UI Anatomy (VS Code / Zed Hybrid)

```text
+-----------------------------------------------------------------------+
| [=] [ main.bl * ] [ buffer.bl ] [ + ]                     [ Run ] [x] | <-- Tab Bar
+---------------+-------------------------------------------------------+
| EXPLORER  EXT | 1 | module editor.buffer                              |
| v src/        | 2 |                                                   |
|   main.bl     | 3 | effect TerminalIO {                               |
|   buffer.bl   | 4 |     op read_event() -> Event                      |
|   mouse.bl    | 5 |     op flush(diff: FrameDiff) -> Unit             |
| > tests/      | 6 | }                                                 |
| README.md     | 7 |                                                   |
|               | 8 | // Highlighted, clickable line numbers            |
+---------------+-------------------------------------------------------+
| TERMINAL  OUTPUT  PROBLEMS                                        [_] | <-- Collapsible Drawer
| $ blood build                                                         |
+-----------------------------------------------------------------------+
| main* | UTF-8 | LF | Blood | Ln 4, Col 12 | LSP: Idle | Ext: 3 [4MB]  | <-- Status Bar
+-----------------------------------------------------------------------+
```

---

## 5. Core Modules Breakdown

All code is one namespace, `potatui`; the folders only sort it. Tests sit beside what they test, in `*_tests.blood`.

| Folder | What is in it |
|---|---|
| `src/main.blood` | The program and its loop |
| `src/desk/` | Processes, downloads and language servers that the app asks for |
| `src/app/` | The editor's state and what it can do: tabs, search, palette, shells, menus, settings |
| `src/input/` | Keys, mouse, the list of commands and the keymap |
| `src/view/` | Drawing, one file for each part of the screen, and themes |
| `src/explorer/` | The file tree, file operations, icons and watching the disk |
| `src/text/` | The text buffer and its rope |
| `src/language/` | Syntax colours, grammars and the language server protocol |
| `src/extensions/` | Zed extensions: reading, installing and running them |

### 5.1. Terminal & Input Backend (`src/main.blood`, `src/desk/`)

* **Raw Mode & Alternate Screen:** Enter/exit cleanly on startup, panic, or `SIGINT`.
* **Mouse Reporting Protocols:** Enable SGR extended mouse mode (`\x1b[?1000h\x1b[?1002h\x1b[?1006h`) to support drag events and terminals wider than 223 columns.
* **Diffed Frame Buffer:** Maintain `prev_grid` and `curr_grid` of `Cell { char, fg, bg, attrs }`. Only emit ANSI escape sequences for cells that changed.

### 5.2. Mouse Interaction Engine (`src/input/mouse.blood`)

Hit-testing system mapping `(x, y)` coordinates to UI regions:

* **Click:** Focus pane, place cursor, switch tab, toggle folder, or click **\[Install\]** on a Zed Marketplace extension.
* **Double/Triple Click:** Select word / select entire line.
* **Drag:** Text selection, scrollbar thumb dragging, split-pane resizing, tab reordering.
* **Wheel:** Smooth vertical/horizontal scrolling inside the hovered pane.
* **Right-Click:** Context menu (Cut, Copy, Paste, Go to Definition, Rename, Reveal in Explorer).

### 5.3. Text Buffer (`src/text/`)

* **Rope Data Structure:** $O(\log n)$ insertions, deletions, and line-to-byte lookups so large files don't stall low-spec CPUs.
* **Line Ending & Encoding Awareness:** Preserve `LF` / `CRLF` and UTF-8 grapheme clusters accurately when mapping mouse clicks to column positions.
* **Undo/Redo Tree:** Store compact edit deltas with timestamp coalescing (group rapid typing into a single undo step).

### 5.4. Command Palette & Keybindings (`src/input/`, `src/app/palette.blood`)

* **Zed-style Palette (`Ctrl+Shift+P` / `Ctrl+P`):** Fuzzy file finder, action runner, and `ext install <extension-id>` command.
* **Declarative Keymap:** JSON/TOML configurable bindings defaulting to VS Code conventions, with Zed-compatible setting overrides.

### 5.5. Zed Marketplace & Extension Engine (`src/extensions/`)

Supporting Zed extensions on low-spec machines works cleanly via a **Tiered Compatibility Architecture** built around `extension.toml` and sandboxed WebAssembly (`wasm32-wasip2`):

* **Tier A — Zero-Runtime Declarative Extensions (0 MB Extra RAM):**
  * **Color Themes (`themes/*.json`):** Map Zed theme palettes and syntax tokens directly to 24-bit TrueColor / 256-color terminal ANSI themes.
  * **Tree-sitter Grammars & Queries (`languages/*/`, `highlights.scm`, `indents.scm`):** Native Tree-sitter highlighting and indentation parsed directly without spawning a separate runtime.
  * **Snippets & Language Configs (`config.toml`, `snippets/`):** Auto-closing brackets, comment toggling, and snippet expansion parsed natively.
* **Tier B — Sandboxed WASM / LSP Extensions (`extension.wasm`):**
  * Host extensions implementing `zed_extension_api::Extension` inside an embedded, lightweight WASI Preview 2 runtime (`Wasmtime` / `Wasmer`).
  * **Capability Gate (Mapped to `blood-lang` Effects):**
    * `process:exec` $\rightarrow$ controlled `Effect::ProcessExec(cmd, args)`
    * `download_file` $\rightarrow$ controlled `Effect::NetDownload(host, path)`
    * `npm:install` $\rightarrow$ opt-in only on low-spec machines (prompts before pulling npm trees)
  * **Lazy & Killable:** Only instantiates an extension's WASM module when a matching filetype or command is triggered; includes a status-bar toggle to suspend the host at any time.
* **Registry Client (`api.zed.dev/extensions` + Local Dev Extensions):**
  * Search, browse metadata/READMEs in a TUI preview pane, download archives, verify checksums, and extract into `~/.config/<ide-name>/extensions/`.
  * Also supports direct GitHub/local directory installs (`extension.toml` + `.wasm`) to bypass public API pagination limits.

### 5.6. Syntax & LSP Integration (`src/language/`)

* **Tier 1 (Instant, Zero-RAM):** Regex/lexer-based fallback highlighting for instant file opening.
* **Tier 2 (Tree-sitter):** Native Tree-sitter bindings powered by installed Zed language extensions.
* **Tier 3 (Lazy LSP):** Spawn language servers *on demand* per workspace/filetype via JSON-RPC over stdio (configured natively or via Tier B WASM extensions). Include a one-click **"Kill / Pause LSP"** button in the status bar to reclaim RAM on low-spec machines.

---

## 6. Effect Signatures (Conceptual `blood-lang`)

```text
effect Filesystem {
    op read_file(path: String) -> Result<String, IoError>
    op write_file(path: String, content: String) -> Result<Unit, IoError>
    op list_dir(path: String) -> Result<List<DirEntry>, IoError>
}

effect Clipboard {
    op get_text() -> String
    op set_text(text: String) -> Unit
}

effect Lsp {
    op notify(method: String, params: Json) -> Unit
    op request(method: String, params: Json) -> Result<Json, LspError>
}

effect ZedRegistry {
    op search_extensions(query: String) -> Result<List<ExtensionMeta>, NetError>
    op download_extension(id: String, version: String) -> Result<Path, NetError>
}

effect WasmExtensionHost {
    op instantiate(ext_id: String, wasm_path: Path) -> Result<Unit, ExtError>
    op invoke_command(ext_id: String, cmd: String, args: Json) -> Result<Json, ExtError>
    op suspend_host() -> Unit
}
```

Separating these effects lets you run the editor logic headlessly in unit tests by simply providing mock handlers.

---

## 7. Phased Roadmap

### Phase 1: Walking Skeleton (MVP)

* \[ \] Raw terminal setup, alternate screen, clean exit.
* \[ \] Basic cell-grid renderer with diffed flushing.
* \[ \] Single-file Rope text buffer with typing, backspace, arrow keys, and `Ctrl+S`.
* \[ \] SGR Mouse click-to-place cursor and wheel scrolling.

### Phase 2: Mouse-First Ergonomics

* \[ \] Click-drag selection, double-click word select, `Ctrl+C`/`X`/`V` clipboard integration (OSC 52 + OS clipboard fallback).
* \[ \] Collapsible File Explorer sidebar with clickable folders/files.
* \[ \] Tab bar with close buttons and mouse-wheel switching.
* \[ \] Status bar with cursor position, dirty indicator, and RAM usage readout.

### Phase 3: Zed / VS Code Polish

* \[ \] Fuzzy file finder (`Ctrl+P`) and Command Palette (`Ctrl+Shift+P`).
* \[ \] Draggable split-pane dividers.
* \[ \] Right-click context menu.
* \[ \] Undo/redo history and multi-file search (`Ctrl+Shift+F`).

### Phase 4: IDE Capabilities & Zed Marketplace Support (Low-Spec Safe)

* \[ \] `extension.toml` manifest parser & local dev-extension loader.
* \[ \] Native Zed Theme, Tree-sitter query (`highlights.scm`, `indents.scm`), and Snippet importer (Tier A plugins).
* \[ \] Extensions Sidebar tab (`Ctrl+Shift+X`) with `api.zed.dev/extensions` search, one-click install/uninstall, and capability toggles.
* \[ \] Embedded terminal drawer (PTY) & Lazy LSP client (`Ctrl+Click` go-to-definition, hover, autocomplete).
* \[ \] Embedded WASI Preview 2 (`wasm32-wasip2`) host for `zed_extension_api` extensions (Tier B plugins) with one-click RAM suspension.

---

## 8. Low-Spec Optimization Checklist

* **Zero-JS Declarative Plugins First:** Parse `extension.toml`, themes, and Tree-sitter queries natively in `blood-lang` so installing 20 themes/languages adds \~0 MB of background RAM.
* **No Node.js / Electron Runtime:** Sandboxed `wasm32-wasip2` modules boot on demand with a fraction of the memory footprint of a JS extension host.
* **Lazy Init:** Never spawn LSP, WASM Extension Host, Git watchers, or search indexers until the user opens a file or invokes the feature.
* **Event-Driven Render Loop:** Block on input/effect events instead of spinning a fixed 60 FPS polling loop when idle (0% idle CPU).
* **Viewport Virtualization:** Only tokenize/highlight and render lines currently visible in the terminal viewport (plus a small buffer).
* **Single Binary Target:** Keep dependencies minimal so the IDE boots instantaneously even over SSH.