import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")


@app.cell
def _():
    import re

    import marimo as mo
    from nand import checks
    from nand.machine import INSTRUCTIONS, PROGRAMS, SIZE, Computer, Machine, as_words, decode, encode

    return (
        Computer,
        INSTRUCTIONS,
        Machine,
        PROGRAMS,
        SIZE,
        as_words,
        checks,
        decode,
        encode,
        mo,
        re,
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # The assembler

    So far, programs were Python lists like `[("SET", 1), ("STORE", 2), ...]`, with the
    instruction numbers counted by hand in the comments. That's fine for ten lines. For
    anything longer, two things hurt:

    - **Jumps.** `JUMPZ 12` only works as long as the instruction it means really is
      number 12. Add one line near the top and every jump below it has to be fixed by hand.
    - **Addresses.** `STORE 2` doesn't say what `RAM[2]` is *for*. You have to remember
      that 2 is where the constant 1 lives.

    This notebook fixes both. Programs become plain text, written the way people write
    them, in what's called **assembly language**. The **assembler** is the program that
    turns that text into the 16-bit numbers that go into ROM.

    The assembler is ordinary Python and runs on your laptop, not on our computer. The book
    does the same: one computer making programs for another is normal.
    """)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## The language

    Five rules.

    1. **One instruction per line,** written as before: `ADD 100`. Upper or lower case
       both work.
    2. **`#` starts a comment.** Everything from `#` to the end of the line is ignored, the
       same as in Python. Empty lines are ignored too.
    3. **Labels.** `loop:` at the start of a line gives the name `loop` to the number of
       the next instruction. A jump then says `JUMP loop`, and the assembler works out the
       number. Every jump has to go to a label (or a plain number).
    4. **Names for numbers.** A line `n = 0` says that from now on the name `n` means 0.
       It doesn't become an instruction. It's for addresses that matter outside the
       program, like where its input goes.
    5. **Variables.** Any other name used in an instruction, like `STORE total`, gets its
       own RAM address, picked by the assembler. The first such name gets address 1024,
       the next 1025, and so on. Addresses below 1024 are left for rules 1 and 4.

    Here is the "add up 1 to n" program from the instructions notebook in this form. It
    becomes exactly the same 13 numbers.
    """)


@app.cell
def _():
    total_text = """
    # add up 1 + 2 + ... + n
    n = 0          # n starts in RAM[0]
    total = 1      # and the answer goes in RAM[1]
    one = 2        # the constant 1 lives in RAM[2]

            SET 1
            STORE one
            SET 0
            STORE total
    loop:   LOAD n
            JUMPZ done
            ADD total
            STORE total
            LOAD n
            SUB one
            STORE n
            JUMP loop
    done:   JUMP done
    """
    return (total_text,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    The assembler goes through the text twice. Going through all the lines once is called
    a **pass**. Two passes are needed because of labels: `JUMPZ done` comes before the line
    that says where `done` is. The first pass only notes down where every label is. The
    second pass then knows every label and can turn each line into a number.

    ## Step 1: taking a line apart

    Every line goes through `split_line` first. It cuts off the comment, takes off a label
    if there is one, and splits what's left into words. Putting spaces around `=` lets
    `n=0` and `n = 0` both work.
    """)


@app.cell
def _():
    def split_line(text):
        """One line -> (label or None, list of words)."""
        text = text.split("#")[0]
        label = None
        if ":" in text:
            label, text = text.split(":", 1)
            label = label.strip()
        return label, text.replace("=", " = ").split()

    return (split_line,)


@app.cell
def _(mo, split_line, total_text):
    _rows = [
        f"| `{line.strip()}` | {label or ''} | {words} |"
        for line in total_text.strip().splitlines()[:12]
        for label, words in [split_line(line)]
    ]
    _head = "| line | label | words |\n|:---|:---|:---|\n"
    mo.hstack([mo.md(_head + "\n".join(_rows[:6])), mo.md(_head + "\n".join(_rows[6:]))], justify="start", gap=2, align="start")


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    So each line is one of three things: nothing (no words), a name for a number
    (three words with `=` in the middle), or an instruction. A label can come in front of
    any of them.

    ## Step 2: the first pass

    The first pass walks through the lines and keeps a count of the instructions seen so
    far. That count is the number the next instruction will get, so it's what a label
    stands for. It also notes every `name = number` line. Everything goes in one
    dictionary, `names`.

    Mistakes are reported with the line they're on, using `AssemblyError`. The checks on
    each name are in `define`: a name has to look like a Python name, can't be an
    instruction, and can't be defined twice.
    """)


