"""Core: wires, chips, the @chip recorder and the simulator."""

from __future__ import annotations

import inspect
import itertools
import os
from contextlib import contextmanager
from dataclasses import dataclass, field

Bit = int  # type hint marker for a 1-bit pin
MAX_TABLE_BITS = 10  # truth tables stop at 2**10 rows

_recording: list["_Graph"] = []
_call_listeners: list = []  # used by nand.checks to see top-level chip calls

# Library chips may carry a fast version (see fast_version). The switch below turns all of
# them off, so everything runs on Nands and DFFs only. NAND_FAST=0 starts with them off.
_fast_on = [os.environ.get("NAND_FAST", "1").strip().lower() not in ("0", "false", "no", "off")]


class _FastSwitch:
    """What fast() returns: the switch is already flipped; `with` flips it back at the end."""

    def __init__(self, before):
        self.before = before

    def __enter__(self):
        return self

    def __exit__(self, *_):
        _fast_on[0] = self.before

    def __bool__(self):
        return _fast_on[0]

    def __repr__(self):
        return f"fast({_fast_on[0]})"


def fast(on: bool = True) -> _FastSwitch:
    """Turn the fast versions of library chips on or off, for everything simulated from now.

        nand.fast(False)            # from here on: gates only
        with nand.fast(False):      # gates only inside the block, as before after it
            ...
        bool(nand.fast_enabled())   # is it on?

    The answers are the same either way; only the speed differs.
    """
    before = _fast_on[0]
    _fast_on[0] = bool(on)
    return _FastSwitch(before)


def fast_enabled() -> bool:
    return _fast_on[0]


def fast_version(fn):
    """Give a library chip a fast version next to its gate definition:

        @fast_version(lambda a, b: a + b)
        @chip
        def Add16(a: Bus[16], b: Bus[16]) -> Bus[16]:
            ...  # the real definition, in gates

    `fn` takes the inputs as plain numbers (in the order of the input pins) and returns the
    output as a number, or a dict of numbers for a chip with several outputs. Results are
    cut to the width of each pin, so `a + b` needs no `& 0xFFFF`.

    The gate definition stays the definition: pins, nand_count(), the parts the widget
    shows all come from it. When this chip is used as a part inside another chip, the
    simulator runs `fn` instead of the gates (unless fast(False)).
    """

    def attach(c: "Chip") -> "Chip":
        if not isinstance(c, Chip) or c.is_primitive:
            raise TypeError("fast_version goes on a chip made with @chip (write it above the @chip line)")
        if c.is_sequential:
            raise NotImplementedError(f"{c.name} remembers things; fast versions with memory are not supported yet")
        c.fast_fn = fn
        c._programs.clear()
        return c

    return attach


class Wire:
    """One wire. Inside a @chip body, `Wire()` makes a wire whose value comes later:

        out = Wire()
        out.drive(DFF(Mux(out, x, load)))   # out is used before it is driven

    That is how a chip feeds its own output back in. Every such loop has to pass through
    a DFF.
    """

    _ids = itertools.count()
    const = None  # 0 or 1 for the two constant wires
    driver = None  # set by drive(): the wire this one is connected to
    fixed = False  # True for chip inputs and part outputs: they already have a driver

    def __init__(self, name: str | None = None):
        self.id = next(Wire._ids)
        self.name = name or f"w{self.id}"

    def __repr__(self):
        return f"Wire({self.name})"

    def drive(self, source):
        """Connect this wire to its source. Only for wires you made yourself with Wire()."""
        if not _recording:
            raise RuntimeError("Wires can only be used inside a @chip body")
        if self.fixed or self.const is not None:
            raise TypeError(f"{self.name} already has a driver; only a wire made with Wire() can be driven")
        if self.driver is not None:
            raise TypeError(f"{self.name} is already driven; a wire can have only one driver")
        source = _as_wires(f"{self.name}.drive", 1, source)
        if _resolve(source) is self:
            raise TypeError(f"{self.name} would drive itself")
        self.driver = source


def _resolve(w: Wire) -> Wire:
    """Follow drive() connections to the wire that really carries the value."""
    while w.driver is not None:
        w = w.driver
    return w


# The constants: writing 0 or 1 where a chip expects a wire connects one of these.
_CONST = (Wire("0"), Wire("1"))
for _v, _w in enumerate(_CONST):
    _w.const = _v


