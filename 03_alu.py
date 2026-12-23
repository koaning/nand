# /// script
# requires-python = ">=3.10,<3.15"
#
# [tool.marimo-studio]
# default = "play"
#
# [tool.marimo-studio.cells]
# cell-18 = {ref = "cell:v1:cdb71afcd0eae8bb5e830c73495eec89b1f30f7ec3b2e155af1acbbae9ec7d0d:cdb71afcd0eae8bb5e830c73495eec89b1f30f7ec3b2e155af1acbbae9ec7d0d:0"}
# cell-19 = {ref = "cell:v1:17bd052ce33c8b6436e720b9c710cdd7a1e0cbb9669580c6330902bab8710925:387c972095de18609fa2adc40d653122337bc071fe5ed7c91a22913b7e9eb058:0"}
# cell-20 = {ref = "cell:v1:1f7054e9d8326c3d88effbe4de4c2947f3facf637c775f84fb632c21cc99f706:1f7054e9d8326c3d88effbe4de4c2947f3facf637c775f84fb632c21cc99f706:0"}
# ///

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")


@app.cell
def _():
    import random

    import marimo as mo
    from nand import Bit, Bus, ChipView, checks, chip
    from nand.gates import Add16, And16, Mux16, Not, Not16, Or, Or8Way

    return (
        Add16,
        And16,
        Bit,
        Bus,
        ChipView,
        Mux16,
        Not,
        Not16,
        Or,
        Or8Way,
        checks,
        chip,
        mo,
        random,
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # The ALU

    The Arithmetic Logic Unit is the part of a computer that computes. It takes two 16-bit
    numbers `x` and `y` and six control bits, and gives back one 16-bit number `out` plus
    two flags about it.

    The surprise is how little it contains. There is one adder and one `And16`, and the
    six control bits only ever do three simple things:

    | step | control bits | what it does |
    |---|---|---|
    | 1. prepare `x` | `zx`, `nx` | replace `x` by zero, then flip all its bits |
    | 1. prepare `y` | `zy`, `ny` | the same for `y` |
    | 2. compute | `f` | `x + y` if `f` is 1, otherwise `x & y` |
    | 3. finish | `no` | flip all bits of the result |

    Out of those come `x - y`, `x + 1`, `-x`, `x | y` and a dozen more. That is the trick of
    this chip, and the second half of the notebook is about why it works.

    The chips from the previous notebook (`Mux16`, `Not16`, `And16`, `Add16`, `Or8Way`) now
    live in `nand.gates`.
    """)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Step 1: preparing an input

    Both inputs get the same treatment, so it is one chip used twice. The order matters:
    first zero, then negate. With both bits on you get zero flipped, which is sixteen ones,
    which is the number -1.

    | `zero` | `negate` | result |
    |---|---|---|
    | 0 | 0 | `a` |
    | 1 | 0 | `0` |
    | 0 | 1 | `!a` (every bit flipped) |
    | 1 | 1 | `-1` |

    Each choice is a `Mux16`: compute both options, let the control bit pick.
    """)
    return


@app.cell
def _(Bit, Bus, Mux16, Not16, chip):
    @chip
    def Prep(a: Bus[16], zero: Bit, negate: Bit) -> Bus[16]:
        zeroed = Mux16(a, 0, zero)
        return Mux16(zeroed, Not16(zeroed), negate)

    return (Prep,)


@app.cell
def _(ChipView, Prep, mo):
    prep_view = mo.ui.anywidget(ChipView(Prep, values={"a": 5}))
    prep_view
    return


@app.cell
def _(Prep, checks, random):
    with checks("Prep") as check_prep:
        _rng = random.Random(0)
        for _a in [0, 1, 0xFFFF, *(_rng.randrange(2**16) for _ in range(20))]:
            check_prep(Prep(_a, 0, 0) == _a)
            check_prep(Prep(_a, 1, 0) == 0)
            check_prep(Prep(_a, 0, 1) == ~_a & 0xFFFF)
            check_prep(Prep(_a, 1, 1) == 0xFFFF)
    check_prep
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## The flags

    The ALU also reports two facts about its result. The computer will need them later to
    decide whether to jump.

    - `zr` is 1 when the result is zero. Or all sixteen bits together (two `Or8Way`s and an
      `Or`); if that is 0, no bit was set.
    - `ng` is 1 when the result is negative. In two's complement that is simply the top
      bit, `out[15]`, so it costs no gates at all.
    """)
    return


@app.cell
def _(Bit, Bus, Not, Or, Or8Way, chip):
    @chip
    def IsZero16(a: Bus[16]) -> Bit:
        return Not(Or(Or8Way(a[:8]), Or8Way(a[8:])))

    return (IsZero16,)


@app.cell
def _(IsZero16, checks):
    with checks("IsZero16") as check_zero:
        check_zero(IsZero16(0) == 1)
        for _i in range(16):
            check_zero(IsZero16(1 << _i) == 0)
    check_zero
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## The ALU itself

    Now it is only wiring: prepare both inputs, compute both `And16` and `Add16`, let `f`
    pick one, let `no` flip it, and read off the flags.
    """)
    return