@app.cell
def _(INSTRUCTIONS, re):
    NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*$")

    class AssemblyError(Exception):
        def __init__(self, line_number, line, message):
            super().__init__(f"line {line_number}: {message}\n    {line.strip()}")

    def define(names, name, value, line_number, line):
        if not NAME.match(name):
            raise AssemblyError(line_number, line, f"{name!r} can't be a name: use letters, digits and _")
        if name.upper() in INSTRUCTIONS:
            raise AssemblyError(line_number, line, f"{name!r} is an instruction, so it can't also be a name")
        if name in names:
            raise AssemblyError(line_number, line, f"{name!r} is already defined")
        names[name] = value

    return AssemblyError, NAME, define


@app.cell
def _(AssemblyError, define, split_line):
    def is_definition(words):
        return len(words) == 3 and words[1] == "="

    def first_pass(lines):
        """-> (names, labels): what every label and `name = number` line stands for."""
        names, labels = {}, set()
        count = 0  # instructions so far
        for line_number, line in lines:
            label, words = split_line(line)
            if label is not None:
                define(names, label, count, line_number, line)
                labels.add(label)
            if is_definition(words):
                if not words[2].isdigit():
                    raise AssemblyError(line_number, line, f"{words[0]} = needs a number, got {words[2]!r}")
                define(names, words[0], int(words[2]), line_number, line)
            elif words:
                count += 1
        return names, labels

    return first_pass, is_definition


@app.cell
def _(first_pass, mo, total_text):
    _names, _labels = first_pass(enumerate(total_text.splitlines(), start=1))
    mo.md(f"`names`: `{_names}`  \n`labels`: `{_labels}`")


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    `loop` is 4 and `done` is 12, the same numbers the hand-written comments had.

    ## Step 3: the second pass

    Now every line that is an instruction becomes a number. The instruction name must be
    in the table. Then the number after it is worked out:

    - Digits are a number as they are.
    - A jump needs a label. That catches a common slip: a typo in a label name would
      otherwise quietly become a variable, and the jump would go somewhere strange.
    - A name from the first pass means what the first pass found.
    - Any other name is a variable. The first time it shows up it gets the next free
      address from 1024 up, and every later use gets the same address.

    Finally `encode` from the instructions notebook packs the operation and the number
    into 16 bits, and complains if the number doesn't fit in 12 bits.
    """)


@app.cell
def _(AssemblyError, INSTRUCTIONS, NAME, SIZE, encode, is_definition, split_line):
    VARIABLES_START = 1024

    def second_pass(lines, names, labels):
        """-> (program, variables): the instructions as numbers, and where each variable went."""
        program, variables = [], {}
        for line_number, line in lines:
            _, words = split_line(line)
            if not words or is_definition(words):
                continue
            name, args = words[0].upper(), words[1:]
            if name not in INSTRUCTIONS:
                raise AssemblyError(line_number, line, f"no instruction called {words[0]!r}")
            if name == "NOT":
                if args:
                    raise AssemblyError(line_number, line, "NOT doesn't take a number")
                program.append(encode("NOT"))
                continue
            if len(args) != 1:
                raise AssemblyError(line_number, line, f"{name} needs exactly one number or name after it")
            arg = args[0]
            if arg.isdigit():
                value = int(arg)
            elif name.startswith("JUMP"):
                if arg not in labels:
                    raise AssemblyError(line_number, line, f"{name} needs a label to jump to, and {arg!r} isn't one")
                value = names[arg]
            elif arg in names:
                value = names[arg]
            elif NAME.match(arg):
                if arg not in variables:
                    variables[arg] = VARIABLES_START + len(variables)
                value = variables[arg]
            else:
                raise AssemblyError(line_number, line, f"{arg!r} is neither a number nor a name")
            if value >= SIZE:
                raise AssemblyError(line_number, line, f"{value} doesn't fit in 12 bits (0 to {SIZE - 1})")
            program.append(encode(name, value))
        return program, variables

    def assemble(text):
        """Program text -> list of 16-bit instructions, ready for ROM."""
        lines = list(enumerate(text.splitlines(), start=1))
        names, labels = first_pass(lines)
        program, _ = second_pass(lines, names, labels)
        return program

    return assemble, second_pass


@app.cell
def _(PROGRAMS, as_words, assemble, mo, total_text):
    _same = assemble(total_text) == as_words(PROGRAMS["total_to_n"])
    mo.md(f"Same numbers as the hand-written list: **{_same}**")


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Mistakes

    An assembler is used by people, so it will mostly see programs with mistakes in them.
    Each mistake should say where it is and what's wrong. Here are a few:
    """)


