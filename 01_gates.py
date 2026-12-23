# /// script
# requires-python = ">=3.10,<3.15"
#
# [tool.marimo-studio]
# default = "play"
# ///

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo
    from nand import Bit, ChipView, Nand, checks, chip

    return Bit, ChipView, Nand, checks, chip, mo


@app.cell
def _(Bit, Nand, chip):
    @chip
    def Not(a: Bit) -> Bit:
        return Nand(a, a)

    @chip
    def And(a: Bit, b: Bit) -> Bit:
        return Not(Nand(a, b))

    @chip
    def Or(a: Bit, b: Bit) -> Bit:
        return Nand(Not(a), Not(b))

    @chip
    def Xor(a: Bit, b: Bit) -> Bit:
        return And(Or(a, b), Nand(a, b))

    @chip
    def HalfAdder(a: Bit, b: Bit) -> {"sum": Bit, "carry": Bit}:
        return {"sum": Xor(a, b), "carry": And(a, b)}

    @chip
    def FullAdder(a: Bit, b: Bit, c: Bit) -> {"sum": Bit, "carry": Bit}:
        h1 = HalfAdder(a, b)
        h2 = HalfAdder(h1.sum, c)
        return {"sum": h2.sum, "carry": Or(h1.carry, h2.carry)}

    return And, FullAdder, HalfAdder, Not, Or, Xor


@app.cell
def _(Xor):
    Xor(1, 0), Xor.nand_count(), Xor.parts


@app.cell
def _(ChipView, Xor, mo):
    xor_view = mo.ui.anywidget(ChipView(Xor))
    xor_view


@app.cell
def _(ChipView, FullAdder, mo):
    fa_view = mo.ui.anywidget(ChipView(FullAdder))
    fa_view


@app.cell
def _(FullAdder, Xor, checks):
    with checks("my gates") as check:
        check(Xor(0, 0) == 0)
        check(Xor(0, 1) == 1)
        check(Xor(1, 1) == 0)
        # check(And(1, 0) == 1, "deliberately wrong")
        for a in (0, 1):
            for b in (0, 1):
                for c in (0, 1):
                    check(FullAdder(a, b, c).carry == (a + b + c) // 2)
        check(FullAdder(1, 1, 0) == {"sum": 1, "carry": 1}, "also wrong")
    check


@app.cell
def _(FullAdder, Xor):
    def test_xor():
        assert Xor(0, 0) == 0
        assert Xor(0, 1) == 1
        assert Xor(1, 0) == 1
        assert Xor(1, 1) == 0

    def test_full_adder():
        for a in (0, 1):
            for b in (0, 1):
                for c in (0, 1):
                    total = a + b + c
                    assert FullAdder(a, b, c) == {"sum": total % 2, "carry": total // 2}


@app.cell(hide_code=True)
def _(mo):
    from html import escape
    from nand.levels import Editor, Level

    def show_attempt(attempt):
        items = []
        if attempt.error:
            items.append(mo.Html(f"<pre class='lab-err'>{escape(attempt.error)}</pre>"))
        elif attempt.solved:
            items.append(
                mo.Html(f"<p class='lab-status ok'>All {len(attempt.rows)} tests pass · {attempt.nands} Nand</p>")
            )
        else:
            items.append(
                mo.Html(
                    f"<p class='lab-status bad'>{attempt.right} / {len(attempt.rows)} tests pass · {attempt.nands} Nand</p>"
                )
            )
        items.append(attempt)
        return mo.vstack(items, gap=0.4)

    LAB_LEVELS = {
        "Xor": Level("Xor", ["a", "b"], lambda a, b: a ^ b, best=4),
        "FullAdder": Level(
            "FullAdder",
            ["a", "b", "c"],
            lambda a, b, c: {"sum": (a + b + c) & 1, "carry": (a + b + c) >> 1},
            outputs=["sum", "carry"],
            best=19,
        ),
    }
    return Editor, LAB_LEVELS, show_attempt


@app.cell(hide_code=True)
def lab_xor_editor(And, Editor, Nand, Not, Or, mo):
    _buggy = """\
from parts import Nand, Not, And, Or

def Xor(a: Bit, b: Bit) -> Bit:
    return Or(And(a, Not(b)), And(a, b))
"""
    xor_editor = mo.ui.anywidget(Editor(_buggy, parts=[Nand, Not, And, Or]))
    xor_editor
    return (xor_editor,)


@app.cell(hide_code=True)
def lab_xor_result(And, LAB_LEVELS, Nand, Not, Or, show_attempt, xor_editor):
    xor_try = LAB_LEVELS["Xor"].attempt(
        xor_editor.value["code"], {"Nand": Nand, "Not": Not, "And": And, "Or": Or}
    )
    show_attempt(xor_try)
    return (xor_try,)


@app.cell(hide_code=True)
def lab_xor_chip(ChipView, LAB_LEVELS, mo, xor_try):
    mo.ui.anywidget(ChipView(xor_try.chip, table=False, plain=True)) if xor_try.chip else mo.Html(
        LAB_LEVELS["Xor"].blank()
    )
    return


@app.cell(hide_code=True)
def lab_fa_editor(And, Editor, HalfAdder, Nand, Not, Or, Xor, mo):
    _buggy = """\
from parts import Or, HalfAdder

def FullAdder(a: Bit, b: Bit, c: Bit) -> {"sum": Bit, "carry": Bit}:
    h1 = HalfAdder(a, b)
    h2 = HalfAdder(h1.sum, c)
    return {"sum": h2.sum, "carry": h2.carry}
"""
    fa_editor = mo.ui.anywidget(Editor(_buggy, parts=[Nand, Not, And, Or, Xor, HalfAdder]))
    fa_editor
    return (fa_editor,)


@app.cell(hide_code=True)
def lab_fa_result(And, HalfAdder, LAB_LEVELS, Nand, Not, Or, Xor, fa_editor, show_attempt):
    fa_try = LAB_LEVELS["FullAdder"].attempt(
        fa_editor.value["code"],
        {"Nand": Nand, "Not": Not, "And": And, "Or": Or, "Xor": Xor, "HalfAdder": HalfAdder},
    )
    show_attempt(fa_try)
    return (fa_try,)


@app.cell(hide_code=True)
def lab_fa_chip(ChipView, LAB_LEVELS, fa_try, mo):
    mo.ui.anywidget(ChipView(fa_try.chip, table=False, plain=True)) if fa_try.chip else mo.Html(
        LAB_LEVELS["FullAdder"].blank()
    )
    return


if __name__ == "__main__":
    app.run()
