import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")


@app.cell
def _():
    import random
    import re
    import textwrap
    from html import escape

    import marimo as mo
    from nand import checks
    from nand.assembler import VARIABLES_START, AssemblyError, assemble
    from nand.machine import INSTRUCTIONS, PROGRAMS, SIZE, Computer, Machine, signed

    return (
        AssemblyError,
        Computer,
        INSTRUCTIONS,
        Machine,
        PROGRAMS,
        SIZE,
        VARIABLES_START,
        assemble,
        checks,
        escape,
        mo,
        random,
        re,
        signed,
        textwrap,
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # The stack

    The assembler took away the counting of instruction numbers, but each line still does
    very little. Adding 1 to a variable `x` takes three lines (`LOAD x`, `ADD one`,
    `STORE x`), and before that, two more to put the number 1 in a RAM register called
    `one`, because `ADD` can only add something that is in RAM. Working out `(5 + 3) - 2`
    means storing 3 and 2 in RAM first, and finding a place to keep `5 + 3` while the 2 is
    fetched. Every program invents its own places for such things.

    This notebook adds a layer on top of assembly: a small language where one line does
    more, and a program, the **translator**, that turns it into assembly. The assembler
    then turns that into numbers, as before:

    **stack language** → translator → **assembly** → assembler → **numbers in ROM** → the computer

    The language is built around one idea, the stack. The book calls this layer a
    *virtual machine*: a machine that exists only as a set of rules, carried out by a
    translator instead of by chips.
    """)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## The stack

    A **stack** is a list of numbers that is only ever changed at one end, called the
    **top**. Think of the numbers as written on cards in a pile: you can only put a card on
    top, or take the top card off.

    - **push** puts a number on top.
    - **pop** takes the top number off.

    Calculations work on the top of the stack. `add` pops two numbers, adds them, and
    pushes the sum. So `(5 + 3) - 2` becomes the five lines on the left below, and nothing
    needs a name or an address.

    The order matters for `sub`. The number that was pushed first is called `x`, the one on
    top `y`, and `sub` computes `x - y`. Here `x` is 8 and `y` is 2. Move the slider to step
    through it.
    """)


@app.cell(hide_code=True)
def _(escape, mo, signed):
    def pile(cells, used, first_address=None):
        """A picture of the stack: `cells` from the bottom up, of which `used` are in use.

        With `first_address`, each cell shows its RAM address, and an arrow shows sp."""
        rows = []
        for i in reversed(range(len(cells))):
            live = i < used
            value = "" if cells[i] is None or (not live and first_address is None) else signed(cells[i])
            border = "1.5px solid #555" if live else "1px dashed #bbb"
            color = "inherit" if live else "#aaa"
            address = (f"<td style='color:#888;padding-right:8px;text-align:right'>{first_address + i}</td>"
                       if first_address is not None else "")
            arrow = ("← sp" if i == used else "") if first_address is not None else ("← top" if i == used - 1 else "")
            rows.append(
                f"<tr>{address}<td style='border:{border};color:{color};width:5em;height:1.7em;"
                f"text-align:center;font-family:ui-monospace,monospace'>{escape(str(value))}</td>"
                f"<td style='padding-left:8px;color:#c2410c;font-weight:600'>{arrow}</td></tr>"
            )
        return mo.Html(f"<table style='border-collapse:separate;border-spacing:0 2px'>{''.join(rows)}</table>")

    def listing(lines, current=None, height=None):
        """Lines of text, with the line at position `current` marked."""
        out = []
        for i, line in enumerate(lines):
            mark = "▶" if i == current else " "
            style = "background:#fde68a;" if i == current else ""
            out.append(f"<span style='{style}'>{mark} {escape(line)}</span>")
        cap = "overflow:auto;" + (f"max-height:{height}em;" if height else "")
        return mo.Html(f"<pre style='{cap}margin:0;font-size:13px;line-height:1.45'>" + "\n".join(out) + "</pre>")

    return listing, pile


@app.cell
def _(mo):
    pile_step = mo.ui.slider(0, 5, value=0, label="step", show_value=True)
    return (pile_step,)