@app.cell
def _(Add16, And16, Bit, Bus, IsZero16, Mux16, Not16, Prep, chip):
    @chip
    def ALU(
        x: Bus[16], y: Bus[16], zx: Bit, nx: Bit, zy: Bit, ny: Bit, f: Bit, no: Bit
    ) -> {"out": Bus[16], "zr": Bit, "ng": Bit}:
        a = Prep(x, zx, nx)
        b = Prep(y, zy, ny)
        result = Mux16(And16(a, b), Add16(a, b), f)
        out = Mux16(result, Not16(result), no)
        return {"out": out, "zr": IsZero16(out), "ng": out[15]}

    return (ALU,)


@app.cell
def _(ALU):
    ALU(x=7, y=3, zx=0, nx=0, zy=0, ny=0, f=1, no=0), ALU.nand_count()
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## What it can compute

    Six control bits give 64 settings. These 18 are the useful ones. Each row says which
    bits to set and what comes out. The check below runs every row on a set of numbers and
    compares against Python doing the same thing.
    """)
    return


@app.cell
def _():
    # name -> (zx nx zy ny f no, what Python says the answer is)
    OPS = {
        "0": ("101010", lambda x, y: 0),
        "1": ("111111", lambda x, y: 1),
        "-1": ("111010", lambda x, y: -1),
        "x": ("001100", lambda x, y: x),
        "y": ("110000", lambda x, y: y),
        "!x": ("001101", lambda x, y: ~x),
        "!y": ("110001", lambda x, y: ~y),
        "-x": ("001111", lambda x, y: -x),
        "-y": ("110011", lambda x, y: -y),
        "x+1": ("011111", lambda x, y: x + 1),
        "y+1": ("110111", lambda x, y: y + 1),
        "x-1": ("001110", lambda x, y: x - 1),
        "y-1": ("110010", lambda x, y: y - 1),
        "x+y": ("000010", lambda x, y: x + y),
        "x-y": ("010011", lambda x, y: x - y),
        "y-x": ("000111", lambda x, y: y - x),
        "x&y": ("000000", lambda x, y: x & y),
        "x|y": ("010101", lambda x, y: x | y),
    }

    def control(name):
        """The six control bits for an operation, as keyword arguments for the ALU."""
        return dict(zip(("zx", "nx", "zy", "ny", "f", "no"), map(int, OPS[name][0])))

    return OPS, control


@app.cell(hide_code=True)
def _(OPS, mo):
    mo.md(
        "| out | zx | nx | zy | ny | f | no |\n|---|---|---|---|---|---|---|\n"
        + "\n".join(f"| `{name}` | " + " | ".join(bits) + " |" for name, (bits, _) in OPS.items())
    )
    return


@app.cell
def _(ALU, OPS, checks, control, random):
    with checks("ALU: all 18 operations") as check_alu:
        _rng = random.Random(0)
        _pairs = [(0, 0), (0, 0xFFFF), (0xFFFF, 1), (17, 3), (3, 17)]
        _pairs += [(_rng.randrange(2**16), _rng.randrange(2**16)) for _ in range(5)]
        for _name, (_, _python) in OPS.items():
            for _x, _y in _pairs:
                _want = _python(_x, _y) & 0xFFFF
                _got = ALU(_x, _y, **control(_name))
                check_alu(_got.out == _want, _name)
                check_alu(_got.zr == (_want == 0), f"zr for {_name}")
                check_alu(_got.ng == (_want >> 15), f"ng for {_name}")
    check_alu
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Try it

    Pick an operation and two numbers. The diagram below starts with those inputs, and you
    can still click the control bits yourself. Click `Prep` to see what happened to
    an input before it reached the adder.
    """)
    return


@app.cell(hide_code=True)
def _(OPS, mo):
    op = mo.ui.dropdown(options=list(OPS), value="x-y", label="operation")
    x_in = mo.ui.number(start=-32768, stop=65535, step=1, value=7, label="x")
    y_in = mo.ui.number(start=-32768, stop=65535, step=1, value=3, label="y")
    mo.hstack([op, x_in, y_in], justify="start", gap=2)
    return op, x_in, y_in


