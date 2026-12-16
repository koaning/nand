"""Every level of the book can be solved, and the grader says so."""

import importlib.util
from pathlib import Path

import pytest

from nand import Nand, gates

BOOK = Path(__file__).resolve().parent.parent / "book"

# what a reader might write for each level, using only the parts that level allows
SOLUTIONS = {
    "Not": """
def Not(a):
    return Nand(a, a)
""",
    "And": """
def And(a, b):
    return Not(Nand(a, b))
""",
    "Or": """
def Or(a, b):
    return Nand(Not(a), Not(b))
""",
    "Xor": """
def Xor(a, b):
    return And(Or(a, b), Nand(a, b))
""",
    "Mux": """
def Mux(a, b, sel):
    return Nand(Nand(a, Not(sel)), Nand(b, sel))
""",
    "DMux": """
def DMux(x, sel):
    return {'a': And(x, Not(sel)), 'b': And(x, sel)}
""",
    "Not16": """
def Not16(a: Bus[16]) -> Bus[16]:
    return [Not(w) for w in a]
""",
    "And16": """
def And16(a: Bus[16], b: Bus[16]) -> Bus[16]:
    return [And(x, y) for x, y in zip(a, b)]
""",
    "Mux16": """
def Mux16(a: Bus[16], b: Bus[16], sel) -> Bus[16]:
    return [Mux(x, y, sel) for x, y in zip(a, b)]
""",
    "Or8Way": """
def Or8Way(a: Bus[8]):
    low = Or(Or(a[0], a[1]), Or(a[2], a[3]))
    high = Or(Or(a[4], a[5]), Or(a[6], a[7]))
    return Or(low, high)
""",
    "HalfAdder": """
def HalfAdder(a, b):
    return {'sum': Xor(a, b), 'carry': And(a, b)}
""",
    "FullAdder": """
def FullAdder(a, b, c):
    first = HalfAdder(a, b)
    second = HalfAdder(first.sum, c)
    return {"sum": second.sum, "carry": Or(first.carry, second.carry)}
""",
    "Add16": """
def Add16(a: Bus[16], b: Bus[16]) -> Bus[16]:
    out, carry = [], 0
    for i in range(16):
        step = FullAdder(a[i], b[i], carry)
        out.append(step.sum)
        carry = step.carry
    return out
""",
    "Inc16": """
def Inc16(a: Bus[16]) -> Bus[16]:
    return Add16(a, 1)
""",
    "IsZero16": """
def IsZero16(a: Bus[16]):
    return Not(Or(Or8Way(a[:8]), Or8Way(a[8:])))
""",
    "Prep": """
def Prep(a: Bus[16], zero, negate) -> Bus[16]:
    zeroed = Mux16(a, 0, zero)
    return Mux16(zeroed, Not16(zeroed), negate)
""",
    "ALU": """
def ALU(x: Bus[16], y: Bus[16], zx, nx, zy, ny, f, no) -> {"out": Bus[16], "zr": Bit, "ng": Bit}:
    a = Prep(x, zx, nx)
    b = Prep(y, zy, ny)
    result = Mux16(And16(a, b), Add16(a, b), f)
    out = Mux16(result, Not16(result), no)
    return {"out": out, "zr": IsZero16(out), "ng": out[15]}
""",
}


def chapter(name):
    spec = importlib.util.spec_from_file_location(name, BOOK / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    _, defs = module.app.run()  # stops before the editors (no browser), after LEVELS
    return defs.get("BEFORE", [Nand]), defs["LEVELS"]


@pytest.mark.parametrize("name", ["gates", "mux", "alu"])
def test_every_level_solves(name):
    before, levels = chapter(name)
    parts = {c.name: c for c in before}
    for level in levels.values():
        start = level.attempt(level.starter(list(parts.values())), parts)
        assert not start.solved and start.error == "Replace the ... with your wiring.", (level.name, start.error)
        got = level.attempt("from parts import *\n" + SOLUTIONS[level.name], parts)
        assert got.solved, (level.name, got.error, got.rows)
        parts[level.name] = getattr(gates, level.name)


def test_wrong_answers_are_marked():
    _, levels = chapter("alu")
    got = levels["HalfAdder"].attempt("def HalfAdder(a, b): return {'sum': a, 'carry': b}", {})
    assert got.chip and not got.solved and 0 < got.right < len(got.rows)
    assert "off" in got._repr_html_()
    wrong_shape = levels["Add16"].attempt("def Add16(a: Bit, b): return b", {})
    assert wrong_shape.error == "a should be a Bus[16]."
