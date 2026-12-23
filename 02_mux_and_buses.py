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
    import random
    from itertools import product

    import marimo as mo
    from nand import Bit, Bus, ChipView, checks, chip
    from nand.gates import And, FullAdder, HalfAdder, Not, Or

    return (
        And,
        Bit,
        Bus,
        ChipView,
        FullAdder,
        HalfAdder,
        Not,
        Or,
        checks,
        chip,
        mo,
        product,
        random,
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # Mux and buses

    The ALU is one chip that can do many things: add, and, negate, pass a value through.
    A handful of control bits say which. Two ideas are still missing before we can build it:

    1. **Choosing.** A control bit has to pick between two signals. That is a `Mux`.
    2. **Width.** The ALU works on 16-bit numbers, not single bits. That needs a `Bus`.

    The gates from the first notebook (`Not`, `And`, `Or`, `Xor`, `HalfAdder`, `FullAdder`)
    now live in `nand.gates`.
    """)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Choosing: Mux and DMux

    `Mux(a, b, sel)` is `a` when `sel` is 0 and `b` when `sel` is 1.

    `DMux(x, sel)` goes the other way: it sends `x` to output `a` when `sel` is 0, to `b`
    when `sel` is 1, and the other output stays 0.
    (Nand2Tetris calls the input `in`, but that is a Python keyword.)
    """)


@app.cell
def _(And, Bit, Not, Or, chip):
    @chip
    def Mux(a: Bit, b: Bit, sel: Bit) -> Bit:
        return Or(And(a, Not(sel)), And(b, sel))

    @chip
    def DMux(x: Bit, sel: Bit) -> {"a": Bit, "b": Bit}:
        return {"a": And(x, Not(sel)), "b": And(x, sel)}

    return DMux, Mux


@app.cell
def _(ChipView, Mux, mo):
    mux_view = mo.ui.anywidget(ChipView(Mux))
    mux_view


@app.cell
def _(DMux, Mux, checks, product):
    with checks("Mux and DMux") as check_mux:
        for _a, _b, _sel in product((0, 1), repeat=3):
            check_mux(Mux(_a, _b, _sel) == (_b if _sel else _a))
        for _x, _sel in product((0, 1), repeat=2):
            check_mux(DMux(_x, _sel) == ((0, _x) if _sel else (_x, 0)))
    check_mux


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Width: buses

    A pin annotated `Bus[16]` is 16 wires side by side. Inside a chip body it behaves like
    a tuple of wires: `a[0]`, `a[4:8]`, `len(a)`, `for w in a`. Bit 0 is the least
    significant bit, so `a[0]` is the ones place and `a[15]` is the sign bit.

    To give a chip a bus output, return a list of wires.

    When you call a chip, give a bus pin a number. Negative numbers wrap around
    (two's complement), so `-1` means sixteen ones.

    The first 16-bit chips are just 16 copies of a 1-bit chip.
    """)


@app.cell
def _(And, Bit, Bus, Mux, Not, chip):
    @chip
    def Not16(a: Bus[16]) -> Bus[16]:
        return [Not(w) for w in a]

    @chip
    def And16(a: Bus[16], b: Bus[16]) -> Bus[16]:
        return [And(x, y) for x, y in zip(a, b)]

    @chip
    def Mux16(a: Bus[16], b: Bus[16], sel: Bit) -> Bus[16]:
        return [Mux(x, y, sel) for x, y in zip(a, b)]

    return And16, Mux16, Not16


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Numbers in, bits out

    A bus is a row of bits, so it often helps to write a number the way the chip sees it.
    Python does that with a `0b` prefix: `0b1100` means the bits `1100`, which is 12.
    `0b1100` and `12` are the same number, spelled differently. An underscore is allowed
    anywhere as a spacer: `0b0000_1100`.

    What comes back from a bus pin is shown as bits, in exactly that spelling. You can
    look at such a value in several ways:

    | you write | you get |
    |---|---|
    | `v == 8` | compare with a number |
    | `v[0]`, `list(v)` | single bits, bit 0 first |
    | `int(v)` | the plain number |
    | `v.signed` | the number with the top bit counted as negative |

    What you can't do is compute with it: `v + 1` raises an error. Adding is what
    `Add16` is for. If you really want Python's arithmetic, step outside with `int(v)`.

    `And16` works on each position separately. Only the position where both inputs have a
    1 survives:

    ```
      1100
    & 1010
    = 1000
    ```
    """)


@app.cell
def _(And16):
    And16(3, 3)


@app.cell
def _(And16):
    eight = And16(0b1100, 0b1010)
    eight, eight == 8, eight[3], int(eight), list(eight)


