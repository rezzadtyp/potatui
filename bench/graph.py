#!/usr/bin/env python3
"""Draws a benchmark result as an HTML page that needs nothing else.

python3 bench/graph.py [results.json]    # the newest result when no file is named
"""
import json, pathlib, sys
from html import escape

BOTH = [("potatui + kitty", "s1", ("potatui", "potatui/total")), ("Zed", "s2", ("zed", "zed/total"))]
ALL = [BOTH[0], ("potatui process only", "s3", ("potatui/alone",)), BOTH[1]]
ALONE = [("potatui", "s1", ("potatui",))]
# Rows in one panel share one axis, so only sizes that can be compared by eye go together.
PANELS = [
    ("RAM usage", "All memory in use, with shared libraries", "MB", ALL, [
        ("40 KB file", "mem_small_rss_mb"), ("Large file", "mem_large_rss_mb"), ("Large file, after jump to end", "mem_end_rss_mb")]),
    ("Key press to pixels", "Time until the screen shows it", "ms", BOTH, [
        ("Typing, 40 KB file", "type_small_ms"), ("Typing, large file", "type_large_ms"), ("Page Down, large file", "page_down_ms")]),
    ("Opening and jumping", "Launch to text on screen, and Ctrl+End. potatui cannot open faster than its terminal", "ms", BOTH, [
        ("Open 40 KB file", "open_small_ms"), ("Open large file", "open_large_ms"), ("Terminal alone, no editor", "open_terminal_ms"), ("Jump to end, large file", "jump_to_end_ms")]),
    ("CPU time for one key", "The whole process tree", "ms", BOTH, [
        ("Typing, 40 KB file", "type_small_cpu_ms"), ("Typing, large file", "type_large_cpu_ms"), ("Page Down, large file", "page_down_cpu_ms")]),
    ("RAM not shared", "RAM usage without what other programs share", "MB", ALL, [
        ("40 KB file", "mem_small_private_mb"), ("Large file", "mem_large_private_mb"), ("Large file, after jump to end", "mem_end_private_mb")]),
    ("CPU while idle", "Time used in each second", "ms", BOTH, [("Idle", "idle_cpu_ms_per_s")]),
    ("potatui without a terminal", "On a bare pseudo-terminal; do not compare with Zed", "ms", ALONE, [
        ("Open 40 KB file", "pty_open_small_ms"), ("Open large file", "pty_open_large_ms"), ("Typing, 40 KB file", "pty_type_small_ms"),
        ("Typing, large file", "pty_type_large_ms"), ("Page Down, large file", "pty_page_down_ms"), ("Jump to end, large file", "pty_jump_to_end_ms")]),
    ("potatui RAM without a terminal", "On a bare pseudo-terminal; do not compare with Zed", "MB", ALONE, [
        ("40 KB file", "pty_mem_small_mb"), ("Large file", "pty_mem_large_mb"), ("Large file, after jump to end", "pty_mem_end_mb")]),
]


def num(v): return f"{v:,.0f}" if v >= 100 else f"{v:.1f}" if v >= 10 else f"{v:.2f}"


