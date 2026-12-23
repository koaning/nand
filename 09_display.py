# /// script
# requires-python = ">=3.10,<3.15"
#
# [tool.marimo-studio]
# default = "play"
#
# [tool.marimo-studio.cells]
# cell-2 = {ref = "cell:v1:2dfaae0ca03839b614fddfaf857e466692d7be8d65ce6f509acb72859a03cea9:8a87ece050a82f6696ea73a96caefc9a22fe3b8f3c1737399dd945b46efaae11:0"}
# cell-3 = {ref = "cell:v1:1903de0f92c315f1ed2492d45d2dabb2bdd6e20231806e5e2b83081c0c196ba9:e8405e7992d4e6a43ee6658305df29deb1a14aecbe8a8dc026796164fd5fd563:0"}
# cell-5 = {ref = "cell:v1:0813bf1b286e52226b658088a7061fa3ade469b24fa4aa1150ec7bb8d9e4b59d:b6b33d5b9f8c860c3b05f0fc9d70013509dd367f630f2a2a9117240af662b24a:0"}
# cell-6 = {ref = "cell:v1:9cb64ee33516cd52ebd4756519c4bb77a8aa253fb2f946a04ce8a20d9b94dfdc:cf1c77982c6d18fb587499db07c6701ba1a5f7f76545848514faddd036a5afb4:0"}
# cell-8 = {ref = "cell:v1:44feb25591eeff6da08cffc3194a657fda11518c79091f0d7cdc8e9907663929:44feb25591eeff6da08cffc3194a657fda11518c79091f0d7cdc8e9907663929:0"}
# cell-9 = {ref = "cell:v1:6e26d15943107f1ed636192f99e09e5f02d3d4977ca28ecd05cb20edaaa56952:77fcd1b8b5d561bab41749f1264082d2d56b392381f071e07283cb5294b13dea:0"}
# cell-11 = {ref = "cell:v1:4e4c5c3343eca70492962fdaa6bafb0d92b7d7ce27b66b88da88c34b2ffb6122:a4f1be132dd6618340dadd94340d5a360dc88e0c51240427c2ebd6cc6c1d4443:0"}
# cell-12 = {ref = "cell:v1:011a3b77996c0a0d5e2b5f4700fdfd8c297c1058b90016a625c164a82bb74509:eeeaf82c259ea1d751537789034bbfb80f99179d26c08cbc41c4e49aa83e9b64:0"}
# cell-14 = {ref = "cell:v1:8b565eb91a72485bd7a5a661a00a89a57b00524e05ce61da9e76b62e467500e7:441e6c4db3d661e44aa99e09ba684f42d985214b5d68d4344d8646e2b84dffb6:0"}
# cell-16 = {ref = "cell:v1:7a7e4d126e0ca149a077f53d3a428ee09f885957e3d734e7e1071ffd5fb63627:7a7e4d126e0ca149a077f53d3a428ee09f885957e3d734e7e1071ffd5fb63627:0"}
# cell-17 = {ref = "cell:v1:2d404354c21467212b6e3ea7141c145228f661b41bac7427b26f343748e76cde:2d404354c21467212b6e3ea7141c145228f661b41bac7427b26f343748e76cde:0"}
# cell-18 = {ref = "cell:v1:1d26e5d60f80e905400292303fd7998f9ab59b3da2e6b45775042708e72ff95a:1590ceab5b16f91e24c0ea3f20de0fbffa00a84b26073cd58720dec867561fc3:0"}
# cell-21 = {ref = "cell:v1:52d609af575da21386f4607667351886279a4c5c6c398e8a011f20168edd1d70:9c0302776a607daa8a6f9fccda781bd68df32ce86894d69ddb2983c98112c9c5:0"}
# cell-22 = {ref = "cell:v1:037267ba252e03d4acd8dfeb9d243e0a6f4939b62500722f28b5ea61297fea15:be196eb294c9a5c88146e6849e7b20bf684745fc01c9faa5fe995895dcc7ba61:0"}
# cell-27 = {ref = "cell:v1:a44efced931c6204b408fd19ba537a6c6c7c2cad9e04b866ea56656e51895d31:dfb14fe9f0eac01bfd09142c768f98ad0aa87d2b4adda8fd2f4b906ab20314bf:0"}
# cell-28 = {ref = "cell:v1:e5bf9862d81937bf082f956b012729972ed6ef7df098d94e492e0ee69e33efd6:04f44a5802b581a19301c84e05a2509d65282c4197a24f90bb7d439021067ca6:0"}
# cell-30 = {ref = "cell:v1:7ef038b46204f1b300d19ed593c5e7607502ab9113ce713b69611bf64e2a7387:194b15560046d2f9b328d9db8faccb9ddd10fa7e36c1d4769e9dee25570fd5f7:0"}
# cell-32 = {ref = "cell:v1:433a9198db39b26384f1c5eda297bfee2866df2d3e62ad1f2b13471538fc32dc:8a15f59ffdc3a7b657f678650674c648e547408d7fc90f681388c74ac278ac97:0"}
# cell-36 = {ref = "cell:v1:343416103f720e3bb79a56f8f2e927b69f46ada30a25b6e6b564188090227dae:8744f1f99c6c11324c2e8ae95fcc7e81e0afddfaf9cac7c27c3b57db5b94533a:0"}
# cell-37 = {ref = "cell:v1:1815aaca16f452b0aee1483bad70e2a791494deeb6885b8347d24bbce2539579:70751660b98d9bd31e9f5b19f0562ba79a2c88e85ffb9553dcf5220c8e9bb867:0"}
# ///

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")