@app.cell
def _(Mux16, Not16):
    Not16(0), Not16(0).signed, Mux16(111, 222, 0), Mux16(111, 222, 1)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    A chip with bus pins has no truth table: `Mux16` alone would need 2³³ rows. So instead
    of checking every row we check random numbers against the Python operator that does the
    same thing.
    """)


@app.cell
def _(And16, Mux16, Not16, checks, random):
    with checks("16-bit gates") as check_16:
        _rng = random.Random(0)
        for _ in range(50):
            _a, _b = _rng.randrange(2**16), _rng.randrange(2**16)
            check_16(Not16(_a) == ~_a & 0xFFFF)
            check_16(And16(_a, _b) == _a & _b)
            check_16(Mux16(_a, _b, 0) == _a)
            check_16(Mux16(_a, _b, 1) == _b)
    check_16


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Many bits in, one bit out: Or8Way

    `Or8Way` is 1 if any of its 8 inputs is 1. The ALU needs it for its `zr` flag
    ("is the result zero?"): or all the bits together and negate.

    Pairing the bits up as a tree keeps the longest path at three `Or`s instead of seven.
    """)


@app.cell
def _(Bit, Bus, Or, chip):
    @chip
    def Or8Way(a: Bus[8]) -> Bit:
        bits = list(a)
        while len(bits) > 1:
            bits = [Or(x, y) for x, y in zip(bits[::2], bits[1::2])]
        return bits[0]

    return (Or8Way,)


@app.cell
def _(ChipView, Or8Way, mo):
    or8_view = mo.ui.anywidget(ChipView(Or8Way))
    or8_view


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Adding numbers: Add16 and Inc16

    Add two numbers the way you would on paper: start at the ones place, add the two bits,
    and carry into the next place. The ones place has no carry coming in, so a `HalfAdder`
    does; every other place needs a `FullAdder`. The carry out of bit 15 is dropped, so the
    sum wraps around at 2¹⁶.

    `Inc16` adds one. Writing a plain `1` where a bus is expected wires in that constant.
    """)


@app.cell
def _(Bus, FullAdder, HalfAdder, chip):
    @chip
    def Add16(a: Bus[16], b: Bus[16]) -> Bus[16]:
        first = HalfAdder(a[0], b[0])
        out, carry = [first.sum], first.carry
        for x, y in zip(a[1:], b[1:]):
            fa = FullAdder(x, y, carry)
            out.append(fa.sum)
            carry = fa.carry
        return out

    @chip
    def Inc16(a: Bus[16]) -> Bus[16]:
        return Add16(a, 1)

    return Add16, Inc16


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    `Inc16` from the outside is one box and two thick wires. Type a number for `a`, then
    click `Add16` to see the carry ripple through all sixteen adders.
    """)


@app.cell
def _(ChipView, Inc16, mo):
    inc_view = mo.ui.anywidget(ChipView(Inc16))
    inc_view


@app.cell
def _(Add16, Inc16, checks, random):
    with checks("Add16 and Inc16") as check_add:
        check_add(Add16(2, 3) == 5)
        check_add(Add16(0xFFFF, 1) == 0, "the carry out of bit 15 is dropped")
        check_add(Add16(5, -3) == 2, "adding a negative number subtracts")
        check_add(Inc16(41) == 42)
        check_add(Inc16(0xFFFF) == 0)
        _rng = random.Random(1)
        for _ in range(50):
            _a, _b = _rng.randrange(2**16), _rng.randrange(2**16)
            check_add(Add16(_a, _b) == (_a + _b) & 0xFFFF)
            check_add(Inc16(_a) == (_a + 1) & 0xFFFF)
    check_add


@app.cell
def _(Add16, Inc16, Or8Way):
    Add16.nand_count(), Inc16.nand_count(), Or8Way.nand_count()


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Next: the ALU

    Everything the ALU needs is now on the table:

    | ALU step | control bit | built from |
    |---|---|---|
    | zero an input | `zx`, `zy` | `Mux16(x, 0, zx)` |
    | negate an input | `nx`, `ny` | `Not16`, `Mux16` |
    | add or and | `f` | `Add16`, `And16`, `Mux16` |
    | negate the output | `no` | `Not16`, `Mux16` |
    | is it zero? | `zr` | `Or8Way` on each half, `Or`, `Not` |
    | is it negative? | `ng` | bit 15 of the output |
    """)


@app.cell
def _(Add16, And16, DMux, Inc16, Mux, Mux16, Not16, Or8Way, product, random):
    def test_mux():
        for a, b, sel in product((0, 1), repeat=3):
            assert Mux(a, b, sel) == (b if sel else a)

    def test_dmux():
        for x, sel in product((0, 1), repeat=2):
            assert DMux(x, sel) == ((0, x) if sel else (x, 0))

    def test_16_bit_gates():
        rng = random.Random(0)
        for _ in range(50):
            a, b = rng.randrange(2**16), rng.randrange(2**16)
            assert Not16(a) == ~a & 0xFFFF
            assert And16(a, b) == a & b
            assert Mux16(a, b, 0) == a
            assert Mux16(a, b, 1) == b

    def test_or8way():
        for a in range(256):
            assert Or8Way(a) == (1 if a else 0)

    def test_add16_and_inc16():
        rng = random.Random(1)
        for _ in range(50):
            a, b = rng.randrange(2**16), rng.randrange(2**16)
            assert Add16(a, b) == (a + b) & 0xFFFF
            assert Inc16(a) == (a + 1) & 0xFFFF
        assert Add16(0xFFFF, 1) == 0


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
        "Mux": Level("Mux", ["a", "b", "sel"], lambda a, b, sel: b if sel else a, best=4),
        "Or8Way": Level(
            "Or8Way",
            ["a"],
            lambda a: int(a != 0),
            widths={"a": 8},
            cases=[0, 1, 0b0001_0000, 0b1000_0000, 0b1010_0101, 0xFF],
            best=21,
        ),
        "Add16": Level(
            "Add16",
            ["a", "b"],
            lambda a, b: (a + b) & 0xFFFF,
            widths={"a": 16, "b": 16, "out": 16},
            cases=[(2, 1), (1, 1), (7, 9), (41, 1), (0xFFFF, 1), (5, 0xFFFD)],
            numbers="dec",
            best=298,
        ),
    }
    return Editor, LAB_LEVELS, show_attempt


@app.cell(hide_code=True)
def lab_mux_editor(And, Editor, Not, Or, mo):
    _buggy = """\
