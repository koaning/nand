"""Seven-segment displays: the decoder chips, the screen on the computer, and the widget."""

from nand.assembler import assemble
from nand.display import (
    BARS, PATTERNS, SCREEN, SHAPES, FourDigits, HexDecoder, Screen, SevenSegment, bars_of, pattern,
    screen_frames, segments,
)

COUNT = """
screen = 4095
        SET 1
        STORE one
loop:   LOAD count
        ADD one
        STORE count
        STORE screen
        JUMP loop
"""


def test_patterns():
    assert pattern("abcdefg") == 0x7F and bars_of(0x7F) == "abcdefg"
    assert bars_of(pattern("bc") | 0x80) == "bc dp"
    assert len(set(PATTERNS.values())) == 16  # every digit looks different


def test_hex_decoder_matches_the_shapes():
    for digit, bars in SHAPES.items():
        out = HexDecoder(digit)
        assert "".join(b for b in BARS if out[b]) == bars, hex(digit)


def test_four_digits():
    assert segments(0x2A3F) == [PATTERNS[2], PATTERNS[0xA], PATTERNS[3], PATTERNS[0xF]]
    for word in [0, 0xFFFF, 0x1234, 0xBEEF]:
        out = FourDigits(word)
        assert [int(v) for v in out] == [PATTERNS[word >> s & 0xF] for s in (12, 8, 4, 0)]


def test_screen_only_listens_to_its_address():
    s = Screen.sim()
    s.step(x=0x1234, address=SCREEN - 1, write=1)
    assert segments(0) == [int(v) for v in s.outputs]
    s.step(x=0x1234, address=SCREEN, write=0)
    assert segments(0) == [int(v) for v in s.outputs]
    s.step(x=0x1234, address=SCREEN, write=1)
    assert segments(0x1234) == [int(v) for v in s.outputs]
    s.step(x=0x9999, address=SCREEN, write=0)
    assert segments(0x1234) == [int(v) for v in s.outputs]


def test_counting_program_drives_the_screen():
    frames, values = screen_frames(assemble(COUNT), ticks=60)
    assert values[-1] == 11  # 2 setup ticks, then 5 ticks per count
    assert all(f == segments(v) for f, v in zip(frames, values))


def test_widget():
    w = SevenSegment(4, decoder=segments, switches=16, caption=lambda v: f"{v}")
    w.word = 0x00FF
    assert w.digits == segments(0x00FF) and w.caption == "255"
    one = SevenSegment([PATTERNS[8]], editable=True, bits=True)
    assert one.digits == [0x7F]
    played = SevenSegment(4, frames=[segments(1), segments(2)])
    assert played.digits == segments(1)
