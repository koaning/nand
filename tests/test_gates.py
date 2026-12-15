"""nand.gates is what later notebooks import, so it gets its own quick check."""

import random

from nand.gates import Add16, And16, DMux, Inc16, Mux, Mux16, Not16, Or8Way


def test_gates_module():
    for a, b, sel in [(0, 1, 0), (0, 1, 1), (1, 0, 0), (1, 0, 1)]:
        assert Mux(a, b, sel) == (b if sel else a)
    assert DMux(1, 0) == (1, 0) and DMux(1, 1) == (0, 1)
    assert Or8Way(0) == 0 and Or8Way(0b0100_0000) == 1
    rng = random.Random(2)
    for _ in range(20):
        a, b = rng.randrange(2**16), rng.randrange(2**16)
        assert Not16(a) == ~a & 0xFFFF
        assert And16(a, b) == a & b
        assert (Mux16(a, b, 0), Mux16(a, b, 1)) == (a, b)
        assert Add16(a, b) == (a + b) & 0xFFFF
        assert Inc16(a) == (a + 1) & 0xFFFF


def test_alu_and_memory_chips_are_importable():
    from nand.gates import ALU, ALU_OPS, PC, RAM8, Register, control

    for name, (_, python) in ALU_OPS.items():
        for x, y in [(17, 3), (3, 17), (0, 0xFFFF)]:
            got = ALU(x, y, **control(name))
            assert got.out == python(x, y) & 0xFFFF, name
    r = Register.sim()
    assert [r.step(x=5, load=1), r.step(x=9, load=0)] == [5, 5]
    ram = RAM8.sim()
    ram.step(x=42, load=1, address=3)
    assert ram.peek(load=0, address=3) == 42 and ram.peek(address=2) == 0
    pc = PC.sim()
    assert [int(pc.step(inc=1)) for _ in range(3)] == [1, 2, 3]
