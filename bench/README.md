# potatui and Zed benchmark

```sh
python3 bench/bench.py              # both editors, 3 rounds, about 4 minutes
python3 bench/bench.py --quick      # one short round, to check that it works
python3 bench/bench.py --pty-only   # potatui alone, a few seconds a round, for catching regressions
```

Results go to `bench/results/` as Markdown, as an HTML page of graphs, and as JSON with every sample.
`python3 bench/graph.py [results.json]` draws the page again, for the newest results when no file is named. `--help` lists the options.
It needs Python 3, `mango`, `Xwayland`, `kitty` and Zed. `--pty-only` needs only Python and potatui.
It tests the `./potatui` binary as it is, so build first.

## How it works

Both editors run on a hidden display: a headless `mango` with `Xwayland` inside, drawn by the real GPU.
Keys are synthetic and the answers are read from pixels, the same way for both editors.
Each run uses a temporary home folder, so your settings, sessions and open editors are not touched.

potatui needs a terminal, so its on-screen numbers include kitty with default settings.
The "potatui process only" column leaves kitty out. Use it to see where a cost comes from, not to compare with Zed.

| Measurement | Meaning |
|---|---|
| Open | From starting the process until the first line of the file is on screen. |
| Terminal alone | The same for kitty showing one line of text, with no editor in it. potatui cannot open faster. |
| Key to pixel | From the key press until the text changes on screen. |
| Jump to the end | From Ctrl+End until the last line is on screen. |
| CPU | CPU time of the whole process tree, at 20 keys a second. |
| RAM usage | All memory in use (resident), with shared libraries. |
| RAM not shared | Private memory: the part that no other program shares. |

## What was made equal

- Same generated C files (40 KB and 20 MB), window size and 15 px font size.
- No language servers, completion popups, cursor blinking, AI, telemetry or network.
- Editors take turns going first in each round.

## Limits

- Starts are warm: the programs are already in the disk cache. A first start after a reboot is slower.
- If your own Zed is open, its private memory here looks smaller, because the two share pages. Resident memory does not change.
- potatui colours C with its built-in lexer, while Zed builds a full syntax tree. Zed does more work for its CPU time.
- Time in the X server, the compositor and the GPU is not counted, nor is the delay of a real monitor.
- Reading the screen adds a little to every latency, the same for both.
- Other programs disturb the numbers. Close what you can, and compare only runs from the same computer.
