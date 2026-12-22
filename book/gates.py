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
def _(Level, Nand):
    BEFORE = [Nand]
    LEVELS = {
        "Not": Level("Not", ["a"], lambda a: 1 - a, best=1),
        "And": Level("And", ["a", "b"], lambda a, b: a & b, best=2),
        "Or": Level("Or", ["a", "b"], lambda a, b: a | b, best=3),
        "Xor": Level("Xor", ["a", "b"], lambda a, b: a ^ b, best=4),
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
def not_editor(Editor, LEVELS, Nand, gates, mo, saved):
    not_code = mo.ui.anywidget(Editor(saved.get("Not") or LEVELS["Not"].starter([Nand]), parts=[Nand]))
    not_code
    return (not_code,)


@app.cell
def not_table(LEVELS, Nand, not_code):
    # parts: Nand, plus the reader's earlier gates (the library's until theirs work)
    not_try = LEVELS["Not"].attempt(not_code.value["code"], {"Nand": Nand})
    not_try
    return (not_try,)


@app.cell
def not_chip(ChipView, LEVELS, mo, not_try):
    mo.ui.anywidget(ChipView(not_try.chip, table=False, plain=True)) if not_try.chip else mo.Html(LEVELS["Not"].blank())
    return


@app.cell
def and_editor(Editor, LEVELS, Nand, gates, mo, saved):
    and_code = mo.ui.anywidget(Editor(saved.get("And") or LEVELS["And"].starter([Nand, gates.Not]), parts=[Nand, gates.Not]))
    and_code
    return (and_code,)


@app.cell
def and_table(LEVELS, Nand, gates, and_code, not_try):
    # parts: Nand, plus the reader's earlier gates (the library's until theirs work)
    and_try = LEVELS["And"].attempt(and_code.value["code"], {"Nand": Nand, "Not": not_try.part(gates.Not)})
    and_try
    return (and_try,)


@app.cell
def and_chip(ChipView, LEVELS, mo, and_try):
    mo.ui.anywidget(ChipView(and_try.chip, table=False, plain=True)) if and_try.chip else mo.Html(LEVELS["And"].blank())
    return


@app.cell
def or_editor(Editor, LEVELS, Nand, gates, mo, saved):
    or_code = mo.ui.anywidget(Editor(saved.get("Or") or LEVELS["Or"].starter([Nand, gates.Not, gates.And]), parts=[Nand, gates.Not, gates.And]))
    or_code
    return (or_code,)


@app.cell
def or_table(LEVELS, Nand, gates, or_code, not_try, and_try):
    # parts: Nand, plus the reader's earlier gates (the library's until theirs work)
    or_try = LEVELS["Or"].attempt(or_code.value["code"], {"Nand": Nand, "Not": not_try.part(gates.Not), "And": and_try.part(gates.And)})
    or_try
    return (or_try,)


@app.cell
def or_chip(ChipView, LEVELS, mo, or_try):
    mo.ui.anywidget(ChipView(or_try.chip, table=False, plain=True)) if or_try.chip else mo.Html(LEVELS["Or"].blank())
    return


@app.cell
def xor_editor(Editor, LEVELS, Nand, gates, mo, saved):
    xor_code = mo.ui.anywidget(Editor(saved.get("Xor") or LEVELS["Xor"].starter([Nand, gates.Not, gates.And, gates.Or]), parts=[Nand, gates.Not, gates.And, gates.Or]))
    xor_code
    return (xor_code,)


@app.cell
def xor_table(LEVELS, Nand, gates, xor_code, not_try, and_try, or_try):
    # parts: Nand, plus the reader's earlier gates (the library's until theirs work)
    xor_try = LEVELS["Xor"].attempt(xor_code.value["code"], {"Nand": Nand, "Not": not_try.part(gates.Not), "And": and_try.part(gates.And), "Or": or_try.part(gates.Or)})
    xor_try
    return (xor_try,)


@app.cell
def xor_chip(ChipView, LEVELS, mo, xor_try):
    mo.ui.anywidget(ChipView(xor_try.chip, table=False, plain=True)) if xor_try.chip else mo.Html(LEVELS["Xor"].blank())
    return


@app.cell
def _(and_try, not_try, or_try, xor_try):
    progress = [t.status() for t in (not_try, and_try, or_try, xor_try)]
    return (progress,)


@app.cell
def _(BEFORE, and_try, glossary_data, not_try, or_try, saved):
    glossary_chips, glossary = glossary_data(BEFORE, attempts=(not_try, and_try, or_try), saved=saved)
    return glossary, glossary_chips


@app.cell
def glossary_chip(ChipView, glossary_chips, mo):
    mo.ui.anywidget(ChipView(next(iter(glossary_chips.values())), table=True, plain=True, catalog=glossary_chips))
    return


if __name__ == "__main__":
    app.run()
