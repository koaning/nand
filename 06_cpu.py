import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")


@app.cell
def _():
    import random

    import marimo as mo
    from nand import DFF, Bit, Bus, ChipView, Wire, checks, chip
    from nand.gates import ALU, ALU_CONTROLS, ALU_OPS, PC, And, DMux, DMux8Way, Mux16, Not, Or, Register
    from nand.machine import INSTRUCTIONS, PROGRAMS, Machine, decode, encode

    return (
        ALU,
        ALU_CONTROLS,
        ALU_OPS,
        And,
        Bit,
        Bus,
        ChipView,
        DFF,
        DMux,
        DMux8Way,
        INSTRUCTIONS,
        Machine,
        Mux16,
        Not,
        Or,
        PC,
        PROGRAMS,
        Register,
        Wire,
        checks,
        chip,
        decode,
        encode,
        mo,
        random,
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # The CPU

    The last notebook described the computer in Python: the reference machine. This one
    builds the same computer from chips. The chip that reads instructions and carries them
    out is the **CPU** (Central Processing Unit).

    The table of instructions, the reference machine and the example programs from the
    last notebook now live in `nand.machine`. The ALU, `Register` and `PC` live in
    `nand.gates`.
    """)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## What goes in and what comes out

    ROM and RAM stay outside the CPU, connected to it by wires. On every tick:

    - The CPU puts the number of the current instruction on its **`pc`** pins. ROM answers
      with that instruction on the CPU's **`instruction`** pins.
    - The CPU puts an address on its **`address`** pins. RAM answers with the value stored
      there on the **`in_ram`** pins.
    - If the instruction stores something, the CPU puts the value on **`out_ram`** and sets
      **`write_ram`** to 1. RAM takes it in at the tick.

    Two more pins: **`reset`** sends the program back to instruction 0, and **`acc`** shows
    what the accumulator holds, so we can watch it.

    Inside, the CPU has the accumulator, the ALU, the PC, and one new part that turns an
    instruction into control bits. That part comes first.
    """)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Step 1: one wire per instruction

    An instruction's top 4 bits are its operation code. The first step turns those 4 bits
    into 16 wires, one per possible code, where only the wire for this code is 1.

    That is a `DMux` tree, the same one RAM uses to send `load` to a single register. The
    RAM notebook built an 8-way one from 3 bits; one more `DMux` in front, on the fourth
    bit, makes it 16-way.
    """)


@app.cell
def _(Bit, Bus, DMux, DMux8Way, chip):
    @chip
    def DMux16Way(x: Bit, sel: Bus[4]) -> Bus[16]:
        half = DMux(x, sel[3])
        return DMux8Way(half.a, sel[:3]) + DMux8Way(half.b, sel[:3])

    return (DMux16Way,)


@app.cell
def _(DMux16Way, INSTRUCTIONS, mo):
    _rows = [f"| `{n}` | `{c:04b}` | `{DMux16Way(1, c)!r}` |" for n, (c, _, _) in INSTRUCTIONS.items()]
    _head = "| instruction | code | the 16 wires (wire 0 on the right) |\n|---|---|---|\n"
    mo.hstack([mo.md(_head + "\n".join(_rows[:7])), mo.md(_head + "\n".join(_rows[7:]))], justify="start", gap=3, align="start")


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Step 2: the decoder

    The **decoder** turns those 16 wires into every control signal the CPU needs.

    **The ALU's six control bits.** Each instruction has a row in the ALU notebook's table
    (`y`, `x+y`, `!x`, …). For each of the six bits, collect the instructions whose row has
    a 1 in that column, and `Or` their wires together. `zx` for example is 1 for `SET`,
    `LOAD` and `LOADP`, because their row, `y`, starts with `zx = 1`.

    The chip below doesn't list those by hand. It reads them out of the two tables while
    it is being built, so the tables and the chip can't disagree.

    `Or`ing many wires is a small helper, `any_of`: it pairs the wires up and `Or`s each
    pair, then does the same to the results until one wire is left. It's an ordinary
    Python function that runs while a chip is built, like `split` inside `DMux8Way`.

    **The other signals**, each again an `Or` of instruction wires:

    | signal | 1 for | meaning |
    |---|---|---|
    | `number` | `SET` | the ALU's `y` is the instruction's number, not RAM |
    | `to_acc` | `SET` `LOAD` `ADD` `SUB` `AND` `OR` `NOT` | store the ALU's result in the accumulator |
    | `to_ram` | `STORE` | store the ALU's result in RAM |
    | `jump`, `jumpz`, `jumpn` | `JUMP`, `JUMPZ`, `JUMPN` | which kind of jump, if any |
    | `loadp`, `storep` | `LOADP`, `STOREP` | the two-tick instructions (step 4) |

    The three unused codes switch nothing on, so they do nothing.
    """)


