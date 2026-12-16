"""Open every notebook in a real (headless) browser, wait for it to finish, check that no
cell raised an error, and use its widgets: click chip inputs and table rows, type bus
numbers, tick the clock, drill into parts, move sliders, pick from dropdowns, edit code.
Every interaction must change what is on the page.

    uv run python scripts/check_notebooks.py web [DIR]    # the export of scripts/build_web.sh
    uv run python scripts/check_notebooks.py run          # `marimo run`, one notebook at a time
    uv run python scripts/check_notebooks.py edit         # `marimo edit`, one notebook at a time

Options: --only 03 (some notebooks), --shots DIR (save screenshots of the widgets, before
and after), --no-native (web: serve the export without the native engine, to check the
Python fallback), --speed (web: also time Computer.run in the browser).
Needs chromium for playwright: `uv run playwright install chromium`.
"""

from __future__ import annotations

import argparse
import functools
import http.server
import os
import re
import shutil
import socket
import socketserver
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
NOTEBOOKS = sorted(p.stem for p in ROOT.glob("[0-9][0-9]_*.py"))

# the text of an element, including what is inside shadow roots (marimo puts every UI
# element, the chip widgets too, in one)
DEEP_TEXT = """(root) => {
  const walk = (n) => {
    let t = "";
    if (n.shadowRoot) t += walk(n.shadowRoot);
    for (const c of n.childNodes) t += c.nodeType === 3 ? c.textContent : walk(c);
    return t;
  };
  return walk(root || document.body);
}"""


class Failed(Exception):
    pass


class Check:
    """One open notebook."""

    def __init__(self, page: Page, name: str, shots: Path | None, log):
        self.page, self.name, self.shots, self.log = page, name, shots, log
        self.done = []

    # -- waiting ------------------------------------------------------------------------
    def text(self, loc=None):
        return (loc or self.page.locator("body")).evaluate(DEEP_TEXT)

    def settle(self, quiet=2.0, timeout=120):
        """Wait until the page stops changing for `quiet` seconds."""
        end = time.time() + timeout
        last, since = None, time.time()
        while time.time() < end:
            now = self.text() + str(self.page.locator(".nand-view").count())
            if now != last:
                last, since = now, time.time()
            elif time.time() - since >= quiet:
                return
            time.sleep(0.25)
        raise Failed("the page kept changing")

    def wait_for(self, selector, count, timeout=180):
        end = time.time() + timeout
        while self.page.locator(selector).count() < count:
            if time.time() > end:
                raise Failed(f"expected {count} x {selector}, found {self.page.locator(selector).count()}")
            time.sleep(0.5)

    # -- acting -------------------------------------------------------------------------
    def shot(self, label, target=None):
        if not self.shots:
            return
        path = self.shots / f"{self.name[:2]}_{label}.png"
        if target is not None:
            target.scroll_into_view_if_needed()
            target.screenshot(path=path)
        else:
            self.page.screenshot(path=path)
        self.log(f"    screenshot {path.relative_to(ROOT) if path.is_relative_to(ROOT) else path}")

    def act(self, what, action, watch=None, expect=None, shot=None):
        """Do `action`, then check that the text of `watch` (default: the whole page)
        changed, and that it contains `expect` if given."""
        watch_text = (lambda: self.text(watch)) if watch is not None else self.text
        before = watch_text()
        action()
        end = time.time() + 30
        while True:
            time.sleep(0.25)
            after = watch_text()
            if after != before and (expect is None or re.search(expect, after)):
                break
            if time.time() > end:
                raise Failed(f"{what}: nothing changed" if after == before else f"{what}: no {expect!r} in result")
        self.settle(quiet=1.0)
        self.done.append(what)
        self.log(f"    ok: {what}")
        if shot:
            self.shot(shot, watch)

    def view(self, i):
        return self.page.locator(".nand-view").nth(i)

    def toggle(self, view, pin):
        """Click a 1-bit input of a chip diagram (the circle labelled `pin`)."""
        g = view.locator("svg g").filter(has=self.page.locator("circle.nv-io.in")).filter(
            has=self.page.locator("text.nv-io-label", has_text=re.compile(f"^{re.escape(pin)}$"))
        )
        g.first.locator("circle").click()

    def drill(self, view, part):
        view.locator("g.nv-open").filter(has=self.page.locator("text.nv-part-label", has_text=re.compile(f"^{part}$"))).first.locator("rect").click()

    def chip_basics(self, i, pin=None, part=None, row=None, bus=None, ticks=0, shots=()):
        """The usual workout for the i-th chip widget on the page."""
        v = self.view(i)
        title = v.locator(".nv-crumb").last.text_content()
        shots = dict.fromkeys(shots)
        if "before" in shots:
            self.shot(f"{title.lower()}_before", v)
        if pin:
            self.act(f"{title}: toggle input {pin}", lambda: self.toggle(v, pin), v, shot="toggle" in shots and f"{title.lower()}_{pin}_toggled")
        if bus:
            name, value = bus
            box = v.locator(f".nv-buses input[data-pin='{name}']")
            self.act(f"{title}: type {name} = {value}", lambda: (box.fill(str(value)), box.press("Enter")), v,
                     shot="bus" in shots and f"{title.lower()}_{name}_{value}")
        if row is not None:
            self.act(f"{title}: click truth-table row {row}", lambda: v.locator(".nv-table tr:not(.cur)").filter(has=self.page.locator("td")).nth(row).click(), v)
        for _ in range(ticks):
            self.act(f"{title}: tick", lambda: v.locator(".nv-tick").click(), v)
        if ticks and "tick" in shots:
            self.shot(f"{title.lower()}_after_{ticks}_ticks", v)
        if part:
            self.act(f"{title}: look inside {part}", lambda: self.drill(v, part), v, expect=f"{title}.*›.*{part}")
            if "drill" in shots:
                self.shot(f"{title.lower()}_inside_{part.lower()}", v)
            time.sleep(0.6)  # the widget ignores a second click right after opening a part
            self.act(f"{title}: back up", lambda: v.locator(".nv-crumb.link").first.click(), v)

    def slider(self, label, keys, shot=None, nth=0):
        s = self.page.locator("marimo-slider").filter(has_text=label).nth(nth).get_by_role("slider")
        def go():
            s.focus()
            for k in keys:
                s.press(k)
        self.act(f"slider '{label}': {' '.join(keys)}", go, shot=shot)
        return s

    def dropdown(self, label, option, shot=None):
        d = self.page.locator("marimo-dropdown").filter(has_text=label).first.locator("select")
        self.act(f"dropdown '{label}': {option}", lambda: d.select_option(label=option), shot=shot)

    def number(self, label, value):
        n = self.page.locator("marimo-number").filter(has_text=label).first.locator("input")
        self.act(f"number '{label}' = {value}", lambda: (n.fill(str(value)), n.press("Enter")))

    def code(self, text, i=0, shot=None):
        ed = self.page.locator("marimo-code-editor").nth(i).locator(".cm-content")
        def go():
            ed.fill(text)
            self.page.locator("body").click(position={"x": 5, "y": 5})  # blur: the editor sends its value
        self.act("edit the program", go, shot=shot)

    def tab(self, name):
        self.act(f"tab '{name}'", lambda: self.page.get_by_role("tab", name=name).first.click())

    def scroll_to(self, loc):
        loc.scroll_into_view_if_needed()
        time.sleep(0.3)