@app.cell
def _():
    from html import escape

    import marimo as mo
    from nand import Bit, Bus, ChipView, checks, chip
    from nand.assembler import AssemblyError, assemble
    from nand.display import SevenSegment
    from nand.gates import And, DMux16Way, Not, Register, any_of
    from nand.machine import PROGRAMS, Computer, decode, signed

    return (
        And,
        AssemblyError,
        Bit,
        Bus,
        ChipView,
        Computer,
        DMux16Way,
        Not,
        PROGRAMS,
        Register,
        SevenSegment,
        any_of,
        assemble,
        checks,
        chip,
        decode,
        escape,
        mo,
        signed,
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # Seeing numbers

    Every number in the last few notebooks was read out of a register by Python and
    printed. A computer on its own has no screen: whatever it computes stays inside, as
    bits in its registers. This notebook gives it something to show numbers with: the
    **seven-segment display**, the kind of digit made of seven little bars that you find
    on alarm clocks, microwave ovens and pocket calculators.

    The plan: light up one digit by hand; build a chip that turns 4 bits into a digit;
    show a whole 16-bit register on four digits; watch registers change while a program
    runs; and finally let a program write to the display itself.
    """)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## One digit, seven bars

    A digit is seven bars, and each bar is a separate light that is either on or off. The
    bars are named with letters: **a** is the top bar, then going round clockwise **b**
    (top right), **c** (bottom right), **d** (bottom), **e** (bottom left), **f** (top
    left), and **g** is the bar in the middle. Most displays have one more light, a dot
    after the digit, called **dp** (decimal point: the dot in a number like 2.5).

    That makes eight lights, each on or off, so eight bits say exactly what a digit shows.
    Bit 0 is bar a, bit 1 is bar b, and so on up to bit 6 for bar g, and bit 7 for the
    dot. Those eight bits, read as one number, are the digit's **pattern**.

    Click the bars, or the bits under them, to switch lights on and off.
    """)


@app.cell
def _(SevenSegment, mo):
    one_digit = mo.ui.anywidget(SevenSegment([0b0111_1111], editable=True, bits=True, letters=True, scale=1.6))
    return (one_digit,)


