"""The simulator. A chip is flattened into its Nands and DFFs, the Nands are put in an
order where each one comes after the ones it listens to, and then running the chip is one
pass down that list.

A DFF is what makes the ordering possible when a chip feeds back into itself: its output
is known at the start of a clock cycle (it is whatever was stored), so it counts as a
starting point, just like an input.

Fast parts: a library chip can carry a plain-Python version (core.fast_version). When such
a chip is used as a *part*, it isn't flattened: it stays one black box (a "block") that
reads its input bits, calls the Python version and writes its output bits. The order then
has stretches of Nands with a block between them (`Program.steps`). The chip being
simulated itself is always flattened one level, so its own wires all have values.

The loops in `settle` and `tick` below are the whole simulator. When the optional Rust
package `nand_native` (native/ in the repository) is installed, a Program hands those two
loops to it; it runs the same steps ~40x faster. Set the environment variable
NAND_ENGINE=python to always use the Python loops.
"""

from __future__ import annotations

import os

from . import core

native = None  # the nand_native module, when it is installed and not switched off
if os.environ.get("NAND_ENGINE", "").lower() != "python":
    try:
        import nand_native as native
    except ImportError:
        pass
from .core import Bits, Outputs, Wire, _resolve


class _Sig:
    """One bit of signal. `to` forwards a placeholder to the real thing once it is known."""

    __slots__ = ("to", "idx")

    def __init__(self):
        self.to = None
        self.idx = -1


def _find(s: _Sig) -> _Sig:
    while s.to is not None:
        s = s.to
    return s


# A part with a fast version only runs fast if it has at least this many Nands. In pure
# Python a call beats even a 4-Nand Mux, so 1 (all of them) is fastest; a native gate loop
# may want this higher, since then each Python call costs as much as many Nands.
FAST_MIN_NANDS = 1

# Use fast versions even when the native engine is there (Nand stretches native, fast
# parts in Python). Slower in practice; the tests turn it on to check that mix.
FAST_WITH_NATIVE = False


class _BlockLoop(TypeError):
    """Sorting failed with fast parts as black boxes. Either the chip really has a loop
    without a DFF, or the loop only exists at the level of whole parts (bit 0 of an adder
    feeding bit 5 of its own input is fine in gates); program_for retries in gates."""


def program_for(chip, fast=None):
    """The chip's Program for the current setting of the fast switch (cached on the chip).

    With the native engine installed, Nands run so quickly that calling a Python fast
    version costs more than running the part's gates, so fast versions are only used
    when the native engine is not there (for example in a browser without its wheel)."""
    if fast is None:
        fast = core.fast_enabled() and (native is None or FAST_WITH_NATIVE)
    key = (fast, FAST_MIN_NANDS)
    prog = chip._programs.get(key)
    if prog is None:
        try:
            prog = Program(chip, fast=fast)
        except _BlockLoop:
            prog = program_for(chip, fast=False)  # raises the gate-level error if there is one
        chip._programs[key] = prog
    return prog


def comb_inputs(chip):
    """The input pins that reach an output without passing through a DFF, worked out from
    the gate definition. A black box must wait for these before it runs; its other inputs
    only matter at the clock tick (for chips that remember)."""
    if chip._comb is None:
        p = program_for(chip, fast=False)
        dep = [0] * p.size
        for k, n in enumerate(chip.inputs):
            for idx in p.inputs[n]:
                dep[idx] |= 1 << k
        for a, b, o in p.order:
            dep[o] = dep[a] | dep[b]
        reach = 0
        for idxs in p.outs.values():
            for idx in idxs:
                reach |= dep[idx]
        chip._comb = [n for k, n in enumerate(chip.inputs) if reach >> k & 1]
    return chip._comb


class Block:
    """One fast part in a Program: signal indices of its pins and a `run(v)` that computes
    its outputs into v from its inputs in v."""

    def __init__(self, chip, ins, outs, top):
        self.chip, self.ins, self.outs, self.top = chip, ins, outs, top
        self.waits_for = sorted({i for n in comb_inputs(chip) for i in ins[n]})
        self.run = _runner(chip, ins, outs)

    def __repr__(self):
        return f"<block {self.chip.name}>"