from parts import Not, And, Or

def Mux(a: Bit, b: Bit, sel: Bit) -> Bit:
    return Or(And(a, sel), And(b, Not(sel)))
"""
    mux_editor = mo.ui.anywidget(Editor(_buggy, parts=[Not, And, Or]))
    mux_editor
    return (mux_editor,)


@app.cell(hide_code=True)
def lab_mux_result(And, LAB_LEVELS, Not, Or, mux_editor, show_attempt):
    mux_try = LAB_LEVELS["Mux"].attempt(
        mux_editor.value["code"], {"Not": Not, "And": And, "Or": Or}
    )
    show_attempt(mux_try)
    return (mux_try,)


@app.cell(hide_code=True)
def lab_mux_chip(ChipView, LAB_LEVELS, mo, mux_try):
    mo.ui.anywidget(ChipView(mux_try.chip, table=False, plain=True)) if mux_try.chip else mo.Html(
        LAB_LEVELS["Mux"].blank()
    )
    return


@app.cell(hide_code=True)
def lab_or8_editor(Editor, Or, mo):
    _buggy = """\
from parts import Or

def Or8Way(a: Bus[8]) -> Bit:
    low = Or(Or(a[0], a[1]), Or(a[2], a[3]))
    high = Or(Or(a[4], a[5]), Or(a[6], a[6]))
    return Or(low, high)
"""
    or8_editor = mo.ui.anywidget(Editor(_buggy, parts=[Or]))
    or8_editor
    return (or8_editor,)


@app.cell(hide_code=True)
def lab_or8_result(LAB_LEVELS, Or, or8_editor, show_attempt):
    or8_try = LAB_LEVELS["Or8Way"].attempt(or8_editor.value["code"], {"Or": Or})
    show_attempt(or8_try)
    return (or8_try,)


@app.cell(hide_code=True)
def lab_or8_chip(ChipView, LAB_LEVELS, mo, or8_try):
    mo.ui.anywidget(ChipView(or8_try.chip, table=False, plain=True)) if or8_try.chip else mo.Html(
        LAB_LEVELS["Or8Way"].blank()
    )
    return


@app.cell(hide_code=True)
def lab_add16_editor(Editor, FullAdder, HalfAdder, mo):
    _buggy = """\
from parts import HalfAdder, FullAdder

def Add16(a: Bus[16], b: Bus[16]) -> Bus[16]:
    first = HalfAdder(a[0], b[0])
    out, carry = [first.sum], first.carry
    for x, y in zip(a[1:], b[1:]):
        fa = FullAdder(x, y, 0)
        out.append(fa.sum)
        carry = fa.carry
    return out
"""
    add16_editor = mo.ui.anywidget(Editor(_buggy, parts=[HalfAdder, FullAdder]))
    add16_editor
    return (add16_editor,)


@app.cell(hide_code=True)
def lab_add16_result(FullAdder, HalfAdder, LAB_LEVELS, add16_editor, show_attempt):
    add16_try = LAB_LEVELS["Add16"].attempt(
        add16_editor.value["code"], {"HalfAdder": HalfAdder, "FullAdder": FullAdder}
    )
    show_attempt(add16_try)
    return (add16_try,)


@app.cell(hide_code=True)
def lab_add16_chip(ChipView, LAB_LEVELS, add16_try, mo):
    mo.ui.anywidget(ChipView(add16_try.chip, table=False, plain=True)) if add16_try.chip else mo.Html(
        LAB_LEVELS["Add16"].blank()
    )
    return


if __name__ == "__main__":
    app.run()