# -- what to do in each notebook ---------------------------------------------------------
# chips: the number of chip widgets the notebook shows. Screenshots: ~2-4 per notebook.
def nb01(c: Check):
    c.chip_basics(0, pin="a", part="Or", row=2, shots=("before", "toggle", "drill"))
    c.chip_basics(1, pin="c", part="HalfAdder", shots=("toggle",))


def nb02(c: Check):
    c.chip_basics(0, pin="sel", row=5, part="Not", shots=("before", "toggle"))
    c.chip_basics(1, bus=("a", 4), part="Or")
    c.chip_basics(2, bus=("a", 41), part="Add16", shots=("bus",))


def nb03(c: Check):
    c.chip_basics(0, pin="zero", shots=("toggle",))
    alu = c.page.locator(".nand-view").nth(1)
    c.shot("alu_before", alu)
    c.dropdown("operation", "x+y")
    c.number("x", 20)
    c.shot("alu_x20_plus_y", c.view(1))
    c.chip_basics(1, part="Prep")


def nb04(c: Check):
    c.chip_basics(0, pin="x", shots=("before",))
    c.chip_basics(0, pin="load", ticks=1, shots=("tick",))
    c.chip_basics(1, bus=("x", 7), pin="load", ticks=1, part="Register", shots=("tick",))
    c.chip_basics(2, ticks=3, shots=("tick",))


def nb05(c: Check):
    c.scroll_to(c.page.locator("marimo-slider").first)
    c.shot("sliders_before")
    c.slider("n", ["ArrowRight", "ArrowRight"])
    c.slider("table up to step", ["ArrowLeft", "ArrowLeft", "ArrowLeft"], shot="sliders_moved")


def nb06(c: Check):
    c.chip_basics(0, ticks=1, part="ALU", shots=("before", "tick", "drill"))
    c.chip_basics(0, bus=("instruction", 12345))
    c.scroll_to(c.page.locator("marimo-slider").first)
    c.slider("table up to tick", ["ArrowRight"] * 4, shot="tick_table_moved")