@app.cell
def _(listing, mo, pile, pile_step):
    _lines = ["push 5", "push 3", "add", "push 2", "sub"]
    _piles = [[], [5], [5, 3], [8], [8, 2], [6]]
    _said = ["Nothing has run yet.", "5 is pushed.", "3 is pushed on top of it.",
             "`add` popped 3 and 5, and pushed 8.", "2 is pushed.",
             "`sub` popped 2 (that's `y`) and 8 (that's `x`), and pushed 8 - 2."]
    _stack = _piles[pile_step.value]
    mo.vstack([
        pile_step,
        mo.hstack([
            listing(_lines, pile_step.value if pile_step.value < 5 else None),
            pile(_stack + [None] * (3 - len(_stack)), len(_stack)),
            mo.md(_said[pile_step.value]),
        ], justify="start", gap=3, align="start"),
    ])
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## The stack language

    These are all the commands. They are written in lower case, so they don't get mixed up
    with the machine's instructions, which are in upper case. As in assembly, `#` starts a
    comment.

    A **variable** is a name for a number, like `total`. `push total` pushes a copy of the
    number in `total`; `pop total` takes the top number off and puts it in `total`. A
    variable starts out as 0.

    Comparisons need a number that means "true" and one that means "false". We use
    **-1 for true and 0 for false**. -1 is sixteen 1 bits, and 0 is sixteen 0 bits, so the
    bit-by-bit commands work as logic: `not` of true is false, and `and` of two answers is
    true only if both are.
    """)


@app.cell(hide_code=True)
def _(mo):
    def _table(rows):
        return mo.md("| command | does |\n|:---|:---|\n" + "\n".join(f"| `{c}` | {d} |" for c, d in rows))

    mo.ui.tabs({
        "moving numbers": _table([
            ("push 5", "push the number 5 (from 0 to 4095)"),
            ("push x", "push a copy of the number in variable `x`"),
            ("pop x", "pop the top number and put it in variable `x`"),
        ]),
        "calculating": _table([
            ("add", "pop `y`, pop `x`, push `x + y`"),
            ("sub", "pop `y`, pop `x`, push `x - y`"),
            ("and, or", "pop `y`, pop `x`, push `x & y` or `x | y`, bit by bit"),
            ("neg", "pop `x`, push `-x`"),
            ("not", "pop `x`, push `!x` (every bit flipped)"),
        ]),
        "comparing": _table([
            ("eq", "pop `y`, pop `x`, push -1 if `x` equals `y`, else 0"),
            ("lt", "pop `y`, pop `x`, push -1 if `x` is less than `y`, else 0"),
            ("gt", "pop `y`, pop `x`, push -1 if `x` is greater than `y`, else 0"),
        ]),
        "jumping": _table([
            ("label loop", "give this place in the program the name `loop`"),
            ("goto loop", "go on at the label `loop`"),
            ("if-goto loop", "pop a number; if it isn't 0, go on at `loop`"),
        ]),
    })


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    `push` takes numbers from 0 to 4095 because, as we'll see, it becomes a `SET`
    instruction, and that is what fits in 12 bits. Negative numbers are `push` followed by
    `neg`.

    ## Reading a program

    Before anything can run, a program has to be taken apart. `parse` goes through the
    lines, drops comments and empty lines, and checks each command: is it one of the
    commands, does it have the right number of words after it, is every name a proper name.
    Along the way it notes where each label is (its position in the list of commands) and
    which variables there are.

    A mistake is reported with its line, using `StackError`, the same way the assembler
    reported `AssemblyError`.
    """)


@app.cell
def _(INSTRUCTIONS, SIZE, re):
    # command -> how many words come after it
    COMMANDS = {
        "push": 1, "pop": 1,
        "add": 0, "sub": 0, "and": 0, "or": 0, "neg": 0, "not": 0,
        "eq": 0, "lt": 0, "gt": 0,
        "label": 1, "goto": 1, "if-goto": 1,
    }
    NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]*$")

    class StackError(Exception):
        def __init__(self, line_number, line, message):
            super().__init__(f"line {line_number}: {message}\n    {line.strip()}")

    def parse(text):
        """Stack text -> (commands, labels, variables).

        commands: one (line number, line, command, word after it or None) per command.
        labels: label -> position in commands. variables: names, in order of first use.
        """
        commands, labels, variables = [], {}, []
        for number, line in enumerate(text.splitlines(), start=1):
            words = line.split("#")[0].split()
            if not words:
                continue
            command, args = words[0], words[1:]
            if command not in COMMANDS:
                raise StackError(number, line, f"no stack command called {command!r}")
            if len(args) != COMMANDS[command]:
                raise StackError(number, line, f"{command} needs {COMMANDS[command]} word(s) after it")
            arg = args[0] if args else None
            if command == "push" and arg.isdigit():
                if int(arg) >= SIZE:
                    raise StackError(number, line, f"push takes numbers from 0 to {SIZE - 1}")
            elif arg is not None:
                if not NAME.match(arg) or arg in COMMANDS or arg.upper() in INSTRUCTIONS:
                    raise StackError(number, line, f"{arg!r} can't be a name: start with a letter, "
                                                   "and don't use a command or instruction")
                if command == "label":
                    if arg in labels:
                        raise StackError(number, line, f"there is already a label {arg!r}")
                    labels[arg] = len(commands)
                elif command in ("push", "pop") and arg not in variables:
                    variables.append(arg)
            commands.append((number, line, command, arg))
        for number, line, command, arg in commands:
            if command in ("goto", "if-goto") and arg not in labels:
                raise StackError(number, line, f"there is no label {arg!r}")
            if command in ("push", "pop") and arg in labels:
                raise StackError(number, line, f"{arg!r} is a label, so it can't be a variable too")
        return commands, labels, variables

    return COMMANDS, StackError, parse