@app.cell
def _(SHAPES, SYMBOLS, mo, one_digit, pattern):
    def describe(p):
        lit = "".join(b for i, b in enumerate("abcdefg") if p >> i & 1) + (" and the dot" if p & 0x80 else "")
        looks = next((SYMBOLS[d] for d, bars in SHAPES.items() if pattern(bars) == p & 0x7F), None)
        return mo.vstack([
            mo.md(f"**pattern** `{p >> 4 & 0xF:04b} {p & 0xF:04b}`, the number **{p}**"),
            mo.md(f"lit: {lit or 'nothing'}"),
            mo.md(f"It shows **{looks}**." if looks else "That isn't one of the sixteen shapes below."),
            mo.md("Try: only b and c is a 1. Add a, g and d and it becomes a 3."),
        ], gap=0.4)

    mo.hstack([one_digit, describe(one_digit.value["digits"][0])], justify="start", gap=3, align="center")
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Sixteen shapes for four bits

    Eight bits make 256 patterns, and most of them look like nothing. A few look like the
    digits 0 to 9.

    Four bits can be written in sixteen ways, from `0000` to `1111`: the numbers 0 to 15.
    To show any four bits as one digit we need a shape for each of the sixteen, so after 9
    come six letters: **A, b, C, d, E, F**, standing for 10 to 15. Two are lowercase
    because a capital B would look exactly like 8 on these bars, and a capital D like 0.

    Here are the sixteen shapes, with the four bits and the number each one stands for:
    """)


@app.cell
def _():
    # which bars are lit for each of the sixteen digits
    SHAPES = {
        0x0: "abcdef", 0x1: "bc", 0x2: "abdeg", 0x3: "abcdg",
        0x4: "bcfg", 0x5: "acdfg", 0x6: "acdefg", 0x7: "abc",
        0x8: "abcdefg", 0x9: "abcdfg", 0xA: "abcefg", 0xB: "cdefg",
        0xC: "adef", 0xD: "bcdeg", 0xE: "adefg", 0xF: "aefg",
    }
    SYMBOLS = "0123456789AbCdEF"

    def pattern(bars):
        """A string of bar names -> the 8-bit number that lights them."""
        return sum(1 << "abcdefg".index(b) for b in bars)

    return SHAPES, SYMBOLS, pattern


@app.cell
def _(SHAPES, SevenSegment, mo, pattern):
    mo.ui.anywidget(
        SevenSegment([pattern(bars) for bars in SHAPES.values()], scale=0.45,
                     labels=[f"{d:04b}\n{d}" for d in SHAPES])
    )
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Hexadecimal

    Writing numbers with these sixteen symbols, 0 to 9 and then A to F for ten to fifteen,
    is called **hexadecimal**, or **hex** for short. The name means "six and ten": six
    letters plus ten digits.

    Counting in hex goes 0, 1, …, 9, A, B, C, D, E, F, and then 10. Ordinary numbers,
    which use ten symbols, work the same way: when a place runs out of symbols it goes
    back to 0 and the place to its left goes up by one. Only here a place runs out after
    sixteen symbols instead of ten. So hex `10` means sixteen, and each place is worth
    sixteen times the place to its right: 1, 16, 256, 4096.

    Why bother? Because every hex symbol stands for exactly four bits. A 16-bit register
    is four groups of four bits, so it is exactly four hex symbols, and each symbol can be
    read off its own group without looking at the rest. An ordinary number doesn't line up
    like that: you can't tell from "42" what its last four bits are.

    Python writes hex with `0x` in front: `0x2A` is 42, and the `0xFFFF` in earlier
    notebooks is the 16-bit number with every bit 1. Type a number to see it split up:
    """)


@app.cell
def _(mo):
    hex_number = mo.ui.number(start=0, stop=65535, step=1, value=42, label="number")
    return (hex_number,)


