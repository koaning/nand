"""Benchmark: a user chip made of imported parts, and the gate-level CPU in machine.Computer."""
import time
import nand
from nand import Bus, Bit, chip
from nand.gates import ALU, Add16, Mux16
from nand.machine import Computer, PROGRAMS


@chip
def Calc(x: Bus[16], y: Bus[16], f: Bit) -> Bus[16]:
    s = Add16(x, y)
    a = ALU(s, y, 0, 0, 0, 0, f, 0)
    return Mux16(a.out, Add16(a.out, x), f)


def rate(fn, seconds=1.0):
    n, t0 = 0, time.perf_counter()
    while time.perf_counter() - t0 < seconds:
        fn(); n += 1
    return n / (time.perf_counter() - t0)


def run(label):
    calc = rate(lambda: Calc.simulate(x=1234, y=4321, f=1))
    c = Computer(PROGRAMS["sum_list"] , [0] * 200 + list(range(1, 11)))
    def tick():
        if c.halted:
            c.__init__(PROGRAMS["sum_list"], [0] * 200 + list(range(1, 11)))
        c.tick()
    ticks = rate(tick, 2.0)
    print(f"{label:10s} Calc.simulate {calc:9.0f}/s   Computer {ticks:8.0f} ticks/s")


if __name__ == "__main__":
    if hasattr(nand, "fast"):
        with nand.fast(False):
            run("gates")
        run("fast")
    else:
        run("baseline")
