"""The stack language from 08_stack.py: a reference that runs it directly in Python,
and a translator that turns it into assembly for nand.assembler.

    push 5          # put the number 5 on top of the stack
    push x          # put a copy of variable x on top
    pop x           # take the top number off and keep it in variable x
    add  sub  and  or         # take y then x off, put x+y, x-y, x&y or x|y back
    neg  not                  # take x off, put -x or !x back
    eq  lt  gt                # take y then x off, put -1 (true) or 0 (false) back
    label loop                # give this place in the program a name
    goto loop                 # go on at `loop`
    if-goto loop              # take one number off; go to `loop` if it isn't 0
"""

import re

from .assembler import VARIABLES_START, assemble
from .machine import INSTRUCTIONS, SIZE, Machine, signed

# command -> how many words come after it
COMMANDS = {
    "push": 1, "pop": 1,
    "add": 0, "sub": 0, "and": 0, "or": 0, "neg": 0, "not": 0,
    "eq": 0, "lt": 0, "gt": 0,
    "label": 1, "goto": 1, "if-goto": 1,
}
NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]*$")
TRUE, FALSE = 0xFFFF, 0  # -1 and 0, as 16-bit numbers


class StackError(Exception):
    def __init__(self, line_number, line, message):
        super().__init__(f"line {line_number}: {message}\n    {line.strip()}")
        self.line_number = line_number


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


# ---------------------------------------------------------------- the reference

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
    """The stack language run directly in Python.

        s = StackMachine("push 5\\npush 3\\nadd")
        s.step()        # run one command
        s.run()         # run until the last command is done
        s.stack, s.variables
    """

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


# --------------------------------------------------------------- the translator

SP = 0  # the stack pointer: the address of the first free slot
ONE = 1  # always holds the number 1
TEMP = 2  # holds y while add, sub, ... work on x
STACK_START = 2048  # the stack grows upward from here
RESERVED = ("sp", "one", "temp")


def push_acc():
    """RAM[sp] = accumulator, then sp = sp + 1."""
    return ["STOREP sp", "LOAD sp", "ADD one", "STORE sp"]


def pop_acc():
    """sp = sp - 1, then accumulator = RAM[sp]."""
    return ["LOAD sp", "SUB one", "STORE sp", "LOADP sp"]


def two_numbers():
    """Take y and then x off the stack: temp = y, accumulator = x."""
    return pop_acc() + ["STORE temp"] + pop_acc()


def compare(k, test):
    """accumulator = x - y, then `test` jumps to _true{k} or not; push -1 or 0."""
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

START = ["SET 1", "STORE one", f"SET {STACK_START}", "STORE sp"]
END = ["_end: JUMP _end"]


def size(code):
    """How many instructions (not lines) a piece of assembly is."""
    return sum(1 for line in code if line.split(":")[-1].strip())


def translate(text):
    """Stack text -> assembly text."""
    commands, _, variables = parse(text)
    for number, line, _, arg in commands:
        if arg in RESERVED:
            raise StackError(number, line, f"{arg!r} is kept for the translator: {', '.join(RESERVED)}")
    out = [f"sp = {SP}", f"one = {ONE}", f"temp = {TEMP}"]
    out += [f"{name} = {VARIABLES_START + i}" for i, name in enumerate(variables)]
    out += ["# start: one = 1, sp = 2048"] + START
    for k, (_, _, command, arg) in enumerate(commands):
        out += [f"# {command}" + (f" {arg}" if arg else "")] + TRANSLATIONS[command](arg, k)
    out += ["# the end"] + END
    return "\n".join(line if line[0] == "#" or ":" in line or "=" in line else "    " + line for line in out)


def run_translated(text, computer=Machine, limit=1_000_000):
    """Translate, assemble and run. -> (stack, variables, the finished machine)."""
    _, _, names = parse(text)
    m = computer(assemble(translate(text)))
    m.run(limit)
    variables = {name: m.ram[VARIABLES_START + i] for i, name in enumerate(names)}
    return m.ram[STACK_START:m.ram[SP]], variables, m
