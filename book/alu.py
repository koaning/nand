# /// script
# requires-python = ">=3.10,<3.15"
#
# [tool.marimo-studio]
# default = "play"
# ///

import marimo

__generated_with = "0.25.2"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo
    from nand import ChipView, Nand, gates
    from nand.levels import Editor, Level, Saved, glossary_data

    return ChipView, Editor, Level, Nand, Saved, gates, glossary_data, mo


@app.cell
def _(Level, Nand, gates):
    # the parts this chapter starts with: what the earlier chapters built
    BEFORE = [Nand, gates.Not, gates.And, gates.Or, gates.Xor, gates.Not16, gates.And16, gates.Mux16, gates.Or8Way]

    def alu(x, y, zx, nx, zy, ny, f, no):
        """What the ALU should give, worked out with Python's own arithmetic."""
        x, y = 0 if zx else x, 0 if zy else y
        x, y = ~x if nx else x, ~y if ny else y
        out = (x + y if f else x & y) & 0xFFFF
        out = ~out & 0xFFFF if no else out
        return {"out": out, "zr": int(out == 0), "ng": out >> 15}

    LEVELS = {
        "HalfAdder": Level("HalfAdder", ["a", "b"], lambda a, b: {"sum": a ^ b, "carry": a & b}, outputs=["sum", "carry"]),
        "FullAdder": Level("FullAdder", ["a", "b", "c"], lambda a, b, c: {"sum": (a + b + c) % 2, "carry": int(a + b + c >= 2)},
                           outputs=["sum", "carry"]),
        "Add16": Level("Add16", ["a", "b"], lambda a, b: a + b, widths={"a": 16, "b": 16, "out": 16}, numbers="dec",
                       cases=[(2, 3), (1000, 234), (255, 1), (12345, 0), (65535, 1)]),
        "Inc16": Level("Inc16", ["a"], lambda a: a + 1, widths={"a": 16, "out": 16}, numbers="dec", cases=[0, 41, 255, 65535]),
        "IsZero16": Level("IsZero16", ["a"], lambda a: int(a == 0), widths={"a": 16},
                          cases=[0, 1, 0b0000000100000000, 0b1000000000000000, 0xFFFF]),
        "Prep": Level("Prep", ["a", "zero", "negate"], lambda a, zero, negate: ~(0 if zero else a) if negate else (0 if zero else a),
                      widths={"a": 16, "out": 16}, cases=[(0b0000000000101010, z, n) for z in (0, 1) for n in (0, 1)]),
        "ALU": Level(
            "ALU", ["x", "y", "zx", "nx", "zy", "ny", "f", "no"], alu, outputs=["out", "zr", "ng"],
            widths={"x": 16, "y": 16, "out": 16}, numbers="signed", notes=['x+y', 'x-y', 'y-x', 'x+1', '-x', 'x&y', 'x|y', '0'],
            cases=[(7, 3, *map(int, gates.ALU_OPS[op][0])) for op in ['x+y', 'x-y', 'y-x', 'x+1', '-x', 'x&y', 'x|y', '0']],
        ),
    }
    return BEFORE, LEVELS


@app.cell
def save_slot(Saved, mo):
    store = mo.ui.anywidget(Saved())
    store
    return (store,)


@app.cell
def _(mo, store):
    mo.stop(not store.widget.ready)  # wait until the browser has handed over the saved work
    saved = store.widget.saved
    return (saved,)


@app.cell
def halfadder_editor(BEFORE, Editor, LEVELS, gates, mo, saved):
    halfadder_code = mo.ui.anywidget(Editor(saved.get("HalfAdder") or LEVELS["HalfAdder"].starter([*BEFORE]), parts=[*BEFORE]))
    halfadder_code
    return (halfadder_code,)


@app.cell
def halfadder_table(BEFORE, LEVELS, gates, halfadder_code):
    # parts: what earlier chapters built, plus the reader's earlier chips (the library's until theirs work)
    halfadder_try = LEVELS["HalfAdder"].attempt(halfadder_code.value["code"], {c.name: c for c in BEFORE})
    halfadder_try
    return (halfadder_try,)


@app.cell
def halfadder_chip(ChipView, LEVELS, mo, halfadder_try):
    mo.ui.anywidget(ChipView(halfadder_try.chip, table=False, plain=True)) if halfadder_try.chip else mo.Html(LEVELS["HalfAdder"].blank())
    return


