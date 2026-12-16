"""Python vs native: settle time on the CPU chip, and Computer speed.

    uv run python native/bench.py
"""

import time

from nand import engine
from nand.engine import Program
from nand.gates import CPU
from nand.machine import PROGRAMS, Computer


def best(fn, repeat=5):
    times = []
    for _ in range(repeat):
        t = time.perf_counter()
        n = fn()
        times.append((time.perf_counter() - t) / n)
    return min(times)


def settles(p, n):
    v = p.fresh()
    def run():
        for _ in range(n):
            p.settle(v)
        return n
    return run


def computer(native, how, ticks):
    def run():
        c = Computer(PROGRAMS["total_to_n"], [1000])  # ~ 9,000 ticks
        if not native:
            c.cpu._p = Program(CPU, use_native=False)
            c.cpu.reset()
        if how == "tick":
            for _ in range(ticks):
                c.tick()
            return ticks
        return c.run(100_000)
    return run


def main():
    py = Program(CPU, use_native=False)
    print(f"CPU: {CPU.nand_count()} Nands, {CPU.dff_count()} DFFs; native: {engine.native is not None}")
    print(f"settle, Python : {best(settles(py, 200)) * 1e6:8.1f} µs")
    if engine.native is None:
        return
    nat = Program(CPU)
    print(f"settle, native : {best(settles(nat, 20000)) * 1e6:8.2f} µs")
    print(f"Computer.tick(), Python engine : {1 / best(computer(False, 'tick', 300), 3):10,.0f} ticks/s")
    print(f"Computer.tick(), native settle : {1 / best(computer(True, 'tick', 3000), 3):10,.0f} ticks/s")
    c = Computer(PROGRAMS["total_to_n"], [1000])
    c.run(100_000)
    print(f"Computer.run(),  native loop   : {1 / best(computer(True, 'run', None), 3):10,.0f} ticks/s"
          f"  ({c.time} ticks per run)")


if __name__ == "__main__":
    main()