@app.cell
def _(mo, parse):
    _commands, _labels, _variables = parse("""
    push 0
    pop total     # a variable
    label loop    # loop is at position 2 (counting from 0)
    push total
    push 1
    add
    pop total
    goto loop
    """)
    mo.md(f"labels: `{_labels}`  \nvariables: `{_variables}`  \nthe first command: `{_commands[0]}`")
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## The reference: the stack language in Python

    As with the machine in the instructions notebook, the first version is plain Python
    that does exactly what the commands say: the **reference**. The translator will have to
    give the same answers.

    The stack is a Python list whose end is the top, and the variables are a dictionary.
    Numbers are kept as 16 bits, as on the computer, so -1 is stored as 65535 (sixteen 1
    bits); `signed` from the instructions notebook reads them back as negative numbers when
    comparing. Commands that pop two numbers look their work up in `TWO`, those that pop
    one in `ONE_NUMBER`.

    The program ends when it runs past its last command.
    """)


@app.cell
def _(StackError, parse, signed):
    TRUE, FALSE = 0xFFFF, 0  # -1 and 0, as 16-bit numbers

    TWO = {
        "add": lambda x, y: (x + y) & 0xFFFF,
        "sub": lambda x, y: (x - y) & 0xFFFF,
        "and": lambda x, y: x & y,
        "or": lambda x, y: x | y,
        "eq": lambda x, y: TRUE if x == y else FALSE,
        "lt": lambda x, y: TRUE if signed(x) < signed(y) else FALSE,
        "gt": lambda x, y: TRUE if signed(x) > signed(y) else FALSE,
    }
    ONE_NUMBER = {
        "neg": lambda x: -x & 0xFFFF,
        "not": lambda x: ~x & 0xFFFF,
    }

    class StackMachine:
        def __init__(self, text):
            self.commands, self.labels, names = parse(text)
            self.stack = []
            self.variables = {name: 0 for name in names}
            self.next = 0  # position of the next command
            self.count = 0  # commands run so far

        @property
        def done(self):
            return self.next == len(self.commands)

        def pop(self):
            if not self.stack:
                number, line, _, _ = self.commands[self.next - 1]
                raise StackError(number, line, "the stack is empty")
            return self.stack.pop()

        def step(self):
            """Run one command."""
            _, _, command, arg = self.commands[self.next]
            self.next += 1
            self.count += 1
            if command == "push":
                self.stack.append(int(arg) if arg.isdigit() else self.variables[arg])
            elif command == "pop":
                self.variables[arg] = self.pop()
            elif command in TWO:
                y, x = self.pop(), self.pop()
                self.stack.append(TWO[command](x, y))
            elif command in ONE_NUMBER:
                self.stack.append(ONE_NUMBER[command](self.pop()))
            elif command == "goto":
                self.next = self.labels[arg]
            elif command == "if-goto" and self.pop() != 0:
                self.next = self.labels[arg]

        def run(self, limit=100_000):
            """Run to the end. Returns how many commands ran."""
            while not self.done:
                if self.count >= limit:
                    raise RuntimeError(f"still running after {limit} commands; does a loop never end?")
                self.step()
            return self.count

    return (StackMachine,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## The stack in RAM

    Now for the computer. The stack has to live in RAM, and the program has to know where
    its top is. That is one more number kept in RAM:

    The **stack pointer**, `sp` (S for stack, P for pointer), is a RAM register that holds
    the address of the first free slot above the top. Pushing stores the number at that
    address and adds 1 to `sp`; popping subtracts 1 from `sp` and reads the number there.
    The stack grows toward higher addresses.

    The translator decides where everything goes. This is the plan for RAM:
    """)