@app.cell(hide_code=True)
def _(ALU, OPS, control, mo, op, x_in, y_in):
    _inputs = {"x": int(x_in.value or 0), "y": int(y_in.value or 0)} | control(op.value)
    _got = ALU(**_inputs)
    mo.md(
        f"""
        `{op.value}` is control bits `{OPS[op.value][0]}` (zx nx zy ny f no).

        | | |
        |---|---|
        | `out` | `{_got.out!r}` |
        | as a number | **{_got.out.signed}** |
        | `zr` (zero?) | {_got.zr} |
        | `ng` (negative?) | {_got.ng} |
        """
    )
    return


@app.cell
def _(ALU, ChipView, control, mo, op, x_in, y_in):
    alu_view = mo.ui.anywidget(
        ChipView(ALU, values={"x": int(x_in.value or 0), "y": int(y_in.value or 0)} | control(op.value))
    )
    alu_view
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Why flipping bits is enough

    There is no subtractor in the ALU, and no `Or16`. Two facts about bits stand in for them.

    **Flipping and negating differ by one.** In two's complement, `!a` is `-a - 1`.
    (Try it above: `!x` of 7 is -8.) So flipping bits before and after an addition moves
    minus signs around:

    - `x - y`: flip `x`, add `y`, flip the result. That is `!(!x + y)`, which is
      `-(-x - 1 + y) - 1`, which is `x - y`.
    - `x + 1`: flip `x`, add -1 (zero `y`, then flip it), flip the result.
      `!(!x + -1)` is `-(-x - 1 - 1) - 1`, which is `x + 1`.
    - `-x`: add -1 to `x`, then flip. `!(x - 1)` is `-(x - 1) - 1`, which is `-x`.

    **Or is And with everything flipped.** `x | y` is `!(!x & !y)`: flip both inputs,
    and them, flip the result. It is the same move as building `Or` out of `Nand` in the
    first notebook, done sixteen bits at a time.
    """)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Next: memory

    Everything so far forgets. Give the ALU the same inputs and it gives the same output,
    every time, with no notion of before and after. A computer needs to hold on to a
    result so the next step can use it.

    That takes two new ideas: a clock, and a chip whose output depends on what it saw one
    tick ago.
    """)
    return


@app.cell
def _(ALU, IsZero16, OPS, Prep, control, random):
    def test_prep():
        rng = random.Random(0)
        for a in [0, 1, 0xFFFF, *(rng.randrange(2**16) for _ in range(20))]:
            assert Prep(a, 0, 0) == a
            assert Prep(a, 1, 0) == 0
            assert Prep(a, 0, 1) == ~a & 0xFFFF
            assert Prep(a, 1, 1) == 0xFFFF

    def test_is_zero():
        assert IsZero16(0) == 1
        for i in range(16):
            assert IsZero16(1 << i) == 0

    def test_alu_operations():
        rng = random.Random(1)
        pairs = [(0, 0), (0, 0xFFFF), (0xFFFF, 1), (17, 3), (3, 17)]
        pairs += [(rng.randrange(2**16), rng.randrange(2**16)) for _ in range(5)]
        for name, (_, python) in OPS.items():
            for x, y in pairs:
                want = python(x, y) & 0xFFFF
                got = ALU(x, y, **control(name))
                assert got.out == want, name
                assert got.zr == (want == 0), name
                assert got.ng == want >> 15, name

    return


@app.cell(hide_code=True)
def _(OPS, mo):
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

    _alu_names = ["x+y", "x-y", "y-x", "x+1", "-x", "x&y", "x|y", "0"]
    _alu_cases = [(7, 3, *(int(b) for b in OPS[name][0])) for name in _alu_names]

    def _alu_want(x, y, zx, nx, zy, ny, f, no):
        a = 0 if zx else x
        a = (~a & 0xFFFF) if nx else a
        b = 0 if zy else y
        b = (~b & 0xFFFF) if ny else b
        r = ((a + b) if f else (a & b)) & 0xFFFF
        out = (~r & 0xFFFF) if no else r
        return {"out": out, "zr": int(out == 0), "ng": out >> 15}

    LAB_LEVELS = {
        "Prep": Level(
            "Prep",
            ["a", "zero", "negate"],
            lambda a, zero, negate: (~(0 if zero else a) & 0xFFFF) if negate else (0 if zero else a),
            widths={"a": 16, "out": 16},
            cases=[(5, 0, 0), (5, 1, 0), (5, 0, 1), (5, 1, 1)],
            numbers="signed",
            best=272,
        ),
        "IsZero16": Level(
            "IsZero16",
            ["a"],
            lambda a: int(a == 0),
            widths={"a": 16},
            cases=[0, 1, 16, 0x8000, 0xFFFF],
            numbers="dec",
            best=46,
        ),
        "ALU": Level(
            "ALU",
            ["x", "y", "zx", "nx", "zy", "ny", "f", "no"],
            _alu_want,
            outputs=["out", "zr", "ng"],
            widths={"x": 16, "y": 16, "out": 16},
            cases=_alu_cases,
            notes=_alu_names,
            numbers="signed",
            best=1198,
        ),
    }
    return Editor, LAB_LEVELS, show_attempt