class BusType:
    """What `Bus[16]` evaluates to: the annotation for a 16-bit pin."""

    def __init__(self, width: int):
        if not isinstance(width, int) or width < 1:
            raise TypeError(f"Bus[n] needs a positive whole number, got {width!r}")
        self.width = width

    def __repr__(self):
        return f"Bus[{self.width}]"


class Bus(tuple):
    """Several wires side by side. Bit 0 is the least significant one.

    As a type hint, `Bus[16]` declares a 16-bit pin. Inside a @chip body such a pin is a
    Bus of wires: `a[0]`, `a[4:8]`, `len(a)`, `for w in a`, `a[:8] + b[:8]`.
    Any list or tuple of wires works wherever a Bus is expected.
    """

    def __class_getitem__(cls, width):
        return BusType(width)

    @classmethod
    def new(cls, width: int) -> "Bus":
        """A bus of wires whose values come later; finish it with `.drive(...)`. See Wire."""
        return cls(Wire() for _ in range(width))

    def drive(self, source):
        for w, src in zip(self, _as_wires("drive", len(self), source)):
            w.drive(src)

    def __getitem__(self, key):
        got = super().__getitem__(key)
        return Bus(got) if isinstance(key, slice) else got

    def __add__(self, other):
        return Bus(tuple(self) + tuple(other))

    def __repr__(self):
        return f"Bus({', '.join(getattr(w, 'name', str(w)) for w in self)})"


class Bits:
    """The value on a bus: a fixed number of bits, shown as bits.

    You can look at it: `v == 12`, `v[0]` (bit 0 is the least significant), `list(v)`,
    `len(v)`, `int(v)`, `v.signed`, `bin(v)`. You cannot compute with it: `v + 1` raises,
    because adding is what a chip is for. Use `int(v)` to step outside into Python numbers.
    """

    __slots__ = ("value", "width")

    def __init__(self, value: int, width: int):
        object.__setattr__(self, "width", width)
        object.__setattr__(self, "value", int(value) & ((1 << width) - 1))

    def __setattr__(self, name, _):
        raise AttributeError("Bits can't be changed")

    @property
    def signed(self) -> int:
        """The value read as two's complement: the top bit counts as negative."""
        return self.value - (1 << self.width) if self.value >> (self.width - 1) else self.value

    def __int__(self):
        return self.value

    __index__ = __int__  # lets bin(), hex() and range() take it

    def __bool__(self):
        return self.value != 0

    def __len__(self):
        return self.width

    def __iter__(self):
        return ((self.value >> i) & 1 for i in range(self.width))

    def __getitem__(self, key):
        got = list(self)[key]
        return Bits(sum(b << i for i, b in enumerate(got)), len(got)) if isinstance(key, slice) else got

    def __eq__(self, other):
        if isinstance(other, Bits):
            return (self.value, self.width) == (other.value, other.width)
        if isinstance(other, int):
            return self.value == other
        if isinstance(other, (list, tuple)):
            return list(self) == list(other)
        return NotImplemented

    def __hash__(self):
        return hash(self.value)

    def __repr__(self):
        digits = format(self.value, f"0{self.width}b")
        head = len(digits) % 4
        groups = ([digits[:head]] if head else []) + [digits[i:i + 4] for i in range(head, len(digits), 4)]
        return "0b" + "_".join(groups)

    def __format__(self, spec):
        return format(self.value, spec) if spec else repr(self)


def _no_operator(symbol):
    def refuse(self, *_):
        raise TypeError(
            f"'{symbol}' doesn't work on the value of a bus: computing is what chips are for. "
            "Use a chip, or int(value) to get a plain Python number."
        )

    return refuse


for _sym, _names in {"+": ("add",), "-": ("sub", "neg"), "*": ("mul",), "/": ("truediv", "floordiv"),
                     "%": ("mod",), "**": ("pow",), "&": ("and",), "|": ("or",), "^": ("xor",),
                     "~": ("invert",), "<<": ("lshift",), ">>": ("rshift",)}.items():
    for _n in _names:
        setattr(Bits, f"__{_n}__", _no_operator(_sym))
        if _n not in ("neg", "invert"):
            setattr(Bits, f"__r{_n}__", _no_operator(_sym))


