"""The instructions, the reference machine, and the CPU chip checked against it."""

import random

from nand.gates import ALU_CONTROLS, ALU_OPS, CPU, Decoder
from nand.machine import INSTRUCTIONS, PROGRAMS, Computer, Machine, decode, encode


def test_encode_decode():
    assert encode("ADD", 100) == 0b0011_0000_0110_0100
    for name in INSTRUCTIONS:
        assert decode(encode(name, 4095)) == (name, 4095)
    assert decode(0xF000) == (None, 0)


def test_example_programs_on_the_reference_machine():
    m = Machine(PROGRAMS["sum_list"], [0] * 200 + list(range(1, 11)))
    assert m.run() == 130 and m.ram[51] == 55 and m.time == 140
    m = Machine(PROGRAMS["total_to_n"], [10])
    m.run()
    assert m.ram[1] == 55


def test_decoder_sets_the_alu_bits_from_the_table():
    for name, (code, alu, _) in INSTRUCTIONS.items():
        d = Decoder(code)
        assert [d[b] for b in ALU_CONTROLS] == [int(c) for c in ALU_OPS[alu][0]], name
        assert d.number == (name == "SET") and d.to_ram == (name == "STORE")


def test_cpu_size():
    assert (CPU.nand_count(), CPU.dff_count()) == (2687, 49)


def test_cpu_agrees_with_the_reference_machine_on_random_programs():
    rng = random.Random(1)
    names = list(INSTRUCTIONS)
    for _ in range(15):
        program = []
        for _ in range(40):
            name = rng.choice(names)
            program.append((name, rng.randrange(41) if name.startswith("JUMP") else rng.randrange(60)))
        ram = [rng.randrange(65536) if rng.random() < 0.5 else rng.randrange(60) for _ in range(60)]
        m, c = Machine(program, ram), Computer(program, ram)
        for _ in range(120):
            m.step()
            while c.time < m.time:
                c.tick()
            assert (c.acc, c.pc, c.ram[:64]) == (m.acc, m.pc, m.ram[:64])


def test_computer_runs_the_examples():
    c = Computer(PROGRAMS["sum_list"], [0] * 200 + list(range(1, 11)))
    assert c.run() == 140 and c.ram[51] == 55
    c = Computer(PROGRAMS["larger"], [3, 9])
    c.run()
    assert c.ram[2] == 9
