"""Levels: a chip the reader writes, graded against the table it should produce.

    level = Level("Xor", ["a", "b"], lambda a, b: a ^ b)
    attempt = level.attempt(source, parts={"Nand": Nand, "Not": their_not})
    attempt.chip        # the chip they built, or None
    attempt.solved      # every row of the table is right
    attempt             # in marimo: shows the table, row by row

`parts` are the chips the reader may use: Nand plus whatever they built in earlier
levels. Nothing else is in scope, so a level cannot be solved with Python's own
`and`/`or`/`^`.
"""

from __future__ import annotations

import sys
import traceback
import types
from dataclasses import dataclass, field
from html import escape
from itertools import product

import anywidget
import traitlets

from .core import Bit, Bus, Chip, Wire, chip


def part_name(part) -> str:
    """Name of a level part (a Chip instance or a primitive class such as Wire)."""
    return part.name if hasattr(part, "name") else part.__name__


class Editor(anywidget.AnyWidget):
    """A small code editor that knows the parts of a level.

        code = mo.ui.anywidget(Editor(level.starter(), parts={"Nand": ["a", "b"]}))
        code.value["code"]

    Typing "Na" offers Nand(a, b). The code is sent a moment after the reader stops
    typing, so there is no button to press. The editor itself is CodeMirror, loaded
    from a CDN.
    """

    _esm = """
    import { EditorView, basicSetup } from "https://esm.sh/codemirror@6.0.1";
    import { pythonLanguage } from "https://esm.sh/@codemirror/lang-python@6.1.6";
    import { LanguageSupport, indentUnit } from "https://esm.sh/@codemirror/language@6";
    import { keymap } from "https://esm.sh/@codemirror/view@6";
    import { indentWithTab } from "https://esm.sh/@codemirror/commands@6";

    export default {
      render({ model, el }) {
        const options = Object.entries(model.get("parts")).map(([name, pins]) => ({
          label: name, type: "function", detail: `(${pins.join(", ")})`, boost: 2,
          apply(view, _completion, from, to) {  // just the name on the import line, a call elsewhere
            const importing = /^\\s*(from|import)\\b/.test(view.state.doc.lineAt(from).text);
            const insert = importing ? name : `${name}(`;
            view.dispatch({ changes: { from, to, insert }, selection: { anchor: from + insert.length } });
          },
        }));
        const parts = (context) => {
          const word = context.matchBefore(/\\w+/);
          if (!word && !context.explicit) return null;
          return { from: word ? word.from : context.pos, options, validFor: /^\\w*$/ };
        };
        let timer;
        const send = EditorView.updateListener.of((update) => {
          if (!update.docChanged) return;
          clearTimeout(timer);
          timer = setTimeout(() => {
            model.set("code", update.state.doc.toString());
            model.save_changes();
          }, 350);
        });
        const look = EditorView.theme({
          "&": { fontSize: "13.5px", backgroundColor: "transparent" },
          "&.cm-focused": { outline: "none" },
          ".cm-content": { fontFamily: "var(--lvl-mono, ui-monospace, monospace)", padding: "10px 0", minHeight: "116px" },
          ".cm-gutters": { backgroundColor: "transparent", border: "none", color: "#d4d4d4", fontFamily: "var(--lvl-mono, ui-monospace, monospace)" },
          ".cm-activeLine, .cm-activeLineGutter": { backgroundColor: "transparent" },
          ".cm-tooltip": { border: "none", borderRadius: "8px", overflow: "hidden", backgroundColor: "#fff",
            boxShadow: "0 0 0 1px rgb(0 0 0 / .08), 0 4px 16px -4px rgb(0 0 0 / .12)" },
          ".cm-tooltip-autocomplete ul li": { padding: "3px 8px", fontFamily: "var(--lvl-mono, ui-monospace, monospace)" },
          ".cm-tooltip-autocomplete ul li[aria-selected]": { backgroundColor: "#171717", color: "#fff" },
          ".cm-completionDetail": { fontStyle: "normal", opacity: ".6" },
        });
        const view = new EditorView({
          doc: model.get("code"),
          parent: el,
          // only the level's parts are offered, not every name Python knows
          extensions: [basicSetup, new LanguageSupport(pythonLanguage, [pythonLanguage.data.of({ autocomplete: parts })]),
            indentUnit.of("    "), keymap.of([indentWithTab]), look, send],
        });
        return () => { clearTimeout(timer); view.destroy(); };
      },
    };
    """
    code = traitlets.Unicode("").tag(sync=True)
    parts = traitlets.Dict().tag(sync=True)

    def __init__(self, code="", parts=None, **kw):
        super().__init__(
            code=code,
            parts={part_name(c): list(getattr(c, "inputs", ())) for c in parts or []},
            **kw,
        )