@app.cell(hide_code=True)
def _(mo):
    def _box(where, what, why):
        return mo.Html(
            "<div style='border:1px solid #999;border-radius:4px;padding:6px 10px;min-width:9em'>"
            f"<div style='color:#888;font-size:12px'>{where}</div><b>{what}</b>"
            f"<div style='font-size:13px'>{why}</div></div>"
        )

    mo.hstack([
        _box("RAM[0]", "sp", "the stack pointer"),
        _box("RAM[1]", "one", "always holds 1"),
        _box("RAM[2]", "temp", "a spare place"),
        _box("RAM[3–1023]", "free", "for inputs"),
        _box("RAM[1024–2047]", "variables", "as in the assembler"),
        _box("RAM[2048–4095]", "the stack", "grows upward"),
    ], justify="start", gap=0.5, wrap=True)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    - `sp`, `one` and `temp` sit at fixed low addresses, so the translator can give them
      names with `name = number` lines, which the assembler from the last notebook
      understands. `one` is there because adding or subtracting 1 (to move `sp`) needs the
      1 in RAM. `temp` holds one number while `add` and the others work on a second.
    - Variables get addresses from 1024 up, in the order they first appear, just as the
      assembler handed them out. The translator writes those as `name = number` lines too,
      so it knows where each one is.
    - The stack starts at 2048, after the variables, and has 2,048 slots up to the end of
      RAM. The two regions can't overlap as long as a program has fewer than 1,024
      variables and never has more than 2,048 numbers on the stack. Nothing checks that;
      these programs come nowhere near.

    Since the translator uses the names `sp`, `one` and `temp`, a stack program can't use
    them as variables or labels.
    """)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Push and pop: what LOADP and STOREP were for

    `sp` is a pointer: a number in RAM that is used as an address. The instructions
    notebook added two instructions for exactly that. `STOREP sp` stores the accumulator at
    the address that `sp` holds, and `LOADP sp` loads from it. So pushing the accumulator,
    and popping into it, are four instructions each:
    """)


