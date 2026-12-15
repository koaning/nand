"""Collect many checks, report all of them at the end.

    with checks() as check:
        check(Xor(0, 1) == 1)
        check(Xor(1, 1) == 0)
    check            # in marimo: shows the report

A failing check doesn't stop the block (a bare `assert` would), so you see
every failure at once. For pytest, end with `assert check` (False if anything failed).
"""

from __future__ import annotations

import ast
import inspect
import linecache
from contextlib import contextmanager
from dataclasses import dataclass, field
from html import escape

from . import core


@dataclass
class Check:
    ok: bool
    expr: str
    calls: list = field(default_factory=list)  # (chip name, inputs, result) made for this check
    note: str = ""


def _fmt_call(name, ins, result):
    return f"{name}({', '.join(f'{k}={v}' for k, v in ins.items())}) → {result}"


def _source_of_call(frame) -> str:
    line = linecache.getline(frame.f_code.co_filename, frame.f_lineno).strip()
    try:
        node = ast.parse(line).body[0]
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call) and node.value.args:
            return ast.unparse(node.value.args[0])
    except (SyntaxError, IndexError):
        pass
    return line or f"line {frame.f_lineno}"


class Checks:
    def __init__(self, title=None):
        self.title = title
        self.results: list[Check] = []
        self._pending_calls = []

    # chip calls made since the last check belong to the next check
    def _on_call(self, name, ins, result):
        self._pending_calls.append((name, ins, result))

    def __call__(self, condition, note: str = "") -> bool:
        frame = inspect.currentframe().f_back
        self.results.append(Check(bool(condition), _source_of_call(frame), self._pending_calls, note))
        self._pending_calls = []
        return bool(condition)

    @property
    def ok(self):
        return all(r.ok for r in self.results)

    @property
    def failures(self):
        return [r for r in self.results if not r.ok]

    def __bool__(self):
        return self.ok

    def _summary(self):
        n, f = len(self.results), len(self.failures)
        head = f"{self.title}: " if self.title else ""
        return f"{head}{n - f}/{n} checks passed"

    # Only failures are listed; passing checks just count toward the summary.
    def __repr__(self):
        lines = [self._summary()]
        for r in self.failures:
            lines.append(f"  ✗ {r.expr}" + (f"  ({r.note})" if r.note else ""))
            lines += [f"      {_fmt_call(*c)}" for c in r.calls]
        return "\n".join(lines)

    def _repr_html_(self):
        color = "#2b8a3e" if self.ok else "#c92a2a"
        rows = []
        for r in self.failures:
            detail = "<br>".join(escape(_fmt_call(*c)) for c in r.calls)
            note = f" <span style='color:#888'>— {escape(r.note)}</span>" if r.note else ""
            rows.append(f"<tr><td style='padding:2px 8px;color:#c92a2a'>✗</td>"
                        f"<td style='padding:2px 8px'>{escape(r.expr)}{note}</td>"
                        f"<td style='padding:2px 8px;color:#c92a2a'>{detail}</td></tr>")
        table = (f"<table style='border-collapse:collapse;margin-top:4px;white-space:nowrap'>{''.join(rows)}</table>"
                 if rows else "")
        return (f"<div style='font-family:ui-monospace,monospace;font-size:13px'>"
                f"<b style='color:{color}'>{'✓ ' if self.ok else ''}{escape(self._summary())}</b>{table}</div>")


@contextmanager
def checks(title=None):
    report = Checks(title)
    core._call_listeners.append(report._on_call)
    try:
        yield report
    finally:
        core._call_listeners.remove(report._on_call)
