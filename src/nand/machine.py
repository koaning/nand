"""The computer from 05_instructions.py onwards: its instructions, and a plain Python
version of it to check the chips against."""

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
NAMES = {code: name for name, (code, _, _) in INSTRUCTIONS.items()}
SIZE = 4096  # 12 address bits: RAM and ROM both have 4096 registers


def encode(name, a=0):
    """One instruction as its 16 bits: 4 for the operation, 12 for the address."""
    if name not in INSTRUCTIONS:
        raise ValueError(f"no instruction called {name!r}; they are {', '.join(INSTRUCTIONS)}")
    if not 0 <= a < SIZE:
        raise ValueError(f"{name} {a}: the address has to fit in 12 bits, so 0 to {SIZE - 1}")
    return INSTRUCTIONS[name][0] << 12 | a


def decode(word):
    """The other way: 16 bits back to (name, address). Unused codes give name None."""
    return NAMES.get(word >> 12), word & 0xFFF


def as_words(program):
    """A program as numbers. Instructions may be given as ("ADD", 100), ("NOT",) or a number."""
    return [w if isinstance(w, int) else encode(*w) for w in program]


def signed(v):
    """A 16-bit value read as a whole number that can be negative."""
    return v - 0x10000 if v & 0x8000 else v


class Machine:
    """The computer, written as plain Python instead of chips.

        m = Machine([("SET", 5), ("STORE", 100), ("JUMP", 2)])
        m.step()        # run one instruction
        m.run()         # run until the program stops
        m.acc, m.pc, m.ram[100], m.time
    """

    def __init__(self, program, ram=None):
        self.rom = as_words(program) + [0] * (SIZE - len(program))
        self.ram = list(ram or []) + [0] * (SIZE - len(ram or []))
        self.acc = 0  # the accumulator
        self.pc = 0  # the number of the next instruction
        self.time = 0  # clock ticks so far

    @property
    def halted(self):
        """A program stops by jumping to itself forever: `JUMP` to its own number."""
        return decode(self.rom[self.pc]) == ("JUMP", self.pc)

    def step(self):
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

    def run(self, limit=100_000):
        """Run until the program stops. Returns the number of instructions run."""
        for count in range(limit):
            if self.halted:
                return count
            self.step()
        raise RuntimeError(f"still running after {limit} instructions; is there a loop that never ends?")


class Computer:
    """The CPU chip, simulated gate by gate, with ROM and RAM as Python lists.

        c = Computer([("SET", 5), ("STORE", 100), ("JUMP", 2)])
        c.tick()        # one clock tick
        c.run()         # tick until the program stops
        c.acc, c.pc, c.ram[100], c.time
    """

    def __init__(self, program, ram=None):
        from .gates import CPU

        m = Machine(program, ram)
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
        cpu.peek(instruction=self.rom[self.pc])  # ROM answers the PC
        address = int(cpu.address)
        out = cpu.peek(in_ram=self.ram[address])  # RAM answers the address
        if out.write_ram:
            self.ram[address] = int(out.out_ram)  # RAM stores at the tick
        cpu.step()

    def run(self, limit=100_000):
        if self.cpu._p.native is not None and not self.cpu._p.blocks:
            return self._run_native(limit)
        for _ in range(limit):
            if self.halted:
                return self.time
            self.tick()
        raise RuntimeError(f"still running after {limit} ticks")

    def _run_native(self, limit):
        """The same as run(), with the whole loop of tick() done in one native call."""
        from . import engine

        cpu, p = self.cpu, self.cpu._p
        if getattr(p, "computer", None) is None:  # made once per CPU chip
            p.computer = engine.native.Computer(
                p.native, p.inputs["instruction"], p.inputs["in_ram"], p.outs["address"],
                p.outs["out_ram"], p.outs["write_ram"][0], p.outs["pc"], encode("JUMP", 0),
            )
        ticks, stopped = p.computer.run(cpu._v, self.rom, self.ram, max(limit, 0))
        cpu.time += ticks
        for name in ("instruction", "in_ram"):  # what the loop left on the input pins
            cpu.inputs[name] = sum(cpu._v[i] << k for k, i in enumerate(p.inputs[name]))
        if stopped:
            return self.time
        raise RuntimeError(f"still running after {limit} ticks")


# The example programs from 05_instructions.py
PROGRAMS = {
    "add_five": [("SET", 5), ("ADD", 100), ("STORE", 100), ("JUMP", 3)],
    "larger": [
        ("LOAD", 0), ("SUB", 1), ("JUMPN", 6), ("LOAD", 0), ("STORE", 2),
        ("JUMP", 8), ("LOAD", 1), ("STORE", 2), ("JUMP", 8),
    ],
    "total_to_n": [
        ("SET", 1), ("STORE", 2), ("SET", 0), ("STORE", 1), ("LOAD", 0), ("JUMPZ", 12),
        ("ADD", 1), ("STORE", 1), ("LOAD", 0), ("SUB", 2), ("STORE", 0), ("JUMP", 4), ("JUMP", 12),
    ],
    "sum_list": [
        ("SET", 200), ("STORE", 50), ("SET", 0), ("STORE", 51), ("SET", 10), ("STORE", 52),
        ("SET", 1), ("STORE", 53), ("LOAD", 52), ("JUMPZ", 20), ("LOADP", 50), ("ADD", 51),
        ("STORE", 51), ("LOAD", 50), ("ADD", 53), ("STORE", 50), ("LOAD", 52), ("SUB", 53),
        ("STORE", 52), ("JUMP", 8), ("JUMP", 20),
    ],
}