@app.cell
def _():
    def push_acc():
        """RAM[sp] = accumulator, then sp = sp + 1."""
        return ["STOREP sp", "LOAD sp", "ADD one", "STORE sp"]

    def pop_acc():
        """sp = sp - 1, then accumulator = RAM[sp]."""
        return ["LOAD sp", "SUB one", "STORE sp", "LOADP sp"]

    return pop_acc, push_acc


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    Without `LOADP` and `STOREP` there would be no way to do this: every other instruction
    has its address written into it, fixed forever in ROM, and the top of the stack moves.

    Each translation is a list of lines of assembly. `push 5` is `SET 5` followed by
    `push_acc()`; `push x` is `LOAD x` followed by `push_acc()`; `pop x` is `pop_acc()`
    followed by `STORE x`.

    ## One small function per command

    The commands that work on two numbers first take `y` off into `temp` and then `x` into
    the accumulator (`two_numbers`). After that, one instruction does the work, because
    `ADD temp` is exactly `x + y`. The result is pushed back.

    The others, each with a reason:

    - **`neg`.** There's no instruction for minus. The ALU notebook showed that flipping
      every bit of `x` gives `-x - 1`, so `-x` is `NOT` followed by `ADD one`.
    - **Comparisons** compute `x - y` and look at it. `x` equals `y` when it is zero
      (`JUMPZ`), and `x` is less than `y` when it is negative (`JUMPN`). For `gt` it turns
      `x - y` into `y - x` with the `neg` trick and checks for negative. A jump goes to a
      line that makes -1 (`SET 0`, then `NOT`); otherwise the result is 0.
      This needs `x - y` to fit in 16 bits, that is, between -32,768 and 32,767. Comparing
      30,000 with -30,000 gives the wrong answer; the reference is exact.
    - **Jumps inside a translation need labels.** The translator makes them up from the
      command's position `k` in the program: `_true3`, `_done3`. They start with `_`, and
      stack-language names must start with a letter, so they can't clash.
    - **`if-goto`** pops into the accumulator. The machine can only jump when the
      accumulator *is* zero, so: if it's zero, jump over the next line; the next line jumps
      to the label.
    - **`label` and `goto`** become an assembly label and a `JUMP`.
    """)


@app.cell
def _(pop_acc, push_acc):
    def two_numbers():
        """Take y and then x off the stack: temp = y, accumulator = x."""
        return pop_acc() + ["STORE temp"] + pop_acc()

    def compare(k, test):
        """accumulator = x - y; `test` jumps to _true{k} or not; push -1 or 0."""
        return (two_numbers() + ["SUB temp"] + [t.format(true=f"_true{k}") for t in test]
                + ["SET 0", f"JUMP _done{k}", f"_true{k}: SET 0", "NOT", f"_done{k}:"] + push_acc())

    TRANSLATIONS = {
        "push": lambda arg, k: [f"SET {arg}" if arg.isdigit() else f"LOAD {arg}"] + push_acc(),
        "pop": lambda arg, k: pop_acc() + [f"STORE {arg}"],
        "add": lambda arg, k: two_numbers() + ["ADD temp"] + push_acc(),
        "sub": lambda arg, k: two_numbers() + ["SUB temp"] + push_acc(),
        "and": lambda arg, k: two_numbers() + ["AND temp"] + push_acc(),
        "or": lambda arg, k: two_numbers() + ["OR temp"] + push_acc(),
        "not": lambda arg, k: pop_acc() + ["NOT"] + push_acc(),
        "neg": lambda arg, k: pop_acc() + ["NOT", "ADD one"] + push_acc(),
        "eq": lambda arg, k: compare(k, ["JUMPZ {true}"]),
        "lt": lambda arg, k: compare(k, ["JUMPN {true}"]),
        "gt": lambda arg, k: compare(k, ["NOT", "ADD one", "JUMPN {true}"]),
        "label": lambda arg, k: [f"{arg}:"],
        "goto": lambda arg, k: [f"JUMP {arg}"],
        "if-goto": lambda arg, k: pop_acc() + [f"JUMPZ _next{k}", f"JUMP {arg}", f"_next{k}:"],
    }
    return (TRANSLATIONS,)


@app.cell
def _(mo):
    command_pick = mo.ui.dropdown(
        ["push 5", "push x", "pop x", "add", "sub", "and", "or", "neg", "not",
         "eq", "lt", "gt", "label loop", "goto loop", "if-goto loop"],
        value="add", label="the assembly for",
    )
    return (command_pick,)


@app.cell
def _(TRANSLATIONS, command_pick, listing, mo):
    _command, *_arg = command_pick.value.split()
    _code = TRANSLATIONS[_command](_arg[0] if _arg else None, 3)
    mo.hstack([
        command_pick,
        listing([line if ":" in line else "    " + line for line in _code], height=20),
        mo.md(f"{sum(1 for line in _code if line.split(':')[-1].strip())} instructions. "
              "(The made-up labels use `k = 3` here.)"),
    ], justify="start", gap=2, align="start")


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## The whole translator

    `translate` puts it together:

    1. The `name = number` lines: `sp`, `one`, `temp`, and one per variable.
    2. A start that puts 1 in `one` and 2048 in `sp`, so the stack starts out empty.
    3. Each command's translation, after a comment line saying which command it is.
    4. At the end, a jump to itself, which is how a program stops.

    Indenting the instructions isn't needed by the assembler, it just makes the result
    easier to read.
    """)