@app.cell
def _(AssemblyError, assemble, mo):
    def error_of(text):
        try:
            assemble(text)
        except AssemblyError as error:
            return str(error)
        return "no mistake found"

    mo.md(
        "| program (⏎ is a new line) | what the assembler says |\n|:---|:---|\n"
        + "\n".join(
            f"| `{_text.replace(chr(10), ' ⏎ ')}` | `{error_of(_text).splitlines()[0]}` |"
            for _text in [
                "ADD 1\nSTOR 5",
                "loop: LOAD x\nJUMP lop",
                "SET 5000",
                "a: SET 1\na: SET 2",
                "load = 3",
            ]
        )
    )
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Try it

    Edit the program below. It is assembled as you type, then run on the reference
    machine. Next to it, the first tab shows each instruction next to the number it
    became. The second shows where every name ended up and what's in RAM there when the
    program stops.

    The program is the list sum from the instructions notebook, now with names. It also
    puts its own ten numbers in RAM first, using a pointer, so it needs no input.
    """)


@app.cell
def _(mo):
    editor = mo.ui.code_editor(
        value="""# fill RAM[200..209] with 10, 9, ..., 1, then add them up
list = 200
one = 1

        SET 1
        STORE one
        SET list
        STORE pointer
        SET 10
        STORE left
fill:   LOAD left
        JUMPZ filled
        STOREP pointer   # RAM[pointer] = left
        LOAD pointer
        ADD one
        STORE pointer
        LOAD left
        SUB one
        STORE left
        JUMP fill

filled: SET list
        STORE pointer
        SET 0
        STORE total
        SET 10
        STORE left
adding: LOAD left
        JUMPZ done
        LOADP pointer    # accumulator = RAM[pointer]
        ADD total
        STORE total
        LOAD pointer
        ADD one
        STORE pointer
        LOAD left
        SUB one
        STORE left
        JUMP adding
