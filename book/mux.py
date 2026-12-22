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
    BEFORE = [Nand, gates.Not, gates.And, gates.Or, gates.Xor]
    LEVELS = {
        "Mux": Level("Mux", ["a", "b", "sel"], lambda a, b, sel: b if sel else a, best=4),
        "DMux": Level("DMux", ["x", "sel"], lambda x, sel: {"a": x * (1 - sel), "b": x * sel}, outputs=["a", "b"]),
        "Not16": Level("Not16", ["a"], lambda a: ~a, widths={"a": 16, "out": 16},
                       cases=[0, 0xFFFF, 0b0000111100001111, 0b1010101010101010, 42]),
        "And16": Level("And16", ["a", "b"], lambda a, b: a & b, widths={"a": 16, "b": 16, "out": 16},
                       cases=[(0xFFFF, 0), (0xFFFF, 0xFFFF), (0xFF00, 0x0FF0), (0b1010101010101010, 0xFFFF)]),
        "Mux16": Level("Mux16", ["a", "b", "sel"], lambda a, b, sel: b if sel else a, widths={"a": 16, "b": 16, "out": 16},
                       cases=[(0xFF00, 0x00FF, 0), (0xFF00, 0x00FF, 1), (42, 0xFFFF, 0), (42, 0xFFFF, 1)]),
        "Or8Way": Level("Or8Way", ["a"], lambda a: int(a != 0), widths={"a": 8},
                        cases=[0, 1, 0b10000000, 0b00010000, 0b00100100, 0xFF]),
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
def mux_editor(BEFORE, Editor, LEVELS, gates, mo, saved):
    mux_code = mo.ui.anywidget(Editor(saved.get("Mux") or LEVELS["Mux"].starter([*BEFORE]), parts=[*BEFORE]))
    mux_code
    return (mux_code,)


@app.cell
def mux_table(BEFORE, LEVELS, gates, mux_code):
    # parts: what earlier chapters built, plus the reader's earlier chips (the library's until theirs work)
    mux_try = LEVELS["Mux"].attempt(mux_code.value["code"], {c.name: c for c in BEFORE})
    mux_try
    return (mux_try,)


@app.cell
def mux_chip(ChipView, LEVELS, mo, mux_try):
    mo.ui.anywidget(ChipView(mux_try.chip, table=False, plain=True)) if mux_try.chip else mo.Html(LEVELS["Mux"].blank())
    return


@app.cell
def dmux_editor(BEFORE, Editor, LEVELS, gates, mo, saved):
    dmux_code = mo.ui.anywidget(Editor(saved.get("DMux") or LEVELS["DMux"].starter([*BEFORE, gates.Mux]), parts=[*BEFORE, gates.Mux]))
    dmux_code
    return (dmux_code,)


@app.cell
def dmux_table(BEFORE, LEVELS, gates, dmux_code, mux_try):
    # parts: what earlier chapters built, plus the reader's earlier chips (the library's until theirs work)
    dmux_try = LEVELS["DMux"].attempt(dmux_code.value["code"], {c.name: c for c in BEFORE} | {"Mux": mux_try.part(gates.Mux)})
    dmux_try
    return (dmux_try,)


@app.cell
def dmux_chip(ChipView, LEVELS, mo, dmux_try):
    mo.ui.anywidget(ChipView(dmux_try.chip, table=False, plain=True)) if dmux_try.chip else mo.Html(LEVELS["DMux"].blank())
    return


@app.cell
def not16_editor(BEFORE, Editor, LEVELS, gates, mo, saved):
    not16_code = mo.ui.anywidget(Editor(saved.get("Not16") or LEVELS["Not16"].starter([*BEFORE, gates.Mux, gates.DMux]), parts=[*BEFORE, gates.Mux, gates.DMux]))
    not16_code
    return (not16_code,)


@app.cell
def not16_table(BEFORE, LEVELS, gates, not16_code, mux_try, dmux_try):
    # parts: what earlier chapters built, plus the reader's earlier chips (the library's until theirs work)
    not16_try = LEVELS["Not16"].attempt(not16_code.value["code"], {c.name: c for c in BEFORE} | {"Mux": mux_try.part(gates.Mux), "DMux": dmux_try.part(gates.DMux)})
    not16_try
    return (not16_try,)


@app.cell
def not16_chip(ChipView, LEVELS, mo, not16_try):
    mo.ui.anywidget(ChipView(not16_try.chip, table=False, plain=True)) if not16_try.chip else mo.Html(LEVELS["Not16"].blank())
    return


@app.cell
def and16_editor(BEFORE, Editor, LEVELS, gates, mo, saved):
    and16_code = mo.ui.anywidget(Editor(saved.get("And16") or LEVELS["And16"].starter([*BEFORE, gates.Mux, gates.DMux, gates.Not16]), parts=[*BEFORE, gates.Mux, gates.DMux, gates.Not16]))
    and16_code
    return (and16_code,)


@app.cell
def and16_table(BEFORE, LEVELS, gates, and16_code, mux_try, dmux_try, not16_try):
    # parts: what earlier chapters built, plus the reader's earlier chips (the library's until theirs work)
    and16_try = LEVELS["And16"].attempt(and16_code.value["code"], {c.name: c for c in BEFORE} | {"Mux": mux_try.part(gates.Mux), "DMux": dmux_try.part(gates.DMux), "Not16": not16_try.part(gates.Not16)})
    and16_try
    return (and16_try,)


@app.cell
def and16_chip(ChipView, LEVELS, mo, and16_try):
    mo.ui.anywidget(ChipView(and16_try.chip, table=False, plain=True)) if and16_try.chip else mo.Html(LEVELS["And16"].blank())
    return


@app.cell
def mux16_editor(BEFORE, Editor, LEVELS, gates, mo, saved):
    mux16_code = mo.ui.anywidget(Editor(saved.get("Mux16") or LEVELS["Mux16"].starter([*BEFORE, gates.Mux, gates.DMux, gates.Not16, gates.And16]), parts=[*BEFORE, gates.Mux, gates.DMux, gates.Not16, gates.And16]))
    mux16_code
    return (mux16_code,)


@app.cell
def mux16_table(BEFORE, LEVELS, gates, mux16_code, mux_try, dmux_try, not16_try, and16_try):
    # parts: what earlier chapters built, plus the reader's earlier chips (the library's until theirs work)
    mux16_try = LEVELS["Mux16"].attempt(mux16_code.value["code"], {c.name: c for c in BEFORE} | {"Mux": mux_try.part(gates.Mux), "DMux": dmux_try.part(gates.DMux), "Not16": not16_try.part(gates.Not16), "And16": and16_try.part(gates.And16)})
    mux16_try
    return (mux16_try,)


@app.cell
def mux16_chip(ChipView, LEVELS, mo, mux16_try):
    mo.ui.anywidget(ChipView(mux16_try.chip, table=False, plain=True)) if mux16_try.chip else mo.Html(LEVELS["Mux16"].blank())
    return


@app.cell
def or8way_editor(BEFORE, Editor, LEVELS, gates, mo, saved):
    or8way_code = mo.ui.anywidget(Editor(saved.get("Or8Way") or LEVELS["Or8Way"].starter([*BEFORE, gates.Mux, gates.DMux, gates.Not16, gates.And16, gates.Mux16]), parts=[*BEFORE, gates.Mux, gates.DMux, gates.Not16, gates.And16, gates.Mux16]))
    or8way_code
    return (or8way_code,)


@app.cell
def or8way_table(BEFORE, LEVELS, gates, or8way_code, mux_try, dmux_try, not16_try, and16_try, mux16_try):
    # parts: what earlier chapters built, plus the reader's earlier chips (the library's until theirs work)
    or8way_try = LEVELS["Or8Way"].attempt(or8way_code.value["code"], {c.name: c for c in BEFORE} | {"Mux": mux_try.part(gates.Mux), "DMux": dmux_try.part(gates.DMux), "Not16": not16_try.part(gates.Not16), "And16": and16_try.part(gates.And16), "Mux16": mux16_try.part(gates.Mux16)})
    or8way_try
    return (or8way_try,)


@app.cell
def or8way_chip(ChipView, LEVELS, mo, or8way_try):
    mo.ui.anywidget(ChipView(or8way_try.chip, table=False, plain=True)) if or8way_try.chip else mo.Html(LEVELS["Or8Way"].blank())
    return


@app.cell
def _(mux_try, dmux_try, not16_try, and16_try, mux16_try, or8way_try):
    progress = [t.status() for t in (mux_try, dmux_try, not16_try, and16_try, mux16_try, or8way_try,)]
    return (progress,)


@app.cell
def _(BEFORE, and16_try, dmux_try, glossary_data, mux16_try, mux_try, not16_try, saved):
    glossary_chips, glossary = glossary_data(
        BEFORE, attempts=(mux_try, dmux_try, not16_try, and16_try, mux16_try), saved=saved
    )
    return glossary, glossary_chips


@app.cell
def glossary_chip(ChipView, glossary_chips, mo):
    mo.ui.anywidget(ChipView(next(iter(glossary_chips.values())), table=True, plain=True, catalog=glossary_chips))
    return


if __name__ == "__main__":
    app.run()
