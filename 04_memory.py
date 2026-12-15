import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")


@app.cell
def _():
    import random

    import marimo as mo
    from nand import DFF, Bit, Bus, ChipView, Wire, checks, chip
    from nand.gates import And, DMux, Inc16, Mux, Mux16, Not

    return (
        And,
        Bit,
        Bus,
        ChipView,
        DFF,
        DMux,
        Inc16,
        Mux,
        Mux16,
        Not,
        Wire,
        checks,
        chip,
        mo,
        random,
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # Memory

    Every chip so far forgets. Give the ALU the same inputs and you get the same output,
    every time; it has no before and after. A computer has to hold on to a result so the
    next step can use it.

    Two new things make that possible:

    1. **A clock.** Time moves in steps, called ticks. Nothing is wired to the clock here;
       it is simply there, the same for every chip.
    2. **The `DFF`.** A second building block next to `Nand`. Its output is whatever its
       input was at the last tick. That one-tick delay is all the memory there is;
       everything else in this notebook is built from it.
    """)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## The DFF, and chips you step instead of call

    A chip that remembers can't be called like a function, because its answer depends on
    what happened before. Instead you make a running copy with `.sim()` and move it forward
    one clock cycle at a time with `.step(...)`:

    - `.step(x=1)` sets inputs, lets one tick pass, and returns the output after it.
    - Inputs you don't mention stay as they were.
    - `.peek(x=1)` sets inputs and looks at the output without a tick.
    """)


@app.cell
def _(DFF):
    d = DFF.sim()
    d.peek(x=1), d.step(), d.step(x=0), d.time


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    Read that left to right: with `x=1` but no tick the output is still 0; after a tick it
    is 1; set `x=0`, tick, and it is 0 again.

    A truth table can't describe this, so the table for a remembering chip is a trace:
    one row per clock cycle, with the inputs during that cycle and the output after it.
    """)


@app.cell
def _(DFF):
    DFF.trace([{"x": 1}, {}, {"x": 0}, {}, {"x": 1}])


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Holding on: one bit

    A `DFF` only remembers for one tick. To keep a bit for as long as we like, feed its
    output back into its own input: each tick it stores what it already had. A `Mux` in
    that loop lets a new value in when `load` is 1.

    The output is needed before it exists, so the body makes a wire first with `Wire()`
    and connects it afterwards with `.drive(...)`.
    """)


@app.cell
def _(Bit, DFF, Mux, Wire, chip):
    @chip
    def BitRegister(x: Bit, load: Bit) -> Bit:
        out = Wire()
        out.drive(DFF(Mux(out, x, load)))
        return out

    return (BitRegister,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    The wire that runs back underneath is the loop. Set `x` and `load` to 1 and press
    **tick**: the bit is stored. Now set `load` to 0 and change `x` as much as you like;
    ticks no longer change the output.
    """)


@app.cell
def _(BitRegister, ChipView, mo):
    bit_view = mo.ui.anywidget(ChipView(BitRegister))
    bit_view


@app.cell
def _(BitRegister):
    BitRegister.trace([{"x": 1, "load": 1}, {"load": 0}, {"x": 0}, {}, {"load": 1}, {"x": 1}])


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Every loop needs a DFF

    Without a `DFF` in it, a loop has no answer: the wire's value would depend on itself
    in the same instant. Such a chip is refused when you define it.
    """)


@app.cell
def _(And, Bit, Not, Wire, chip, mo):
    try:

        @chip
        def Chase(a: Bit) -> Bit:
            w = Wire()
            w.drive(And(Not(w), a))
            return w

    except TypeError as _error:
        _message = mo.callout(str(_error), kind="danger")
    _message


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Sixteen bits: the Register

    Sixteen `BitRegister`s side by side, all sharing one `load`.
    """)


@app.cell
def _(Bit, BitRegister, Bus, chip):
    @chip
    def Register(x: Bus[16], load: Bit) -> Bus[16]:
        return [BitRegister(b, load) for b in x]

    return (Register,)


@app.cell
def _(Register, checks, random):
    with checks("Register") as check_register:
        _r = Register.sim()
        check_register(_r.out == 0, "starts empty")
        check_register(_r.step(x=5, load=1) == 5)
        check_register(_r.step(x=9, load=0) == 5, "load is 0, so 9 is ignored")
        check_register(_r.step() == 5, "and it stays")
        _rng, _held = random.Random(0), 5
        for _ in range(100):
            _x, _load = _rng.randrange(2**16), _rng.randrange(2)
            _held = _x if _load else _held
            check_register(_r.step(x=_x, load=_load) == _held)
    check_register


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Many registers: RAM

    A RAM is a row of registers plus an `address` that says which one you mean.

    - **Writing** has to reach one register only. A `DMux` tree sends `load` to the
      register the address points at; all the others get 0 and keep what they have.
    - **Reading** has to pick one register's output. That is a `Mux` tree.

    Both trees do the same thing at each level: look at one bit of the address and go left
    or right. Three address bits give eight leaves.
    """)


