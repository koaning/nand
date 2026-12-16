"""The native (Rust) loops must do exactly what the Python loops in engine.py do.

Every comparison looks at every signal of the chip, not only the outputs."""

import os
import random
import subprocess
import sys

import pytest

from nand import engine, gates
from nand.core import Chip
from nand.engine import Program
from nand.machine import PROGRAMS, Computer, Machine
from nand.stack import translate
from nand.assembler import assemble
from test_stack import LARGER, SUM, expression

pytestmark = pytest.mark.skipif(engine.native is None, reason="nand_native is not installed")

CHIPS = [c for c in vars(gates).values() if isinstance(c, Chip)]
COMBINATIONAL = [c for c in CHIPS if c.dff_count() == 0]
SEQUENTIAL = [c for c in CHIPS if c.dff_count() > 0]


def both(chip):
    py, nat = Program(chip, use_native=False), Program(chip)
    assert py.native is None and nat.native is not None
    return py, nat


def input_values(chip, rng, n):
    """Every combination of inputs when there are few, else n random ones."""
    bits = sum(chip.widths[name] for name in chip.inputs)
    if bits <= 12:
        for k in range(1 << bits):
            values, shift = {}, 0
            for name in chip.inputs:
                values[name] = (k >> shift) & ((1 << chip.widths[name]) - 1)
                shift += chip.widths[name]
            yield values
    else:
        for _ in range(n):
            yield {name: rng.getrandbits(chip.widths[name]) for name in chip.inputs}


@pytest.mark.parametrize("chip", COMBINATIONAL, ids=lambda c: c.name)
def test_combinational_chips(chip):
    py, nat = both(chip)
    rng = random.Random(chip.name)
    for values in input_values(chip, rng, 300):
        vp, vn = py.fresh(), nat.fresh()
        py.set_inputs(vp, values), nat.set_inputs(vn, values)
        py.settle(vp), nat.settle(vn)
        assert list(vn) == vp, values


@pytest.mark.parametrize("chip", SEQUENTIAL, ids=lambda c: c.name)
def test_sequential_chips_step_by_step(chip):
    py, nat = both(chip)
    rng = random.Random(chip.name)
    vp, vn = py.fresh(), nat.fresh()
    for _ in range(300):
        values = {name: rng.getrandbits(chip.widths[name]) for name in chip.inputs}
        if "reset" in values:
            values["reset"] = int(rng.random() < 0.05)
        for p, v in ((py, vp), (nat, vn)):
            p.set_inputs(v, values)
            p.settle(v)
            p.tick(v)
            p.settle(v)
        assert [vn[q] for _, q in nat.dffs] == [vp[q] for _, q in py.dffs]
        assert list(vn) == vp


def test_settle_in_stretches():
    """What a scheduler with black boxes between the stretches will do."""
    py, nat = both(gates.ALU)
    rng = random.Random(3)
    for _ in range(50):
        values = {name: rng.getrandbits(gates.ALU.widths[name]) for name in gates.ALU.inputs}
        vp, vn = py.fresh(), nat.fresh()
        py.set_inputs(vp, values), nat.set_inputs(vn, values)
        py.settle(vp)
        cuts = sorted(rng.sample(range(len(nat.order)), 5))
        for start, end in zip([0, *cuts], [*cuts, None]):
            nat.run_nands(vn, start, end)
        assert list(vn) == vp


def python_computer(program, ram=None):
    c = Computer(program, ram)
    c.cpu._p = Program(gates.CPU, use_native=False)
    c.cpu.reset()
    return c


def same(c, p):
    assert (c.acc, c.pc, c.time, c.ram) == (p.acc, p.pc, p.time, p.ram)
    assert c.cpu.inputs == p.cpu.inputs
    assert list(c.cpu._v) == p.cpu._v


RUNS = [
    (PROGRAMS["add_five"], [0] * 100 + [7]),
    (PROGRAMS["larger"], [3, 9]),
    (PROGRAMS["larger"], [9, 3]),
    (PROGRAMS["total_to_n"], [10]),
    (PROGRAMS["sum_list"], [0] * 200 + list(range(1, 11))),
    (assemble(translate(SUM)), None),
    (assemble(translate(LARGER)), None),
    (assemble(translate(expression(random.Random(1), 4)[0])), None),
]


@pytest.mark.parametrize("program, ram", RUNS)
def test_computer_run(program, ram):
    c, p = Computer(program, ram), python_computer(program, ram)
    assert c.run() == p.run()
    same(c, p)
    m = Machine(program, ram)
    m.run()
    assert (c.acc, c.pc, c.ram) == (m.acc, m.pc, m.ram)


@pytest.mark.parametrize("program, ram", RUNS[:5])
def test_computer_run_in_pieces_and_ticks(program, ram):
    """Stopping after a limit, mixing run() with tick(): always the same state."""
    c, p = Computer(program, ram), python_computer(program, ram)
    rng = random.Random(len(program))
    while not p.halted:
        limit = rng.randrange(1, 8)
        assert outcome(c, limit) == outcome(p, limit)
        same(c, p)
        if not p.halted:
            c.tick(), p.tick()
            same(c, p)


def outcome(c, limit):
    try:
        return c.run(limit)
    except RuntimeError as e:
        return str(e)


def test_computer_random_programs():
    rng = random.Random(5)
    names = ["SET", "LOAD", "STORE", "ADD", "SUB", "AND", "OR", "NOT", "JUMP", "JUMPZ", "JUMPN", "LOADP", "STOREP"]
    for _ in range(10):
        program = [(n := rng.choice(names), rng.randrange(41) if n.startswith("JUMP") else rng.randrange(60))
                   for _ in range(40)]
        ram = [rng.randrange(65536) if rng.random() < 0.5 else rng.randrange(60) for _ in range(60)]
        c, p = Computer(program, ram), python_computer(program, ram)
        assert outcome(c, 150) == outcome(p, 150)
        same(c, p)


def test_python_backend_can_be_forced():
    code = "from nand import engine; from nand.gates import CPU; print(engine.native, CPU.program.native)"
    out = subprocess.run([sys.executable, "-c", code], env=os.environ | {"NAND_ENGINE": "python"},
                         capture_output=True, text=True, check=True).stdout
    assert out.split() == ["None", "None"]
