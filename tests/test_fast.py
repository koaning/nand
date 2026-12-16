"""Fast versions of library chips: same answers as the gates, used only for parts."""

import inspect
import itertools
import os
import random
import subprocess
import sys

import pytest

import nand
from nand import DFF, Bit, Bus, Chip, ChipView, Wire, chip, engine, gates
from nand.engine import program_for
from nand.machine import PROGRAMS, Computer

LIBRARY = [c for c in vars(gates).values() if isinstance(c, Chip) and not c.is_primitive]
COMBINATIONAL = [c for c in LIBRARY if not c.is_sequential]


@pytest.fixture(autouse=True)
def fast_even_with_native(monkeypatch):
    """With the native engine installed, fast versions are normally skipped (native gates
    are quicker). Here they are used anyway, so the mix native gates + fast parts is tested."""
    monkeypatch.setattr(engine, "FAST_WITH_NATIVE", True)


@pytest.fixture
def every_part_fast(monkeypatch):
    """Even the smallest chips (Not, And) run as black boxes."""
    monkeypatch.setattr(engine, "FAST_MIN_NANDS", 1)


def gate_answer(c, ins):
    p = program_for(c, fast=False)
    v = p.fresh()
    p.set_inputs(v, ins)
    p.settle(v)
    return p.outputs(v)


def fast_answer(c, ins):
    r = c.fast_fn(*(ins[n] for n in c.inputs))
    r = r if isinstance(r, dict) else {c.outputs[0]: r}
    assert set(r) == set(c.outputs)
    return {n: r[n] & ((1 << c.widths[n]) - 1) for n in c.outputs}


def inputs_for(c, rng, count=300):
    """Every input combination for a small chip; for a big one, edge cases plus random."""
    if c.input_bits <= 12:
        for values in itertools.product(*(range(2 ** c.widths[n]) for n in c.inputs)):
            yield dict(zip(c.inputs, values))
        return
    for k in range(count):
        ins = {}
        for n in c.inputs:
            top = (1 << c.widths[n]) - 1
            ins[n] = [0, top, 1 << (c.widths[n] - 1), 1][k] if k < 4 else rng.randrange(top + 1)
        yield ins


def wrap(c):
    """A user chip whose only part is c, so c runs as a black box inside it."""
    def pin(n):
        return Bus[c.widths[n]] if c.widths[n] > 1 else Bit

    def Wrapped(**pins):
        return c(**pins)

    outs = {n: pin(n) for n in c.outputs} if len(c.outputs) > 1 else pin(c.outputs[0])
    Wrapped.__signature__ = inspect.Signature(
        [inspect.Parameter(n, inspect.Parameter.POSITIONAL_OR_KEYWORD, annotation=pin(n)) for n in c.inputs],
        return_annotation=outs,
    )
    return chip(Wrapped)


def test_every_library_chip_without_memory_has_a_fast_version():
    assert {c.name for c in COMBINATIONAL if c.fast_fn is None} == set()
    assert all(c.fast_fn is None for c in LIBRARY if c.is_sequential)  # those come later


@pytest.mark.parametrize("c", COMBINATIONAL, ids=lambda c: c.name)
def test_fast_version_agrees_with_the_gates(c, every_part_fast):
    rng = random.Random(c.name)
    wrapped = wrap(c)
    p = program_for(wrapped, fast=True)
    assert [b.chip for b in p.blocks] == [c] and p.steps is not None
    for ins in inputs_for(c, rng):
        want = gate_answer(c, ins)
        assert fast_answer(c, ins) == want, ins
        v = p.fresh()
        p.set_inputs(v, ins)
        p.settle(v)
        assert p.outputs(v) == want, ins  # the same, packed and unpacked by the simulator


def test_the_chip_itself_is_never_a_black_box():
    p = program_for(gates.ALU, fast=True)
    assert [b.chip.name for b in p.blocks] == ["Prep", "Prep", "And16", "Add16", "Mux16", "Not16", "Mux16", "IsZero16"]
    assert gates.ALU.nand_count() == program_for(gates.ALU, fast=False).chip.nand_count()


def test_counts_and_parts_come_from_the_gates():
    assert (gates.CPU.nand_count(), gates.CPU.dff_count()) == (2687, 49)
    assert [p.chip.name for p in gates.Add16.parts][:2] == ["HalfAdder", "FullAdder"]
    with nand.fast(False):
        assert gates.CPU.nand_count() == 2687


# -- user chips mixing their own gates with fast library parts ------------------------

@chip
def MyMux(a: Bit, b: Bit, sel: Bit) -> Bit:
    return gates.Nand(gates.Nand(a, gates.Not(sel)), gates.Nand(b, sel))


@chip
def MyRegister(x: Bus[16], load: Bit) -> Bus[16]:
    out = Bus.new(16)
    out.drive([DFF(MyMux(o, b, load)) for o, b in zip(out, x)])
    return out