@app.cell
def _(Bit, Bus, DMux, Mux16, chip):
    @chip
    def DMux8Way(x: Bit, sel: Bus[3]) -> Bus[8]:
        def split(x, sel):
            if not sel:
                return [x]
            half = DMux(x, sel[-1])  # the top bit decides between the two halves
            return split(half.a, sel[:-1]) + split(half.b, sel[:-1])

        return split(x, sel)

    @chip
    def Mux4Way16(a: Bus[16], b: Bus[16], c: Bus[16], d: Bus[16], sel: Bus[2]) -> Bus[16]:
        return Mux16(Mux16(a, b, sel[0]), Mux16(c, d, sel[0]), sel[1])

    @chip
    def Mux8Way16(
        a: Bus[16], b: Bus[16], c: Bus[16], d: Bus[16],
        e: Bus[16], f: Bus[16], g: Bus[16], h: Bus[16], sel: Bus[3],
    ) -> Bus[16]:
        return Mux16(Mux4Way16(a, b, c, d, sel[:2]), Mux4Way16(e, f, g, h, sel[:2]), sel[2])

    return DMux8Way, Mux8Way16


@app.cell
def _(DMux8Way, Mux8Way16, checks):
    with checks("the two trees") as check_trees:
        for _i in range(8):
            check_trees(DMux8Way(1, _i) == 1 << _i, "only output number sel is 1")
            check_trees(DMux8Way(0, _i) == 0)
            check_trees(Mux8Way16(10, 11, 12, 13, 14, 15, 16, 17, sel=_i) == 10 + _i)
    check_trees


@app.cell
def _(Bit, Bus, DMux8Way, Mux8Way16, Register, chip):
    @chip
    def RAM8(x: Bus[16], load: Bit, address: Bus[3]) -> Bus[16]:
        loads = DMux8Way(load, address)
        registers = [Register(x, one_load) for one_load in loads]
        return Mux8Way16(*registers, address)

    return (RAM8,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    Try it: set `x` to 42, `address` to 3, `load` to 1 and tick. Then set `load` to 0 and
    walk `address` from 0 to 7. Only address 3 answers 42. Click a `Register` to
    look inside the copy at that address.
    """)


@app.cell(expand_output=True)
def _(ChipView, RAM8, mo):
    ram_view = mo.ui.anywidget(ChipView(RAM8))
    ram_view


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Bigger: RAM64

    The same idea one level up: eight `RAM8`s. The top three address bits choose the
    `RAM8`, the bottom three go into it to choose the register.

    That recipe keeps working (eight `RAM64`s make a `RAM512`, and so on), and the real
    computer wants 16,384 registers. Simulating that many gates one by one is too slow, so
    for the big memory later we will swap in a stand-in that behaves the same. The check
    below is the kind of evidence that makes such a swap safe: the gate version and a plain
    Python list are given the same random reads and writes and must always agree.
    """)


@app.cell
def _(Bit, Bus, DMux8Way, Mux8Way16, RAM8, chip):
    @chip
    def RAM64(x: Bus[16], load: Bit, address: Bus[6]) -> Bus[16]:
        loads = DMux8Way(load, address[3:])
        rams = [RAM8(x, one_load, address[:3]) for one_load in loads]
        return Mux8Way16(*rams, address[3:])

    return (RAM64,)


@app.cell
def _(RAM64, RAM8):
    {
        "RAM8": (RAM8.nand_count(), RAM8.dff_count()),
        "RAM64": (RAM64.nand_count(), RAM64.dff_count()),
    }