@app.cell
def _(SYMBOLS, hex_number, mo):
    def split_up(n):
        groups = [n >> s & 0xF for s in (12, 8, 4, 0)]
        cells = " | ".join(f"`{g:04b}`" for g in groups)
        symbols = " | ".join(f"**{SYMBOLS[g]}**" for g in groups)
        worth = " | ".join(f"× {w}" for w in (4096, 256, 16, 1))
        total = " + ".join(f"{g}×{w}" for g, w in zip(groups, (4096, 256, 16, 1)))
        return mo.md(
            f"| | bits 15–12 | bits 11–8 | bits 7–4 | bits 3–0 |\n|---|:-:|:-:|:-:|:-:|\n"
            f"| the bits | {cells} |\n| hex symbol | {symbols} |\n| place worth | {worth} |\n\n"
            f"{total} = **{n}**, written `0x{n:04X}`"
        )

    mo.hstack([hex_number, split_up(hex_number.value or 0)], justify="start", gap=2, align="start")
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## The decoder: 4 bits in, 7 bars out

    Now a chip that does the lighting: four bits go in, and one wire per bar comes out,
    1 where the bar should be lit. A chip that turns a code into one signal per thing to
    switch on is called a **decoder**, like the one in the CPU that turns an instruction's
    code into control bits. This one is built the same way, in two steps.

    **Step 1: one wire per digit.** `DMux16Way` from the CPU notebook turns 4 bits into 16
    wires, where only the wire for this number is 1.

    **Step 2: one small chip per bar.** Each bar looks at those 16 wires. Bar a is lit for
    twelve digits and dark for only four: 1, 4, b and d. So it is simpler to `Or` together
    the four wires where it is dark, which gives 1 exactly when bar a should be off, and
    then flip that with `Not`. Every bar is dark for between four and six of the digits,
    so every bar is done this way. `any_of`, also from the CPU notebook, is the helper
    that `Or`s any number of wires.

    `bar_chip` is an ordinary Python function that makes the chip for one bar while the
    decoder is being built, like `split` inside `DMux8Way`. It looks up the dark digits in
    `SHAPES`, so the table and the chip can't disagree.
    """)


@app.cell
def _(Bit, Bus, DMux16Way, Not, SHAPES, any_of, chip):
    def bar_chip(bar):
        dark = [digit for digit, bars in SHAPES.items() if bar not in bars]

        @chip
        def Bar(x: Bus[16]) -> Bit:
            return Not(any_of(x[d] for d in dark))

        Bar.name = f"Bar_{bar}"
        return Bar

    BAR_CHIPS = {bar: bar_chip(bar) for bar in "abcdefg"}

    @chip
    def HexDecoder(x: Bus[4]) -> {"a": Bit, "b": Bit, "c": Bit, "d": Bit, "e": Bit, "f": Bit, "g": Bit}:
        digit = DMux16Way(1, x)
        return {bar: BAR_CHIPS[bar](digit) for bar in "abcdefg"}

    return (HexDecoder,)


@app.cell(hide_code=True)
def _(HexDecoder, mo):
    mo.md(f"""
    `HexDecoder` is **{HexDecoder.nand_count()}** `Nand`s. Click a row of its table, or
    type a number from 0 to 15 into `x`; the digit on the right is lit by the chip's seven
    outputs. Click `Bar_a` to see the four dark digits' wires going into its `Or`s.
    """)
    return


@app.cell(expand_output=True)
def _(ChipView, HexDecoder, mo):
    decoder_view = mo.ui.anywidget(ChipView(HexDecoder, values={"x": 0x2}))
    return (decoder_view,)


@app.cell
def _(HexDecoder, SevenSegment, decoder_view, mo):
    def lit_by_decoder(x):
        out = HexDecoder(x)
        p = sum(out[bar] << i for i, bar in enumerate("abcdefg"))
        return mo.ui.anywidget(SevenSegment([p], scale=1.2, labels=[f"x = {x}"]))

    mo.hstack(
        [decoder_view, lit_by_decoder(int(decoder_view.value["values"].get("x", 0)) & 0xF)],
        justify="start", gap=1.5, align="start", wrap=True,
    )
    return


@app.cell
def _(HexDecoder, SHAPES, SYMBOLS, checks):
    with checks("the decoder against the sixteen shapes") as check_decoder:
        for _digit, _bars in SHAPES.items():
            _out = HexDecoder(_digit)
            check_decoder("".join(b for b in "abcdefg" if _out[b]) == _bars, SYMBOLS[_digit])
    check_decoder
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## A whole register on four digits

    A register holds 16 bits, which is four groups of four, which is four hex digits. So
    four decoders show a whole register: bits 12 to 15 go to the leftmost digit, bits 0
    to 3 to the rightmost. Each digit gets eight wires, the seven bars and a dot that
    stays dark (a constant 0).
    """)


@app.cell
def _(Bus, HexDecoder, chip):
    def digit_wires(x):
        out = HexDecoder(x)
        return [out.a, out.b, out.c, out.d, out.e, out.f, out.g, 0]

    @chip
    def FourDigits(x: Bus[16]) -> {"d3": Bus[8], "d2": Bus[8], "d1": Bus[8], "d0": Bus[8]}:
        return {"d3": digit_wires(x[12:]), "d2": digit_wires(x[8:12]),
                "d1": digit_wires(x[4:8]), "d0": digit_wires(x[:4])}

    def segments(word):
        """A 16-bit number -> four patterns, leftmost digit first, worked out by the gates."""
        return [int(p) for p in FourDigits(word & 0xFFFF)]

    return FourDigits, segments