def ticks(top):
    """A round step that gives three to six ticks, and the end of the axis."""
    unit = 10.0 ** -3
    while True:
        for k in (1, 2, 5):
            if top / (unit * k) <= 5:
                n = int(-(-top // (unit * k)))
                return [i * unit * k for i in range(n + 1)]
        unit *= 10


def spread(s):
    """The high end shown by the thin line: p95 for many samples, else the slowest round."""
    return ("p95", s["p95"]) if s["n"] >= 20 else ("range", s["max"])


def panel(metrics, title, note, unit, series, rows):
    got = []
    for label, key in rows:
        m = metrics.get(key, {})
        bars = [(who, css, next((m[k] for k in keys if k in m), None)) for who, css, keys in series]
        if any(s for _, _, s in bars): got.append((label, [b for b in bars if b[2]]))
    if not got: return ""
    marks = ticks(max(spread(s)[1] for _, bars in got for _, _, s in bars) or 1)
    pct = lambda v: f"{100 * v / marks[-1]:.3f}%"
    out = [f'<section><h2>{escape(title)}</h2><p class="note">{escape(note)}, in {unit}</p><div class="plot">']
    table = []
    for label, bars in got:
        out.append(f'<div class="name">{escape(label)}</div><div class="band">')
        out += [f'<i class="grid" style="left:{pct(t)}"></i>' for t in marks]
        for who, css, s in bars:
            kind, high = spread(s)
            low = s["median"] if kind == "p95" else s["min"]
            more = f"p95 {num(high)} {unit}, {s['n']} samples" if kind == "p95" else f"{num(low)} to {num(high)} {unit} in {s['n']} rounds"
            value = f"{num(s['median'])} {unit}"
            out.append(f'<div class="hit" tabindex="0" role="img" aria-label="{escape(f"{label}, {who}: {value}, {more}")}" '
                       f'data-v="{escape(value)}" data-w="{escape(who)}" data-m="{escape(more)}" data-c="{css}">'
                       f'<i class="bar {css}" style="width:{pct(s["median"])}"></i>'
                       f'<i class="span" style="left:{pct(low)};width:{pct(high - low)}"></i>'
                       f'<b style="left:{pct(max(high, s["median"]))}">{num(s["median"])}</b></div>')
            table.append(f"<tr><td>{escape(label)}</td><td>{escape(who)}</td><td>{num(s['median'])}</td><td>{num(s['min'])}</td><td>{num(s['p95'])}</td><td>{num(s['max'])}</td><td>{s['n']}</td></tr>")
        out.append("</div>")
    out.append('<div></div><div class="axis">' + "".join(f'<span style="left:{pct(t)}">{t:,g}</span>' for t in marks) + "</div></div>")
    out.append(f"<details><summary>Table</summary><div class='wide'><table><tr><th></th><th></th><th>Median</th><th>Min</th><th>p95</th><th>Max</th><th>Samples</th></tr>{''.join(table)}</table></div></details></section>")
    return "".join(out)


def page(res):
    info = "".join(f"<dt>{escape(str(k))}</dt><dd>{escape(str(v))}</dd>" for k, v in res["info"].items())
    body = "".join(panel(res["metrics"], *p) for p in PANELS)
    legend = "".join(f'<span><i class="{css}"></i>{escape(who)}</span>' for who, css, keys in ALL if any(k in m for m in res["metrics"].values() for k in keys))
    return TEMPLATE.replace("@LEGEND@", legend).replace("@INFO@", info).replace("@BODY@", body)


TEMPLATE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>potatui and Zed benchmark</title>
<style>
:root { color-scheme: light dark; --page: #f9f9f9; --card: #ffffff; --ink: #191919; --soft: #666666; --grid: #e7e7e7; --base: #c2c2c2; --s1: #257de0; --s2: #f47230; --s3: #00b894; }
@media (prefers-color-scheme: dark) { :root { --page: #0b0b0b; --card: #191919; --ink: #efefef; --soft: #9c9c9c; --grid: #303030; --base: #474747; --s1: #338ced; --s2: #e76624; --s3: #00a888; } }
* { box-sizing: border-box; }
body { margin: 0 auto; max-width: 1180px; padding: 32px 16px; background: var(--page); color: var(--ink); font: 14px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif; }
h1 { font-size: 24px; margin: 0 0 4px; } h2 { font-size: 16px; margin: 0; }
.note, .lead { color: var(--soft); margin: 0 0 16px; }
.legend { display: flex; flex-wrap: wrap; gap: 8px 20px; margin: 0 0 16px; color: var(--soft); }
.legend i { display: inline-block; width: 12px; height: 12px; border-radius: 3px; margin-right: 7px; vertical-align: -1px; }
.legend i.line { height: 2px; border-radius: 0; background: var(--ink); vertical-align: 4px; }
main { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 460px), 1fr)); gap: 16px; }
section { background: var(--card); border-radius: 10px; padding: 18px 20px; min-width: 0; }
.plot { display: grid; grid-template-columns: 140px 1fr; column-gap: 12px; padding-right: 52px; }
.name { align-self: center; text-align: right; color: var(--soft); }
.band { position: relative; padding: 8px 0; }
.grid { position: absolute; top: 0; bottom: 0; width: 1px; background: var(--grid); }
.grid:first-child { background: var(--base); }
.hit { position: relative; height: 24px; outline: none; }
.bar { position: absolute; left: 0; top: 4px; height: 16px; min-width: 1px; border-radius: 0 4px 4px 0; }
.s1 { background: var(--s1); } .s2 { background: var(--s2); } .s3 { background: var(--s3); }
.span { position: absolute; top: 11px; height: 2px; background: var(--ink); }
.hit b { position: absolute; top: 2px; margin-left: 6px; font-weight: 500; white-space: nowrap; background: var(--card); padding: 0 2px; line-height: 20px; }
.hit:hover .bar, .hit:focus-visible .bar { filter: brightness(1.15); }
.hit:focus-visible { outline: 2px solid var(--ink); outline-offset: 1px; }
.axis { position: relative; height: 20px; color: var(--soft); font-size: 12px; font-variant-numeric: tabular-nums; }
.axis span { position: absolute; transform: translateX(-50%); }
details { margin-top: 12px; color: var(--soft); } summary { cursor: pointer; }
.wide { overflow-x: auto; }
table { border-collapse: collapse; margin-top: 8px; width: 100%; font-variant-numeric: tabular-nums; color: var(--ink); }
th, td { padding: 4px 8px 4px 0; text-align: right; border-bottom: 1px solid var(--grid); white-space: nowrap; } th { font-weight: 500; color: var(--soft); }
td:nth-child(-n+2) { text-align: left; }
dl { display: grid; grid-template-columns: max-content 1fr; gap: 2px 16px; margin: 24px 0 0; color: var(--soft); } dd { margin: 0; overflow-wrap: anywhere; }
#tip { position: fixed; pointer-events: none; background: var(--card); border: 1px solid var(--base); border-radius: 8px; padding: 8px 12px; max-width: 280px; }
#tip strong { display: block; font-size: 16px; } #tip span { color: var(--soft); display: block; }
#tip i { display: inline-block; width: 14px; height: 3px; margin-right: 6px; vertical-align: 3px; }
@media (max-width: 520px) { .plot { grid-template-columns: 96px 1fr; } section { padding: 16px 12px; } }
</style></head><body>
<h1>potatui and Zed benchmark</h1>
<p class="lead">Shorter bars are better. Each panel has its own scale.</p>
<div class="legend">@LEGEND@<span><i class="line"></i>spread: slowest and fastest round, or up to p95 with 20 samples or more</span></div>
<main>@BODY@</main>
<dl>@INFO@</dl>
<div id="tip" hidden><strong></strong><span><i></i><em style="font-style:normal"></em></span><span></span></div>
<script>
const tip = document.getElementById("tip"), [value, who, more] = tip.children;
function show(e) {
  const d = e.currentTarget.dataset, r = e.currentTarget.getBoundingClientRect();
  value.textContent = d.v; who.lastChild.textContent = d.w; who.firstChild.className = d.c; more.textContent = d.m;
  tip.hidden = false;
  const x = e.clientX ?? r.left, y = e.clientY ?? r.bottom;
  tip.style.left = Math.max(8, Math.min(x + 14, innerWidth - tip.offsetWidth - 8)) + "px";
  tip.style.top = (y + 16 + tip.offsetHeight > innerHeight ? y - tip.offsetHeight - 12 : y + 16) + "px";
}
for (const h of document.querySelectorAll(".hit")) {
  h.addEventListener("pointermove", show); h.addEventListener("focus", show);
  for (const e of ["pointerleave", "blur"]) h.addEventListener(e, () => { tip.hidden = true; });
}
</script></body></html>
"""

if __name__ == "__main__":
    found = sorted((pathlib.Path(__file__).resolve().parent / "results").glob("*.json"))
    if len(sys.argv) < 2 and not found: sys.exit("no results yet: run bench/bench.py first")
    src = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else found[-1]
    out = src.with_suffix(".html")
    out.write_text(page(json.loads(src.read_text())))
    print(out)
