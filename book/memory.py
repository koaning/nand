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
    from nand import DFF, ChipView, Nand, Wire, gates
    from nand.levels import Editor, Level, Saved, glossary_data, part_name

    return ChipView, DFF, Editor, Level, Nand, Saved, Wire, gates, glossary_data, mo, part_name


@app.cell
def _(DFF, Level, Nand, Wire, gates):
    # the parts this chapter starts with: what earlier chapters built, plus DFF and Wire
    BEFORE = [Nand, DFF, Wire, gates.Not, gates.And, gates.Or, gates.Xor, gates.Mux, gates.DMux, gates.Mux16, gates.Inc16]

    def register_trace(ticks):
        held, out = 0, []
        for s in ticks:
            if s["load"]:
                held = s["x"]
            out.append(held)
        return out

    def ram_trace(size):
        def expected(ticks):
            mem, out = [0] * size, []
            for s in ticks:
                if s["load"]:
                    mem[s["address"]] = s["x"]
                out.append(mem[s["address"]])
            return out

        return expected

    def pc_trace(ticks):
        val, out = 0, []
        for s in ticks:
            if s["reset"]:
                val = 0
            elif s["load"]:
                val = s["x"]
            elif s["inc"]:
                val = (val + 1) & 0xFFFF
            out.append(val)
        return out

    LEVELS = {
        "BitRegister": Level(
            "BitRegister", ["x", "load"], register_trace,
            steps=[
                {"x": 1, "load": 1},
                {"load": 0},
                {"x": 0},
                {},
                {"load": 1},
                {"load": 0},
                {"x": 1},
                {"load": 1},
            ],
            notes=["store 1", "hold", "ignore x", "still 1", "store 0", "hold 0", "ignore x", "store 1"],
        ),
        "Register": Level(
            "Register", ["x", "load"], register_trace,
            widths={"x": 16, "out": 16}, numbers="dec",
            steps=[
                {"x": 42, "load": 1},
                {"x": 99, "load": 0},
                {},
                {"x": 1000, "load": 1},
                {"x": 7, "load": 0},
                {"x": 0, "load": 1},
                {"x": 65535, "load": 0},
            ],
            notes=["store 42", "ignore 99", "hold", "store 1000", "ignore 7", "clear", "hold 0"],
        ),
        "DMux8Way": Level(
            "DMux8Way", ["x", "sel"], lambda x, sel: x << sel,
            widths={"sel": 3, "out": 8}, numbers="bin",
            cases=[(1, s) for s in range(8)] + [(0, 3)],
        ),
        "Mux4Way16": Level(
            "Mux4Way16", ["a", "b", "c", "d", "sel"], lambda a, b, c, d, sel: (a, b, c, d)[sel],
            widths={"a": 16, "b": 16, "c": 16, "d": 16, "sel": 2, "out": 16}, numbers="dec",
            cases=[(10, 20, 30, 40, s) for s in range(4)] + [(100, 200, 300, 400, 2)],
        ),
        "Mux8Way16": Level(
            "Mux8Way16", ["a", "b", "c", "d", "e", "f", "g", "h", "sel"],
            lambda a, b, c, d, e, f, g, h, sel: (a, b, c, d, e, f, g, h)[sel],
            widths={**{n: 16 for n in "abcdefgh"}, "sel": 3, "out": 16}, numbers="dec",
            cases=[(10, 11, 12, 13, 14, 15, 16, 17, s) for s in range(8)],
        ),
        "RAM8": Level(
            "RAM8", ["x", "load", "address"], ram_trace(8),
            widths={"x": 16, "address": 3, "out": 16}, numbers="dec",
            steps=[
                {"x": 42, "load": 1, "address": 3},
                {"x": 99, "load": 1, "address": 7},
                {"x": 0, "load": 0, "address": 3},
                {"address": 0},
                {"x": 777, "load": 0, "address": 3},
                {"x": 500, "load": 1, "address": 3},
                {"load": 0, "address": 7},
            ],
            notes=["write @3", "write @7", "read @3", "read @0", "ignore write", "overwrite @3", "still @7"],
        ),
        "RAM64": Level(
            "RAM64", ["x", "load", "address"], ram_trace(64),
            widths={"x": 16, "address": 6, "out": 16}, numbers="dec",
            steps=[
                {"x": 42, "load": 1, "address": 3},
                {"x": 111, "load": 1, "address": 11},
                {"x": 999, "load": 1, "address": 63},
                {"x": 0, "load": 0, "address": 3},
                {"address": 1},
                {"x": 555, "load": 0, "address": 11},
                {"address": 63},
            ],
            notes=["write @3", "write @11", "write @63", "read @3", "untouched @1", "ignore write", "still @63"],
        ),
        "PC": Level(
            "PC", ["x", "load", "inc", "reset"], pc_trace,
            widths={"x": 16, "out": 16}, numbers="dec",
            steps=[
                {"inc": 1},
                {},
                {"inc": 0},
                {"x": 100, "load": 1, "inc": 1},
                {"load": 0},
                {"x": 65535, "load": 1, "inc": 0},
                {"load": 0, "inc": 1},
                {},
                {"x": 500, "load": 1, "inc": 1, "reset": 1},
                {"load": 0, "reset": 0, "inc": 1},
            ],
            notes=["count", "count", "hold", "load beats inc", "count on", "load top", "wrap to 0", "count", "reset beats all", "count again"],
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
def bitregister_editor(BEFORE, Editor, LEVELS, gates, mo, saved):
    bitregister_code = mo.ui.anywidget(Editor(saved.get("BitRegister") or LEVELS["BitRegister"].starter([*BEFORE]), parts=[*BEFORE]))
    bitregister_code
    return (bitregister_code,)


@app.cell
def bitregister_table(BEFORE, LEVELS, gates, bitregister_code, part_name):
    # parts: what earlier chapters built, plus the reader's earlier chips (the library's until theirs work)
    bitregister_try = LEVELS["BitRegister"].attempt(bitregister_code.value["code"], {part_name(c): c for c in BEFORE})
    bitregister_try
    return (bitregister_try,)


@app.cell
def bitregister_chip(ChipView, LEVELS, mo, bitregister_try):
    mo.ui.anywidget(ChipView(bitregister_try.chip, table=False, plain=True)) if bitregister_try.chip else mo.Html(LEVELS["BitRegister"].blank())
    return


@app.cell
def register_editor(BEFORE, Editor, LEVELS, gates, mo, saved):
    register_code = mo.ui.anywidget(Editor(saved.get("Register") or LEVELS["Register"].starter([*BEFORE, gates.BitRegister]), parts=[*BEFORE, gates.BitRegister]))
    register_code
    return (register_code,)


@app.cell
def register_table(BEFORE, LEVELS, gates, register_code, bitregister_try, part_name):
    # parts: what earlier chapters built, plus the reader's earlier chips (the library's until theirs work)
    register_try = LEVELS["Register"].attempt(register_code.value["code"], {part_name(c): c for c in BEFORE} | {"BitRegister": bitregister_try.part(gates.BitRegister)})
    register_try
    return (register_try,)


@app.cell
def register_chip(ChipView, LEVELS, mo, register_try):
    mo.ui.anywidget(ChipView(register_try.chip, table=False, plain=True)) if register_try.chip else mo.Html(LEVELS["Register"].blank())
    return


@app.cell
def dmux8way_editor(BEFORE, Editor, LEVELS, gates, mo, saved):
    dmux8way_code = mo.ui.anywidget(Editor(saved.get("DMux8Way") or LEVELS["DMux8Way"].starter([*BEFORE, gates.BitRegister, gates.Register]), parts=[*BEFORE, gates.BitRegister, gates.Register]))
    dmux8way_code
    return (dmux8way_code,)


@app.cell
def dmux8way_table(BEFORE, LEVELS, gates, dmux8way_code, bitregister_try, register_try, part_name):
    # parts: what earlier chapters built, plus the reader's earlier chips (the library's until theirs work)
    dmux8way_try = LEVELS["DMux8Way"].attempt(dmux8way_code.value["code"], {part_name(c): c for c in BEFORE} | {"BitRegister": bitregister_try.part(gates.BitRegister), "Register": register_try.part(gates.Register)})
    dmux8way_try
    return (dmux8way_try,)


@app.cell
def dmux8way_chip(ChipView, LEVELS, mo, dmux8way_try):
    mo.ui.anywidget(ChipView(dmux8way_try.chip, table=False, plain=True)) if dmux8way_try.chip else mo.Html(LEVELS["DMux8Way"].blank())
    return


@app.cell
def mux4way16_editor(BEFORE, Editor, LEVELS, gates, mo, saved):
    mux4way16_code = mo.ui.anywidget(Editor(saved.get("Mux4Way16") or LEVELS["Mux4Way16"].starter([*BEFORE, gates.BitRegister, gates.Register, gates.DMux8Way]), parts=[*BEFORE, gates.BitRegister, gates.Register, gates.DMux8Way]))
    mux4way16_code
    return (mux4way16_code,)


@app.cell
def mux4way16_table(BEFORE, LEVELS, gates, mux4way16_code, bitregister_try, register_try, dmux8way_try, part_name):
    # parts: what earlier chapters built, plus the reader's earlier chips (the library's until theirs work)
    mux4way16_try = LEVELS["Mux4Way16"].attempt(mux4way16_code.value["code"], {part_name(c): c for c in BEFORE} | {"BitRegister": bitregister_try.part(gates.BitRegister), "Register": register_try.part(gates.Register), "DMux8Way": dmux8way_try.part(gates.DMux8Way)})
    mux4way16_try
    return (mux4way16_try,)


@app.cell
def mux4way16_chip(ChipView, LEVELS, mo, mux4way16_try):
    mo.ui.anywidget(ChipView(mux4way16_try.chip, table=False, plain=True)) if mux4way16_try.chip else mo.Html(LEVELS["Mux4Way16"].blank())
    return


@app.cell
def mux8way16_editor(BEFORE, Editor, LEVELS, gates, mo, saved):
    mux8way16_code = mo.ui.anywidget(Editor(saved.get("Mux8Way16") or LEVELS["Mux8Way16"].starter([*BEFORE, gates.BitRegister, gates.Register, gates.DMux8Way, gates.Mux4Way16]), parts=[*BEFORE, gates.BitRegister, gates.Register, gates.DMux8Way, gates.Mux4Way16]))
    mux8way16_code
    return (mux8way16_code,)


@app.cell
def mux8way16_table(BEFORE, LEVELS, gates, mux8way16_code, bitregister_try, register_try, dmux8way_try, mux4way16_try, part_name):
    # parts: what earlier chapters built, plus the reader's earlier chips (the library's until theirs work)
    mux8way16_try = LEVELS["Mux8Way16"].attempt(mux8way16_code.value["code"], {part_name(c): c for c in BEFORE} | {"BitRegister": bitregister_try.part(gates.BitRegister), "Register": register_try.part(gates.Register), "DMux8Way": dmux8way_try.part(gates.DMux8Way), "Mux4Way16": mux4way16_try.part(gates.Mux4Way16)})
    mux8way16_try
    return (mux8way16_try,)


@app.cell
def mux8way16_chip(ChipView, LEVELS, mo, mux8way16_try):
    mo.ui.anywidget(ChipView(mux8way16_try.chip, table=False, plain=True)) if mux8way16_try.chip else mo.Html(LEVELS["Mux8Way16"].blank())
    return


@app.cell
def ram8_editor(BEFORE, Editor, LEVELS, gates, mo, saved):
    ram8_code = mo.ui.anywidget(Editor(saved.get("RAM8") or LEVELS["RAM8"].starter([*BEFORE, gates.BitRegister, gates.Register, gates.DMux8Way, gates.Mux4Way16, gates.Mux8Way16]), parts=[*BEFORE, gates.BitRegister, gates.Register, gates.DMux8Way, gates.Mux4Way16, gates.Mux8Way16]))
    ram8_code
    return (ram8_code,)


@app.cell
def ram8_table(BEFORE, LEVELS, gates, ram8_code, bitregister_try, register_try, dmux8way_try, mux4way16_try, mux8way16_try, part_name):
    # parts: what earlier chapters built, plus the reader's earlier chips (the library's until theirs work)
    ram8_try = LEVELS["RAM8"].attempt(ram8_code.value["code"], {part_name(c): c for c in BEFORE} | {"BitRegister": bitregister_try.part(gates.BitRegister), "Register": register_try.part(gates.Register), "DMux8Way": dmux8way_try.part(gates.DMux8Way), "Mux4Way16": mux4way16_try.part(gates.Mux4Way16), "Mux8Way16": mux8way16_try.part(gates.Mux8Way16)})
    ram8_try
    return (ram8_try,)


@app.cell
def ram8_chip(ChipView, LEVELS, mo, ram8_try):
    mo.ui.anywidget(ChipView(ram8_try.chip, table=False, plain=True)) if ram8_try.chip else mo.Html(LEVELS["RAM8"].blank())
    return


@app.cell
def ram64_editor(BEFORE, Editor, LEVELS, gates, mo, saved):
    ram64_code = mo.ui.anywidget(Editor(saved.get("RAM64") or LEVELS["RAM64"].starter([*BEFORE, gates.BitRegister, gates.Register, gates.DMux8Way, gates.Mux4Way16, gates.Mux8Way16, gates.RAM8]), parts=[*BEFORE, gates.BitRegister, gates.Register, gates.DMux8Way, gates.Mux4Way16, gates.Mux8Way16, gates.RAM8]))
    ram64_code
    return (ram64_code,)


@app.cell
def ram64_table(BEFORE, LEVELS, gates, ram64_code, bitregister_try, register_try, dmux8way_try, mux4way16_try, mux8way16_try, ram8_try, part_name):
    # parts: what earlier chapters built, plus the reader's earlier chips (the library's until theirs work)
    ram64_try = LEVELS["RAM64"].attempt(ram64_code.value["code"], {part_name(c): c for c in BEFORE} | {"BitRegister": bitregister_try.part(gates.BitRegister), "Register": register_try.part(gates.Register), "DMux8Way": dmux8way_try.part(gates.DMux8Way), "Mux4Way16": mux4way16_try.part(gates.Mux4Way16), "Mux8Way16": mux8way16_try.part(gates.Mux8Way16), "RAM8": ram8_try.part(gates.RAM8)})
    ram64_try
    return (ram64_try,)


@app.cell
def ram64_chip(ChipView, LEVELS, mo, ram64_try):
    mo.ui.anywidget(ChipView(ram64_try.chip, table=False, plain=True)) if ram64_try.chip else mo.Html(LEVELS["RAM64"].blank())
    return


@app.cell
def pc_editor(BEFORE, Editor, LEVELS, gates, mo, saved):
    pc_code = mo.ui.anywidget(Editor(saved.get("PC") or LEVELS["PC"].starter([*BEFORE, gates.BitRegister, gates.Register, gates.DMux8Way, gates.Mux4Way16, gates.Mux8Way16, gates.RAM8, gates.RAM64]), parts=[*BEFORE, gates.BitRegister, gates.Register, gates.DMux8Way, gates.Mux4Way16, gates.Mux8Way16, gates.RAM8, gates.RAM64]))
    pc_code
    return (pc_code,)


@app.cell
def pc_table(BEFORE, LEVELS, gates, pc_code, bitregister_try, register_try, dmux8way_try, mux4way16_try, mux8way16_try, ram8_try, ram64_try, part_name):
    # parts: what earlier chapters built, plus the reader's earlier chips (the library's until theirs work)
    pc_try = LEVELS["PC"].attempt(pc_code.value["code"], {part_name(c): c for c in BEFORE} | {"BitRegister": bitregister_try.part(gates.BitRegister), "Register": register_try.part(gates.Register), "DMux8Way": dmux8way_try.part(gates.DMux8Way), "Mux4Way16": mux4way16_try.part(gates.Mux4Way16), "Mux8Way16": mux8way16_try.part(gates.Mux8Way16), "RAM8": ram8_try.part(gates.RAM8), "RAM64": ram64_try.part(gates.RAM64)})
    pc_try
    return (pc_try,)


@app.cell
def pc_chip(ChipView, LEVELS, mo, pc_try):
    mo.ui.anywidget(ChipView(pc_try.chip, table=False, plain=True)) if pc_try.chip else mo.Html(LEVELS["PC"].blank())
    return


@app.cell
def _(bitregister_try, register_try, dmux8way_try, mux4way16_try, mux8way16_try, ram8_try, ram64_try, pc_try):
    progress = [t.status() for t in (bitregister_try, register_try, dmux8way_try, mux4way16_try, mux8way16_try, ram8_try, ram64_try, pc_try,)]
    return (progress,)


@app.cell
def _(
    BEFORE,
    bitregister_try,
    dmux8way_try,
    glossary_data,
    mux4way16_try,
    mux8way16_try,
    ram64_try,
    ram8_try,
    register_try,
    saved,
):
    glossary_chips, glossary = glossary_data(
        BEFORE,
        attempts=(bitregister_try, register_try, dmux8way_try, mux4way16_try, mux8way16_try, ram8_try, ram64_try),
        saved=saved,
    )
    return glossary, glossary_chips


@app.cell
def glossary_chip(ChipView, glossary_chips, mo):
    mo.ui.anywidget(ChipView(next(iter(glossary_chips.values())), table=True, plain=True, catalog=glossary_chips))
    return


if __name__ == "__main__":
    app.run()