@app.cell
def fulladder_editor(BEFORE, Editor, LEVELS, gates, mo, saved):
    fulladder_code = mo.ui.anywidget(Editor(saved.get("FullAdder") or LEVELS["FullAdder"].starter([*BEFORE, gates.HalfAdder]), parts=[*BEFORE, gates.HalfAdder]))
    fulladder_code
    return (fulladder_code,)


@app.cell
def fulladder_table(BEFORE, LEVELS, gates, fulladder_code, halfadder_try):
    # parts: what earlier chapters built, plus the reader's earlier chips (the library's until theirs work)
    fulladder_try = LEVELS["FullAdder"].attempt(fulladder_code.value["code"], {c.name: c for c in BEFORE} | {"HalfAdder": halfadder_try.part(gates.HalfAdder)})
    fulladder_try
    return (fulladder_try,)


@app.cell
def fulladder_chip(ChipView, LEVELS, mo, fulladder_try):
    mo.ui.anywidget(ChipView(fulladder_try.chip, table=False, plain=True)) if fulladder_try.chip else mo.Html(LEVELS["FullAdder"].blank())
    return


@app.cell
def add16_editor(BEFORE, Editor, LEVELS, gates, mo, saved):
    add16_code = mo.ui.anywidget(Editor(saved.get("Add16") or LEVELS["Add16"].starter([*BEFORE, gates.HalfAdder, gates.FullAdder]), parts=[*BEFORE, gates.HalfAdder, gates.FullAdder]))
    add16_code
    return (add16_code,)


@app.cell
def add16_table(BEFORE, LEVELS, gates, add16_code, halfadder_try, fulladder_try):
    # parts: what earlier chapters built, plus the reader's earlier chips (the library's until theirs work)
    add16_try = LEVELS["Add16"].attempt(add16_code.value["code"], {c.name: c for c in BEFORE} | {"HalfAdder": halfadder_try.part(gates.HalfAdder), "FullAdder": fulladder_try.part(gates.FullAdder)})
    add16_try
    return (add16_try,)


@app.cell
def add16_chip(ChipView, LEVELS, mo, add16_try):
    mo.ui.anywidget(ChipView(add16_try.chip, table=False, plain=True)) if add16_try.chip else mo.Html(LEVELS["Add16"].blank())
    return


@app.cell
def inc16_editor(BEFORE, Editor, LEVELS, gates, mo, saved):
    inc16_code = mo.ui.anywidget(Editor(saved.get("Inc16") or LEVELS["Inc16"].starter([*BEFORE, gates.HalfAdder, gates.FullAdder, gates.Add16]), parts=[*BEFORE, gates.HalfAdder, gates.FullAdder, gates.Add16]))
    inc16_code
    return (inc16_code,)


@app.cell
def inc16_table(BEFORE, LEVELS, gates, inc16_code, halfadder_try, fulladder_try, add16_try):
    # parts: what earlier chapters built, plus the reader's earlier chips (the library's until theirs work)
    inc16_try = LEVELS["Inc16"].attempt(inc16_code.value["code"], {c.name: c for c in BEFORE} | {"HalfAdder": halfadder_try.part(gates.HalfAdder), "FullAdder": fulladder_try.part(gates.FullAdder), "Add16": add16_try.part(gates.Add16)})
    inc16_try
    return (inc16_try,)


@app.cell
def inc16_chip(ChipView, LEVELS, mo, inc16_try):
    mo.ui.anywidget(ChipView(inc16_try.chip, table=False, plain=True)) if inc16_try.chip else mo.Html(LEVELS["Inc16"].blank())
    return


@app.cell
def iszero16_editor(BEFORE, Editor, LEVELS, gates, mo, saved):
    iszero16_code = mo.ui.anywidget(Editor(saved.get("IsZero16") or LEVELS["IsZero16"].starter([*BEFORE, gates.HalfAdder, gates.FullAdder, gates.Add16, gates.Inc16]), parts=[*BEFORE, gates.HalfAdder, gates.FullAdder, gates.Add16, gates.Inc16]))
    iszero16_code
    return (iszero16_code,)


@app.cell
def iszero16_table(BEFORE, LEVELS, gates, iszero16_code, halfadder_try, fulladder_try, add16_try, inc16_try):
    # parts: what earlier chapters built, plus the reader's earlier chips (the library's until theirs work)
    iszero16_try = LEVELS["IsZero16"].attempt(iszero16_code.value["code"], {c.name: c for c in BEFORE} | {"HalfAdder": halfadder_try.part(gates.HalfAdder), "FullAdder": fulladder_try.part(gates.FullAdder), "Add16": add16_try.part(gates.Add16), "Inc16": inc16_try.part(gates.Inc16)})
    iszero16_try
    return (iszero16_try,)


