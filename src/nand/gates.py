"""The chips built in the notebooks, importable so later notebooks can build on them.

Each chip without memory also has a fast version: the `@fast_version(...)` line above it,
the same thing in plain Python. The gate definition below that line is the real one; the
fast version is only used when the chip is a part of something bigger, to simulate it
quicker. `nand.fast(False)` switches them all off.
"""

from .core import Bit, Nand, chip, fast_version

M16 = 0xFFFF


@fast_version(lambda a: 1 - a)
@chip
def Not(a: Bit) -> Bit:
    return Nand(a, a)


@fast_version(lambda a, b: a & b)
@chip
def And(a: Bit, b: Bit) -> Bit:
    return Not(Nand(a, b))


@fast_version(lambda a, b: a | b)
@chip
def Or(a: Bit, b: Bit) -> Bit:
    return Nand(Not(a), Not(b))


@fast_version(lambda a, b: a ^ b)
@chip
def Xor(a: Bit, b: Bit) -> Bit:
    return And(Or(a, b), Nand(a, b))


@fast_version(lambda a, b: {"sum": a ^ b, "carry": a & b})
@chip
def HalfAdder(a: Bit, b: Bit) -> {"sum": Bit, "carry": Bit}:
    return {"sum": Xor(a, b), "carry": And(a, b)}


@fast_version(lambda a, b, c: {"sum": a ^ b ^ c, "carry": (a + b + c) >> 1})
@chip
def FullAdder(a: Bit, b: Bit, c: Bit) -> {"sum": Bit, "carry": Bit}:
    h1 = HalfAdder(a, b)
    h2 = HalfAdder(h1.sum, c)
    return {"sum": h2.sum, "carry": Or(h1.carry, h2.carry)}


# -- from 02_mux_and_buses.py ----------------------------------------------------

from .core import Bus  # noqa: E402


@fast_version(lambda a, b, sel: b if sel else a)
@chip
def Mux(a: Bit, b: Bit, sel: Bit) -> Bit:
    return Or(And(a, Not(sel)), And(b, sel))


@fast_version(lambda x, sel: {"a": 0, "b": x} if sel else {"a": x, "b": 0})
@chip
def DMux(x: Bit, sel: Bit) -> {"a": Bit, "b": Bit}:
    return {"a": And(x, Not(sel)), "b": And(x, sel)}


@fast_version(lambda a: ~a)
@chip
def Not16(a: Bus[16]) -> Bus[16]:
    return [Not(w) for w in a]


@fast_version(lambda a, b: a & b)
@chip
def And16(a: Bus[16], b: Bus[16]) -> Bus[16]:
    return [And(x, y) for x, y in zip(a, b)]


@fast_version(lambda a, b, sel: b if sel else a)
@chip
def Mux16(a: Bus[16], b: Bus[16], sel: Bit) -> Bus[16]:
    return [Mux(x, y, sel) for x, y in zip(a, b)]


@fast_version(lambda a: int(a != 0))
@chip
def Or8Way(a: Bus[8]) -> Bit:
    bits = list(a)
    while len(bits) > 1:
        bits = [Or(x, y) for x, y in zip(bits[::2], bits[1::2])]
    return bits[0]


@fast_version(lambda a, b: a + b)
@chip
def Add16(a: Bus[16], b: Bus[16]) -> Bus[16]:
    first = HalfAdder(a[0], b[0])
    out, carry = [first.sum], first.carry
    for x, y in zip(a[1:], b[1:]):
        fa = FullAdder(x, y, carry)
        out.append(fa.sum)
        carry = fa.carry
    return out


@fast_version(lambda a: a + 1)
@chip
def Inc16(a: Bus[16]) -> Bus[16]:
    return Add16(a, 1)


# -- from 03_alu.py --------------------------------------------------------------


@fast_version(lambda a, zero, negate: ~(0 if zero else a) if negate else (0 if zero else a))
@chip
def Prep(a: Bus[16], zero: Bit, negate: Bit) -> Bus[16]:
    zeroed = Mux16(a, 0, zero)
    return Mux16(zeroed, Not16(zeroed), negate)


@fast_version(lambda a: int(a == 0))
@chip
def IsZero16(a: Bus[16]) -> Bit:
    return Not(Or(Or8Way(a[:8]), Or8Way(a[8:])))


def _alu(x, y, zx, nx, zy, ny, f, no):
    x = ~(0 if zx else x) if nx else (0 if zx else x)
    y = ~(0 if zy else y) if ny else (0 if zy else y)
    out = (x + y if f else x & y) & M16
    if no:
        out ^= M16
    return {"out": out, "zr": int(out == 0), "ng": out >> 15}


@fast_version(_alu)
@chip
def ALU(
    x: Bus[16], y: Bus[16], zx: Bit, nx: Bit, zy: Bit, ny: Bit, f: Bit, no: Bit
) -> {"out": Bus[16], "zr": Bit, "ng": Bit}:
    a = Prep(x, zx, nx)
    b = Prep(y, zy, ny)
    result = Mux16(And16(a, b), Add16(a, b), f)
    out = Mux16(result, Not16(result), no)
    return {"out": out, "zr": IsZero16(out), "ng": out[15]}