def nb07(c: Check):
    ed = c.page.locator("marimo-code-editor").first
    c.scroll_to(ed)
    c.shot("editor_before")
    c.code("SET 7\nSTORE 100\nJUMP 2\n", shot="editor_edited")
    c.tab("names")


def nb08(c: Check):
    c.scroll_to(c.page.locator("marimo-slider").first)
    c.slider("step", ["ArrowRight"] * 3, shot="pile_step3")
    c.tab("calculating")
    c.dropdown("the assembly for", "eq")
    c.scroll_to(c.page.locator("marimo-dropdown").filter(has_text="example").first)
    c.shot("try_it_before")
    c.dropdown("example", "(5 + 3) - 2")
    c.code("push 4\npush 5\nadd\n", shot="try_it_edited")
    c.scroll_to(c.page.locator("marimo-slider").nth(1))
    c.slider("step", ["ArrowRight"] * 2, nth=1)


def nb09(c: Check):
    ssd = lambda has: c.page.locator(".ssd").filter(has=c.page.locator(has)).first  # noqa: E731
    digit = ssd(".ssd-bit.click")  # the one digit whose bars can be clicked
    c.shot("one_digit_before", digit)
    c.act("seven-segment: click bar g", lambda: digit.locator(".ssd-bit.click").last.click(), digit)
    c.act("seven-segment: click bar a", lambda: digit.locator(".ssd-bit.click").nth(1).click(), digit,
          shot="one_digit_clicked")
    c.number("number", 51966)
    c.chip_basics(0, bus=("x", 11), row=4, part="Bar_a")
    reg = ssd(".ssd-switch")  # the register with its 16 switches
    c.act("register: flip bit 15", lambda: reg.locator(".ssd-switch").first.click(), reg, expect="read as one")
    c.dropdown("program", c.page.locator("marimo-dropdown").filter(has_text="program").first.locator("option").nth(1).text_content())
    c.slider("tick", ["ArrowRight"] * 5)
    screen = ssd(".ssd-player button")  # the screen of the computer, with its player
    label = screen.locator(".ssd-frame-label")
    c.shot("screen_before", screen)
    def play():
        screen.locator(".ssd-speed").select_option(label="fast")
        screen.locator(".ssd-btn").first.click()
        time.sleep(3)
    c.act("screen: play", play, label, expect=r"tick [1-9]")
    c.shot("screen_played", screen)
    c.act("screen: back to the start", lambda: screen.locator(".ssd-btn").nth(1).click(), label, expect="tick 0:")
    c.dropdown("example", "counting down")


SPECS = {
    "01_gates": (2, nb01), "02_mux_and_buses": (3, nb02), "03_alu": (2, nb03), "04_memory": (3, nb04),
    "05_instructions": (0, nb05), "06_cpu": (1, nb06), "07_assembler": (0, nb07), "08_stack": (0, nb08),
    "09_display": (1, nb09),
}

ERROR = re.compile(r'Traceback \(most recent call last\)|"type":"exception"|Failed to load packages')


# -- serving -------------------------------------------------------------------------------
def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve_dir(directory):
    srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(directory)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{srv.server_address[1]}", srv


def start_marimo(mode, notebook, log_path):
    port = free_port()
    env = dict(os.environ)
    proc = subprocess.Popen(
        ["uv", "run", "marimo", mode, f"{notebook}.py", "--headless", "--no-token", "--port", str(port)],
        cwd=ROOT, stdout=open(log_path, "w"), stderr=subprocess.STDOUT, env=env,
    )
    for _ in range(120):
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.5).close()
            return proc, f"http://127.0.0.1:{port}"
        except OSError:
            time.sleep(0.5)
    proc.kill()
    raise Failed("marimo did not start")


def speed_probe(directory: Path, browser, log):
    """Export a small notebook into (a copy of) the export and read Computer.run's speed off it."""
    wheel = next((directory / "public/wheels").glob("nand-*.whl"))
    with tempfile.TemporaryDirectory() as tmp:
        nb = Path(tmp) / "speed.py"
        nb.write_text(f'# /// script\n# dependencies = ["nand @ {wheel}"]\n# ///\n' + PROBE)
        subprocess.run(["uv", "run", "-q", "marimo", "export", "html-wasm", str(nb), "-o", str(directory / "speed.html"),
                        "--mode", "run", "-f"], cwd=ROOT, check=True, capture_output=True)
    base, srv = serve_dir(directory)
    page = browser.new_page()
    page.goto(f"{base}/speed.html")
    page.locator("#speed").wait_for(timeout=180_000)
    result = page.locator("#speed").text_content()
    page.close()
    srv.shutdown()
    (directory / "speed.html").unlink()
    log(f"  speed in the browser: {result}")
    return result