@app.cell(hide_code=True)
def lab_prep_editor(Editor, Mux16, Not16, mo):
    _buggy = """\
from parts import Mux16, Not16

def Prep(
    a: Bus[16], zero: Bit, negate: Bit
) -> Bus[16]:
    flipped = Mux16(a, Not16(a), negate)
    return Mux16(flipped, 0, zero)
"""
    prep_editor = mo.ui.anywidget(Editor(_buggy, parts=[Mux16, Not16]))
    prep_editor
    return (prep_editor,)


@app.cell(hide_code=True)
def lab_prep_result(LAB_LEVELS, Mux16, Not16, prep_editor, show_attempt):
    prep_try = LAB_LEVELS["Prep"].attempt(
        prep_editor.value["code"], {"Mux16": Mux16, "Not16": Not16}
    )
    show_attempt(prep_try)
    return (prep_try,)


@app.cell(hide_code=True)
def lab_prep_chip(ChipView, LAB_LEVELS, mo, prep_try):
    mo.ui.anywidget(
        ChipView(prep_try.chip, values={"a": 5, "zero": 1, "negate": 1}, table=False, plain=True)
    ) if prep_try.chip else mo.Html(LAB_LEVELS["Prep"].blank())
    return


@app.cell(hide_code=True)
def lab_zero_editor(Editor, Not, Or, Or8Way, mo):
    _buggy = """\
from parts import Not, Or, Or8Way

def IsZero16(a: Bus[16]) -> Bit:
    return Or(Or8Way(a[:8]), Or8Way(a[8:]))
"""
    zero_editor = mo.ui.anywidget(Editor(_buggy, parts=[Not, Or, Or8Way]))
    zero_editor
    return (zero_editor,)


@app.cell(hide_code=True)
def lab_zero_result(LAB_LEVELS, Not, Or, Or8Way, show_attempt, zero_editor):
    zero_try = LAB_LEVELS["IsZero16"].attempt(
        zero_editor.value["code"], {"Not": Not, "Or": Or, "Or8Way": Or8Way}
    )
    show_attempt(zero_try)
    return (zero_try,)


@app.cell(hide_code=True)
def lab_zero_chip(ChipView, LAB_LEVELS, mo, zero_try):
    mo.ui.anywidget(ChipView(zero_try.chip, table=False, plain=True)) if zero_try.chip else mo.Html(
        LAB_LEVELS["IsZero16"].blank()
    )
    return


@app.cell(hide_code=True)
def lab_alu_editor(Add16, And16, Editor, IsZero16, Mux16, Not16, Prep, mo):
    _buggy = """\
from parts import Add16, And16, IsZero16, Mux16, Not16, Prep

def ALU(
    x: Bus[16], y: Bus[16], zx: Bit, nx: Bit, zy: Bit, ny: Bit, f: Bit, no: Bit
) -> {"out": Bus[16], "zr": Bit, "ng": Bit}:
    a = Prep(x, zx, nx)
    b = Prep(y, zy, ny)
    result = Mux16(Add16(a, b), And16(a, b), f)
    out = Mux16(result, Not16(result), no)
    return {"out": out, "zr": IsZero16(out), "ng": out[15]}
"""
    alu_editor = mo.ui.anywidget(Editor(_buggy, parts=[Prep, And16, Add16, Mux16, Not16, IsZero16]))
    alu_editor
    return (alu_editor,)


@app.cell(hide_code=True)
def lab_alu_result(Add16, And16, IsZero16, LAB_LEVELS, Mux16, Not16, Prep, alu_editor, show_attempt):
    alu_try = LAB_LEVELS["ALU"].attempt(
        alu_editor.value["code"],
        {
            "Prep": Prep,
            "And16": And16,
            "Add16": Add16,
            "Mux16": Mux16,
            "Not16": Not16,
            "IsZero16": IsZero16,
        },
    )
    show_attempt(alu_try)
    return (alu_try,)


@app.cell(hide_code=True)
def lab_alu_chip(ChipView, LAB_LEVELS, alu_try, mo):
    mo.ui.anywidget(
        ChipView(alu_try.chip, values={"x": 7, "y": 3, "f": 1}, table=False, plain=True)
    ) if alu_try.chip else mo.Html(LAB_LEVELS["ALU"].blank())
    return


if __name__ == "__main__":
    app.run()