# name -> (zx nx zy ny f no, what Python says the answer is)
ALU_OPS = {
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
ALU_CONTROLS = ("zx", "nx", "zy", "ny", "f", "no")


def control(name):
    """The six control bits for an ALU operation, as keyword arguments for the ALU."""
    return dict(zip(ALU_CONTROLS, map(int, ALU_OPS[name][0])))


# -- from 04_memory.py -----------------------------------------------------------

from .core import DFF, Wire  # noqa: E402


@chip
def BitRegister(x: Bit, load: Bit) -> Bit:
    out = Wire()
    out.drive(DFF(Mux(out, x, load)))
    return out


@chip
def Register(x: Bus[16], load: Bit) -> Bus[16]:
    return [BitRegister(b, load) for b in x]


@fast_version(lambda x, sel: x << sel)
@chip
def DMux8Way(x: Bit, sel: Bus[3]) -> Bus[8]:
    def split(x, sel):
        if not sel:
            return [x]
        half = DMux(x, sel[-1])
        return split(half.a, sel[:-1]) + split(half.b, sel[:-1])

    return split(x, sel)


@fast_version(lambda a, b, c, d, sel: (a, b, c, d)[sel])
@chip
def Mux4Way16(a: Bus[16], b: Bus[16], c: Bus[16], d: Bus[16], sel: Bus[2]) -> Bus[16]:
    return Mux16(Mux16(a, b, sel[0]), Mux16(c, d, sel[0]), sel[1])


@fast_version(lambda a, b, c, d, e, f, g, h, sel: (a, b, c, d, e, f, g, h)[sel])
@chip
def Mux8Way16(
    a: Bus[16], b: Bus[16], c: Bus[16], d: Bus[16],
    e: Bus[16], f: Bus[16], g: Bus[16], h: Bus[16], sel: Bus[3],
) -> Bus[16]:
    return Mux16(Mux4Way16(a, b, c, d, sel[:2]), Mux4Way16(e, f, g, h, sel[:2]), sel[2])


@chip
def RAM8(x: Bus[16], load: Bit, address: Bus[3]) -> Bus[16]:
    loads = DMux8Way(load, address)
    registers = [Register(x, one_load) for one_load in loads]
    return Mux8Way16(*registers, address)


@chip
def RAM64(x: Bus[16], load: Bit, address: Bus[6]) -> Bus[16]:
    loads = DMux8Way(load, address[3:])
    rams = [RAM8(x, one_load, address[:3]) for one_load in loads]
    return Mux8Way16(*rams, address[3:])


@chip
def PC(x: Bus[16], load: Bit, inc: Bit, reset: Bit) -> Bus[16]:
    out = Bus.new(16)
    counted = Mux16(out, Inc16(out), inc)
    jumped = Mux16(counted, x, load)
    cleared = Mux16(jumped, 0, reset)
    out.drive(Register(cleared, 1))
    return out


# -- from 06_cpu.py --------------------------------------------------------------


def any_of(wires):
    """Or together any number of wires (0 if there are none). Used while building a chip."""
    wires = list(wires)
    if not wires:
        return 0
    while len(wires) > 1:
        pairs = [Or(a, b) for a, b in zip(wires[::2], wires[1::2])]
        wires = pairs + wires[len(pairs) * 2:]
    return wires[0]


@fast_version(lambda x, sel: x << sel)
@chip
def DMux16Way(x: Bit, sel: Bus[4]) -> Bus[16]:
    half = DMux(x, sel[3])
    return DMux8Way(half.a, sel[:3]) + DMux8Way(half.b, sel[:3])


def _decoder_table():
    """What the Decoder answers for each of the 16 operation codes, worked out in Python."""
    from .machine import INSTRUCTIONS

    table = []
    for op in range(16):
        name = next((n for n, (code, _, _) in INSTRUCTIONS.items() if code == op), None)
        alu = ALU_OPS[INSTRUCTIONS[name][1]][0] if name else "000000"
        row = {bit: int(c) for bit, c in zip(ALU_CONTROLS, alu)}
        row["number"] = int(name == "SET")
        row["to_acc"] = int(name in ("SET", "LOAD", "ADD", "SUB", "AND", "OR", "NOT"))
        row["to_ram"] = int(name == "STORE")
        for n in ("LOADP", "STOREP", "JUMP", "JUMPZ", "JUMPN"):
            row[n.lower()] = int(name == n)
        table.append(row)
    return table


def _decoder():
    from .machine import INSTRUCTIONS

    @fast_version(_decoder_table().__getitem__)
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
            out[bit] = any_of(wire[n] for n, (_, alu, _) in INSTRUCTIONS.items() if ALU_OPS[alu][0][i] == "1")
        out["number"] = wire["SET"]
        out["to_acc"] = any_of(wire[n] for n in ("SET", "LOAD", "ADD", "SUB", "AND", "OR", "NOT"))
        out["to_ram"] = wire["STORE"]
        for n in ("LOADP", "STOREP", "JUMP", "JUMPZ", "JUMPN"):
            out[n.lower()] = wire[n]
        return out

    return Decoder


Decoder = _decoder()


@chip
def CPU(instruction: Bus[16], in_ram: Bus[16], reset: Bit) -> {
    "address": Bus[12], "out_ram": Bus[16], "write_ram": Bit, "pc": Bus[12], "acc": Bus[16],
}:
    d = Decoder(instruction[12:])
    n = instruction[:12] + [0, 0, 0, 0]

    second = Wire()
    pointer = Or(d.loadp, d.storep)
    first = And(pointer, Not(second))
    second.drive(DFF(And(first, Not(reset))))
    saved = Register(in_ram, first)

    acc = Bus.new(16)
    y = Mux16(in_ram, n, d.number)
    alu = ALU(acc, y, d.zx, d.nx, d.zy, d.ny, d.f, d.no)
    acc.drive(Register(alu.out, Or(d.to_acc, And(d.loadp, second))))

    jump = Or(d.jump, Or(And(d.jumpz, alu.zr), And(d.jumpn, alu.ng)))
    pc = PC(n, jump, Not(first), reset)
    return {
        "address": Mux16(n, saved, second)[:12],
        "out_ram": alu.out,
        "write_ram": Or(d.to_ram, And(d.storep, second)),
        "pc": pc[:12],
        "acc": acc,
    }
