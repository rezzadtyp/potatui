#!/usr/bin/env python3
"""End-to-end benchmark: potatui (inside kitty) against Zed.

Both run on a hidden, GPU-backed display: a headless mango compositor with Xwayland inside.
Input is synthetic (XTEST) and results are read from pixels, so both are measured the same way.
Your own editors, settings and desktop are not touched. See README.md.
"""
import argparse, ctypes as C, datetime, fcntl, json, os, pathlib, platform, pty, random, re
import select, shutil, signal, statistics, struct, subprocess, sys, tempfile, termios, time

import graph

HERE = pathlib.Path(__file__).resolve().parent
START_BLOCKS, END_BLOCKS = 16, 24   # marker lengths on the first and the last line
FONT_PX = 15
now = time.perf_counter


# ---------------------------------------------------------------- X11

class XImage(C.Structure):
    _fields_ = [("width", C.c_int), ("height", C.c_int), ("xoffset", C.c_int), ("format", C.c_int),
                ("data", C.c_void_p), ("byte_order", C.c_int), ("bitmap_unit", C.c_int),
                ("bitmap_bit_order", C.c_int), ("bitmap_pad", C.c_int), ("depth", C.c_int),
                ("bytes_per_line", C.c_int), ("bits_per_pixel", C.c_int)]


ERR = C.CFUNCTYPE(C.c_int, C.c_void_p, C.c_void_p)
_ignore = ERR(lambda d, e: 0)   # windows may vanish between two calls