@app.cell
def _(StackError, TRANSLATIONS, VARIABLES_START, parse):
    SP, ONE, TEMP = 0, 1, 2  # where sp, one and temp live
    STACK_START = 2048
    START = ["SET 1", "STORE one", f"SET {STACK_START}", "STORE sp"]
    END = ["_end: JUMP _end"]

    def translate(text):
        """Stack text -> assembly text."""
        commands, _, variables = parse(text)
        for number, line, _, arg in commands:
            if arg in ("sp", "one", "temp"):
                raise StackError(number, line, f"{arg!r} is kept for the translator: sp, one, temp")
        out = [f"sp = {SP}", f"one = {ONE}", f"temp = {TEMP}"]
        out += [f"{name} = {VARIABLES_START + i}" for i, name in enumerate(variables)]
        out += ["# start: one = 1, sp = 2048"] + START
        for k, (_, _, command, arg) in enumerate(commands):
            out += [f"# {command}" + (f" {arg}" if arg else "")] + TRANSLATIONS[command](arg, k)
        out += ["# the end"] + END
        return "\n".join(line if line[0] == "#" or ":" in line or "=" in line else "    " + line
                         for line in out)

    return SP, STACK_START, START, translate


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Running a translated program

    `run_translated` does the whole chain: translate, assemble, run on a machine, then read
    the answer out of RAM. The stack is everything from 2048 up to where `sp` points; each
    variable is at its address.
    """)


@app.cell
def _(Machine, SP, STACK_START, VARIABLES_START, assemble, parse, translate):
    def run_translated(text, computer=Machine, limit=1_000_000):
        """Translate, assemble and run. -> (stack, variables, the finished machine)."""
        _, _, names = parse(text)
        m = computer(assemble(translate(text)))
        m.run(limit)
        variables = {name: m.ram[VARIABLES_START + i] for i, name in enumerate(names)}
        return m.ram[STACK_START:m.ram[SP]], variables, m

    return (run_translated,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Try it

    Pick an example or edit the program. On the left the stack program, in the middle what
    the translator makes of it, and on the right the answer worked out two ways: translated
    and run on the machine from the instructions notebook, and run directly by the stack
    reference.

    - **(5 + 3) - 2** is the example from the start.
    - **1 + 2 + … + n** is the loop from the instructions notebook. `n` is set by the first
      two lines; change the 10.
    - **the larger of two** uses `lt` and `if-goto` to put the larger of `a` and `b` in
      `larger`.
    """)


@app.cell
def _(textwrap):
    EXAMPLES = {
        "(5 + 3) - 2": """\
    push 5
    push 3
    add
    push 2
    sub
    """,
        "1 + 2 + … + n": """\
    push 10
    pop n          # n = 10
    push 0
    pop total      # total = 0
    label loop
    push n
    if-goto more   # n isn't 0 yet
    goto done
    label more
    push total
    push n
    add
    pop total      # total = total + n
    push n
    push 1
    sub
    pop n          # n = n - 1
    goto loop
    label done
    """,
        "the larger of two": """\
    push 7
    pop a
    push 19
    pop b
    push a
    push b
    lt             # is a less than b?
    if-goto b_wins
    push a
    pop larger
    goto end
    label b_wins
    push b
    pop larger
    label end
    """,
    }
    EXAMPLES = {name: textwrap.dedent(text) for name, text in EXAMPLES.items()}
    return (EXAMPLES,)


@app.cell
def _(EXAMPLES, mo):
    example = mo.ui.dropdown(list(EXAMPLES), value="1 + 2 + … + n", label="example")
    example
    return (example,)


@app.cell
def _(EXAMPLES, example, mo):
    editor = mo.ui.code_editor(value=EXAMPLES[example.value], language="python", min_height=330)
    return (editor,)