def _runner(chip, ins, outs):
    """Python source for one block, compiled once: pack bits, call, unpack bits."""

    def pack(idxs):
        return " | ".join(f"v[{i}]" if k == 0 else f"v[{i}] << {k}" for k, i in enumerate(idxs))

    def unpack(idxs, value):
        return [f"    v[{i}] = {value} & 1" if k == 0 else f"    v[{i}] = {value} >> {k} & 1" for k, i in enumerate(idxs)]

    lines = ["def run(v):", f"    r = fn({', '.join(pack(ins[n]) for n in chip.inputs)})"]
    if len(chip.outputs) == 1:
        lines += unpack(outs[chip.outputs[0]], "r")
    else:
        for k, n in enumerate(chip.outputs):
            lines.append(f"    o{k} = r[{n!r}]")
            lines += unpack(outs[n], f"o{k}")
    space = {"fn": chip.fast_fn}
    exec(compile("\n".join(lines), f"<fast {chip.name}>", "exec"), space)
    return space["run"]


class Program:
    def __init__(self, chip, fast=False, use_native=None):
        """fast: run parts that have a fast version as black boxes.
        use_native: None to use the native loops when they are there, False to never."""
        self.chip = chip
        self.fast = fast  # use fast versions of parts (never of the chip itself)
        self._const = (_Sig(), _Sig())
        self._nands = []  # (a, b, out, index of the top-level part it sits in)
        self._dffs = []  # (x, out)
        self._blocks = []  # (chip, ins, outs, index of the top-level part) for fast parts
        self.part_dffs = []  # per top-level part: (first, one past last) of its DFFs
        ins = {n: self._new(chip.widths[n]) for n in chip.inputs}
        self.env = {}  # wire id -> signal, for the wires of the chip itself (not of its parts)
        outs = self._build(chip, ins, None)

        # number the signals
        sigs = []

        def index(s):
            s = _find(s)
            if s.idx < 0:
                s.idx = len(sigs)
                sigs.append(s)
            return s.idx

        self.zero, self.one = index(self._const[0]), index(self._const[1])
        self.inputs = {n: [index(s) for s in _bits(v)] for n, v in ins.items()}
        dffs = [(x, index(q)) for x, q in self._dffs]
        made = {self.zero, self.one, *(i for v in self.inputs.values() for i in v), *(q for _, q in dffs)}
        nands = [(index(a), index(b), index(o), top) for a, b, o, top in self._nands]
        made.update(o for _, _, o, _ in nands)

        def pins(d):
            return {n: [index(s) for s in _bits(v)] for n, v in d.items()}

        blocks = [Block(c, pins(i), pins(o), top) for c, i, o, top in self._blocks]
        made.update(idx for blk in blocks for v in blk.outs.values() for idx in v)
        self.dffs = [(index(x), q) for x, q in dffs]
        self.outs = {n: [index(s) for s in _bits(v)] for n, v in outs.items()}
        self.size = len(sigs)
        read = {i for a, b, _, _ in nands for i in (a, b)} | {x for x, _ in self.dffs}
        read |= {i for v in self.outs.values() for i in v}
        read |= {idx for blk in blocks for v in blk.ins.values() for idx in v}
        if read - made:
            raise TypeError(
                f"{chip.name} uses a wire that nothing in it drives. "
                "Did a wire from another chip's body end up in this one?"
            )
        # `order`: every (a, b, out) Nand, in an order that can be run top to bottom.
        # Without fast parts `steps` is None. With them, `steps` is a list of
        # (start, end, Block or None): run Nands start..end of `order`, then the block.
        self.blocks = blocks
        if blocks:
            self.order, self.steps = [], []
            for stretch, block in self._sort_mixed(nands, blocks):
                start = len(self.order)
                self.order += stretch
                self.steps.append((start, len(self.order), block))
        else:
            self.order, self.steps = self._sort(nands), None
        self.env = {wid: _find(s).idx for wid, s in self.env.items()}
        del self._nands, self._dffs, self._const, self._blocks
        self.native = None  # the same Nands and DFFs as a nand_native.Net
        if native is not None and use_native is not False:
            self.native = native.Net(
                self.size, [i for gate in self.order for i in gate], [i for dff in self.dffs for i in dff]
            )

    @staticmethod
    def _new(width):
        return _Sig() if width == 1 else [_Sig() for _ in range(width)]

    def _build(self, chip, ins, top):
        """Add everything inside one use of `chip`; returns the signals on its output pins."""
        if chip.kind == "nand":
            out = _Sig()
            self._nands.append((ins["a"], ins["b"], out, top))
            return {"out": out}
        if chip.kind == "dff":
            out = _Sig()
            self._dffs.append((ins["x"], out))
            return {"out": out}
        env = {}
        const = self._const

        def sig(w):
            w = _resolve(w)
            if w.const is not None:
                return const[w.const]
            s = env.get(w.id)
            if s is None:  # used before the part that drives it: a placeholder for now
                s = env[w.id] = _Sig()
            return s

        def sigs(ws):
            return sig(ws) if isinstance(ws, Wire) else [sig(w) for w in ws]

        for n, ws in chip.in_wires.items():
            for w, s in zip(_bits(ws), _bits(ins[n])):
                env[w.id] = s
        is_top = top is None
        for i, part in enumerate(chip.parts):
            first = len(self._dffs)
            pins = {pin: sigs(ws) for pin, ws in part.ins.items()}
            if self._black_box(part.chip):
                outs = {n: self._new(part.chip.widths[n]) for n in part.chip.outputs}
                self._blocks.append((part.chip, pins, outs, i if is_top else top))
            else:
                outs = self._build(part.chip, pins, i if is_top else top)
            if is_top:
                self.part_dffs.append((first, len(self._dffs)))
            for pin, ws in part.outs.items():
                for w, s in zip(_bits(ws), _bits(outs[pin])):
                    waiting = env.get(w.id)
                    if waiting is None:
                        env[w.id] = s
                    elif _find(s) is _find(waiting):
                        raise TypeError(f"{chip.name}: a wire is connected straight back to itself")
                    else:
                        _find(waiting).to = s
        result = {n: sigs(ws) for n, ws in chip.out_wires.items()}
        if is_top:
            self.env = env
        return result

    def _black_box(self, chip):
        return self.fast and chip.fast_fn is not None and chip.nand_count() >= FAST_MIN_NANDS

    def _sort_mixed(self, nands, blocks):
        """Like _sort, with blocks as nodes too: a block runs once everything it waits for
        is known. Nands go first whenever they can, so the stretches between blocks are long."""
        n = len(nands)
        maker = {o: k for k, (_, _, o, _) in enumerate(nands)}
        for j, blk in enumerate(blocks):
            for idxs in blk.outs.values():
                for o in idxs:
                    maker[o] = n + j
        sources = [{a, b} for a, b, _, _ in nands] + [blk.waits_for for blk in blocks]
        waiting = [0] * len(sources)
        listeners = [[] for _ in sources]
        for k, srcs in enumerate(sources):
            for src in srcs:
                m = maker.get(src)
                if m is not None:
                    waiting[k] += 1
                    listeners[m].append(k)
        gates = [k for k in range(n) if waiting[k] == 0]
        boxes = [k for k in range(n, len(sources)) if waiting[k] == 0]
        steps, stretch, done = [], [], 0
        while gates or boxes:
            if gates:
                k = gates.pop()
                stretch.append(nands[k][:3])
            else:
                k = boxes.pop()
                steps.append((stretch, blocks[k - n]))
                stretch = []
            done += 1
            for m in listeners[k]:
                waiting[m] -= 1
                if waiting[m] == 0:
                    (gates if m < n else boxes).append(m)
        if done < len(sources):
            raise _BlockLoop(self.chip.name)
        steps.append((stretch, None))
        return steps

    def _sort(self, nands):
        """Every Nand after the Nands it listens to. Impossible exactly when there is a loop
        that doesn't pass through a DFF."""
        maker = {o: k for k, (_, _, o, _) in enumerate(nands)}
        waiting = [0] * len(nands)
        listeners = [[] for _ in nands]
        for k, (a, b, _, _) in enumerate(nands):
            for src in {a, b}:
                m = maker.get(src)
                if m is not None:
                    waiting[k] += 1
                    listeners[m].append(k)
        ready = [k for k, n in enumerate(waiting) if n == 0]
        order = []
        while ready:
            k = ready.pop()
            order.append(nands[k][:3])
            for m in listeners[k]:
                waiting[m] -= 1
                if waiting[m] == 0:
                    ready.append(m)
        if len(order) < len(nands):
            stuck = sorted({nands[k][3] for k, n in enumerate(waiting) if n > 0})
            names = ", ".join(f"{self.chip.parts[i].chip.name} (part {i + 1})" for i in stuck)
            raise TypeError(
                f"{self.chip.name} has a loop that doesn't pass through a DFF, so its value would chase "
                f"its own tail. The loop runs through: {names}. Put a DFF somewhere in the loop."
            )
        return order

    # -- running -------------------------------------------------------------
    def fresh(self):
        """The value of every signal, all 0 except the constant 1. The native loops want a
        bytearray; for Python a list is a little faster. Either works with v[i]."""
        v = [0] * self.size if self.native is None else bytearray(self.size)
        v[self.one] = 1
        return v

    def set_inputs(self, v, values):
        for n, value in values.items():
            for i, idx in enumerate(self.inputs[n]):
                v[idx] = (value >> i) & 1

    def settle(self, v):
        """Bring every signal up to date: the Nands in order, and fast parts in between."""
        if self.steps is None:
            return self.run_nands(v)
        for start, end, block in self.steps:
            if start < end:
                self.run_nands(v, start, end)
            if block is not None:
                block.run(v)

    def run_nands(self, v, start=0, end=None):
        """Run Nands start..end of the order (all of them by default), each one after the
        ones it listens to."""
        if self.native is not None:
            return self.native.settle(v, start, end)
        order = self.order if start == 0 and end is None else self.order[start:end]
        for a, b, o in order:
            v[o] = 1 - (v[a] & v[b])

    def tick(self, v):
        """The clock edge: every DFF takes in what is on its input, all at the same moment."""
        if self.native is not None:
            return self.native.tick(v)
        seen = [v[x] for x, _ in self.dffs]
        for (_, q), bit in zip(self.dffs, seen):
            v[q] = bit

    def outputs(self, v):
        return {n: sum(v[idx] << i for i, idx in enumerate(idxs)) for n, idxs in self.outs.items()}