class Display:
    def __init__(self, name):
        x, t = C.CDLL("libX11.so.6"), C.CDLL("libXtst.so.6")
        P, U, I = C.c_void_p, C.c_ulong, C.c_int
        for lib, fn, res, args in [
            (x, "XOpenDisplay", P, [C.c_char_p]), (x, "XDefaultRootWindow", U, [P]),
            (x, "XGetImage", C.POINTER(XImage), [P, U, I, I, C.c_uint, C.c_uint, U, I]),
            (x, "XDestroyImage", I, [C.POINTER(XImage)]), (x, "XSync", I, [P, I]),
            (x, "XStringToKeysym", U, [C.c_char_p]), (x, "XKeysymToKeycode", C.c_ubyte, [P, U]),
            (x, "XQueryTree", I, [P, U, C.POINTER(U), C.POINTER(U), C.POINTER(C.POINTER(U)), C.POINTER(C.c_uint)]),
            (x, "XGetGeometry", I, [P, U, C.POINTER(U)] + [C.POINTER(I)] * 2 + [C.POINTER(C.c_uint)] * 4),
            (x, "XkbLockModifiers", I, [P, C.c_uint, C.c_uint, C.c_uint]), (x, "XSetInputFocus", I, [P, U, I, U]), (x, "XFree", I, [P]),
            (x, "XMoveResizeWindow", I, [P, U, I, I, C.c_uint, C.c_uint]), (x, "XSetErrorHandler", P, [ERR]),
            (t, "XTestFakeKeyEvent", I, [P, C.c_uint, I, U]), (t, "XTestFakeMotionEvent", I, [P, I, I, I, U]),
        ]:
            f = getattr(lib, fn); f.restype, f.argtypes = res, args
        x.XSetErrorHandler(_ignore)
        self.x, self.t = x, t
        self.d = x.XOpenDisplay(name.encode())
        if not self.d: raise RuntimeError(f"cannot open display {name}")
        self.root = x.XDefaultRootWindow(self.d)
        self.w, self.h = self.size(self.root)

    def size(self, win):
        r, i, w, h, u = C.c_ulong(), C.c_int(), C.c_uint(), C.c_uint(), C.c_uint()
        ok = self.x.XGetGeometry(self.d, win, r, i, C.c_int(), w, h, u, C.c_uint())
        return (w.value, h.value) if ok else (0, 0)

    def grab(self, box=None):
        """Raw BGRX bytes of a box (x, y, w, h) of the screen."""
        x, y, w, h = box or (0, 0, self.w, self.h)
        p = self.x.XGetImage(self.d, self.root, x, y, w, h, 0xFFFFFFFF, 2)
        if not p: raise RuntimeError("cannot read the screen")
        i = p.contents
        assert i.bits_per_pixel == 32 and i.bytes_per_line == w * 4
        out = C.string_at(i.data, w * h * 4)
        self.x.XDestroyImage(p)
        return out

    def key(self, name, ctrl=False):
        """Presses and releases a key. Returns the time just before the press was sent."""
        code = self.x.XKeysymToKeycode(self.d, self.x.XStringToKeysym(name.encode()))
        # Without a real keyboard, pressing Control does not change the modifier state here. Set it directly.
        if ctrl: self.x.XkbLockModifiers(self.d, 0x100, 4, 4); self.x.XSync(self.d, 0); time.sleep(0.05)
        t = now()
        for down in (1, 0): self.t.XTestFakeKeyEvent(self.d, code, down, 0)
        self.x.XSync(self.d, 0)
        if ctrl: self.x.XkbLockModifiers(self.d, 0x100, 4, 0); self.x.XSync(self.d, 0)
        return t

    def focus_window(self):
        """Gives the biggest window the whole screen and the keyboard. There is no window manager to do it."""
        a, b, kids, n = C.c_ulong(), C.c_ulong(), C.POINTER(C.c_ulong)(), C.c_uint()
        self.x.XQueryTree(self.d, self.root, a, b, C.byref(kids), n)
        wins = [kids[i] for i in range(n.value)]
        if n.value: self.x.XFree(kids)
        big = [w for w in wins if self.size(w)[0] > 300]
        if not big: return False
        if self.size(big[-1]) != (self.w, self.h):
            self.x.XMoveResizeWindow(self.d, big[-1], 0, 0, self.w, self.h)
        self.x.XSetInputFocus(self.d, big[-1], 1, 0)
        self.t.XTestFakeMotionEvent(self.d, -1, self.w - 60, self.h // 2, 0)
        self.x.XSync(self.d, 0)
        return True

    def ppm(self, path):
        b = self.grab()
        rgb = bytearray(self.w * self.h * 3)
        rgb[0::3], rgb[1::3], rgb[2::3] = b[2::4], b[1::4], b[0::4]
        path.write_bytes(b"P6 %d %d 255\n" % (self.w, self.h) + rgb)


def blocks_in_row(row):
    """Length of the longest `X X X X` run pattern in a row of pixels: evenly spaced, equal blocks."""
    g = row[1::4]
    if max(g) - min(g) < 40: return 0
    back = max(set(g), key=g.count)   # works for light and dark themes
    bits = bytes(49 if abs(v - back) > 35 else 48 for v in g).decode()
    runs = [(m.group()[0], len(m.group())) for m in re.finditer(r"0+|1+", bits)]
    best = 0
    for start in range(len(runs)):
        if runs[start][0] != "1" or not 5 <= runs[start][1] <= 20: continue
        n, i = 1, start
        while i + 2 < len(runs) and all(abs(runs[i + k][1] - runs[start][1]) <= 2 for k in (1, 2)):
            n, i = n + 1, i + 2
        best = max(best, n)
        if best >= START_BLOCKS: break
    return best


def wait_marker(x, blocks, timeout, alive, focus=False, last=None):
    """Waits until the marker with this many blocks is on screen. Returns when that was.
    Rows that are the same as in the picture `last` are not searched."""
    end = now() + timeout
    while now() < end:
        if focus and x.focus_window(): focus = False
        t, img = now(), x.grab()
        if img != last:
            stride = x.w * 4
            for y in range(0, x.h, 5):
                row = img[y * stride:(y + 1) * stride]
                if last and row == last[y * stride:(y + 1) * stride]: continue
                if blocks_in_row(row) == blocks: return t
            last = img
        if not alive(): raise RuntimeError("the editor ended early")
        time.sleep(0.002)
    raise TimeoutError(f"the {blocks}-block marker did not appear in {timeout} s")


def quiet(x, still=0.4, timeout=20, box=None):
    """Waits until the screen has not changed for a while."""
    last, since, end = x.grab(box), now(), now() + timeout
    while now() < end:
        time.sleep(0.02)
        img = x.grab(box)
        if img != last: last, since = img, now()
        elif now() - since > still: return True
    return False


# ---------------------------------------------------------------- processes

def tree(pid):
    kids = {}
    for p in os.listdir("/proc"):
        if not p.isdigit(): continue
        try: s = pathlib.Path("/proc", p, "stat").read_text()
        except OSError: continue
        kids.setdefault(int(s[s.rindex(")") + 2:].split()[1]), []).append(int(p))
    out, todo = [], [pid]
    while todo:
        q = todo.pop(); out.append(q); todo += kids.get(q, [])
    return out


def comm(pid):
    try: return pathlib.Path(f"/proc/{pid}/comm").read_text().strip()
    except OSError: return ""


def cpu_ns(pids):
    """Nanoseconds on a CPU for each live thread."""
    out = {}
    for p in pids:
        try:
            for t in os.listdir(f"/proc/{p}/task"):
                out[t] = int(pathlib.Path(f"/proc/{p}/task/{t}/schedstat").read_text().split()[0])
        except OSError: pass
    return out


def cpu_ms(a, b):
    return sum(v - a.get(t, 0) for t, v in b.items()) / 1e6


def memory(pids):
    """Resident and private megabytes. Private leaves out pages other programs could share."""
    rss = priv = 0
    for p in pids:
        try: s = pathlib.Path(f"/proc/{p}/smaps_rollup").read_text()
        except OSError: continue
        f = {k: int(v) for k, v in re.findall(r"^(\w+):\s+(\d+) kB", s, re.M)}
        rss += f["Rss"]; priv += f["Private_Clean"] + f["Private_Dirty"]
    return rss / 1024, priv / 1024


def stop(p):
    if not p: return
    pids = tree(p.pid)
    for sig in (signal.SIGTERM, signal.SIGKILL):
        for q in pids:
            try: os.kill(q, sig)
            except ProcessLookupError: pass
        try: p.wait(3); break
        except subprocess.TimeoutExpired: pass
    for q in pids[1:]:
        try: os.kill(q, signal.SIGKILL)
        except ProcessLookupError: pass


# ---------------------------------------------------------------- setup

def write_source(path, size):
    """Repeatable C source of about `size` bytes, with a marker on its first and last lines."""
    r = random.Random(7)
    words = "alpha beta gamma delta node index count value buffer state".split()
    with open(path, "w") as f:
        f.write("// " + "█ " * START_BLOCKS + "\n\n")
        for _ in range(30): f.write("// plain comment line used as the typing target\n")
        n, i = 2000, 0
        while n < size:
            a, b, c = (r.choice(words) for _ in range(3))
            s = (f"static int {a}_{i}(int {b}, const char *{c}) {{\n"
                 f"    /* {a} {b} {c} */\n"
                 f"    int total = {r.randrange(9999)};\n"
                 f"    for (int i = 0; i < {b}; i++) {{ total += {c}[i] * {r.randrange(99)}; }}\n"
                 f"    return total ? printf(\"{a} %d\\n\", total) : 0;\n}}\n\n")
            f.write(s); n += len(s); i += 1
        f.write("// " + "█ " * END_BLOCKS + "end")   # the text keeps a block cursor away from the marker


class Lab:
    """A temporary home, a project for each file, and the hidden display."""
    def __init__(self, args):
        self.args, self.procs, self.display = args, [], None
        self.dir = pathlib.Path(tempfile.mkdtemp(prefix="potbench-"))
        self.home, self.run = self.dir / "home", self.dir / "run"
        self.run.mkdir(mode=0o700)
        zed, pot = self.dir / "zed/config", self.home / ".config/potatui"
        zed.mkdir(parents=True); pot.mkdir(parents=True)
        # Same conditions for both: no language server, no completion popups, no blinking, no network.
        (zed / "settings.json").write_text(json.dumps({
            "auto_update": False, "telemetry": {"diagnostics": False, "metrics": False},
            "enable_language_server": False, "show_completions_on_input": False,
            "show_edit_predictions": False, "agent": {"enabled": False}, "disable_ai": True,
            "cursor_blink": False, "cursor_animation": {"enabled": False},
            "buffer_font_size": FONT_PX, "theme": "One Dark", "restore_on_startup": "none",
            "session": {"trust_all_worktrees": True}, "auto_install_extensions": {"html": False}}))
        (pot / "settings.toml").write_text("[language_servers]\nenabled = false\n")
        self.files = {}
        for name, size in (("small", 40_000), ("large", int(args.large_mb * 1e6))):
            d = self.dir / name; d.mkdir()
            write_source(d / "main.c", size)
            self.files[name] = d / "main.c"

    def env(self, **more):
        keep = {k: os.environ[k] for k in ("PATH", "LANG", "USER", "LOGNAME") if k in os.environ}
        return keep | {"HOME": str(self.home), "XDG_RUNTIME_DIR": str(self.run), "SHELL": "/bin/sh"} | more

    def start_display(self):
        conf = self.dir / "mango.conf"; conf.write_text("")
        log = open(self.dir / "display.log", "w")
        self.procs.append(subprocess.Popen(
            ["mango", "-c", str(conf)], stdout=log, stderr=log,
            env=self.env(WLR_BACKENDS="headless", WLR_LIBINPUT_NO_DEVICES="1")))
        end = now() + 10
        while not (socks := [p.name for p in self.run.glob("wayland-*") if p.suffix != ".lock"]):
            if now() > end: raise RuntimeError(f"no compositor, see {log.name}")
            time.sleep(0.05)
        r, w = os.pipe()
        self.procs.append(subprocess.Popen(
            ["Xwayland", "-geometry", "1280x720", "-noreset", "-nolisten", "tcp", "-ac", "-displayfd", str(w)],
            stdout=log, stderr=log, pass_fds=[w], env=self.env(WAYLAND_DISPLAY=socks[0])))
        os.close(w)
        number = b""
        while not number.endswith(b"\n"):   # it writes the newline separately and dies if nobody reads it
            got = os.read(r, 16) if select.select([r], [], [], 10)[0] else b""
            if not got: raise RuntimeError("Xwayland did not start:\n" + pathlib.Path(log.name).read_text()[-1000:])
            number += got
        os.close(r)
        self.display = ":" + number.decode().strip()
        time.sleep(1)   # the compositor resizes the X screen once
        return Display(self.display)

    def command(self, editor, file):
        if editor == "zed":
            return [self.args.zed, "--user-data-dir", str(self.dir / "zed"), str(file.parent), str(file)]
        run = [str(self.args.potatui), str(file)]
        if editor == "terminal":   # the same terminal and first line, with nothing to start inside it
            mark = self.dir / "mark"; mark.write_text("// " + "█ " * START_BLOCKS + "\n")
            run = ["sh", "-c", f"cat {mark}; exec sleep 60"]
        return ["kitty", "--config", "NONE", "-o", "remember_window_size=no", "-o", "initial_window_width=1280",
                "-o", "initial_window_height=720", "-o", f"font_size={FONT_PX * 0.75}", "-o", "cursor_blink_interval=0",
                "-o", "update_check_interval=0", *run]

    def launch(self, editor, file):
        log = open(self.dir / f"{editor}.log", "a")
        return subprocess.Popen(["unshare", "-c", "-n", *self.command(editor, file)], cwd=file.parent,
                                env=self.env(DISPLAY=self.display, ZED_WINDOW_SIZE="1280,720", ZED_WINDOW_POSITION="0,0"),
                                stdin=subprocess.DEVNULL, stdout=log, stderr=log)

    def close(self):
        for p in reversed(self.procs): stop(p)
        shutil.rmtree(self.dir, ignore_errors=True)


# ---------------------------------------------------------------- measurements on screen

def parts(p):
    """Processes by role: everything, and potatui without its terminal."""
    all_ = tree(p.pid)
    return {"total": all_, "alone": [q for q in all_ if comm(q) == "potatui"]}


def typing_strip(x):
    """Finds the pixels of the line being typed on, by typing one letter and looking for the change."""
    box = (0, 100, x.w, x.h - 200)
    a = x.grab(box); x.key("m"); time.sleep(0.3); quiet(x, 0.2, box=box); b = x.grab(box)
    stride = x.w * 4
    rows = [y for y in range(box[3]) if a[y * stride:(y + 1) * stride] != b[y * stride:(y + 1) * stride]]
    if not rows or rows[-1] - rows[0] > 60: raise RuntimeError(f"cannot find the typed line (rows {rows[:1]}..{rows[-1:]})")
    # Columns too: a sidebar redraw must not count as an answer.
    cols = [c for y in rows for c in range(x.w) if a[y * stride + c * 4:y * stride + c * 4 + 4] != b[y * stride + c * 4:y * stride + c * 4 + 4]]
    left = max(min(cols) - 20, 0)
    return (left, 100 + rows[0], min(480, x.w - left), rows[-1] - rows[0] + 1)


def latency(x, key, box, rnd):
    """Milliseconds from a key press to the first changed pixel in the box."""
    before = x.grab(box)
    t = x.key(key)
    while now() - t < 5:
        if x.grab(box) != before:
            ms = (now() - t) * 1000
            time.sleep(rnd.uniform(0.05, 0.09))   # a new phase against the screen's refresh each time
            return ms
        time.sleep(0.0002)
    raise TimeoutError(f"no answer to {key}")


def letters(n):
    """Letters, then as many backspaces, over and over: the line never leaves its strip."""
    out = []
    while len(out) < n: out += list("thequickbrownfoxjumps") + ["BackSpace"] * 21
    return out[:n - n % 42 or 42]


def paced(x, keys, p, who):
    """CPU milliseconds per key at 20 keys a second, without reading the screen."""
    pids = parts(p)
    a = {k: cpu_ns(v) for k, v in pids.items()}
    t = now()
    for i, k in enumerate(keys):
        time.sleep(max(0, t + i * 0.05 - now())); x.key(k)
    time.sleep(0.5)
    b = {k: cpu_ns(v) for k, v in pids.items()}
    return {k: cpu_ms(a[k], b[k]) / len(keys) for k in who}


def opens(lab, x, editors, turn, add):
    """Launches only. They vary more than anything else here, so they get more samples."""
    todo = [(e, s) for e in editors for s in ("small", "large")] + ([("terminal", "small")] if "potatui" in editors else [])
    for e, size in todo[turn % len(todo):] + todo[:turn % len(todo)]:
        t0 = now(); p = lab.launch(e, lab.files[size])
        try: ms = (wait_marker(x, START_BLOCKS, 30, lambda: p.poll() is None, focus=True) - t0) * 1000
        finally: stop(p)
        add(*(("open_terminal_ms", "potatui") if e == "terminal" else (f"open_{size}_ms", e)), ms)
        time.sleep(0.3)


def on_screen(lab, x, editor, scale, shots, add):
    """One round for one editor."""
    who = ("total",) if editor == "zed" else ("total", "alone")
    rnd = random.Random(1)
    keys = letters(scale["keys"])
    for size in ("small", "large"):
        original = lab.files[size].stat().st_size
        t0 = now(); p = lab.launch(editor, lab.files[size])
        try:
            alive = lambda: p.poll() is None
            add(f"open_{size}_ms", editor, (wait_marker(x, START_BLOCKS, 30, alive, focus=True) - t0) * 1000)
            x.focus_window(); quiet(x); time.sleep(scale["settle"])
            if shots: x.ppm(shots / f"{editor}-{size}.ppm")
            pids = parts(p)
            for k in who:
                rss, priv = memory(pids[k])
                add(f"mem_{size}_rss_mb", (editor, k), rss); add(f"mem_{size}_private_mb", (editor, k), priv)
            if size == "small":
                a = {k: cpu_ns(pids[k]) for k in who}; time.sleep(scale["idle"])
                for k in who: add("idle_cpu_ms_per_s", (editor, k), cpu_ms(a[k], cpu_ns(pids[k])) / scale["idle"])
            for _ in range(12): x.key("Down"); time.sleep(0.03)
            x.key("End"); quiet(x)
            strip = typing_strip(x)
            for k in keys: add(f"type_{size}_ms", editor, latency(x, k, strip, rnd))
            quiet(x, 0.3)
            for k, v in paced(x, keys, p, who).items(): add(f"type_{size}_cpu_ms", (editor, k), v)
            if size == "large":
                before = x.grab()   # searching the old screen after the key would count as waiting
                t = x.key("End", ctrl=True)
                add("jump_to_end_ms", editor, (wait_marker(x, END_BLOCKS, 20, alive, last=before) - t) * 1000)
                time.sleep(scale["settle"])
                for k in who:
                    rss, priv = memory(parts(p)[k])
                    add("mem_end_rss_mb", (editor, k), rss); add("mem_end_private_mb", (editor, k), priv)
                x.key("Home", ctrl=True); quiet(x)
                # The first one may only move the cursor down the page; time steady scrolling.
                for _ in range(2): x.key("Next"); quiet(x)
                box = (400, 200, 300, 240)
                for _ in range(scale["pages"]): add("page_down_ms", editor, latency(x, "Next", box, rnd))
                quiet(x, 0.3)
                for k, v in paced(x, ["Next"] * scale["pages"], p, who).items(): add("page_down_cpu_ms", (editor, k), v)
        except Exception:
            if shots: x.ppm(shots / f"{editor}-{size}-failed.ppm")
            raise
        finally: stop(p)
        assert lab.files[size].stat().st_size == original, "the editor changed the file"
        time.sleep(0.5)


# ---------------------------------------------------------------- potatui alone on a pseudo-terminal

def on_pty(lab, scale, add):
    """potatui's own share: from a byte written to its terminal to the first byte it answers."""
    for size in ("small", "large"):
        t0 = now(); pid, fd = pty.fork()
        if pid == 0:
            fcntl.ioctl(0, termios.TIOCSWINSZ, struct.pack("HHHH", 42, 140, 0, 0))
            os.execve(lab.args.potatui, ["potatui", str(lab.files[size])], lab.env(TERM="xterm-256color", COLORTERM="truecolor"))
        try:
            seen = b""
            while "█".encode() not in seen:
                if not select.select([fd], [], [], 30)[0]: raise TimeoutError("potatui drew nothing")
                seen = seen[-8:] + os.read(fd, 65536)
            add(f"pty_open_{size}_ms", "potatui", (now() - t0) * 1000)

            def drain(s):
                while select.select([fd], [], [], s)[0]: os.read(fd, 65536)

            def send(data):
                t = now(); os.write(fd, data)
                if not select.select([fd], [], [], 5)[0]: raise TimeoutError("potatui did not answer")
                ms = (now() - t) * 1000; drain(0.015); return ms

            drain(1.0)
            add(f"pty_mem_{size}_mb", "potatui", memory([pid])[0])
            for _ in range(12): send(b"\x1b[B")
            for k in letters(scale["keys"]):
                add(f"pty_type_{size}_ms", "potatui", send(b"\x7f" if k == "BackSpace" else k.encode()))
            if size == "large":
                for _ in range(scale["pages"]): add("pty_page_down_ms", "potatui", send(b"\x1b[6~"))
                add("pty_jump_to_end_ms", "potatui", send(b"\x1b[1;5F")); drain(scale["settle"])
                add("pty_mem_end_mb", "potatui", memory([pid])[0])
        finally:
            os.kill(pid, signal.SIGKILL); os.waitpid(pid, 0); os.close(fd)


# ---------------------------------------------------------------- report

ROWS = [
    ("Open a 40 KB file, launch to text on screen", "open_small_ms", "ms"),
    ("Open the large file", "open_large_ms", "ms"),
    ("The terminal alone, launch to text on screen", "open_terminal_ms", "ms"),
    ("Key to pixel, typing, small file", "type_small_ms", "ms"),
    ("Key to pixel, typing, large file", "type_large_ms", "ms"),
    ("Key to pixel, Page Down, large file", "page_down_ms", "ms"),
    ("Jump to the end of the large file", "jump_to_end_ms", "ms"),
    ("CPU for one typed key, small file", "type_small_cpu_ms", "ms"),
    ("CPU for one typed key, large file", "type_large_cpu_ms", "ms"),
    ("CPU for one Page Down, large file", "page_down_cpu_ms", "ms"),
    ("CPU while idle, for each second", "idle_cpu_ms_per_s", "ms"),
    ("RAM usage, small file", "mem_small_rss_mb", "MB"),
    ("RAM usage, large file", "mem_large_rss_mb", "MB"),
    ("RAM usage, large file after the jump to its end", "mem_end_rss_mb", "MB"),
    ("RAM not shared with other programs, small file", "mem_small_private_mb", "MB"),
    ("RAM not shared with other programs, large file", "mem_large_private_mb", "MB"),
    ("RAM not shared with other programs, after the jump", "mem_end_private_mb", "MB"),
]
PTY_ROWS = [("Open a 40 KB file", "pty_open_small_ms", "ms"), ("Open the large file", "pty_open_large_ms", "ms"),
            ("Typing, small file", "pty_type_small_ms", "ms"), ("Typing, large file", "pty_type_large_ms", "ms"),
            ("Page Down, large file", "pty_page_down_ms", "ms"), ("Jump to the end of the large file", "pty_jump_to_end_ms", "ms"),
            ("RAM usage, small file", "pty_mem_small_mb", "MB"), ("RAM usage, large file", "pty_mem_large_mb", "MB"),
            ("RAM usage, large file after the jump to its end", "pty_mem_end_mb", "MB")]


def summary(v):
    s = sorted(v)
    return {"n": len(s), "median": statistics.median(s), "p95": s[min(len(s) - 1, int(len(s) * 0.95))],
            "min": s[0], "max": s[-1], "samples": [round(x, 4) for x in v]}


def cell(s, unit):
    if not s: return "-"
    d = 0 if s["median"] >= 100 else 1 if s["median"] >= 10 else 2
    text = f"{s['median']:.{d}f}"
    if s["n"] >= 20: text += f" (p95 {s['p95']:.{d}f})"
    elif s["n"] > 1: text += f" ({s['min']:.{d}f}-{s['max']:.{d}f})"
    return f"{text} {unit}"


def report(res, info):
    m = res["metrics"]
    get = lambda k, who: m.get(k, {}).get(who)
    out = ["# potatui and Zed benchmark", "", *(f"- {k}: {v}" for k, v in info.items()), "",
           "Median, with p95 for 20 samples or more and the range for fewer. Lower is better.", ""]
    if any(k in m for _, k, _ in ROWS):
        out += ["| | potatui + kitty | potatui process only | Zed |", "|---|--:|--:|--:|"]
        for label, k, u in ROWS:
            both = get(k, "potatui") or get(k, "potatui/total")
            out.append(f"| {label} | {cell(both, u)} | {cell(get(k, 'potatui/alone'), u)} | {cell(get(k, 'zed') or get(k, 'zed/total'), u)} |")
        out.append("")
    if any(k in m for _, k, _ in PTY_ROWS):
        out += ["potatui on a bare pseudo-terminal, with no terminal emulator or screen. Do not compare these with Zed.", "",
                "| | potatui |", "|---|--:|"]
        out += [f"| {label} | {cell(get(k, 'potatui'), u)} |" for label, k, u in PTY_ROWS] + [""]
    return "\n".join(out)


def first_line(cmd):
    try: return subprocess.run(cmd, capture_output=True, text=True, timeout=10).stdout.strip().split("\n")[0]
    except (OSError, subprocess.TimeoutExpired): return "?"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--editors", default="potatui,zed", help="comma-separated: potatui, zed")
    ap.add_argument("--rounds", type=int, default=3, help="fresh launches of each editor and file (default 3)")
    ap.add_argument("--large-mb", type=float, default=20, help="size of the large file (default 20)")
    ap.add_argument("--quick", action="store_true", help="one short round, to check that it works")
    ap.add_argument("--pty-only", action="store_true", help="only potatui on a pseudo-terminal; needs no GPU, Zed or kitty")
    ap.add_argument("--shots", type=pathlib.Path, help="save screenshots (PPM) in this folder")
    ap.add_argument("--out", type=pathlib.Path, default=HERE / "results", help="where results go")
    ap.add_argument("--potatui", type=pathlib.Path, default=HERE.parent / "potatui")
    ap.add_argument("--zed", default="/usr/lib/zed/zed-editor", help="the editor binary, not the zeditor launcher")
    args = ap.parse_args()
    args.potatui = args.potatui.resolve()
    editors = [] if args.pty_only else args.editors.split(",")
    if bad := set(editors) - {"potatui", "zed"}: ap.error(f"unknown editor: {', '.join(bad)}")
    need = [] if args.pty_only else ["mango", "Xwayland", "unshare"]
    if args.pty_only or "potatui" in editors: need.append(str(args.potatui))
    if "potatui" in editors: need.append("kitty")
    if "zed" in editors: need.append(args.zed)
    if missing := [n for n in need if not shutil.which(n)]: sys.exit(f"missing: {', '.join(missing)}")
    scale = {"keys": 42, "pages": 8, "idle": 2, "settle": 1, "opens": 1} if args.quick else {"keys": 42, "pages": 20, "idle": 5, "settle": 2, "opens": 7}
    rounds = 1 if args.quick else args.rounds
    if args.shots: args.shots.mkdir(parents=True, exist_ok=True)

    raw = {}
    def add(metric, who, v):
        raw.setdefault(metric, {}).setdefault(who if isinstance(who, str) else "/".join(who), []).append(v)

    cpu = re.search(r"model name\s*: (.*)", pathlib.Path("/proc/cpuinfo").read_text())
    info = {"Date": datetime.datetime.now().isoformat(" ", "minutes"), "CPU": f"{cpu[1] if cpu else '?'}, {os.cpu_count()} threads",
            "Kernel": platform.release(), "Large file": f"{args.large_mb:g} MB", "Rounds": rounds,
            "Load before": f"{os.getloadavg()[0]:.2f}"}
    if "zed" in editors: info["Zed"] = first_line(["zeditor", "--version"])
    if "potatui" in editors: info["Terminal"] = first_line(["kitty", "--version"])

    lab = Lab(args)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))
    try:
        if editors:
            x = lab.start_display()
            for e in editors:   # a first launch builds databases and shader caches; do not count it
                print(f"warming up {e}", file=sys.stderr, flush=True)
                p = lab.launch(e, lab.files["small"])
                try: wait_marker(x, START_BLOCKS, 30, lambda: p.poll() is None, focus=True); time.sleep(3)
                except Exception:
                    if args.shots: x.ppm(args.shots / f"{e}-warmup-failed.ppm")
                    raise
                finally: stop(p)
        for r in range(rounds):
            for e in editors[r % 2:] + editors[:r % 2]:   # take turns going first
                print(f"round {r + 1}/{rounds}: {e}", file=sys.stderr, flush=True)
                on_screen(lab, x, e, scale, args.shots if r == 0 else None, add)
            if args.pty_only or "potatui" in editors: on_pty(lab, scale, add)
        if editors:
            for i in range(scale["opens"]):
                print(f"launches {i + 1}/{scale['opens']}", file=sys.stderr, flush=True)
                opens(lab, x, editors, i, add)
    finally: lab.close()

    res = {"info": info, "metrics": {k: {w: summary(v) for w, v in d.items()} for k, d in raw.items()}}
    text = report(res, info)
    args.out.mkdir(parents=True, exist_ok=True)
    stem = args.out / datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    stem.with_suffix(".json").write_text(json.dumps(res, indent=1))
    stem.with_suffix(".md").write_text(text)
    stem.with_suffix(".html").write_text(graph.page(res))
    print(text); print(f"saved {stem}.md, .json and .html", file=sys.stderr)


if __name__ == "__main__": main()