@app.cell
def _(
    AssemblyError,
    StackError,
    StackMachine,
    assemble,
    editor,
    listing,
    mo,
    run_translated,
    signed,
    translate,
):
    def show(stack, variables):
        return mo.md(
            f"stack: `{[signed(v) for v in stack]}`  \n"
            + "  \n".join(f"`{name}` = {signed(v)}" for name, v in variables.items())
        )

    def try_it(text):
        try:
            assembly = translate(text)
            reference = StackMachine(text)
            reference.run(limit=20_000)
            stack, variables, m = run_translated(text, limit=200_000)
        except (StackError, AssemblyError, RuntimeError) as error:
            return mo.hstack([editor, mo.callout(mo.md(f"```\n{error}\n```"), kind="danger")], widths=[1, 2])
        same = (stack, variables) == (reference.stack, reference.variables)
        lines = assembly.splitlines()
        return mo.hstack([
            editor,
            mo.vstack([mo.md(f"**assembly**, {len(assemble(assembly))} instructions"),
                       listing(lines, height=22)]),
            mo.vstack([
                mo.md("**translated, on the machine**"),
                show(stack, variables),
                mo.md("**stack reference**"),
                show(reference.stack, reference.variables),
                mo.md(("✓ the same" if same else "✗ **different!**")
                      + f"  \n{reference.count} stack commands ran; on the machine that took {m.time} ticks."),
            ], gap=0.4),
        ], widths=[1.1, 1, 1], gap=1.5, align="start")

    try_it(editor.value)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Watching the stack in RAM

    The same program, one stack command at a time, on the machine. On the left the command
    about to run; next to it its assembly; then the RAM registers from 2048 up, with the
    arrow at the address `sp` holds. Grey cells are above the top: popping leaves the old
    number in RAM, but it is no longer on the stack, and the next push overwrites it.
    """)


@app.cell
def _(
    AssemblyError,
    Machine,
    SP,
    STACK_START,
    START,
    StackError,
    TRANSLATIONS,
    VARIABLES_START,
    assemble,
    editor,
    parse,
    translate,
):
    def snapshots(text, limit=400):
        """Run translated text on the machine; note RAM each time a stack command is about to start."""
        commands, _, names = parse(text)
        starts, address = {}, len(START)  # ROM address -> command position
        for k, (_, _, command, arg) in enumerate(commands):
            code = TRANSLATIONS[command](arg, k)
            size = sum(1 for line in code if line.split(":")[-1].strip())
            if size:
                starts.setdefault(address, k)
            address += size
        m = Machine(assemble(translate(text)))
        shots = []
        for _ in range(200_000):
            if m.halted or m.pc in starts:
                shots.append({
                    "next": None if m.halted else starts[m.pc],
                    "sp": m.ram[SP], "cells": m.ram[STACK_START:STACK_START + 12],
                    "variables": {n: m.ram[VARIABLES_START + i] for i, n in enumerate(names)},
                    "time": m.time,
                })
                if m.halted or len(shots) == limit:
                    break
            m.step()
        return commands, shots

    try:
        watched = snapshots(editor.value)
    except (StackError, AssemblyError):
        watched = None
    return (watched,)


@app.cell
def _(mo, watched):
    ram_step = mo.ui.slider(0, max(1, len(watched[1]) - 1) if watched else 1, value=0,
                            label="step", show_value=True, full_width=True)
    return (ram_step,)


@app.cell
def _(
    STACK_START,
    TRANSLATIONS,
    editor,
    listing,
    mo,
    pile,
    ram_step,
    signed,
    watched,
):
    def watch():
        if watched is None:
            return mo.md("*(Fix the program above first.)*")
        commands, shots = watched
        shot = shots[min(ram_step.value, len(shots) - 1)]
        depth = max(s["sp"] for s in shots) - STACK_START
        slots = min(max(4, depth + 1), 12)
        source = editor.value.splitlines()
        if shot["next"] is None:
            current, code, said = None, [], "The program has stopped."
        else:
            number, _, command, arg = commands[shot["next"]]
            current = number - 1
            code = TRANSLATIONS[command](arg, shot["next"])
            said = f"Next: `{command}{' ' + arg if arg else ''}`"
        variables = "  \n".join(f"`{n}` = {signed(v)}" for n, v in shot["variables"].items())
        return mo.vstack([
            ram_step,
            mo.hstack([
                listing(source, current),
                mo.vstack([mo.md(said), listing([c if ":" in c else "    " + c for c in code])]),
                mo.vstack([mo.md(f"`sp` = RAM[0] = {shot['sp']}"),
                           pile(shot["cells"][:slots], shot["sp"] - STACK_START, STACK_START)]),
                mo.md(f"{variables}  \n\n{shot['time']} ticks so far"
                      + ("" if len(shots) < 400 else "  \n*(only the first 400 commands are shown)*")),
            ], justify="start", gap=2, align="start"),
        ])

    watch()
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## The price

    The stack program for 1 + … + 10 runs about ten times as many instructions as the
    hand-written loop in the instructions notebook. Every command moves numbers through
    RAM: even `push n` followed by `pop total` goes through the stack instead of copying
    directly. That's the cost of a translator that looks at one command at a time and
    always does the same thing for it. In return, the program is written once in a few
    clear lines, and no one had to think about where `5 + 3` is kept.

    A smarter translator could notice such pairs and skip the stack. We keep it plain, so
    that every translation can be read on its own.
    """)