@app.cell
def _(SevenSegment, mo, segments, signed):
    register_display = mo.ui.anywidget(SevenSegment(
        4, switches=16, decoder=segments, word=0x2A, scale=1.05,
        caption=lambda w: f"{w} as a whole number" + (f"\n{signed(w)} read as one that can be negative" if w >= 0x8000 else ""),
    ))
    return (register_display,)


@app.cell(hide_code=True)
def _(FourDigits, mo, register_display):
    mo.hstack([
        register_display,
        mo.vstack([
            mo.md(f"""
            The orange row is the register's 16 bits: click one to flip it. Every click runs
            `FourDigits`, all **{FourDigits.nand_count()}** `Nand`s of it, and the digits
            show what its outputs say.
            """),
            mo.md("""
            - Flip only bits 0 to 3: only the rightmost digit changes.
            - Turn all four bits of a group on: that digit becomes F.
            - Turn on bit 15: the number is now negative when read the way the ALU notebook
              reads it, but the display doesn't know or care. It shows bits.
            """),
        ], gap=0.5),
    ], widths=[1, 1], gap=2.5, align="start")
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Watching a program's registers

    With a display we can look inside the computer while it runs. Below, a program from
    the instructions notebook runs on the CPU chip from the CPU notebook, gate by gate.
    The slider picks a tick; the dropdowns pick a program and which register the display
    shows: the accumulator, the PC (the number of the instruction that runs next), or one
    of the RAM registers the program uses.

    In "add up a list", watch the pointer in `RAM[50]`. It starts at 200, which is
    `0x00C8`, and then counts `C9`, `CA`, `Cb`, …
    """)


@app.cell
def _(PROGRAMS):
    _numbers = [3, 1, 4, 1, 5, 9, 2, 6, 5, 3]
    RUNS = {
        "add up a list": (PROGRAMS["sum_list"], [0] * 200 + _numbers,
                          {"RAM[50], the pointer": 50, "RAM[51], the total": 51, "RAM[52], numbers left": 52}),
        "add up 1 to n, with n = 20": (PROGRAMS["total_to_n"], [20],
                                       {"RAM[0], n": 0, "RAM[1], the total": 1}),
        "the larger of two": (PROGRAMS["larger"], [700, 1234],
                              {"RAM[0]": 0, "RAM[1]": 1, "RAM[2], the larger": 2}),
    }
    return (RUNS,)


@app.cell
def _(RUNS, mo):
    run_pick = mo.ui.dropdown(list(RUNS), value="add up a list", label="program")
    return (run_pick,)


@app.cell
def _(Computer, RUNS, mo, run_pick):
    def record(program, ram, watch, limit=400):
        """The registers after every tick, starting before the first."""
        c = Computer(program, ram)
        shots = []
        while True:
            shots.append({"accumulator": c.acc, "PC": c.pc} | {n: c.ram[a] for n, a in watch.items()})
            if c.halted or len(shots) > limit:
                return c, shots
            c.tick()

    watched_program, _ram, _watch = RUNS[run_pick.value]
    watched_computer, watched_shots = record(watched_program, _ram, _watch)
    register_pick = mo.ui.dropdown(list(watched_shots[0]), value="accumulator", label="show")
    watch_tick = mo.ui.slider(0, len(watched_shots) - 1, value=0, label="tick", show_value=True, full_width=True)
    return register_pick, watch_tick, watched_computer, watched_program, watched_shots


@app.cell
def _(escape, mo):
    def listing(lines, current=None, height=16):
        """Lines of text, with the line at position `current` marked."""
        out = []
        for i, line in enumerate(lines):
            style = "background:#fde68a;" if i == current else ""
            out.append(f"<span style='{style}'>{'▶' if i == current else ' '} {escape(line)}</span>")
        return mo.Html(f"<pre style='overflow:auto;max-height:{height}em;margin:0;font-size:13px;"
                       f"line-height:1.45'>" + "\n".join(out) + "</pre>")

    return (listing,)


@app.cell
def _(
    SevenSegment,
    decode,
    listing,
    mo,
    register_pick,
    run_pick,
    segments,
    watch_tick,
    watched_computer,
    watched_program,
    watched_shots,
):
    def watch_view():
        shot = watched_shots[watch_tick.value]
        value = shot[register_pick.value]
        lines = []
        for k in range(len(watched_program)):
            name, a = decode(watched_computer.rom[k])
            lines.append(f"{k:>2}  {name} {a}")
        table = "| register | value | hex |\n|:--|--:|--:|\n" + "\n".join(
            f"| {'**' + n + '**' if n == register_pick.value else n} | {v} | `{v:04X}` |" for n, v in shot.items()
        )
        last = watch_tick.value == len(watched_shots) - 1
        first = max(0, min(shot["PC"] - 4, len(lines) - 12))  # twelve lines around the current one
        return mo.vstack([
            mo.hstack([run_pick, register_pick], justify="start", gap=2),
            watch_tick,
            mo.hstack([
                mo.vstack([mo.md("▶ runs next"), listing(lines[first:first + 12], shot["PC"] - first)], gap=0.3),
                mo.vstack([
                    mo.ui.anywidget(SevenSegment(segments(value), scale=1.05)),
                    mo.md(f"**{register_pick.value}** = {value}"
                          + ("  \n*The program has stopped.*" if last else "")),
                ], gap=0.5),
                mo.md(table),
            ], justify="start", gap=2, align="start"),
        ], gap=0.6)

    watch_view()
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Letting the program show a number

    So far *we* chose what to look at, from outside, like poking a wire with a probe. The
    program itself has no way to show anything. It can only read and write RAM.

    That is enough, though. Remember how the CPU talks to RAM: it puts an address on its
    `address` wires and a value on `out_ram`, and sets `write_ram` to 1 when RAM should
    store. Nothing stops a second chip from listening to the same wires. So give the
    display a register of its own, and let it take in `out_ram` whenever the CPU writes
    to one particular address. We pick the last one, **4095**. Now `STORE 4095` shows a
    number, and no new instruction is needed.

    Giving a device an address of its own, so that programs use it with the ordinary
    instructions for reading and writing RAM, is called **memory-mapped** input and
    output: the device has a place on the map of addresses. Real computers reach their
    screens, keyboards and sound this way.

    Why 4095? It is the address where all twelve bits are 1, so "is the address 4095?" is
    a single `And` of the twelve address wires. `all_of` is `any_of` with `And` in place
    of `Or`. (The programs only have to stay away from `RAM[4095]`; the assembler hands
    out variables from 1024 upwards, so they do.)
    """)