@chip
def Accumulator(x: Bus[16], add: Bit, op: Bus[6]) -> {"out": Bus[16], "zr": Bit, "ng": Bit}:
    """Feedback through DFFs (in MyRegister), with the ALU and Add16 from the library."""
    acc = Bus.new(16)
    alu = gates.ALU(acc, x, *op)
    total = gates.Add16(alu.out, gates.Inc16(x))
    acc.drive(MyRegister(gates.Mux16(alu.out, total, add), 1))
    return {"out": acc, "zr": alu.zr, "ng": alu.ng}


def run_trace(c, steps):
    s = c.sim()
    return [(s.step(**ins), s.wire_values()) for ins in steps]


def test_feedback_through_a_dff_gives_the_same_answers_on_and_off(every_part_fast):
    rng = random.Random(5)
    steps = [{"x": rng.randrange(65536), "add": rng.randrange(2), "op": rng.randrange(64)} for _ in range(300)]
    on = run_trace(Accumulator, steps)
    assert {b.chip.name for b in Accumulator.program.blocks} == {"ALU", "Add16", "Inc16", "Mux16", "Not"}
    with nand.fast(False):
        assert Accumulator.program.blocks == []
        off = run_trace(Accumulator, steps)
    assert on == off


def test_a_loop_without_a_dff_is_still_caught():
    for setting in (True, False):
        with nand.fast(setting):
            with pytest.raises(TypeError, match="loop that doesn't pass through a DFF.*Add16"):
                @chip
                def Runaway(x: Bus[16]) -> Bus[16]:
                    out = Bus.new(16)
                    out.drive(gates.Add16(out, x))
                    return out


def test_a_loop_that_only_exists_between_whole_parts_falls_back_to_gates():
    # bit 0 of the sum feeds bit 15 of an input: fine in gates (bit 0 doesn't depend on
    # bit 15), a loop if Add16 is one box. The simulator quietly uses the gates instead.
    @chip
    def Twisted(x: Bus[16]) -> Bus[16]:
        loop = Wire()
        s = gates.Add16(x[:15] + [loop], x)
        loop.drive(s[0])
        return s

    assert Twisted.program.blocks == [] and Twisted.program.order is not None
    for x in (0, 1, 3, 0x1234, 0xFFFF):
        with nand.fast(False):
            want = Twisted(x)
        assert Twisted(x) == want


def test_the_switch():
    assert nand.fast_enabled()
    with nand.fast(False):
        assert not nand.fast_enabled()
        with nand.fast(True):
            assert nand.fast_enabled()
        assert not nand.fast_enabled()
    assert nand.fast_enabled()
    nand.fast(False)
    try:
        assert not nand.fast_enabled() and gates.ALU.program.blocks == []
    finally:
        nand.fast(True)
    assert gates.ALU.program.blocks
    code = "import nand; from nand.gates import ALU; print(nand.fast_enabled(), len(ALU.program.blocks))"
    out = subprocess.run([sys.executable, "-c", code], env=os.environ | {"NAND_FAST": "0"},
                         capture_output=True, text=True, check=True).stdout
    assert out.split() == ["False", "0"]


def test_fast_version_needs_a_chip_without_memory():
    with pytest.raises(NotImplementedError):
        nand.fast_version(lambda x, load: x)(MyRegister)
    with pytest.raises(TypeError):
        nand.fast_version(lambda a, b: 0)(nand.Nand)


def test_computer_is_the_same_on_and_off():
    ram = [0] * 200 + list(range(1, 11))
    on = Computer(PROGRAMS["sum_list"], ram)
    with nand.fast(False):
        off = Computer(PROGRAMS["sum_list"], ram)
    assert on.cpu._p.blocks and not off.cpu._p.blocks
    for _ in range(60):
        on.tick()
        off.tick()
        assert (on.acc, on.pc, on.ram[:64], on.cpu.wire_values()) == (off.acc, off.pc, off.ram[:64], off.cpu.wire_values())


def test_widget_shows_the_same_wires_and_can_look_inside_a_fast_part():
    def look():
        view = ChipView(Accumulator, {"x": 1234, "add": 1, "op": 0b000010})
        for _ in range(3):
            view._on_msg(None, {"tick": 1}, [])
        seen = [dict(view.wire_values)]
        view._on_msg(None, {"drill": 0}, [])  # into the ALU, a fast part
        assert view.crumbs == ["Accumulator", "ALU"]
        seen.append(dict(view.wire_values))
        view._on_msg(None, {"drill": 3}, [])  # and into the Add16 inside it
        assert view.crumbs == ["Accumulator", "ALU", "Add16"]
        seen.append(dict(view.wire_values))
        return seen

    on = look()
    with nand.fast(False):
        assert look() == on