class Saved(anywidget.AnyWidget):
    """What the reader wrote on earlier visits: {level name: source}.

    The page (book.js) writes each attempt to the browser's own storage under `key`.
    This widget reads it back when the page opens (and again when an account pulls or
    resets saved work) and hands it to Python:

        store = mo.ui.anywidget(Saved())
        store                                  # must be on the page for the reading to happen
        mo.stop(not store.widget.ready)        # in the cells that need it
        store.widget.saved.get("Not")

    Nothing leaves the reader's browser.
    """

    _esm = """
    export default {
      render({ model }) {
        const send = (bump) => {
          let saved = {};
          try { saved = JSON.parse(localStorage.getItem(model.get("key")) || "{}"); } catch {}
          model.set("saved", saved);
          model.set("ready", true);
          if (bump) model.set("rev", (model.get("rev") || 0) + 1);
          model.save_changes();
        };
        send(false);
        const onPulled = (event) => {
          if (event.detail?.changed || event.detail?.reset) send(true);
        };
        window.addEventListener("nand-book:pulled", onPulled);
        return () => window.removeEventListener("nand-book:pulled", onPulled);
      },
    };
    """
    key = traitlets.Unicode("nand-book").tag(sync=True)
    saved = traitlets.Dict().tag(sync=True)
    ready = traitlets.Bool(False).tag(sync=True)
    rev = traitlets.Int(0).tag(sync=True)


# Colours come from the page when it sets them, so the table fits any theme.
_STYLE = """<style>
.lvl-table{border-collapse:collapse;font-family:var(--lvl-mono,ui-monospace,monospace);font-size:14px;font-variant-numeric:tabular-nums}
.lvl-table th{font-weight:500;font-size:11px;letter-spacing:.04em;text-transform:uppercase;opacity:.45;padding:2px 14px 6px;text-align:center;white-space:nowrap}
.lvl-table th.group{padding-bottom:0}
.lvl-table td{padding:5px 14px;text-align:center;white-space:nowrap;border-top:1px solid color-mix(in srgb,currentColor 12%,transparent)}
.lvl-table td.bus{font-size:12.5px;letter-spacing:-.02em}
.lvl-table td.note{text-align:left;opacity:.55}
.lvl-table td.tick{opacity:.45}
.lvl-table .sep{border-left:1px solid color-mix(in srgb,currentColor 12%,transparent)}
.lvl-table td:last-child{width:2em;padding-left:0;font-weight:700}
.lvl-table tr.todo td.yours{opacity:.3}
.lvl-table tr.ok td:last-child{color:var(--lvl-ok,#15803d)}
.lvl-table tr.bad td:last-child,.lvl-table td.off{color:var(--lvl-bad,#dc2626)}
.lvl-blank{display:block;max-width:100%;height:auto}
.lvl-blank .wire{fill:none;stroke:#d4d4d4;stroke-width:2;stroke-dasharray:3 5;stroke-linecap:round}
.lvl-blank .wire.bus{stroke-width:4;stroke-dasharray:2 7}
.lvl-blank .io{fill:#fff;stroke:#d4d4d4;stroke-width:2}
.lvl-blank .io-val{font:600 13px var(--lvl-mono,ui-monospace,monospace);text-anchor:middle;fill:#a3a3a3}
.lvl-blank .io-label{font:13px var(--lvl-mono,ui-monospace,monospace);fill:#737373}
.lvl-blank .box{fill:#fafafa;stroke:#d4d4d4;stroke-width:1.5;stroke-dasharray:5 5}
.lvl-blank .box-label{font:600 13px var(--lvl-mono,ui-monospace,monospace);text-anchor:middle;fill:#a3a3a3}
</style>"""


