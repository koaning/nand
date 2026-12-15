import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo
    from nand import checks

    return checks, mo


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # Instructions

    All the parts of a computer are built now. The ALU computes, registers hold numbers,
    RAM holds many numbers, and the PC counts. Nothing yet says *what* to compute, one step
    after another. That is what this notebook adds: instructions. The next notebook builds
    the chip that follows them.

    This computer is our own design. The book uses one called Hack. Ours is simpler to
    read, and it is built from exactly the same parts.
    """)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Instructions, programs and ROM

    An **instruction** is one step for the computer, such as "add the number in RAM
    register 100 to what you have so far".

    A **program** is a numbered list of instructions. The computer starts at instruction
    0 and normally goes on to the next one each clock tick.

    The program lives in a second memory, separate from RAM, called **ROM** (Read-Only
    Memory). The computer can read it but not change it. The program is put in before the
    computer starts.

    The **PC** from the memory notebook holds the number of the instruction that runs
    next. Counting up moves to the next instruction; loading a new number jumps somewhere
    else.

    ## The accumulator

    The computer gets one register of its own, separate from RAM: the **accumulator**. It
    holds the result so far. Every calculation uses it as one input, and the result goes
    back into it.
    """)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## The instructions

    Every instruction is written as a name and one number, like `ADD 100`. For most
    instructions the number is an **address**: which RAM register to use. `RAM[100]` means
    the RAM register at address 100.

    Three kinds of instruction use the number differently:

    - `SET 5` puts the number 5 itself in the accumulator.
    - The jumps use it as an instruction number: `JUMP 7` means "go on at instruction 7".
      `JUMPZ` jumps only when the accumulator is zero (Z for zero), and `JUMPN` only when
      it is negative (N for negative). If the condition doesn't hold, the computer goes on
      to the next instruction as usual.
    - `NOT` has no number at all.

    The last two, `LOADP` and `STOREP`, use a **pointer** (that's the P): a number in RAM
    that is used as an address. They get their own section further down, where they're
    needed.
    """)


@app.cell
def _():
    # name -> (operation code, what the ALU computes, what the instruction does)
    INSTRUCTIONS = {
        "SET":    (0b0000, "y",   "accumulator = n (the 12 bits are a number, not an address)"),
        "LOAD":   (0b0001, "y",   "accumulator = RAM[a]"),
        "STORE":  (0b0010, "x",   "RAM[a] = accumulator"),
        "ADD":    (0b0011, "x+y", "accumulator = accumulator + RAM[a]"),
        "SUB":    (0b0100, "x-y", "accumulator = accumulator - RAM[a]"),
        "AND":    (0b0101, "x&y", "accumulator = accumulator & RAM[a], bit by bit"),
        "OR":     (0b0110, "x|y", "accumulator = accumulator | RAM[a], bit by bit"),
        "NOT":    (0b0111, "!x",  "flip every bit of the accumulator (no address)"),
        "JUMP":   (0b1000, "x",   "next instruction is number a"),
        "JUMPZ":  (0b1001, "x",   "if accumulator is 0, next instruction is number a"),
        "JUMPN":  (0b1010, "x",   "if accumulator is negative, next instruction is number a"),
        "LOADP":  (0b1011, "y",   "accumulator = RAM[RAM[a]], takes two ticks"),
        "STOREP": (0b1100, "x",   "RAM[RAM[a]] = accumulator, takes two ticks"),
    }
    return (INSTRUCTIONS,)


@app.cell(hide_code=True)
def _(INSTRUCTIONS, mo):
    mo.hstack([
        mo.md(
            "| written | does | ALU computes |\n|:---|:---|:---|\n"
            + "\n".join(
                f"| `{name}{'' if name == 'NOT' else ' n' if name == 'SET' else ' a'}` | {what} | `{alu}` |"
                for name, (_, alu, what) in INSTRUCTIONS.items()
            )
        ),
        mo.md(r"""
        The third column says what the ALU has to compute for each one. In every instruction
        the ALU's `x` input is the accumulator and its `y` input is the value read from RAM (for
        `SET`, the number itself). These are rows of the table in the ALU notebook, which is
        how the next notebook will turn instructions into control bits.
        """),
    ], widths=[3, 2], gap=2, align="start")


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## A computer written in Python

    To try programs before the chip exists, here is the same computer as plain Python: the
    **reference machine**. It does exactly what the table says. In the next notebook it
    becomes the yardstick: the chip has to do the same thing on every tick.

    In Python a program is a list, and one instruction is a pair like `("ADD", 100)`. The
    numbers are 16 bits wide, so after each calculation only the lowest 16 bits are kept
    (`& 0xFFFF`), just as the ALU would.

    Two details you'll see in the code:

    - Instructions are stored in ROM as numbers, not as pairs. How a pair becomes a number
      is the last section of this notebook; until then, `encode` and `decode` do it.
    - RAM and ROM both have 4,096 registers. Why that number is also in the last section.
    """)


