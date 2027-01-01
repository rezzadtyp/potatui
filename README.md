<img src="assets/potatui.jpeg" alt="A pixel-art potato, the potatui logo" width="200">

# potatui

A mouse-first code editor for the terminal. Click, drag, scroll and right-click as you would in a desktop editor, with the shortcuts you already know. No modes to learn.

![potatui with a file open, the explorer on the left and a terminal below](docs/screenshot.png)

- **Light:** about 8 MB of memory with a small file open and 30 MB with a 20 MB file, plus your terminal's own.
- **Made for the mouse:** tabs, split panes, scrollbars and dividers you can drag, and a right-click menu on everything.
- **Works with Zed extensions:** install themes, languages and snippets from Zed's marketplace.
- **Batteries included:** file explorer, search in all files, image viewer, terminals, language servers and a command palette.

[Install](#install) · [First steps](#first-steps) · [Shortcuts](#shortcuts) · [Settings](#settings) · [Themes](#themes-and-extensions) · [Build from source](#build-from-source) · [Troubleshooting](#troubleshooting)

> [!NOTE]
> potatui is young (version 0.2.0). Keep your work in Git, and expect rough edges.

## Install

You need 64-bit Linux on an Intel or AMD processor, and `curl`, `tar` and `sha256sum`, which most systems already have.

```sh
curl -fsSL https://raw.githubusercontent.com/rezzadtyp/potatui/main/install.sh | bash
```

This downloads the latest release, checks it, and puts `potatui` in `~/.local/bin`. It doesn't need `sudo`. If that folder isn't in your `PATH`, the installer shows the line to add.

| To | Run |
|---|---|
| **Update** | The same command again |
| **Uninstall** | `curl -fsSL https://raw.githubusercontent.com/rezzadtyp/potatui/main/install.sh \| bash -s -- --uninstall` |
| **Install somewhere else** | `curl -fsSL https://raw.githubusercontent.com/rezzadtyp/potatui/main/install.sh \| POTATUI_BIN=~/bin bash` |

Uninstalling keeps your settings and extensions. To remove those too, delete `~/.config/potatui`.

<details>
<summary>Install by hand</summary>

1. Download `potatui-linux-x86_64.tar.gz` and `potatui-linux-x86_64.tar.gz.sha256` from the [latest release](https://github.com/rezzadtyp/potatui/releases/latest).
2. In the folder you saved them to, run:

   ```sh
   sha256sum -c potatui-linux-x86_64.tar.gz.sha256
   tar -xzf potatui-linux-x86_64.tar.gz potatui
   mkdir -p ~/.local/bin && mv potatui ~/.local/bin/
   ```

</details>

There are no builds for macOS, Windows or ARM yet.

### Optional programs

potatui runs without these, and uses them when they are there:

| Program | For |
|---|---|
| `wl-clipboard` (Wayland) or `xclip` (X11) | Pasting text copied in other programs |
| `git` | Colours for files that are not committed |
| A [language server](#language-servers) | Completions, errors and Go to Definition |
| `npm` | Extensions that install their language server with it |
| A [Nerd Font](https://www.nerdfonts.com) | The Nerd Font icon set |

## First steps

```sh
potatui              # open this folder
potatui ~/my-project # open another folder
potatui main.rs      # open one file
```

- **Open a file:** click it in the explorer, or press `Ctrl+P` and type part of its name.
- **Scroll sideways:** hold `Alt` and turn the wheel, swipe sideways on a touchpad, or drag the bar under the code. In the sidebar, `Alt` and the wheel show the rest of long names.
- **Find any command:** press `F1` and type what you want to do.
- **See what you can do with something:** right-click it.
- **Quit:** press `Ctrl+Q`.

![The right-click menu in the editor](docs/right-click.png)

### Sidebar icons

The three icons at the top of the sidebar open Files, Search and Extensions. Point at one to see its name in the status bar. They need a [Nerd Font](https://www.nerdfonts.com) in your terminal, whichever file icons you choose.

### Move the sidebar

Right-click the status bar and choose **Move Sidebar to the Right**, or press `F1` and type `move sidebar`. potatui remembers your choice.

### Look at images

Open an image like any other file. potatui shows PNG, JPEG, GIF (the first frame), WebP, BMP, TIFF, TGA, QOI and PPM, scaled down to fit the pane. In kitty and Ghostty you see the real picture. Other terminals, and tmux, get a coarse version made of coloured blocks.

### See what is not committed

In a Git repository, names in the sidebar and on tabs are coloured until you commit:

| Colour in the default theme | Meaning |
|---|---|
| Green | New file |
| Yellow | Changed since the last commit |
| Red | Merge conflict |
| Grey | Ignored by Git |

A folder takes the colour of the changes inside it. The colours are the theme's `ok`, `warning` and `error`, which you can change under `[colors]`. This needs `git` on your computer.

### Copy from the terminal

Drag over text in the terminal panel to select it, double-click for a word or path, or triple-click for a line. Then press `Ctrl+C`, or right-click and choose **Copy**. When nothing is selected, `Ctrl+C` interrupts the program as usual.

### Work with files

| Action | How |
|---|---|
| **New file** | Click a folder, then press `Ctrl+N` |
| **New folder** | `Ctrl+Alt+N` |
| **Rename** | `F2` in the sidebar |
| **Move** | Drag it onto a folder, or press `m` in the sidebar |
| **Delete** | `Delete` in the sidebar, then confirm |

You can type a path such as `a/b/file.rs` for a new file, and missing folders are made for you. These actions never overwrite a file that already exists.

> [!WARNING]
> Delete is permanent. Files don't go to the trash.

## Shortcuts

Press `Alt+/` in potatui for the full list, which you can search. These are the ones to start with:

| Key | Action |
|---|---|
| `Ctrl+P` | Go to a file |
| `F1` or `Ctrl+Shift+P` | Command palette |
| `Ctrl+S` / `Ctrl+W` | Save / close the tab |
| `Ctrl+Z` / `Ctrl+Y` | Undo / redo |
| `Ctrl+F` / `Ctrl+Alt+F` | Find in this file / in all files |
| `Ctrl+G` | Go to a line |
| `Ctrl+/` | Toggle comment |
| `Alt+K` or `Ctrl+Shift+K` | Delete the line, or all selected lines |
| `Alt+Backspace` | Delete the word before the cursor (`Ctrl` works too in some terminals) |
| `F12` / `F2` | Go to definition / rename symbol |
| `Ctrl+Space` | Suggestions |
| `F8` / `Shift+F8` | Next / previous problem |
| `Alt+Left` / `Alt+Right` | Move by word (`Ctrl` works too) |
| `Alt+-` / `Alt+=` | Go back / forward |
| `Ctrl+B` | Show or hide the sidebar |
| `` Ctrl+` `` | Show or hide the terminal |
| `Ctrl+\` | Split the editor |
| `Alt+1` to `Alt+9` | Go to that tab |
| `F5` | Build the project |
| `Alt+T` / `Alt+I` | Choose a theme / file icons |
| `Alt+,` | Settings |

`F5` picks the build command from your project: `cargo build`, `go build ./...`, `make`, `npm run build` or `blood build`. Set your own with `command` under `[build]` in the settings.

## Settings

Press `Alt+,` to open `~/.config/potatui/settings.toml`. The file explains every setting, and changes apply when you save.

```toml
theme = "Potatui Dark"
icons = "Symbols"        # Symbols, Nerd Font, Emoji, Letters or None
transparent = true       # leave this out to let the theme decide

[editor]
tab_size = 4

[sidebar]
position = "right"       # or "left"

[terminal]
position = "right"       # or "bottom"

# One kind of file
[language.go]
insert_spaces = false

# Your own colours, on top of the theme
[colors]
accent = "#ff8800"

# Give a key a command, or false to free it
[keys]
ctrl-d = "editor::SelectLine"
```

If you have a Zed `keymap.json`, copy it to `~/.config/potatui/keymap.json` to use the shortcuts for commands that potatui also has. Keys in `settings.toml` win over it.

## Themes and extensions

potatui comes with six themes: Potatui Dark, Light, Midnight, Forest, Rose and Sand. Press `Alt+T` to try them.

To add more from [Zed's marketplace](https://zed.dev/extensions):

1. Press `Ctrl+Shift+X`, type a name such as `dracula`, and press `Enter`.
2. Click **Get**.
3. For a theme, press `Alt+T` and pick it.

You can also paste a `https://github.com/...` address into the search box. Extensions can run programs and download files by default, and can use `npm` only if you turn it on. You can switch each of these off or on for every extension in the extensions panel, so install only what you trust.

**Transparent background:** themes that ask for it are see-through by themselves. For any other theme, right-click the status bar and choose **Transparent Background**. Your terminal decides how see-through it is, for example with `background_opacity 0.8` in kitty.

<details>
<summary>Make your own theme</summary>

Create two files, then restart potatui and press `Alt+T`.

`~/.config/potatui/extensions/my-theme/extension.toml`

```toml
id = "my-theme"
name = "My Theme"
version = "1.0.0"
```

`~/.config/potatui/extensions/my-theme/themes/my-theme.json`

```json
{
  "themes": [{
    "name": "My Theme",
    "appearance": "dark",
    "style": {
      "editor.background": "#1a1b26",
      "editor.foreground": "#c0caf5",
      "text.accent": "#7aa2f7",
      "panel.background": "#16161e",
      "syntax": {
        "keyword": { "color": "#bb9af7" },
        "string": { "color": "#9ece6a" },
        "comment": { "color": "#565f89", "font_style": "italic" }
      }
    }
  }]
}
```

</details>

## Language servers

Install the server for your language, and potatui starts it when you open a matching file.

| Language | Server |
|---|---|
| Rust | `rust-analyzer` |
| C, C++ | `clangd` |
| Go | `gopls` |
| Python | `pyright-langserver` |
| JavaScript, TypeScript | `typescript-language-server` |
| Lua | `lua-language-server` |
| Zig | `zls` |
| TOML | `taplo` |
| Blood | `blood` |

Extensions can add others. To choose a different one yourself:

```toml
[language.py]
server = ["pylsp"]
```

## Speed

Compared with Zed on a 2013 laptop processor (Intel Core i5-4300U). Lower is better.

| | potatui in kitty | Zed |
|---|--:|--:|
| Typing in a 40 KB file, key to screen | 6.7 ms | 31 ms |
| Page Down in a 20 MB file | 14 ms | 69 ms |
| Open a 20 MB file | 468 ms | 579 ms |
| Open a 40 KB file | 459 ms | 453 ms |
| Jump to the end of a 20 MB file | 14.8 ms | 14.6 ms |
| Memory with a 40 KB file open | 170 MB | 259 MB |
| Memory with a 20 MB file open | 190 MB | 458 MB |

These are medians from 29 December 2026 with potatui 0.1.0 and Zed 1.33.0. kitty is counted in potatui's numbers, and accounts for about 430 ms of each opening time and most of the memory. The comparison isn't perfect: for example, Zed builds a full syntax tree and potatui's built-in colouring doesn't. See the [method and its limits](bench/README.md) and the [full results](bench/results/20261229-125727.md).

## Build from source

potatui is written in [Blood](https://github.com/anomalyco/blood). Blood is in early development, so a newer version may not build potatui. This version was built with Blood 0.0.26.

### 1. Install the tools

You need Git and Clang 16 or newer:

```sh
sudo pacman -S git clang      # Arch
sudo apt install git clang    # Debian, Ubuntu
sudo dnf install git clang    # Fedora
```

Check with `clang --version`, because older releases of Debian and Ubuntu ship an older Clang. Then install Blood:

```sh
curl -fsSL https://blood-lang.org/install.sh | sh
export PATH="$HOME/.blood/bin:$PATH"
blood --version
```

Add the `export` line to `~/.bashrc` or `~/.zshrc` to keep it.

### 2. Build and run

```sh
git clone https://github.com/rezzadtyp/potatui.git
cd potatui
blood build -o ./potatui
./potatui
```

The first build takes a minute or more. On a processor without AVX2 (before Intel Haswell or AMD Zen), run `BLOOD_CPU=generic blood build -o ./potatui`.

### 3. Run it from anywhere

```sh
mkdir -p ~/.local/bin
ln -s "$PWD/potatui" ~/.local/bin/potatui
```

This is a link, so the command always runs your latest build.

### Work on the code

```sh
blood check   # find mistakes quickly
blood test    # run all tests
blood lint    # style advice
```

| Folder | What is in it |
|---|---|
| `src/main.blood` | The program and its main loop |
| `src/app/` | The editor's state and what it can do |
| `src/input/` | Keyboard, mouse, commands and shortcuts |
| `src/view/` | Drawing and themes |
| `src/explorer/` | File tree and file operations |
| `src/text/` | The text buffer |
| `src/language/` | Syntax colours and language servers |
| `src/extensions/` | Zed extensions |
| `src/desk/` | Processes and downloads |
| `fixtures/` | Files that the tests read |
| `bench/` | The benchmark |

Tests sit next to the code they check, in `*_tests.blood`. [BLUEPRINT.md](BLUEPRINT.md) explains the design.

### Make a release

`release.sh` builds one file that needs no other libraries, so it runs on any 64-bit Intel or AMD Linux. It needs musl (`sudo pacman -S musl` or `sudo apt install musl-dev`).

```sh
./release.sh
```

Then create a GitHub release and upload both files from `dist/`. `install.sh` always downloads the latest release.

## Troubleshooting

- **`potatui: command not found`:** add `export PATH="$HOME/.local/bin:$PATH"` to `~/.bashrc` or `~/.zshrc`, then open a new terminal.
- **A shortcut does nothing:** some terminals keep keys such as `Ctrl+Shift+P` for themselves or can't send them. Use `F1` instead, or choose another key under `[keys]`.
- **Icons show as boxes:** press `Alt+I` and pick **Symbols** or **Letters**, or use a Nerd Font in your terminal.
- **Pasting from other programs doesn't work:** install `wl-clipboard` on Wayland or `xclip` on X11.
- **The background isn't transparent:** turn on transparency in your terminal first, then right-click the status bar and choose **Transparent Background**.
- **No completions or errors:** check that the [language server](#language-servers) is installed. The status bar shows its state after `LSP:`.
- **Images look blocky:** your terminal can't show real pictures inside potatui. Use kitty or Ghostty, outside tmux.

Found a bug? [Open an issue](https://github.com/rezzadtyp/potatui/issues) with your terminal's name and what you did.

## License

[MIT](LICENSE). Some files in `fixtures/` come from other projects and keep their own licenses.
