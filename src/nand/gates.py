"""The chips built in the notebooks, importable so later notebooks can build on them."""

from .core import Bit, Nand, chip


@chip
def Not(a: Bit) -> Bit:
    return Nand(a, a)


@chip
def And(a: Bit, b: Bit) -> Bit:
    return Not(Nand(a, b))


@chip
def Or(a: Bit, b: Bit) -> Bit:
    return Nand(Not(a), Not(b))


@chip
def Xor(a: Bit, b: Bit) -> Bit:
    return And(Or(a, b), Nand(a, b))


@chip
def HalfAdder(a: Bit, b: Bit) -> {"sum": Bit, "carry": Bit}:
    return {"sum": Xor(a, b), "carry": And(a, b)}


@chip
def FullAdder(a: Bit, b: Bit, c: Bit) -> {"sum": Bit, "carry": Bit}:
    h1 = HalfAdder(a, b)
    h2 = HalfAdder(h1.sum, c)
    return {"sum": h2.sum, "carry": Or(h1.carry, h2.carry)}


# -- from 02_mux_and_buses.py ----------------------------------------------------

from .core import Bus  # noqa: E402


@chip
def Mux(a: Bit, b: Bit, sel: Bit) -> Bit:
    return Or(And(a, Not(sel)), And(b, sel))


@chip
def DMux(x: Bit, sel: Bit) -> {"a": Bit, "b": Bit}:
    return {"a": And(x, Not(sel)), "b": And(x, sel)}


@chip
def Not16(a: Bus[16]) -> Bus[16]:
    return [Not(w) for w in a]


@chip
def And16(a: Bus[16], b: Bus[16]) -> Bus[16]:
    return [And(x, y) for x, y in zip(a, b)]


@chip
def Mux16(a: Bus[16], b: Bus[16], sel: Bit) -> Bus[16]:
    return [Mux(x, y, sel) for x, y in zip(a, b)]


@chip
def Or8Way(a: Bus[8]) -> Bit:
    bits = list(a)
    while len(bits) > 1:
        bits = [Or(x, y) for x, y in zip(bits[::2], bits[1::2])]
    return bits[0]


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