PROBE = '''
import marimo

app = marimo.App()


@app.cell
def _():
    import sys
    import time

    import marimo as mo
    from nand import engine
    from nand.engine import Program
    from nand.gates import CPU
    from nand.machine import PROGRAMS, Computer

    def speed(native, n):
        c = Computer(PROGRAMS["total_to_n"], [n])
        if not native:
            c.cpu._p = Program(CPU, use_native=False)
            c.cpu.reset()
        t = time.perf_counter()
        ticks = c.run(1_000_000)
        return f"{ticks / (time.perf_counter() - t):,.0f} ticks/s ({ticks:,} ticks)"

    engine_name = getattr(engine.native, "__name__", None)
    out = [f"platform={sys.platform}", f"nand.engine.native={engine_name}"]
    if engine.native is not None:
        speed(True, 100)
        out.append("native: " + speed(True, 5000))
    out.append("python: " + speed(False, 300))
    mo.Html(f"<pre id='speed'>{' | '.join(out)}</pre>")
    return


if __name__ == "__main__":
    app.run()
'''


# -- main ----------------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["web", "run", "edit"])
    ap.add_argument("dir", nargs="?", default=str(ROOT / "web"))
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--shots")
    ap.add_argument("--no-native", action="store_true")
    ap.add_argument("--speed", action="store_true")
    args = ap.parse_args()
    shots = Path(args.shots).resolve() if args.shots else None
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
    names = [n for n in NOTEBOOKS if not args.only or any(n.startswith(o) for o in args.only)]
    log = functools.partial(print, flush=True)

    tmp = Path(tempfile.mkdtemp(prefix="nand-check-"))
    web = None
    if args.mode == "web":
        web = tmp / "web"  # a copy, so the probe and --no-native leave the real one alone
        shutil.copytree(args.dir, web)
        if args.no_native:
            (web / "public/nand_native.whl").unlink(missing_ok=True)
        base, srv = serve_dir(web)

    failures = {}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        if args.speed:
            speed_probe(web, browser, log)
        for name in names:
            n_chips, spec = SPECS[name]
            log(f"{name} ({args.mode}{', no native' if args.no_native else ''})")
            proc = None
            if args.mode == "web":
                url = f"{base}/{name}.html"
            else:
                proc, url = start_marimo(args.mode, name, tmp / f"{name}.log")
            page = browser.new_page(viewport={"width": 1280, "height": 1000})
            console = []
            page.on("console", lambda m: console.append(m.text))
            page.on("pageerror", lambda e: console.append(f"pageerror: {e}"))
            check = Check(page, name, shots, log)
            t0 = time.time()
            try:
                page.goto(url)
                page.locator(".marimo-cell").first.wait_for(state="attached", timeout=120_000)
                if args.mode == "edit":  # the editor may open with nothing run yet: run all
                    time.sleep(3)
                    page.keyboard.press("Control+Shift+r")  # marimo's "run all stale cells"
                check.wait_for(".nand-view", n_chips)
                check.settle(quiet=3.0)
                log(f"  ran in {time.time() - t0:.0f} s; {page.locator('.nand-view').count()} chip widgets")
                if args.mode == "web":
                    engine = [m for m in console if m.startswith("nand: ")]
                    log(f"  {engine[0] if engine else 'nand: (no engine message)'}")
                    if not args.no_native and not any("using the native engine" in m for m in engine):
                        raise Failed("the native engine did not load")
                spec(check)
                check.settle(quiet=1.0)
            except Exception as e:  # noqa: BLE001
                failures[name] = f"{type(e).__name__}: {e}".splitlines()[0]
                page.screenshot(path=tmp / f"{name}-failure.png", full_page=True)
                log(f"  FAILED: {failures[name]} (screenshot in {tmp})")
            errors = [m for m in console if ERROR.search(m)]
            if args.mode != "web":
                # marimo's own reactive-pytest hook (cells with test_ functions, edit mode) can
                # fail with "dictionary changed size during iteration" inside marimo; that is
                # not the notebook's doing, so it is reported but doesn't fail the check
                for block in (tmp / f"{name}.log").read_text().split("Traceback (most recent call last)")[1:]:
                    if "marimo/_runtime/pytest.py" in block:
                        log("  note: marimo's pytest hook raised inside marimo (" + block.strip().splitlines()[-1].strip()[:80] + ")")
                    else:
                        errors.append("Traceback" + block[:300])
                errors += ["error shown in a cell"] if args.mode == "edit" and page.locator(".marimo-error, [data-testid='marimo-traceback']").count() else []
            if errors:
                failures.setdefault(name, f"errors: {errors[0][:300]}")
                log(f"  ERRORS: {errors[0][:500]}")
            page.close()
            if proc:
                proc.terminate()
                proc.wait()
        browser.close()

    print()
    for name in names:
        print(f"{name:20} {'FAILED: ' + failures[name] if name in failures else 'ok'}")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