def _width(annotation) -> int:
    return annotation.width if isinstance(annotation, BusType) else 1


def _is_bit(v) -> bool:
    return isinstance(v, int) and v in (0, 1)


def _has_wire(v) -> bool:
    return isinstance(v, Wire) or (isinstance(v, (list, tuple)) and any(isinstance(x, Wire) for x in v))


def _as_wires(where: str, width: int, v):
    """What gets connected to a pin while recording: a Wire, or a Bus of `width` wires."""

    def bit(x):
        if isinstance(x, Wire):
            return x
        if _is_bit(x):
            return _CONST[x]
        raise TypeError(f"{where}: expected a wire, 0 or 1, got {x!r}")

    if isinstance(v, Bits):
        v = list(v)
    if width == 1:
        if isinstance(v, (list, tuple)):
            raise TypeError(f"{where} is a single bit but got a {len(v)}-bit bus; pick one bit, like x[0]")
        return bit(v)
    if isinstance(v, Wire):
        raise TypeError(f"{where} is {width} bits wide but got a single wire")
    if isinstance(v, int) and not isinstance(v, bool):
        return Bus(_CONST[(v >> i) & 1] for i in range(width))
    if not isinstance(v, (list, tuple)):
        raise TypeError(f"{where}: expected {width} wires, got {v!r}")
    if len(v) != width:
        raise TypeError(f"{where} is {width} bits wide but got {len(v)} bits")
    return Bus(bit(x) for x in v)


def _as_int(where: str, width: int, v) -> int:
    """The value on a pin when simulating; a bus is one number, bit 0 least significant."""
    if isinstance(v, Bits):
        if v.width != width:
            raise TypeError(f"{where} is {width} bit{'s' * (width > 1)} wide but got {v.width} bits")
        return v.value
    if isinstance(v, (list, tuple)):
        if len(v) != width or not all(_is_bit(x) for x in v):
            raise TypeError(f"{where}: expected {width} bits (0s and 1s), got {v!r}")
        return sum(int(x) << i for i, x in enumerate(v))
    if not isinstance(v, int):
        raise TypeError(f"{where}: expected a number, got {v!r}")
    return int(v) & ((1 << width) - 1)


class Outputs:
    """What a multi-output chip returns: `h.sum`, `h["sum"]`, `s, c = h`, `h == {"sum": 1, ...}`.

    Holds Wires while recording a @chip body, ints when simulating.
    """

    __slots__ = ("_values",)

    def __init__(self, values: dict):
        object.__setattr__(self, "_values", dict(values))

    def __getattr__(self, name):
        try:
            return self._values[name]
        except KeyError:
            raise AttributeError(f"no output named {name!r}; outputs are {list(self._values)}") from None

    def __getitem__(self, key):
        return self._values[key] if isinstance(key, str) else list(self._values.values())[key]

    def __iter__(self):
        return iter(self._values.values())

    def __len__(self):
        return len(self._values)

    def __eq__(self, other):
        if isinstance(other, Outputs):
            return self._values == other._values
        if isinstance(other, dict):
            return self._values == other
        if isinstance(other, tuple):
            return tuple(self._values.values()) == other
        return NotImplemented

    def __repr__(self):
        return "(" + ", ".join(f"{k}={v}" for k, v in self._values.items()) + ")"

    def _asdict(self):
        return dict(self._values)


@dataclass
class Part:
    chip: "Chip"
    ins: dict[str, Wire | Bus]
    outs: dict[str, Wire | Bus]


@dataclass
class _Graph:
    parts: list[Part] = field(default_factory=list)