def _bits(x):
    return x if isinstance(x, (list, tuple)) else [x]


class Sim:
    """A running chip.

        r = Register.sim()
        r.step(x=5, load=1)    # one clock cycle; returns the output after it
        r.step(load=0)         # inputs stay as they were unless you change them
        r.peek(x=9)            # change inputs and look, without a clock cycle
        r.out, r.time
    """

    def __init__(self, chip):
        self.chip = chip
        self._p = chip.program
        self.reset()

    def reset(self):
        """Back to the start: everything stored is 0, all inputs 0, time 0."""
        self._v = self._p.fresh()
        self.inputs = {n: 0 for n in self.chip.inputs}
        self.time = 0
        self._p.settle(self._v)

    def _set(self, inputs):
        unknown = set(inputs) - set(self.chip.inputs)
        if unknown:
            raise TypeError(f"{self.chip.name} has no inputs named {sorted(unknown)}; inputs are {self.chip.inputs}")
        if not inputs:
            return  # nothing changed, and the chip is always left settled
        inputs = self.chip._ints(inputs)
        self.inputs.update(inputs)
        self._p.set_inputs(self._v, inputs)
        self._p.settle(self._v)

    def _step(self, inputs):
        self._set(inputs)
        self._p.tick(self._v)
        self._p.settle(self._v)
        self.time += 1

    def _outs(self):
        return self._p.outputs(self._v)

    @property
    def outputs(self):
        """What is on the output pins right now."""
        return self.chip._value(self.chip._show(self._outs()))

    def peek(self, **inputs):
        """Set inputs (the others stay) and return the outputs. No clock cycle happens."""
        self._set(inputs)
        return self.outputs

    def step(self, **inputs):
        """Set inputs (the others stay), let one clock cycle pass, return the outputs."""
        self._step(inputs)
        value = self.outputs
        for listener in core._call_listeners:
            listener(f"{self.chip.name}.step", self.chip._show(self.chip._ints(inputs)), value)
        return value

    def __getattr__(self, name):
        if name.startswith("_") or name not in self.chip.outputs:
            raise AttributeError(f"no output named {name!r}; outputs are {self.chip.outputs}")
        return self.chip._show(self._outs())[name]

    def __repr__(self):
        ins = ", ".join(f"{k}={v}" for k, v in self.chip._show(self.inputs).items())
        return f"<{self.chip.name} at time {self.time}: {ins} -> {self.outputs}>"

    # -- for the widget ---------------------------------------------------------
    def wire_values(self):
        """wire id -> 0/1 for every wire of the chip itself."""
        v = self._v
        return {wid: v[idx] for wid, idx in self._p.env.items()}

    def stored(self, first=0, last=None):
        return [self._v[q] for _, q in self._p.dffs[first:last]]

    def restore(self, bits):
        for (_, q), bit in zip(self._p.dffs, bits):
            self._v[q] = bit
        self._p.settle(self._v)
