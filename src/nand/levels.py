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

from .core import Bit, Chip, chip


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
        super().__init__(code=code, parts={c.name: list(c.inputs) for c in parts or []}, **kw)


class Saved(anywidget.AnyWidget):
    """What the reader wrote on earlier visits: {level name: source}.

    The page (book.js) writes each attempt to the browser's own storage under `key`.
    This widget reads it back once, when the page opens, and hands it to Python:

        store = mo.ui.anywidget(Saved())
        store                                  # must be on the page for the reading to happen
        mo.stop(not store.widget.ready)        # in the cells that need it
        store.widget.saved.get("Not")

    Nothing leaves the reader's browser.
    """

    _esm = """
    export default {
      render({ model }) {
        let saved = {};
        try { saved = JSON.parse(localStorage.getItem(model.get("key")) || "{}"); } catch {}
        model.set("saved", saved);
        model.set("ready", true);
        model.save_changes();
      },
    };
    """
    key = traitlets.Unicode("nand-book").tag(sync=True)
    saved = traitlets.Dict().tag(sync=True)
    ready = traitlets.Bool(False).tag(sync=True)


# Colours come from the page when it sets them, so the table fits any theme.
_STYLE = """<style>
.lvl-table{border-collapse:collapse;font-family:var(--lvl-mono,ui-monospace,monospace);font-size:14px;font-variant-numeric:tabular-nums}
.lvl-table th{font-weight:500;font-size:11px;letter-spacing:.04em;text-transform:uppercase;opacity:.45;padding:2px 14px 6px;text-align:center}
.lvl-table td{padding:5px 14px;text-align:center;border-top:1px solid color-mix(in srgb,currentColor 12%,transparent)}
.lvl-table .sep{border-left:1px solid color-mix(in srgb,currentColor 12%,transparent)}
.lvl-table td:last-child{width:2em;padding-left:0;font-weight:700}
.lvl-table tr.todo td:nth-last-child(2){opacity:.3}
.lvl-table tr.ok td:last-child{color:var(--lvl-ok,#15803d)}
.lvl-table tr.bad td:nth-last-child(-n+2){color:var(--lvl-bad,#dc2626)}
.lvl-blank{display:block;max-width:100%;height:auto}
.lvl-blank .wire{fill:none;stroke:#d4d4d4;stroke-width:2;stroke-dasharray:3 5;stroke-linecap:round}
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
    rows: list = field(default_factory=list)  # (inputs dict, wanted, got)
    source: str = ""

    @property
    def right(self) -> int:
        return sum(want == got for _, want, got in self.rows if got is not None)

    @property
    def solved(self) -> bool:
        return self.chip is not None and self.right == len(self.rows)

    @property
    def nands(self) -> int:
        return self.chip.nand_count() if self.chip else 0

    def status(self) -> dict:
        """Plain numbers and text, for a page to draw."""
        return {
            "name": self.level.name,
            "built": self.chip is not None,
            "solved": self.solved,
            "right": self.right,
            "total": len(self.rows),
            "nands": self.nands,
            "error": self.error,
            "source": self.source,  # the page keeps this, so a reader's work survives a reload
        }

    def part(self, stand_in: Chip) -> Chip:
        """The reader's chip once it works; until then the library's, so later levels are
        never blocked by an earlier one."""
        return self.chip if self.solved else stand_in

    def _repr_html_(self):
        """The table to design for. The `yours` column fills in once there is a chip."""
        ins = self.level.inputs
        head = "".join(f"<th>{escape(n)}</th>" for n in ins) + "<th class='sep'>wanted</th><th>yours</th><th></th>"
        body = ""
        for values, want, got in self.rows:
            state = "todo" if got is None else "ok" if want == got else "bad"
            mark = {"todo": "", "ok": "✓", "bad": "✗"}[state]
            cells = "".join(f"<td>{values[n]}</td>" for n in ins)
            body += (
                f"<tr class='{state}'>{cells}<td class='sep'>{want}</td>"
                f"<td>{'·' if got is None else got}</td><td>{mark}</td></tr>"
            )
        return f"{_STYLE}<table class='lvl-table'><tr>{head}</tr>{body}</table>"


@dataclass
class Level:
    name: str
    inputs: list
    wanted: callable  # (ints...) -> int
    best: int = 0  # fewest Nands we know of; 0 = don't show

    def starter(self, parts=()) -> str:
        """What the editor starts with. The import line is there to show which parts
        this level allows; `parts` is the module it names."""
        args = ", ".join(f"{n}: Bit" for n in self.inputs)
        names = ", ".join(c.name for c in parts)
        head = f"from parts import {names}\n\n" if names else ""
        return f"{head}def {self.name}({args}) -> Bit:\n    return ...\n"

    def _rows(self, built=None):
        rows = []
        for combo in product((0, 1), repeat=len(self.inputs)):
            got = None if built is None else int(built(*combo))
            rows.append((dict(zip(self.inputs, combo)), self.wanted(*combo), got))
        return rows

    def attempt(self, source: str, parts: dict) -> Attempt:
        result = self._attempt(source, parts)
        result.source = source
        result.rows = result.rows or self._rows()
        return result

    def blank(self):
        """The chip before anything is wired: its inputs, an empty box, its output."""
        n = len(self.inputs)
        h = max(90, 44 * n + 30)
        mid = h / 2
        ys = [mid + 44 * (i - (n - 1) / 2) for i in range(n)]
        pins = "".join(
            f"<text x='22' y='{y + 4}' class='io-label' text-anchor='end'>{escape(name)}</text>"
            f"<circle cx='42' cy='{y}' r='13' class='io'/><text x='42' y='{y + 4.5}' class='io-val'>0</text>"
            f"<path d='M55 {y} H150' class='wire'/>"
            for name, y in zip(self.inputs, ys)
        )
        return (
            f"{_STYLE}<svg class='lvl-blank' viewBox='0 0 420 {h}' width='420' height='{h}' role='img' "
            f"aria-label='{escape(self.name)}, not wired yet'>{pins}"
            f"<rect x='150' y='{mid - max(26, 22 * n)}' width='120' height='{max(52, 44 * n)}' rx='8' class='box'/>"
            f"<text x='210' y='{mid + 5}' class='box-label'>{escape(self.name)} ?</text>"
            f"<path d='M270 {mid} H340' class='wire'/><circle cx='353' cy='{mid}' r='13' class='io'/>"
            f"<text x='353' y='{mid + 4.5}' class='io-val'>?</text><text x='374' y='{mid + 4}' class='io-label'>out</text></svg>"
        )

    def _attempt(self, source: str, parts: dict) -> Attempt:
        scope = {"Bit": Bit, **parts}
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
            built = fn if isinstance(fn, Chip) else chip(fn)
            if built.inputs != self.inputs:
                return Attempt(self, error=f"{self.name} should take {', '.join(self.inputs)}.")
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