@app.cell
def _(Or):
    def any_of(wires):
        wires = list(wires)
        if not wires:
            return 0
        while len(wires) > 1:
            pairs = [Or(a, b) for a, b in zip(wires[::2], wires[1::2])]
            wires = pairs + wires[len(pairs) * 2:]  # an odd one out waits for the next round
        return wires[0]

    return (any_of,)


@app.cell
def _(ALU_CONTROLS, ALU_OPS, Bit, Bus, DMux16Way, INSTRUCTIONS, any_of, chip):
    @chip
    def Decoder(op: Bus[4]) -> {
        "zx": Bit, "nx": Bit, "zy": Bit, "ny": Bit, "f": Bit, "no": Bit,
        "number": Bit, "to_acc": Bit, "to_ram": Bit,
        "loadp": Bit, "storep": Bit, "jump": Bit, "jumpz": Bit, "jumpn": Bit,
    }:
        line = DMux16Way(1, op)
        wire = {name: line[code] for name, (code, _, _) in INSTRUCTIONS.items()}
        out = {}
        for i, bit in enumerate(ALU_CONTROLS):
            out[bit] = any_of(
                wire[name] for name, (_, alu, _) in INSTRUCTIONS.items() if ALU_OPS[alu][0][i] == "1"
            )
        out["number"] = wire["SET"]
        out["to_acc"] = any_of(wire[n] for n in ("SET", "LOAD", "ADD", "SUB", "AND", "OR", "NOT"))
        out["to_ram"] = wire["STORE"]
        for name in ("LOADP", "STOREP", "JUMP", "JUMPZ", "JUMPN"):
            out[name.lower()] = wire[name]
        return out

    return (Decoder,)


@app.cell
def _(Decoder, INSTRUCTIONS, mo):
    _cols = Decoder.outputs
    mo.md(
        "| instruction | " + " | ".join(f"`{c}`" for c in _cols) + " |\n|---|" + "---|" * len(_cols) + "\n"
        + "\n".join(
            f"| `{n}` | " + " | ".join(str(Decoder(c)[col]) for col in _cols) + " |"
            for n, (c, _, _) in INSTRUCTIONS.items()
        )
    )