class Chip:
    """A chip: named input pins, named output pins, and a list of parts.

    Calling it with Wires (inside another @chip) records a part.
    Calling it with numbers simulates it; a bus pin takes a number and gives Bits.
    A chip that remembers (it has a DFF somewhere inside) can't be called like that:
    make a simulation with `.sim()` and move it forward with `.step(...)`.
    """

    def __init__(self, name, inputs, outputs, parts=(), kind=None, in_wires=None, out_wires=None, widths=None):
        self.name = name
        self.inputs: list[str] = list(inputs)
        self.outputs: list[str] = list(outputs)
        self.parts: list[Part] = list(parts)
        self.kind = kind  # "nand" or "dff" for the two primitives, None for everything else
        self.in_wires: dict[str, Wire | Bus] = in_wires or {}
        self.out_wires: dict[str, Wire | Bus] = out_wires or {}
        self.widths: dict[str, int] = {n: 1 for n in self.inputs + self.outputs} | (widths or {})
        self.fast_fn = None  # a plain-Python version of the chip, see fast_version
        self._programs = {}  # simulator setting -> Program
        self._counts = None
        self._comb = None

    @property
    def is_primitive(self):
        return self.kind is not None

    @property
    def is_sequential(self) -> bool:
        """Does it remember anything, i.e. is there a DFF somewhere inside?"""
        return self.dff_count() > 0

    def _pin(self, n):
        return n if self.widths[n] == 1 else f"{n}[{self.widths[n]}]"

    def __repr__(self):
        return f"<chip {self.name}({', '.join(map(self._pin, self.inputs))}) -> {', '.join(map(self._pin, self.outputs))}>"

    # -- calling -------------------------------------------------------------
    def _bind(self, args, kwargs):
        if len(args) > len(self.inputs):
            raise TypeError(f"{self.name} takes {len(self.inputs)} inputs")
        unknown = set(kwargs) - set(self.inputs)
        if unknown:
            raise TypeError(f"{self.name} has no inputs named {sorted(unknown)}; inputs are {self.inputs}")
        bound = dict(zip(self.inputs, args)) | kwargs
        missing = set(self.inputs) - set(bound)
        if missing:
            raise TypeError(f"{self.name} missing inputs: {sorted(missing)}")
        return bound

    def __call__(self, *args, **kwargs):
        bound = self._bind(args, kwargs)
        if any(_has_wire(v) for v in bound.values()):
            if not _recording:
                raise RuntimeError("Wires can only be used inside a @chip body")
            bound = {n: _as_wires(f"{self.name}.{n}", self.widths[n], v) for n, v in bound.items()}
            outs = {o: _new_wires(None, self.widths[o]) for o in self.outputs}
            _recording[-1].parts.append(Part(self, bound, outs))
            value = self._value(outs)
        else:
            if self.is_sequential:
                raise TypeError(
                    f"{self.name} remembers things, so its answer depends on what happened before and it "
                    f"can't be called like a function. Make a simulation and step it:\n"
                    f"    s = {self.name}.sim()\n    s.step({', '.join(f'{n}=...' for n in self.inputs)})"
                )
            bound = self._ints(bound)
            value = self._value(self._show(self.simulate(**bound)))
            bound = self._show(bound)
        for listener in _call_listeners:
            listener(self.name, bound, value)
        return value

    def _ints(self, values):
        return {n: _as_int(f"{self.name}.{n}", self.widths[n], v) for n, v in values.items()}

    def _show(self, values):
        """Pin values as handed to the user: 0/1 for a bit, Bits for a bus."""
        return {n: v if self.widths[n] == 1 else Bits(v, self.widths[n]) for n, v in values.items()}

    def _value(self, outs):
        """One output comes back bare, several as an Outputs."""
        return outs[self.outputs[0]] if len(self.outputs) == 1 else Outputs(outs)

    # -- simulation ----------------------------------------------------------
    @property
    def program(self):
        """The chip flattened to Nands and DFFs, in an order that can be run top to bottom.
        Parts that have a fast version (and are big enough) stay whole and run fast."""
        from .engine import program_for

        return program_for(self)

    def simulate(self, **values) -> dict[str, int]:
        """Plain numbers in, plain numbers out. Only for chips that don't remember."""
        prog = self.program
        v = prog.fresh()
        prog.set_inputs(v, values)
        prog.settle(v)
        return prog.outputs(v)

    def sim(self) -> "Sim":
        """A running copy of this chip, with its own memory. Move it forward with .step()."""
        from .engine import Sim

        return Sim(self)

    def trace(self, steps):
        """Run a fresh simulation, one clock cycle per item of `steps` (each a dict of the
        inputs that change that cycle), and return a table of what came out."""
        from .table import Trace

        sim, rows = self.sim(), []
        for inputs in steps:
            sim._step(inputs)
            rows.append({"time": sim.time} | sim.inputs | sim._outs())
        return Trace(self, rows)

    # -- inspection ----------------------------------------------------------
    def _count(self):
        if self._counts is None:
            if self.is_primitive:
                self._counts = (int(self.kind == "nand"), int(self.kind == "dff"))
            else:
                each = [p.chip._count() for p in self.parts]
                self._counts = (sum(c[0] for c in each), sum(c[1] for c in each))
        return self._counts

    def nand_count(self) -> int:
        return self._count()[0]

    def dff_count(self) -> int:
        return self._count()[1]

    @property
    def input_bits(self) -> int:
        return sum(self.widths[n] for n in self.inputs)

    def truth_table(self):
        from .table import TruthTable

        if self.is_sequential:
            raise ValueError(
                f"{self.name} remembers things, so one row per input isn't enough to describe it. "
                f"Use {self.name}.trace([...]) to see what it does over time."
            )
        if self.input_bits > MAX_TABLE_BITS:
            raise ValueError(
                f"{self.name} has {self.input_bits} input bits, so {2**self.input_bits:,} rows: "
                "too many for a truth table. Check it against a formula instead."
            )
        rows = []
        for values in itertools.product(*(range(2 ** self.widths[n]) for n in self.inputs)):
            ins = dict(zip(self.inputs, values))
            rows.append(ins | self.simulate(**ins))
        return TruthTable(self, rows)

    def _repr_html_(self):
        if self.is_sequential or self.input_bits > MAX_TABLE_BITS:
            from html import escape

            return f"<code>{escape(repr(self))}</code>"
        return self.truth_table()._repr_html_()