@app.cell
def _(EXAMPLES, Machine, PROGRAMS, StackMachine, mo, run_translated):
    _text = EXAMPLES["1 + 2 + … + n"]
    _, _variables, _m = run_translated(_text)
    _hand = Machine(PROGRAMS["total_to_n"], [10])
    _hand.run()
    _s = StackMachine(_text)
    mo.md(
        f"For n = 10 the hand-written program takes **{_hand.time}** ticks. The stack program "
        f"runs {_s.run()} commands, which take **{_m.time}** ticks. "
        f"Both get {_hand.ram[1]}, and {_variables['total']}."
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Checking the translator

    Every check runs a stack program twice, translated on the machine and directly on the
    stack reference, and compares the stack and the variables at the end.

    - **Every command** on pairs of numbers, including negative ones and 4095, the largest
      `push`.
    - **The examples**, with several inputs.
    - **Random expressions:** a random calculation like `((3 - 7) & 12) < -5`, turned into
      stack commands. The answer has to match Python's too.
    - **On the chips:** one short program on the CPU chip from the CPU notebook, gate by
      gate. It takes a few hundred ticks, so only one.
    """)


@app.cell
def _(
    Computer,
    EXAMPLES,
    StackMachine,
    checks,
    random,
    run_translated,
    signed,
):
    def agree(text, computer=None):
        stack, variables, _ = run_translated(text, computer) if computer else run_translated(text)
        s = StackMachine(text)
        s.run()
        return (stack, variables) == (s.stack, s.variables)

    def number(v):
        """Stack text that pushes v, which may be negative."""
        return f"push {-v}\nneg" if v < 0 else f"push {v}"

    def expression(rng, depth):
        """A random calculation as (stack text, its value in Python)."""
        if depth == 0 or rng.random() < 0.3:
            v = rng.randrange(-50, 51)
            return number(v), v
        if rng.random() < 0.2:
            text, v = expression(rng, depth - 1)
            command = rng.choice(["neg", "not"])
            return f"{text}\n{command}", -v if command == "neg" else ~v
        (a, x), (b, y) = expression(rng, depth - 1), expression(rng, depth - 1)
        command = rng.choice(["add", "sub", "and", "or", "eq", "lt", "gt"])
        value = {"add": x + y, "sub": x - y, "and": x & y, "or": x | y,
                 "eq": -(x == y), "lt": -(x < y), "gt": -(x > y)}[command]
        return f"{a}\n{b}\n{command}", value

    with checks("the translator against the reference") as check_stack:
        _values = [0, 1, 5, 4095, -1, -3, -4095]
        for _command in ("add", "sub", "and", "or", "eq", "lt", "gt"):
            for _x in _values:
                for _y in _values:
                    check_stack(agree(f"{number(_x)}\n{number(_y)}\n{_command}"), f"{_x} {_command} {_y}")
        for _command in ("neg", "not"):
            for _x in _values:
                check_stack(agree(f"{number(_x)}\n{_command}"), f"{_command} {_x}")
        for _n in (0, 1, 5, 30):
            _text = EXAMPLES["1 + 2 + … + n"].replace("push 10", f"push {_n}")
            check_stack(agree(_text) and run_translated(_text)[1]["total"] == _n * (_n + 1) // 2, f"sum to {_n}")
        for _a, _b in [(7, 19), (19, 7), (4, 4), (0, 4095)]:
            _text = EXAMPLES["the larger of two"].replace("push 7\npop a", f"push {_a}\npop a").replace("push 19\npop b", f"push {_b}\npop b")
            check_stack(run_translated(_text)[1]["larger"] == max(_a, _b), f"larger of {_a} and {_b}")
        _rng = random.Random(8)
        for _ in range(40):
            _text, _value = expression(_rng, 4)
            check_stack(agree(_text) and [signed(v) for v in run_translated(_text)[0]] == [_value],
                        "a random expression")
        check_stack(agree(EXAMPLES["(5 + 3) - 2"] + "push 6\npush 6\neq", Computer), "on the CPU chip")
    check_stack
    return (agree,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Next

    The stack language can calculate, choose and repeat, but a program is still one long
    list. The next step is **functions**: a named piece of program that can be used from
    many places, with its own inputs and its own variables, and that comes back to where it
    was called from. The stack is what makes that work. After that, a small language with
    ordinary expressions like `total = total + n`, translated into stack commands.
    """)


@app.cell
def _(EXAMPLES, StackError, agree, translate):
    def test_examples_agree_with_the_reference():
        for text in EXAMPLES.values():
            assert agree(text)

    def test_same_as_the_library_version():
        from nand.stack import translate as library_translate

        for text in EXAMPLES.values():
            assert translate(text) == library_translate(text)

    def test_mistakes_are_reported_with_their_line():
        import pytest

        for text, line in [("push 1\npusj 2", 2), ("push 5000", 1), ("goto nowhere", 1), ("push sp", 1)]:
            with pytest.raises(StackError, match=f"line {line}:"):
                translate(text)

    return


if __name__ == "__main__":
    app.run()