@dataclass
class Attempt:
    level: "Level"
    chip: Chip | None = None
    error: str = ""
    rows: list = field(default_factory=list)  # (inputs dict, wanted dict, got dict or None)
    source: str = ""

    @property
    def right(self) -> int:
        return sum(want == got for _, want, got in self.rows)

    @property
    def solved(self) -> bool:
        return self.chip is not None and self.right == len(self.rows)

    @property
    def nands(self) -> int:
        return self.chip.nand_count() if self.chip else 0

    @property
    def dffs(self) -> int:
        return self.chip.dff_count() if self.chip else 0

    def status(self) -> dict:
        """Plain numbers and text, for a page to draw."""
        return {
            "name": self.level.name,
            "built": self.chip is not None,
            "solved": self.solved,
            "right": self.right,
            "total": len(self.rows),
            "nands": self.nands,
            "dffs": self.dffs,
            "sequential": self.level.steps is not None,
            "error": self.error,
            "source": self.source,  # the page keeps this, so a reader's work survives a reload
        }

    def part(self, stand_in: Chip) -> Chip:
        """The reader's chip once it works; until then the library's, so later levels are
        never blocked by an earlier one."""
        return self.chip if self.solved else stand_in

    def _repr_html_(self):
        """The table to design for. The `yours` columns fill in once there is a chip."""
        lv = self.level
        ins, outs = lv.inputs, lv.outputs
        seq = lv.steps is not None
        note = "<th></th>" if lv.notes else ""
        tick = "<th>t</th>" if seq else ""
        in_head = "".join(f"<th{' class=sep' if seq and i == 0 else ''}>{escape(n)}</th>" for i, n in enumerate(ins))
        if len(outs) == 1:
            head = f"<tr>{note}{tick}{in_head}<th class='sep'>wanted</th><th>yours</th><th></th></tr>"
        else:  # a row naming the two groups, then one with the outputs in each
            span = len(outs)
            tick_group = "<th></th>" if seq else ""
            head = (
                f"<tr>{note}{tick_group}<th class='group{' sep' if seq else ''}' colspan='{len(ins)}'></th><th class='group sep' colspan='{span}'>wanted</th>"
                f"<th class='group' colspan='{span}'>yours</th><th></th></tr>"
                f"<tr>{note}{tick}{in_head}"
                + "".join(f"<th{' class=sep' if i == 0 else ''}>{escape(o)}</th>" for i, o in enumerate(outs))
                + "".join(f"<th>{escape(o)}</th>" for o in outs) + "<th></th></tr>"
            )
        body = ""
        for r, (values, want, got) in enumerate(self.rows):
            state = "todo" if got is None else "ok" if want == got else "bad"
            mark = {"todo": "", "ok": "✓", "bad": "✗"}[state]
            cells = f"<td class='note'>{escape(lv.notes[r])}</td>" if lv.notes else ""
            if seq:
                cells += f"<td class='tick'>{r + 1}</td>"
            cells += "".join(lv._cell(n, values[n], "sep" if seq and i == 0 else "") for i, n in enumerate(ins))
            cells += "".join(lv._cell(o, want[o], "sep" if i == 0 else "") for i, o in enumerate(outs))
            for o in outs:
                mine = "·" if got is None else got[o]
                off = got is not None and got[o] != want[o]
                cells += lv._cell(o, mine, "yours off" if off else "yours")
            body += f"<tr class='{state}'>{cells}<td>{mark}</td></tr>"
        return f"{_STYLE}<table class='lvl-table'>{head}{body}</table>"


def _imports(names: list, limit=56) -> str:
    """`from parts import A, B`, or the names in brackets over several lines when that is too long."""
    line = f"from parts import {', '.join(names)}"
    if len(line) <= limit:
        return line
    lines = [""]
    for name in names:
        if lines[-1] and len(lines[-1]) + len(name) + 6 > limit:
            lines.append("")
        lines[-1] += f"{name}, "
    return "from parts import (\n" + "".join(f"    {l.rstrip()}\n" for l in lines) + ")"