done:   JUMP done
""",
        language="python",
        min_height=300,
    )
    return (editor,)


@app.cell
def _(AssemblyError, Machine, decode, editor, first_pass, mo, second_pass, split_line):
    def listing(text):
        lines = list(enumerate(text.splitlines(), start=1))
        try:
            names, labels = first_pass(lines)
            program, variables = second_pass(lines, names, labels)
        except AssemblyError as error:
            return mo.callout(mo.md(f"```\n{error}\n```"), kind="danger")
        rows, number = [], 0
        for _, line in lines:
            _, words = split_line(line)
            if words and not (len(words) == 3 and words[1] == "="):
                name, a = decode(program[number])
                b = format(program[number], "016b")
                rows.append([number, line.split("#")[0].strip(), f"{name} {a}", f"{b[:4]} {b[4:]}"])
                number += 1
        m = Machine(program)
        try:
            count = m.run(limit=20_000)
            ran = f"Stopped after {count} instructions ({m.time} ticks)."
        except RuntimeError as error:
            ran = f"{error}"
        everything = {n: (v, "label" if n in labels else "name") for n, v in names.items()}
        everything |= {n: (v, "variable") for n, v in variables.items()}
        named = [[n, kind, v, m.ram[v] if kind != "label" else ""] for n, (v, kind) in everything.items()]
        return mo.vstack([
            mo.md(ran),
            mo.ui.tabs({
                "instructions": small_table(["#", "line", "as numbers", "in ROM"], rows),
                "names": small_table(["name", "kind", "stands for", "RAM there at the end"], named),
            }),
        ])

    def small_table(cols, rows):
        """A table with tight rows, so it is about as tall as the program beside it."""
        from html import escape

        cell = "padding:0 10px;line-height:1.45;text-align:left;white-space:nowrap"
        head = "".join(f"<th style='{cell};border-bottom:1px solid #ccc'>{c}</th>" for c in cols)
        body = "".join(
            "<tr>" + "".join(f"<td style='{cell}'>{escape(str(v))}</td>" for v in r) + "</tr>" for r in rows
        )
        return mo.Html(
            f"<table style='border-collapse:collapse;font:13px ui-monospace,monospace'>"
            f"<tr>{head}</tr>{body}</table>"
        )

    mo.hstack([editor, listing(editor.value)], widths=[2, 3], gap=1.5, align="start")
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Checking the assembler

    Two kinds of checks: each example program from the instructions notebook, written as
    text, has to give exactly the numbers of the hand-written list. And programs with
    variables have to run and leave the right answer at the variable's address, on the
    reference machine and on the CPU chip.
    """)


@app.cell
def _(Computer, Machine, PROGRAMS, as_words, assemble, checks, total_text):
    _larger = """
    a = 0
    b = 1
    bigger = 2
            LOAD a
            SUB b
            JUMPN b_wins
            LOAD a
            STORE bigger
            JUMP end
    b_wins: LOAD b
            STORE bigger
    end:    JUMP end
    """
    _add_five = "SET 5 \n ADD 100 \n STORE 100 \n stop: JUMP stop"
    _variables = """
            SET 6
            STORE x      # x gets 1024
            ADD x
            STORE y      # y gets 1025
            NOT
            STORE z      # z gets 1026
    end:    JUMP end
    """
    with checks("the assembler") as check_asm:
        check_asm(assemble(total_text) == as_words(PROGRAMS["total_to_n"]))
        check_asm(assemble(_larger) == as_words(PROGRAMS["larger"]))
        check_asm(assemble(_add_five) == as_words(PROGRAMS["add_five"]))
        check_asm(assemble("set 1\nSet 2\nnot") == assemble("SET 1\nSET 2\nNOT"), "upper or lower case")
        for _run in (Machine, Computer):
            _m = _run(assemble(_variables))
            _m.run()
            check_asm(_m.ram[1024:1027] == [6, 12, 0xFFFF - 12], _run.__name__)
    check_asm
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Next

    The assembler takes away the counting, but every program is still a long list of tiny
    steps: three lines to add one to a variable, and the constant 1 has to be stored in RAM
    by hand before it can be used. The next layer is a language where one line does more,
    translated into this assembly language by a program, just as the assembler translates
    assembly into numbers.
    """)


@app.cell
def _(AssemblyError, PROGRAMS, as_words, assemble, total_text):
    def test_total_text_matches_the_list():
        assert assemble(total_text) == as_words(PROGRAMS["total_to_n"])

    def test_same_as_the_library_version():
        from nand.assembler import assemble as library_assemble

        assert assemble(total_text) == library_assemble(total_text)

    def test_mistakes_are_reported_with_their_line():
        import pytest

        for text, line in [("ADD 1\nSTOR 5", 2), ("loop: LOAD x\nJUMP lop", 2), ("a: SET 1\na: SET 2", 2)]:
            with pytest.raises(AssemblyError, match=f"line {line}:"):
                assemble(text)

    return


if __name__ == "__main__":
    app.run()