def _new_wires(name, width):
    """Wires that already have a driver: the inputs of a chip, the outputs of a part."""

    def wire(n):
        w = Wire(n)
        w.fixed = True
        return w

    if width == 1:
        return wire(name)
    return Bus(wire(f"{name}[{i}]" if name else None) for i in range(width))


def _bit_wires(w):
    return [w] if isinstance(w, Wire) else list(w)


def chip(fn) -> Chip:
    """Turn a function over wires into a Chip by running it once and recording."""
    try:
        sig = inspect.signature(fn, eval_str=True)
    except Exception:
        sig = inspect.signature(fn)
    inputs = list(sig.parameters)
    widths = {n: _width(p.annotation) for n, p in sig.parameters.items()}
    ret = sig.return_annotation
    out_types = ret if isinstance(ret, dict) else {"out": ret}
    outputs = list(out_types)
    clash = set(inputs) & set(outputs)
    if clash:
        raise TypeError(f"{fn.__name__}: {sorted(clash)} used as both an input and an output name")
    widths |= {n: _width(t) for n, t in out_types.items()}

    in_wires = {n: _new_wires(n, widths[n]) for n in inputs}
    _recording.append(_Graph())
    try:
        result = fn(**in_wires)
    finally:
        graph = _recording.pop()

    if isinstance(result, Outputs):
        result = result._asdict()
    if not isinstance(result, dict):
        result = {"out": result}
    if set(result) != set(outputs):
        raise TypeError(f"{fn.__name__} returned {sorted(result)}, expected {outputs}")
    out_wires = {n: _as_wires(f"{fn.__name__} output {n}", widths[n], result[n]) for n in outputs}

    # wires the body made itself with Wire(): each needs a driver, and the loops they close
    # have to be checked
    used = [w for p in graph.parts for ws in p.ins.values() for w in _bit_wires(ws)]
    used += [w for ws in out_wires.values() for w in _bit_wires(ws)]
    made = [w for w in used if not w.fixed and w.const is None]
    for w in made:
        if _resolve(w).fixed or _resolve(w).const is not None:
            continue
        raise TypeError(
            f"{fn.__name__}: a wire made with Wire() is used but nothing drives it. "
            "Connect it with .drive(...) before the end of the chip."
        )
    made_chip = Chip(fn.__name__, inputs, outputs, graph.parts, in_wires=in_wires, out_wires=out_wires, widths=widths)
    if made:
        made_chip.program  # flattening finds any loop that doesn't pass through a DFF
    return made_chip


Nand = Chip("Nand", ["a", "b"], ["out"], kind="nand")

# The one chip that remembers: its output is whatever its input was at the last clock tick.
DFF = Chip("DFF", ["x"], ["out"], kind="dff")