@dataclass
class Level:
    """One chip to build.

    name, inputs     the function the reader writes: def Mux(a, b, sel)
    wanted           what it should give, from plain numbers: lambda a, b, sel: b if sel else a.
                     With several outputs it returns a dict, {"sum": ..., "carry": ...}
    outputs          the output names; one output is called "out"
    widths           pins that are buses, e.g. {"a": 16, "out": 16}; the rest are single wires
    cases            the rows to check, as tuples of input values (or plain values, for one
                     input). Leave it out to check every combination, which is only sensible
                     for a handful of input wires
    steps            for sequential (clocked) chips: a list of dicts of inputs that change on
                     each clock cycle (mutually exclusive with `cases`). Unmentioned inputs
                     carry forward from the previous cycle starting at 0, and `wanted` takes
                     the list of resolved full input dicts and returns expected outputs per tick
    numbers          how bus values are written: "bin" (bits), "dec", or "signed" (top bit negative)
    notes            a word in front of each row, saying what the row is about
    best             fewest Nands we know of; 0 = don't show
    """

    name: str
    inputs: list
    wanted: callable
    best: int = 0
    outputs: list = field(default_factory=lambda: ["out"])
    widths: dict = field(default_factory=dict)
    cases: list | None = None
    steps: list[dict] | None = None
    numbers: str = "bin"
    notes: list | None = None

    def __post_init__(self):
        if self.cases is not None and self.steps is not None:
            raise ValueError(f"{self.name}: set either cases or steps, not both")

    def width(self, pin: str) -> int:
        return self.widths.get(pin, 1)

    def _type(self, pin: str) -> str:
        w = self.width(pin)
        return "Bit" if w == 1 else f"Bus[{w}]"

    def _cell(self, pin, value, cls=""):
        w = self.width(pin)
        if w == 1 or not isinstance(value, int):
            text = str(value)
        elif self.numbers == "dec":
            text = str(value)
        elif self.numbers == "signed":
            text = str(value - (1 << w) if value >> (w - 1) else value)
        else:  # bits, most significant first, in groups of four like the chip view
            digits = format(value, f"0{w}b")
            text = " ".join(digits[i:i + 4] for i in range(0, w, 4))
        cls = f"{cls} bus" if w > 1 else cls
        return f"<td{f' class={chr(39)}{cls.strip()}{chr(39)}' if cls.strip() else ''}>{escape(text)}</td>"

    def starter(self, parts=()) -> str:
        """What the editor starts with. The import line is there to show which parts
        this level allows; `parts` is the module it names."""
        head = _imports([part_name(c) for c in parts]) if parts else ""
        args = [f"{n}: {self._type(n)}" for n in self.inputs]
        if len(self.outputs) == 1:
            returns, body = self._type(self.outputs[0]), "..."
        else:
            returns = "{" + ", ".join(f'"{o}": {self._type(o)}' for o in self.outputs) + "}"
            body = "{" + ", ".join(f'"{o}": ...' for o in self.outputs) + "}"
        sig = f"def {self.name}({', '.join(args)}) -> {returns}:"
        if len(sig) > 56:
            sig = f"def {self.name}(\n    {', '.join(args)}\n) -> {returns}:"
        return f"{head}\n\n{sig}\n    return {body}\n" if head else f"{sig}\n    return {body}\n"

    def _cases(self):
        if self.cases is not None:
            return [tuple(c) if isinstance(c, (tuple, list)) else (c,) for c in self.cases]
        return list(product(*(range(2 ** self.width(n)) for n in self.inputs)))

    def _rows(self, built=None):
        if self.steps is not None:
            cur = {n: 0 for n in self.inputs}
            resolved = []
            for step in self.steps:
                cur = cur | {n: int(v) & ((1 << self.width(n)) - 1) for n, v in step.items()}
                resolved.append(dict(cur))
            wants = self.wanted(resolved)
            sim = None if built is None else built.sim()
            rows = []
            for step, values, want in zip(self.steps, resolved, wants):
                if not isinstance(want, dict):
                    want = {self.outputs[0]: want}
                want = {o: int(want[o]) & ((1 << self.width(o)) - 1) for o in self.outputs}
                if sim is None:
                    got = None
                else:
                    sim._step(step)
                    got = {o: int(v) for o, v in sim._outs().items()}
                rows.append((values, want, got))
            return rows
        rows = []
        for combo in self._cases():
            values = {n: v & ((1 << self.width(n)) - 1) for n, v in zip(self.inputs, combo)}
            want = self.wanted(*combo)
            if not isinstance(want, dict):
                want = {self.outputs[0]: want}
            want = {o: int(want[o]) & ((1 << self.width(o)) - 1) for o in self.outputs}
            got = None if built is None else {o: int(v) for o, v in built.simulate(**values).items()}
            rows.append((values, want, got))
        return rows

    def attempt(self, source: str, parts: dict) -> Attempt:
        result = self._attempt(source, parts)
        result.source = source
        result.rows = result.rows or self._rows()
        return result

    def blank(self):
        """The chip before anything is wired: its inputs, an empty box, its outputs."""
        ins, outs = self.inputs, self.outputs
        n = max(len(ins), len(outs))
        step = 44 if n < 6 else 36
        h = max(90, step * n + 30)
        mid = h / 2

        def ys(k):
            return [mid + step * (i - (k - 1) / 2) for i in range(k)]

        def wire(pin):
            return "wire bus" if self.width(pin) > 1 else "wire"

        dx = max(0, 8 * max((len(n) for n in ins), default=0) + 6 - 22)
        w = 420 + dx
        pins = "".join(
            f"<text x='{22 + dx}' y='{y + 4}' class='io-label' text-anchor='end'>{escape(name)}</text>"
            f"<circle cx='{42 + dx}' cy='{y}' r='13' class='io'/><text x='{42 + dx}' y='{y + 4.5}' class='io-val'>0</text>"
            f"<path d='M{55 + dx} {y} H{150 + dx}' class='{wire(name)}'/>"
            for name, y in zip(ins, ys(len(ins)))
        )
        pins += "".join(
            f"<path d='M{270 + dx} {y} H{340 + dx}' class='{wire(name)}'/><circle cx='{353 + dx}' cy='{y}' r='13' class='io'/>"
            f"<text x='{353 + dx}' y='{y + 4.5}' class='io-val'>?</text><text x='{374 + dx}' y='{y + 4}' class='io-label'>{escape(name)}</text>"
            for name, y in zip(outs, ys(len(outs)))
        )
        box = max(52, step * n)
        return (
            f"{_STYLE}<svg class='lvl-blank' viewBox='0 0 {w} {h}' width='{w}' height='{h}' role='img' "
            f"aria-label='{escape(self.name)}, not wired yet'>"
            f"<rect x='{150 + dx}' y='{mid - box / 2}' width='120' height='{box}' rx='8' class='box'/>{pins}"
            f"<text x='{210 + dx}' y='{mid + 5}' class='box-label'>{escape(self.name)} ?</text></svg>"
        )

    def _attempt(self, source: str, parts: dict) -> Attempt:
        scope = {"Bit": Bit, "Bus": Bus, "Wire": Wire, **parts}
        # `from parts import Nand` works, and only for the parts of this level
        module = types.ModuleType("parts")
        module.__dict__.update(parts)
        before = sys.modules.get("parts")
        sys.modules["parts"] = module
        try:
            try:
                exec(compile(source, f"<{self.name}>", "exec"), scope)
            finally:
                sys.modules.pop("parts")
                if before is not None:
                    sys.modules["parts"] = before
            fn = scope.get(self.name)
            if not callable(fn):
                return Attempt(self, error=f"Define a function called {self.name}.")
            if not isinstance(fn, Chip):  # pins left without a type get the level's
                pin = lambda n: Bit if self.width(n) == 1 else Bus[self.width(n)]  # noqa: E731
                hints = {n: pin(n) for n in self.inputs}
                hints["return"] = pin(self.outputs[0]) if len(self.outputs) == 1 else {o: pin(o) for o in self.outputs}
                fn.__annotations__ = hints | dict(fn.__annotations__)
            built = fn if isinstance(fn, Chip) else chip(fn)
            if built.inputs != self.inputs:
                return Attempt(self, error=f"{self.name} should take {', '.join(self.inputs)}.")
            if built.outputs != self.outputs:
                return Attempt(self, error=f"{self.name} should give {', '.join(self.outputs)}.")
            for pin in self.inputs + self.outputs:
                if built.widths[pin] != self.width(pin):
                    return Attempt(self, error=f"{pin} should be a {self._type(pin)}.")
            return Attempt(self, chip=built, rows=self._rows(built))
        except Exception as e:  # the reader's code: show what went wrong, in one line
            line = ""
            for frame in traceback.extract_tb(e.__traceback__):
                if frame.filename == f"<{self.name}>":
                    line = f" (line {frame.lineno})"
            if isinstance(e, SyntaxError) and e.filename == f"<{self.name}>":
                line = f" (line {e.lineno})"
            if isinstance(e, ImportError) and e.name == "parts":
                wrong = str(e).split("'")[1] if "'" in str(e) else "that"
                return Attempt(self, error=f"{wrong} is not a part of this level{line}. You can use: {', '.join(parts)}.")
            if isinstance(e, NameError):
                return Attempt(self, error=f"{e}{line}. You can use: {', '.join(parts)}.")
            if "Ellipsis" in str(e):
                return Attempt(self, error="Replace the ... with your wiring.")
            return Attempt(self, error=f"{type(e).__name__}: {e}{line}")