@app.cell
def _(ALU_CONTROLS, ALU_OPS, Decoder, INSTRUCTIONS, checks):
    with checks("the decoder against the two tables") as check_decoder:
        for _name, (_code, _alu, _) in INSTRUCTIONS.items():
            _d = Decoder(_code)
            check_decoder([_d[b] for b in ALU_CONTROLS] == [int(c) for c in ALU_OPS[_alu][0]], _name)
        for _code in (13, 14, 15):
            check_decoder(not any(Decoder(_code)), f"unused code {_code} does nothing")
    check_decoder


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Step 3: the CPU, one tick at a time

    With the decoder, most of the CPU is wiring. Call the instruction's 12-bit number `n`
    (with four 0s on top, so it is 16 bits like everything else).

    1. **The ALU's inputs.** `x` is the accumulator. `y` is `in_ram`, or `n` when the
       decoder says `number`. A `Mux16` makes that choice.
    2. **The accumulator** is a `Register` holding the ALU's result. Its `load` is
       `to_acc`, so it only changes on instructions that store there. Like the PC in the
       memory notebook, it feeds its own output back (into the ALU's `x`), so it's made
       first with `Bus.new(16)` and driven afterwards.
    3. **RAM** gets the ALU's result on `out_ram`, and `write_ram` is `to_ram`. For
       `STORE` the ALU computes `x`, which is the accumulator, so the accumulator is what
       gets stored.
    4. **Jumping.** The jump happens if the instruction is `JUMP`, or if it's `JUMPZ` and
       the ALU's `zr` flag is 1, or if it's `JUMPN` and `ng` is 1. For jumps the ALU
       computes `x`, so the flags describe the accumulator. Jumping means the PC's `load`
       is 1, with `n` as the new value; otherwise the PC counts up.
    5. **The address** sent to RAM is `n`.

    That covers every instruction except `LOADP` and `STOREP`.
    """)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Step 4: two ticks for LOADP and STOREP

    `LOADP 50` needs two values from RAM: first `RAM[50]`, which holds an address, then the
    value at that address. RAM gives one value per tick, and the second question depends
    on the first answer, so the answer has to be held somewhere in between. Holding on to
    something takes a register, and a register only takes a new value at a tick. So these
    two instructions take two ticks.

    The CPU needs two new parts for this:

    - **`second`**: a `DFF` that is 1 during the second tick of a pointer instruction.
    - **`saved`**: a `Register` that keeps the first answer, the pointer.

    Call the first tick of a pointer instruction `first`: the decoder says `loadp` or
    `storep`, and `second` is 0. Then:

    | | first tick | second tick |
    |---|---|---|
    | address sent to RAM | `n` (as always) | `saved` |
    | `saved` | takes in `in_ram`, the pointer | keeps it |
    | the PC | stays put, so the same instruction comes back | counts up |
    | `second` at the next tick | becomes 1 | back to 0 |
    | `LOADP` | nothing stored | accumulator takes in `in_ram` (the ALU computes `y`) |
    | `STOREP` | nothing stored | RAM takes in the accumulator (the ALU computes `x`) |

    In gates: `second`'s next value is `first`. The PC counts when *not* `first`. The
    accumulator loads on `to_acc`, or on `loadp` and `second`. RAM writes on `to_ram`, or
    on `storep` and `second`. The address is a `Mux16` between `n` and `saved`, chosen by
    `second`. And `reset` also clears `second`, so a reset always starts on a first tick.
    """)


@app.cell
def _(ALU, And, Bit, Bus, DFF, Decoder, Mux16, Not, Or, PC, Register, Wire, chip):
    @chip
    def CPU(instruction: Bus[16], in_ram: Bus[16], reset: Bit) -> {
        "address": Bus[12], "out_ram": Bus[16], "write_ram": Bit, "pc": Bus[12], "acc": Bus[16],
    }:
        d = Decoder(instruction[12:])
        n = instruction[:12] + [0, 0, 0, 0]

        # step 4: which tick of a pointer instruction this is, and the pointer itself
        second = Wire()
        pointer = Or(d.loadp, d.storep)
        first = And(pointer, Not(second))
        second.drive(DFF(And(first, Not(reset))))
        saved = Register(in_ram, first)

        # step 3: the ALU and the accumulator
        acc = Bus.new(16)
        y = Mux16(in_ram, n, d.number)
        alu = ALU(acc, y, d.zx, d.nx, d.zy, d.ny, d.f, d.no)
        acc.drive(Register(alu.out, Or(d.to_acc, And(d.loadp, second))))

        # jumping, and the PC
        jump = Or(d.jump, Or(And(d.jumpz, alu.zr), And(d.jumpn, alu.ng)))
        pc = PC(n, jump, Not(first), reset)
        return {
            "address": Mux16(n, saved, second)[:12],
            "out_ram": alu.out,
            "write_ram": Or(d.to_ram, And(d.storep, second)),
            "pc": pc[:12],
            "acc": acc,
        }

    return (CPU,)