@app.cell
def _(INSTRUCTIONS):
    SIZE = 4096
    NAMES = {code: name for name, (code, _, _) in INSTRUCTIONS.items()}

    def encode(name, a=0):
        """One instruction as its 16 bits: 4 for the operation, 12 for the number."""
        if name not in INSTRUCTIONS:
            raise ValueError(f"no instruction called {name!r}; they are {', '.join(INSTRUCTIONS)}")
        if not 0 <= a < SIZE:
            raise ValueError(f"{name} {a}: the number has to fit in 12 bits, so 0 to {SIZE - 1}")
        return INSTRUCTIONS[name][0] << 12 | a

    def decode(word):
        """16 bits back to (name, number). The three unused codes give name None."""
        return NAMES.get(word >> 12), word & 0xFFF

    return SIZE, decode, encode


@app.cell
def _(SIZE, decode, encode):
    class Machine:
        def __init__(self, program, ram=()):
            self.rom = [encode(*i) for i in program] + [0] * (SIZE - len(program))
            self.ram = list(ram) + [0] * (SIZE - len(ram))
            self.acc = 0  # the accumulator
            self.pc = 0  # the number of the next instruction
            self.time = 0  # clock ticks so far

        def step(self):
            """Run one instruction."""
            name, a = decode(self.rom[self.pc])
            acc, ram = self.acc, self.ram
            self.pc = (self.pc + 1) % SIZE
            self.time += 1
            if name == "SET":
                acc = a
            elif name == "LOAD":
                acc = ram[a]
            elif name == "STORE":
                ram[a] = acc
            elif name == "ADD":
                acc = acc + ram[a]
            elif name == "SUB":
                acc = acc - ram[a]
            elif name == "AND":
                acc = acc & ram[a]
            elif name == "OR":
                acc = acc | ram[a]
            elif name == "NOT":
                acc = ~acc
            elif name == "JUMP":
                self.pc = a
            elif name == "JUMPZ" and acc == 0:
                self.pc = a
            elif name == "JUMPN" and acc & 0x8000:
                self.pc = a
            elif name == "LOADP":
                acc = ram[ram[a] % SIZE]
                self.time += 1
            elif name == "STOREP":
                ram[ram[a] % SIZE] = acc
                self.time += 1
            self.acc = acc & 0xFFFF

        @property
        def halted(self):
            """A program stops by jumping to itself forever (see "Stopping" below)."""
            return decode(self.rom[self.pc]) == ("JUMP", self.pc)

        def run(self, limit=100_000):
            """Run until the program stops. Returns how many instructions ran."""
            for count in range(limit):
                if self.halted:
                    return count
                self.step()
            raise RuntimeError(f"still running after {limit} instructions; does a loop never end?")

    return (Machine,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    To watch a program run, `trace` makes a table with one row per instruction: which
    instruction ran, and what the accumulator and a few chosen RAM registers held after it.
    Numbers are shown as whole numbers that can be negative, the way the ALU notebook read
    its `out`. For a long run, `upto` shows only a few rows, ending at that step.
    """)


@app.cell
def _(Machine, decode, mo):
    def signed(v):
        return v - 0x10000 if v & 0x8000 else v

    def trace(program, ram=(), watch=(), limit=60, upto=None, rows_shown=8):
        m = Machine(program, ram)
        rows = []
        while not m.halted and len(rows) < limit:
            number = m.pc
            name, a = decode(m.rom[number])
            m.step()
            rows.append(
                {"step": len(rows) + 1, "#": number, "instruction": name if name == "NOT" else f"{name} {a}",
                 "accumulator": signed(m.acc)}
                | {f"RAM[{w}]": signed(m.ram[w]) for w in watch}
            )
        rows.append({"#": m.pc, "instruction": "JUMP to itself: stopped" if m.halted else "…"})
        if upto is None:
            cols = list(rows[0])[1:]  # the whole run: no need to number the steps
        else:
            cols = list(rows[0])
            rows = rows[max(0, upto - rows_shown):upto]
        return mo.md(
            "| " + " | ".join(cols) + " |\n|" + "---|" * len(cols) + "\n"
            + "\n".join("| " + " | ".join(str(r.get(c, "")) for c in cols) + " |" for r in rows)
        )

    return (trace,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## A first program

    Add 5 to whatever is in `RAM[100]`. Say `RAM[100]` holds 42.

    `ADD` can only add a value that is in RAM, and `SET` can only put a number in the
    accumulator. So the 5 goes in the accumulator first, then `RAM[100]` is added to it,
    then the result is stored back.
    """)


