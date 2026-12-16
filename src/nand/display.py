"""Seven-segment displays, from 09_display.py: the chips that light them, and a widget
that draws them.

One digit has seven bars, a to g, and a dot. Each is one light, so one digit is 8 bits:

     aaa
    f   b
    f   b          bit 0 is a, bit 1 is b, ... bit 6 is g, bit 7 is the dot
     ggg
    e   c
    e   c
     ddd  .
"""

from pathlib import Path

import anywidget
import traitlets

from .core import Bit, Bus, chip
from .gates import And, DMux16Way, Not, Register, any_of

BARS = "abcdefg"
DOT = 1 << 7

# which bars are lit for each of the sixteen hexadecimal digits
SHAPES = {
    0x0: "abcdef", 0x1: "bc", 0x2: "abdeg", 0x3: "abcdg",
    0x4: "bcfg", 0x5: "acdfg", 0x6: "acdefg", 0x7: "abc",
    0x8: "abcdefg", 0x9: "abcdfg", 0xA: "abcefg", 0xB: "cdefg",
    0xC: "adef", 0xD: "bcdeg", 0xE: "adefg", 0xF: "aefg",
}
SYMBOLS = "0123456789AbCdEF"  # what each shape looks like, as a letter


def pattern(bars):
    """A string of bar names -> the 8-bit number that lights them."""
    return sum(1 << BARS.index(b) for b in bars)


PATTERNS = {digit: pattern(bars) for digit, bars in SHAPES.items()}


def bars_of(p):
    """The other way: 8-bit number -> the names of the lit bars ("dp" for the dot)."""
    return "".join(b for i, b in enumerate(BARS) if p >> i & 1) + (" dp" if p & DOT else "")


# -- the chips ----------------------------------------------------------------


def all_of(wires):
    """And together any number of wires. Used while building a chip."""
    wires = list(wires)
    while len(wires) > 1:
        pairs = [And(a, b) for a, b in zip(wires[::2], wires[1::2])]
        wires = pairs + wires[len(pairs) * 2:]
    return wires[0]


def bar_chip(bar):
    """The chip for one bar: lit unless the digit is one of the few where it is dark."""
    dark = [d for d, bars in SHAPES.items() if bar not in bars]

    @chip
    def Bar(x: Bus[16]) -> Bit:
        return Not(any_of(x[d] for d in dark))

    Bar.name = f"Bar_{bar}"
    return Bar


BAR_CHIPS = {bar: bar_chip(bar) for bar in BARS}


@chip
def HexDecoder(x: Bus[4]) -> {"a": Bit, "b": Bit, "c": Bit, "d": Bit, "e": Bit, "f": Bit, "g": Bit}:
    digit = DMux16Way(1, x)
    return {bar: BAR_CHIPS[bar](digit) for bar in BARS}


def _digit(x):
    h = HexDecoder(x)
    return [h.a, h.b, h.c, h.d, h.e, h.f, h.g, 0]  # the dot stays dark


@chip
def FourDigits(x: Bus[16]) -> {"d3": Bus[8], "d2": Bus[8], "d1": Bus[8], "d0": Bus[8]}:
    return {"d3": _digit(x[12:]), "d2": _digit(x[8:12]), "d1": _digit(x[4:8]), "d0": _digit(x[:4])}


def segments(word):
    """A 16-bit number -> four 8-bit bar patterns, leftmost digit first, computed by the
    FourDigits chip gate by gate."""
    out = FourDigits(word & 0xFFFF)
    return [int(v) for v in out]


SCREEN = 4095  # the RAM address wired to the display


@chip
def IsScreen(address: Bus[12]) -> Bit:
    return all_of(address)  # 1 only for address 4095, where all twelve bits are 1


@chip
def Screen(x: Bus[16], address: Bus[12], write: Bit) -> {"d3": Bus[8], "d2": Bus[8], "d1": Bus[8], "d0": Bus[8]}:
    shown = Register(x, And(write, IsScreen(address)))
    return FourDigits(shown)


def screen_frames(program, ram=(), ticks=400):
    """Run a program on the CPU chip with a Screen listening to its RAM wires.
    Returns (frames, values): the four bar patterns after every tick (tick 0 first), and
    the number the screen holds."""
    from .machine import Computer

    c = Computer(program, ram)
    screen = Screen.sim()
    frames, values = [[int(v) for v in screen.outputs]], [0]
    for _ in range(ticks):
        if c.halted:
            break
        cpu = c.cpu
        cpu.peek(instruction=c.rom[c.pc])
        out = cpu.peek(in_ram=c.ram[int(cpu.address)])
        screen.step(x=out.out_ram, address=out.address, write=out.write_ram)
        c.tick()
        frames.append([int(v) for v in screen.outputs])
        values.append(c.ram[SCREEN])
    return frames, values


# -- the widget ----------------------------------------------------------------


class SevenSegment(anywidget.AnyWidget):
    """One or more seven-segment digits, drawn like a real LED display.

        SevenSegment([0b0111_1111])                 # one digit showing 8
        SevenSegment(1, editable=True, bits=True)   # click bars or bits to light them
        SevenSegment(4, switches=16, decoder=segments)
        SevenSegment(4, frames=[...], frame_labels=[...])   # with a play button

    `digits` holds the patterns, leftmost digit first; bit 0 is bar a, bit 7 the dot.
    With `switches`, a row of that many clickable bits sits above the digits; they set
    `word`, and `decoder(word)` gives the patterns.
    """

    _esm = Path(__file__).with_name("display.js")
    _css = Path(__file__).with_name("display.css")

    digits = traitlets.List(traitlets.Int()).tag(sync=True)
    editable = traitlets.Bool(False).tag(sync=True)
    bits = traitlets.Bool(False).tag(sync=True)  # show each digit's 8 bits under it
    letters = traitlets.Bool(False).tag(sync=True)  # write a..g on the bars
    labels = traitlets.List(traitlets.Unicode()).tag(sync=True)  # one under each digit
    caption = traitlets.Unicode("").tag(sync=True)
    scale = traitlets.Float(1.0).tag(sync=True)
    switches = traitlets.Int(0).tag(sync=True)
    word = traitlets.Int(0).tag(sync=True)
    frames = traitlets.List().tag(sync=True)
    frame_labels = traitlets.List(traitlets.Unicode()).tag(sync=True)
    frame = traitlets.Int(0).tag(sync=True)

    def __init__(self, digits=1, decoder=None, caption=None, **kw):
        if isinstance(digits, int):
            digits = [0] * digits
        super().__init__(digits=list(digits), **kw)
        self._decoder = decoder
        self._caption = caption
        if decoder is not None:
            self._decode(None)
        elif self.frames:
            self.digits = list(self.frames[0])

    @traitlets.observe("word")
    def _decode(self, change):
        if getattr(self, "_decoder", None) is None:
            return
        with self.hold_sync():
            self.digits = list(self._decoder(self.word))
            if getattr(self, "_caption", None) is not None:
                self.caption = self._caption(self.word)