@app.cell
def _(CPU, Decoder, mo):
    mo.md(
        f"The CPU: **{CPU.nand_count()}** `Nand`s and **{CPU.dff_count()}** `DFF`s. "
        f"Of those, the decoder: {Decoder.nand_count()} `Nand`s and {Decoder.dff_count()} `DFF`s."
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    That is 49 `DFF`s: 16 in the accumulator, 16 in the PC, 16 in `saved`, and `second`.

    Try it below. The instruction is `SET 7`. Press **tick**: the accumulator becomes 7 and
    the PC counts to 1. Click `Decoder` to see which wires the code `0000` switched on.
    Then type 12388 into `instruction`: that is `ADD 100` as a number. `in_ram` is set to
    35, playing the part of `RAM[100]`, so after the next tick the accumulator holds 42.
    """)


@app.cell(expand_output=True)
def _(CPU, ChipView, encode, mo):
    cpu_view = mo.ui.anywidget(ChipView(CPU, values={"instruction": encode("SET", 7), "in_ram": 35}))
    cpu_view


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## The computer: CPU, ROM and RAM

    A whole computer is the CPU wired to ROM and RAM. We could build RAM with 4,096
    registers from gates, but simulating it one gate at a time is far too slow. The memory
    notebook checked that the gate RAM and a Python list behave the same, so here ROM and
    RAM are Python lists standing in for the chips. The CPU itself is simulated gate by
    gate.

    One tick of the computer, in order:

    1. ROM answers the CPU's `pc`: put that instruction on `instruction`.
    2. RAM answers the CPU's `address`: put that value on `in_ram`.
    3. If `write_ram` is 1, RAM stores `out_ram` at that address.
    4. The clock ticks inside the CPU.

    Steps 1 and 2 use `peek` from the memory notebook: set inputs and look, without a
    tick. The order matters because the address can depend on the instruction (which
    instruction it is decides between `n` and `saved`).
    """)


@app.cell
def _(CPU, Machine, decode):
    class Computer:
        def __init__(self, program, ram=()):
            m = Machine(program, ram)  # only to turn the program into ROM, the same way
            self.rom, self.ram = m.rom, m.ram
            self.cpu = CPU.sim()

        acc = property(lambda self: int(self.cpu.acc))
        pc = property(lambda self: int(self.cpu.pc))
        time = property(lambda self: self.cpu.time)

        @property
        def halted(self):
            return decode(self.rom[self.pc]) == ("JUMP", self.pc)

        def tick(self):
            cpu = self.cpu
            cpu.peek(instruction=self.rom[self.pc])  # 1. ROM answers the PC
            address = int(cpu.address)
            out = cpu.peek(in_ram=self.ram[address])  # 2. RAM answers the address
            if out.write_ram:
                self.ram[address] = int(out.out_ram)  # 3. RAM stores
            cpu.step()  # 4. tick

        def run(self, limit=100_000):
            """Tick until the program stops. Returns the number of ticks."""
            for _ in range(limit):
                if self.halted:
                    return self.time
                self.tick()
            raise RuntimeError(f"still running after {limit} ticks")

    return (Computer,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Running a program on the chips

    The list sum from the last notebook, with ten numbers in `RAM[200]` to `RAM[209]`.
    Each row is one tick; the slider picks which ticks the table shows. Look for the
    `LOADP 50` rows: it shows up twice in a row. On its
    first tick the CPU sends address 50 and gets the pointer; on its second tick it sends
    the pointer as the address and gets the number. Only then does the PC move on.

    The `address` column shows what the CPU sends to RAM on every tick, even when the
    instruction doesn't use it: for `SET 200` RAM is asked about address 200, and the
    answer is simply ignored.
    """)


@app.cell
def _(Computer, PROGRAMS, decode, mo):
    def tick_trace(program, ram=(), ticks=30, watch=()):
        c = Computer(program, ram)
        rows = []
        for _ in range(ticks):
            name, a = decode(c.rom[c.pc])
            before = c.pc
            c.cpu.peek(instruction=c.rom[c.pc])
            address = int(c.cpu.address)
            c.tick()
            rows.append(
                {"tick": c.time, "#": before, "instruction": name if name == "NOT" else f"{name} {a}",
                 "address": address, "accumulator": c.acc, "next #": c.pc}
                | {f"RAM[{w}]": c.ram[w] for w in watch}
            )
        return rows

    def tick_table(rows):
        cols = list(rows[0])
        return mo.md(
            "| " + " | ".join(cols) + " |\n|" + "---|" * len(cols) + "\n"
            + "\n".join("| " + " | ".join(str(r[col]) for col in cols) + " |" for r in rows)
        )

    sum_ticks = tick_trace(PROGRAMS["sum_list"], [0] * 200 + [3, 1, 4, 1, 5, 9, 2, 6, 5, 3], ticks=40, watch=[50, 51])
    tick_slider = mo.ui.slider(8, len(sum_ticks), value=13, label="table up to tick", show_value=True, full_width=True)
    tick_slider
    return sum_ticks, tick_slider, tick_table


@app.cell
def _(sum_ticks, tick_slider, tick_table):
    tick_table(sum_ticks[tick_slider.value - 8:tick_slider.value])


@app.cell
def _(Computer, Machine, PROGRAMS, mo):
    _numbers = [3, 1, 4, 1, 5, 9, 2, 6, 5, 3]
    _chips = Computer(PROGRAMS["sum_list"], [0] * 200 + _numbers)
    _python = Machine(PROGRAMS["sum_list"], [0] * 200 + _numbers)
    _ticks = _chips.run()
    _python.run()
    mo.md(
        f"Run to the end, the chips give **{_chips.ram[51]}** after {_ticks} ticks. "
        f"The reference machine gives {_python.ram[51]} after {_python.time} ticks."
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Checking the chips against the reference machine

    Same programs, same RAM, and after every instruction the accumulator, the PC and RAM
    must match. The example programs are one test. Random programs are a harsher one:
    forty random instructions with random numbers, which jump around and store in odd
    places in ways nobody would write on purpose.
    """)