@app.cell
def _(trace):
    add_five = [
        ("SET", 5),  # accumulator = 5
        ("ADD", 100),  # accumulator = 5 + RAM[100]
        ("STORE", 100),  # RAM[100] = accumulator
        ("JUMP", 3),  # stop
    ]
    trace(add_five, ram=[0] * 100 + [42], watch=[100])
    return (add_five,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Stopping

    The last line, `JUMP 3`, is instruction number 3 jumping to itself. There is no
    instruction that stops the computer; it runs as long as it has power. A program ends by
    going round in this tiny loop forever, doing nothing. The reference machine sees this
    and stops (`halted`), which is how `trace` and `run` know when to finish.
    """)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Deciding: the larger of two numbers

    A jump that depends on the accumulator lets a program choose. To find the larger of
    `RAM[0]` and `RAM[1]`, subtract one from the other: if the answer is negative, the
    second one was larger.

    The comment on each line gives its instruction number, because the jumps need them.
    """)


@app.cell
def _(trace):
    larger = [
        ("LOAD", 0),  # 0  accumulator = RAM[0]
        ("SUB", 1),  # 1  accumulator = RAM[0] - RAM[1]
        ("JUMPN", 6),  # 2  negative: RAM[1] is larger, go to 6
        ("LOAD", 0),  # 3
        ("STORE", 2),  # 4  RAM[2] = RAM[0]
        ("JUMP", 8),  # 5  skip over the other case
        ("LOAD", 1),  # 6
        ("STORE", 2),  # 7  RAM[2] = RAM[1]
        ("JUMP", 8),  # 8  stop
    ]
    trace(larger, ram=[7, 19], watch=[0, 1, 2])
    return (larger,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Repeating: adding up 1 to n

    Jumping back to an earlier instruction repeats the instructions in between, which is a
    **loop**. This program adds up 1 + 2 + … + n, where n starts in `RAM[0]`, and leaves the
    total in `RAM[1]`. It counts n down to zero and adds each value on the way.

    It needs the number 1 to subtract, and the only place `SUB` can find a number is RAM,
    so the first two instructions put a 1 in `RAM[2]`.
    """)


@app.cell
def _():
    total_to_n = [
        ("SET", 1),  # 0
        ("STORE", 2),  # 1   RAM[2] = 1, needed for counting down
        ("SET", 0),  # 2
        ("STORE", 1),  # 3   total = 0
        ("LOAD", 0),  # 4   start of the loop: accumulator = n
        ("JUMPZ", 12),  # 5   n is 0: done
        ("ADD", 1),  # 6
        ("STORE", 1),  # 7   total = total + n
        ("LOAD", 0),  # 8
        ("SUB", 2),  # 9
        ("STORE", 0),  # 10  n = n - 1
        ("JUMP", 4),  # 11  back to the start of the loop
        ("JUMP", 12),  # 12  stop
    ]
    return (total_to_n,)


@app.cell
def _(mo):
    n_slider = mo.ui.slider(0, 100, value=3, label="n", show_value=True)
    return (n_slider,)


@app.cell
def _(Machine, mo, n_slider, total_to_n):
    total_machine = Machine(total_to_n, [n_slider.value])
    total_count = total_machine.run()
    step_slider = mo.ui.slider(
        1, total_count + 1, value=min(14, total_count + 1), label="table up to step", show_value=True, full_width=True
    )
    mo.hstack([n_slider, step_slider], widths=[1, 2], gap=2)
    return step_slider, total_count, total_machine


@app.cell
def _(mo, n_slider, step_slider, total_count, total_machine, total_to_n, trace):
    mo.hstack([
        trace(total_to_n, [n_slider.value], watch=[0, 1], limit=100_000, upto=step_slider.value),
        mo.md(
            f"Total: **{total_machine.ram[1]}**, after {total_count} instructions.\n\n"
            "Every extra 1 in n costs eight more instructions, one trip round the loop.\n\n"
            "Slide along the steps to watch the loop go round: the `#` column runs 4 to 11, "
            "then jumps back to 4."
        ),
    ], widths=[3, 2], gap=2, align="start")


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    Notice how much of the work is bookkeeping: every jump needs the right instruction
    number, and adding one line near the top would shift all of them. Keeping track of that
    is a job for a program, which is what the assembler notebook will do.
    """)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Pointers: LOADP and STOREP

    Every instruction so far has its address written into it. `LOAD 200` reads `RAM[200]`,
    always. The program is in ROM, which can't change, so that address can't change either.

    That is a problem as soon as the same work has to be done on many registers. Say ten
    numbers sit in `RAM[200]` to `RAM[209]` and we want their total. A loop repeats the
    *same* instructions, but each time round it needs a *different* address.

    The way out is to keep the address in RAM, where it can change. A number in RAM that is
    used as an address is a **pointer**.

    - `LOADP 50` looks in `RAM[50]`, takes the number there as an address, and loads from
      that address. If `RAM[50]` holds 200, it reads `RAM[200]`.
    - `STOREP 50` does the same for storing.

    Now one loop can visit every number: read through the pointer, then add 1 to the
    pointer.

    Both take two clock ticks instead of one: RAM can give one value per tick, and these
    need two (first the pointer, then what it points at). The next notebook shows how the
    chip does that. The reference machine counts it in `time`.
    """)


@app.cell
def _():
    sum_list = [
        ("SET", 200),  # 0
        ("STORE", 50),  # 1   pointer = 200, the first number
        ("SET", 0),  # 2
        ("STORE", 51),  # 3   total = 0
        ("SET", 10),  # 4
        ("STORE", 52),  # 5   left = 10, how many numbers are still to add
        ("SET", 1),  # 6
        ("STORE", 53),  # 7   RAM[53] = 1
        ("LOAD", 52),  # 8   start of the loop
        ("JUMPZ", 20),  # 9   none left: done
        ("LOADP", 50),  # 10  accumulator = the number the pointer points at
        ("ADD", 51),  # 11
        ("STORE", 51),  # 12  total = total + that number
        ("LOAD", 50),  # 13
        ("ADD", 53),  # 14
        ("STORE", 50),  # 15  pointer = pointer + 1
        ("LOAD", 52),  # 16
        ("SUB", 53),  # 17
        ("STORE", 52),  # 18  left = left - 1
        ("JUMP", 8),  # 19  back to the start of the loop
        ("JUMP", 20),  # 20  stop
    ]
    return (sum_list,)


@app.cell
def _(Machine, mo, sum_list):
    _numbers = [3, 1, 4, 1, 5, 9, 2, 6, 5, 3]
    _m = Machine(sum_list, [0] * 200 + _numbers)
    _count = _m.run()
    mo.md(
        f"The numbers {_numbers} add up to **{_m.ram[51]}** "
        f"(Python says {sum(_numbers)}). That took {_count} instructions and {_m.time} ticks: "
        "the ten `LOADP`s took two ticks each."
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## From instruction to 16 bits

    ROM holds numbers, so each instruction has to become one 16-bit number. The split:

    - **4 bits for the operation.** There are 13 instructions, and 4 bits give 16 codes,
      so three codes are left over for later. The codes are the first column of
      `INSTRUCTIONS`.
    - **12 bits for the number.** That is where 4,096 comes from: 12 bits can count from 0
      to 4,095. So addresses go from 0 to 4,095, which makes 4,096 RAM registers.
      Instruction numbers have the same range, so ROM has 4,096 registers too. And 4,095
      is the largest number `SET` can put in the accumulator.

    `encode` puts the operation code in the top 4 bits (shifting it up 12 places) and the
    number in the bottom 12. Here is the first program as it sits in ROM:
    """)