@app.cell
def _(RAM64, RAM8, checks, random):
    with checks("RAM8 and RAM64 against a Python list") as check_ram:
        for _chip, _size in ((RAM8, 8), (RAM64, 64)):
            _ram, _list, _rng = _chip.sim(), [0] * _size, random.Random(_size)
            for _ in range(150):
                _address, _x, _load = _rng.randrange(_size), _rng.randrange(2**16), _rng.randrange(2)
                if _load:
                    _list[_address] = _x
                check_ram(_ram.step(x=_x, load=_load, address=_address) == _list[_address], _chip.name)
    check_ram


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## A register that counts: the PC

    The program counter holds the address of the instruction the computer is running. Each
    tick it does one of four things. When several control bits are on, the one listed
    first wins:

    | control | next value |
    |---|---|
    | `reset` | 0 |
    | `load` | `x` (jump there) |
    | `inc` | current value + 1 |
    | none | stays the same |

    It is a `Register` with its own output fed back through an `Inc16` and three `Mux16`s.
    The last `Mux16` in the chain has the final say, which is why `reset` comes last in
    the body and first in the table. The loop is sixteen wires wide, so the wire made up
    front is a `Bus.new(16)`.
    """)


@app.cell
def _(Bit, Bus, Inc16, Mux16, Register, chip):
    @chip
    def PC(x: Bus[16], load: Bit, inc: Bit, reset: Bit) -> Bus[16]:
        out = Bus.new(16)
        counted = Mux16(out, Inc16(out), inc)
        jumped = Mux16(counted, x, load)
        cleared = Mux16(jumped, 0, reset)
        out.drive(Register(cleared, 1))
        return out

    return (PC,)


@app.cell(expand_output=True)
def _(ChipView, PC, mo):
    pc_view = mo.ui.anywidget(ChipView(PC, values={"inc": 1}))
    pc_view


@app.cell
def _(PC):
    PC.trace([
        {"inc": 1}, {}, {},
        {"x": 100, "load": 1}, {"load": 0}, {},
        {"inc": 0}, {"reset": 1}, {"reset": 0, "inc": 1},
    ])


@app.cell
def _(PC, checks, random):
    with checks("PC") as check_pc:
        _pc, _rng, _value = PC.sim(), random.Random(3), 0
        for _ in range(200):
            _x = _rng.randrange(2**16)
            _load, _inc, _reset = (int(_rng.random() < p) for p in (0.15, 0.7, 0.1))
            if _reset:
                _value = 0
            elif _load:
                _value = _x
            elif _inc:
                _value = (_value + 1) & 0xFFFF
            check_pc(_pc.step(x=_x, load=_load, inc=_inc, reset=_reset) == _value)
        check_pc(PC.sim().step(x=0xFFFF, load=1) == 0xFFFF)
        _wrap = PC.sim()
        _wrap.step(x=0xFFFF, load=1)
        check_pc(_wrap.step(load=0, inc=1) == 0, "counting past the top wraps to 0")
    check_pc


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Next: the computer

    The pieces are all here now. The ALU computes, registers hold on to results, RAM holds
    data, and the PC says which instruction is next. What is left is the CPU that connects
    them: a chip that reads an instruction, sets the ALU's control bits from it, decides
    where the result goes, and tells the PC whether to count or jump.
    """)


@app.cell
def _(
    BitRegister,
    DFF,
    DMux8Way,
    Mux8Way16,
    PC,
    RAM64,
    RAM8,
    Register,
    random,
):
    def test_dff_delays_by_one_tick():
        d = DFF.sim()
        assert d.peek(x=1) == 0
        assert [d.step(), d.step(x=0), d.step()] == [1, 0, 0]

    def test_bit_register():
        b = BitRegister.sim()
        assert [b.step(x=1, load=1), b.step(x=0, load=0), b.step(), b.step(load=1)] == [1, 1, 1, 0]

    def test_register():
        r, rng, held = Register.sim(), random.Random(0), 0
        for _ in range(100):
            x, load = rng.randrange(2**16), rng.randrange(2)
            held = x if load else held
            assert r.step(x=x, load=load) == held

    def test_trees():
        for i in range(8):
            assert DMux8Way(1, i) == 1 << i
            assert Mux8Way16(10, 11, 12, 13, 14, 15, 16, 17, sel=i) == 10 + i

    def test_ram():
        for ram_chip, size in ((RAM8, 8), (RAM64, 64)):
            ram, model, rng = ram_chip.sim(), [0] * size, random.Random(size)
            for _ in range(150):
                address, x, load = rng.randrange(size), rng.randrange(2**16), rng.randrange(2)
                if load:
                    model[address] = x
                assert ram.step(x=x, load=load, address=address) == model[address]

    def test_pc():
        pc, rng, value = PC.sim(), random.Random(3), 0
        for _ in range(200):
            x = rng.randrange(2**16)
            load, inc, reset = (int(rng.random() < p) for p in (0.15, 0.7, 0.1))
            value = 0 if reset else x if load else (value + 1) & 0xFFFF if inc else value
            assert pc.step(x=x, load=load, inc=inc, reset=reset) == value


if __name__ == "__main__":
    app.run()