@app.cell
def _(Computer, INSTRUCTIONS, Machine, PROGRAMS, checks, random):
    def same_run(program, ram, instructions):
        """Run both side by side; True if they agree after every instruction."""
        m, c = Machine(program, ram), Computer(program, ram)
        for _ in range(instructions):
            if m.halted:
                break
            m.step()
            while c.time < m.time:  # LOADP and STOREP take the chips two ticks
                c.tick()
            if (c.acc, c.pc, c.ram[:64]) != (m.acc, m.pc, m.ram[:64]):
                return False
        return True

    with checks("the CPU against the reference machine") as check_cpu:
        check_cpu(same_run(PROGRAMS["add_five"], [0] * 100 + [42], 10))
        for _x, _y in [(7, 19), (19, 7)]:
            check_cpu(same_run(PROGRAMS["larger"], [_x, _y], 20))
        check_cpu(same_run(PROGRAMS["total_to_n"], [6], 100))
        check_cpu(same_run(PROGRAMS["sum_list"], [0] * 200 + list(range(10)), 200))
        _rng = random.Random(0)
        for _ in range(8):
            _program = []
            for _ in range(40):
                _name = _rng.choice(list(INSTRUCTIONS))
                _program.append((_name, _rng.randrange(41 if _name.startswith("JUMP") else 60)))
            _ram = [_rng.randrange(2**16) if _rng.random() < 0.5 else _rng.randrange(60) for _ in range(60)]
            check_cpu(same_run(_program, _ram, 100), "a random program")
    check_cpu
    return (same_run,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Next: the assembler

    Every program so far was a Python list with the instruction numbers counted by hand in
    the comments. The next notebook writes programs as text, the way people write them,
    and builds the **assembler**: the program that turns that text into the numbers in ROM,
    including working out where each jump should go.
    """)


@app.cell
def _(ALU_CONTROLS, ALU_OPS, CPU, Decoder, INSTRUCTIONS, PROGRAMS, same_run):
    def test_decoder():
        for name, (code, alu, _) in INSTRUCTIONS.items():
            d = Decoder(code)
            assert [d[b] for b in ALU_CONTROLS] == [int(c) for c in ALU_OPS[alu][0]], name

    def test_cpu_size():
        assert (CPU.nand_count(), CPU.dff_count()) == (2687, 49)

    def test_examples_agree():
        assert same_run(PROGRAMS["sum_list"], [0] * 200 + list(range(10)), 200)
        assert same_run(PROGRAMS["total_to_n"], [5], 100)

    return


if __name__ == "__main__":
    app.run()