@app.cell
def _(add_five, encode, mo):
    def bits(word):
        b = format(word, "016b")
        return f"`{b[:4]} {b[4:8]}_{b[8:12]}_{b[12:]}`"

    mo.md(
        "| # | instruction | in ROM |\n|---|:---|:---|\n"
        + "\n".join(f"| {i} | `{n} {a}` | {bits(encode(n, a))} |" for i, (n, a) in enumerate(add_five))
    )
    return


@app.cell
def _(INSTRUCTIONS, Machine, checks, decode, encode, larger, sum_list, total_to_n):
    with checks("the reference machine") as check_machine:
        for _name in INSTRUCTIONS:
            for _a in (0, 1, 100, 4095):
                check_machine(decode(encode(_name, _a)) == (_name, _a), "decode undoes encode")
        for _x, _y in [(7, 19), (19, 7), (5, 5), (0, 300)]:
            _m = Machine(larger, [_x, _y])
            _m.run()
            check_machine(_m.ram[2] == max(_x, _y), "larger")
        for _n in range(15):
            _m = Machine(total_to_n, [_n])
            _m.run()
            check_machine(_m.ram[1] == _n * (_n + 1) // 2, "1 + 2 + ... + n")
        _m = Machine(sum_list, [0] * 200 + list(range(10, 20)))
        _m.run()
        check_machine(_m.ram[51] == sum(range(10, 20)), "sum_list")
        _m = Machine([("SET", 7), ("STORE", 9), ("SET", 300), ("STOREP", 9), ("LOADP", 9), ("JUMP", 5)])
        _m.run()
        check_machine(_m.ram[7] == 300 and _m.acc == 300, "STOREP then LOADP through the same pointer")
        _m = Machine([("SET", 1), ("NOT",), ("JUMPN", 4), ("SET", 9), ("JUMP", 4)])
        _m.run()
        check_machine(_m.acc == 0xFFFE, "NOT of 1 is -2, which is negative, so SET 9 is skipped")
    check_machine


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Next: the CPU

    The reference machine is Python pretending to be a computer. The next notebook builds
    the real thing from the chips we have: a **CPU** (Central Processing Unit) that reads
    one instruction, sets the ALU's control bits from its 4-bit code, stores the result in
    the right place, and tells the PC whether to count or jump.
    """)


@app.cell
def _(INSTRUCTIONS, Machine, decode, encode, larger, sum_list, total_to_n):
    def test_encode_decode():
        for name in INSTRUCTIONS:
            for a in (0, 1, 100, 4095):
                assert decode(encode(name, a)) == (name, a)

    def test_programs():
        for x, y in [(7, 19), (19, 7), (5, 5)]:
            m = Machine(larger, [x, y])
            m.run()
            assert m.ram[2] == max(x, y)
        for n in range(15):
            m = Machine(total_to_n, [n])
            m.run()
            assert m.ram[1] == n * (n + 1) // 2
        m = Machine(sum_list, [0] * 200 + list(range(10, 20)))
        m.run()
        assert m.ram[51] == sum(range(10, 20))
        assert m.time == 140, "ten LOADPs at two ticks each"


if __name__ == "__main__":
    app.run()