@app.cell
def iszero16_chip(ChipView, LEVELS, mo, iszero16_try):
    mo.ui.anywidget(ChipView(iszero16_try.chip, table=False, plain=True)) if iszero16_try.chip else mo.Html(LEVELS["IsZero16"].blank())
    return


@app.cell
def prep_editor(BEFORE, Editor, LEVELS, gates, mo, saved):
    prep_code = mo.ui.anywidget(Editor(saved.get("Prep") or LEVELS["Prep"].starter([*BEFORE, gates.HalfAdder, gates.FullAdder, gates.Add16, gates.Inc16, gates.IsZero16]), parts=[*BEFORE, gates.HalfAdder, gates.FullAdder, gates.Add16, gates.Inc16, gates.IsZero16]))
    prep_code
    return (prep_code,)


@app.cell
def prep_table(BEFORE, LEVELS, gates, prep_code, halfadder_try, fulladder_try, add16_try, inc16_try, iszero16_try):
    # parts: what earlier chapters built, plus the reader's earlier chips (the library's until theirs work)
    prep_try = LEVELS["Prep"].attempt(prep_code.value["code"], {c.name: c for c in BEFORE} | {"HalfAdder": halfadder_try.part(gates.HalfAdder), "FullAdder": fulladder_try.part(gates.FullAdder), "Add16": add16_try.part(gates.Add16), "Inc16": inc16_try.part(gates.Inc16), "IsZero16": iszero16_try.part(gates.IsZero16)})
    prep_try
    return (prep_try,)


@app.cell
def prep_chip(ChipView, LEVELS, mo, prep_try):
    mo.ui.anywidget(ChipView(prep_try.chip, table=False, plain=True)) if prep_try.chip else mo.Html(LEVELS["Prep"].blank())
    return


@app.cell
def alu_editor(BEFORE, Editor, LEVELS, gates, mo, saved):
    alu_code = mo.ui.anywidget(Editor(saved.get("ALU") or LEVELS["ALU"].starter([*BEFORE, gates.HalfAdder, gates.FullAdder, gates.Add16, gates.Inc16, gates.IsZero16, gates.Prep]), parts=[*BEFORE, gates.HalfAdder, gates.FullAdder, gates.Add16, gates.Inc16, gates.IsZero16, gates.Prep]))
    alu_code
    return (alu_code,)


@app.cell
def alu_table(BEFORE, LEVELS, gates, alu_code, halfadder_try, fulladder_try, add16_try, inc16_try, iszero16_try, prep_try):
    # parts: what earlier chapters built, plus the reader's earlier chips (the library's until theirs work)
    alu_try = LEVELS["ALU"].attempt(alu_code.value["code"], {c.name: c for c in BEFORE} | {"HalfAdder": halfadder_try.part(gates.HalfAdder), "FullAdder": fulladder_try.part(gates.FullAdder), "Add16": add16_try.part(gates.Add16), "Inc16": inc16_try.part(gates.Inc16), "IsZero16": iszero16_try.part(gates.IsZero16), "Prep": prep_try.part(gates.Prep)})
    alu_try
    return (alu_try,)


@app.cell
def alu_chip(ChipView, LEVELS, mo, alu_try):
    mo.ui.anywidget(ChipView(alu_try.chip, table=False, plain=True)) if alu_try.chip else mo.Html(LEVELS["ALU"].blank())
    return


@app.cell
def _(halfadder_try, fulladder_try, add16_try, inc16_try, iszero16_try, prep_try, alu_try):
    progress = [t.status() for t in (halfadder_try, fulladder_try, add16_try, inc16_try, iszero16_try, prep_try, alu_try,)]
    return (progress,)


@app.cell
def _(BEFORE, add16_try, fulladder_try, glossary_data, halfadder_try, inc16_try, iszero16_try, prep_try, saved):
    glossary_chips, glossary = glossary_data(
        BEFORE, attempts=(halfadder_try, fulladder_try, add16_try, inc16_try, iszero16_try, prep_try), saved=saved
    )
    return glossary, glossary_chips


@app.cell
def glossary_chip(ChipView, glossary_chips, mo):
    mo.ui.anywidget(ChipView(next(iter(glossary_chips.values())), table=True, plain=True, catalog=glossary_chips))
    return


if __name__ == "__main__":
    app.run()