@app.cell
def _(And, Bit, Bus, FourDigits, Register, chip):
    def all_of(wires):
        wires = list(wires)
        while len(wires) > 1:
            pairs = [And(a, b) for a, b in zip(wires[::2], wires[1::2])]
            wires = pairs + wires[len(pairs) * 2:]
        return wires[0]

    @chip
    def IsScreen(address: Bus[12]) -> Bit:
        return all_of(address)

    @chip
    def Screen(x: Bus[16], address: Bus[12], write: Bit) -> {"d3": Bus[8], "d2": Bus[8], "d1": Bus[8], "d0": Bus[8]}:
        shown = Register(x, And(write, IsScreen(address)))
        return FourDigits(shown)

    return (Screen,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    Running a program now takes one more line per tick. The CPU notebook's tick was: ROM
    answers the PC, RAM answers the address, RAM stores if `write_ram` is 1, and the
    clock ticks. The screen gets the CPU's three wires and ticks along with it.
    """)


@app.cell
def _(Computer, Screen):
    def run_with_screen(program, ticks=600):
        """-> the screen's four patterns after every tick, and the number it holds."""
        c, screen = Computer(program), Screen.sim()
        frames, shown = [[int(p) for p in screen.outputs]], [0]
        for _ in range(ticks):
            if c.halted:
                break
            cpu = c.cpu
            cpu.peek(instruction=c.rom[c.pc])  # ROM answers the PC
            out = cpu.peek(in_ram=c.ram[int(cpu.address)])  # RAM answers the address
            screen.step(x=out.out_ram, address=out.address, write=out.write_ram)  # the screen listens
            c.tick()  # RAM stores, and the CPU's clock ticks
            frames.append([int(p) for p in screen.outputs])
            shown.append(c.ram[4095])
        return frames, shown

    return (run_with_screen,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    Pick an example, or change the program, and press **play**. The display only changes
    on a tick where the program stores to `screen`; in between it holds its number, because
    it is a register. Things to try:

    - **counting up**: watch 9 turn into A, and F into 10.
    - **counting down**: after 0 comes `FFFF`, the 16-bit pattern for -1.
    - **adding the last two**: each number is the sum of the two before it. They grow
      fast, and after `b520` (46368) the next one doesn't fit in 16 bits and wraps round.
    """)


@app.cell
def _():
    import textwrap

    SCREEN_EXAMPLES = {
        "counting up": """\
    screen = 4095

            SET 1
            STORE one
    loop:   LOAD count
            ADD one
            STORE count
            STORE screen    # show it
            JUMP loop
    """,
        "counting down": """\
    screen = 4095

            SET 5
            STORE n
            SET 1
            STORE one
    loop:   LOAD n
            STORE screen    # show it
            SUB one
            STORE n
            JUMP loop
    """,
        "adding the last two": """\
    screen = 4095

            SET 1
            STORE a
            STORE b
    loop:   LOAD a
            STORE screen    # show a
            ADD b
            STORE next      # next = a + b
            LOAD b
            STORE a         # a = b
            LOAD next
            STORE b         # b = next
            JUMP loop
    """,
    }
    SCREEN_EXAMPLES = {name: textwrap.dedent(text) for name, text in SCREEN_EXAMPLES.items()}
    return (SCREEN_EXAMPLES,)


@app.cell
def _(SCREEN_EXAMPLES, mo):
    screen_example = mo.ui.dropdown(list(SCREEN_EXAMPLES), value="counting up", label="example")
    return (screen_example,)


@app.cell
def _(SCREEN_EXAMPLES, mo, screen_example):
    screen_editor = mo.ui.code_editor(value=SCREEN_EXAMPLES[screen_example.value], language="python", min_height=300)
    return (screen_editor,)


@app.cell
def _(AssemblyError, SevenSegment, assemble, mo, run_with_screen, screen_editor, screen_example):
    def screen_view():
        try:
            program = assemble(screen_editor.value)
        except AssemblyError as error:
            shown = mo.callout(mo.md(f"```\n{error}\n```"), kind="danger")
        else:
            frames, values = run_with_screen(program)
            shown = mo.ui.anywidget(SevenSegment(
                4, frames=frames, scale=1.15,
                frame_labels=[f"tick {t}: the screen holds {v}" for t, v in enumerate(values)],
            ))
        return mo.hstack([
            mo.vstack([screen_example, screen_editor], gap=0.4),
            mo.vstack([shown, mo.md("*(the first 600 ticks)*")], gap=0.3),
        ], widths=[1, 1], gap=2, align="start")

    screen_view()
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Hex, not decimal

    Our display shows hex because it costs nothing: each digit simply shows its own four
    bits. Showing an ordinary number like 42 as "4" and "2" is a different job. The 16
    bits have to be split into how many ten-thousands, thousands, hundreds, tens and ones
    they hold, and no digit can be worked out from its own bits alone.

    Four digits fit numbers up to 9999. Our computer has no instruction for dividing, but a
    program can split such a number the slow way: subtract 1000 as many times as it can
    without going below zero, and count how many times that was; the count is the
    thousands digit. Then the same with 100, and with 10; what is left is the ones digit.
    Each digit then goes into its own four bits of `screen`: the thousands times 4096, the
    hundreds times 256, the tens times 16. There is no instruction for multiplying either,
    so multiplying is adding over and over. The display then only ever shows 0 to 9. A
    good exercise for the editor above.

    ## Next

    Back to the plan from the stack notebook: **functions**.
    """)


@app.cell
def _(FourDigits, HexDecoder, SCREEN_EXAMPLES, assemble, run_with_screen):
    def test_same_as_the_library():
        from nand import display

        for x in range(16):
            assert HexDecoder(x) == display.HexDecoder(x)
        for word in (0, 0x2A, 0xBEEF, 0xFFFF):
            assert FourDigits(word) == display.FourDigits(word)

    def test_screen_examples():
        from nand import display

        for text in SCREEN_EXAMPLES.values():
            frames, values = run_with_screen(assemble(text), ticks=200)
            assert values[-1] != 0
            assert frames == display.screen_frames(assemble(text), ticks=200)[0]

    return


if __name__ == "__main__":
    app.run()
