"""The assembler from 07_assembler.py: program text in, 16-bit instructions out.

    count = 3            # a name for a number
    loop:                # a label: the number of the next instruction
        LOAD count       # `count` means 3 here
        JUMPZ done
        SUB one          # a name that isn't defined anywhere becomes a variable
        ...
    done: JUMP done
"""

import re

from .machine import INSTRUCTIONS, SIZE, encode

VARIABLES_START = 1024  # the first address handed out to a variable
NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*$")


class AssemblyError(Exception):
    def __init__(self, line_number, line, message):
        super().__init__(f"line {line_number}: {message}\n    {line.strip()}")
        self.line_number = line_number


def split_line(text):
    """One line -> (label or None, list of words). Comments and spaces are dropped."""
    text = text.split("#")[0]
    label = None
    if ":" in text:
        label, text = text.split(":", 1)
        label = label.strip()
    return label, text.replace("=", " = ").split()


def assemble(text):
    """Program text -> list of 16-bit instructions."""
    lines = list(enumerate(text.splitlines(), start=1))
    names = {}  # name -> number, from labels and `name = number` lines
    kinds = {}  # name -> "label" or "name", for error messages

    def define(name, value, kind, number, line):
        if not NAME.match(name or ""):
            raise AssemblyError(number, line, f"{name!r} can't be a name: use letters, digits and _")
        if name.upper() in INSTRUCTIONS:
            raise AssemblyError(number, line, f"{name!r} is an instruction, so it can't also be a name")
        if name in names:
            raise AssemblyError(number, line, f"{name!r} is already defined")
        names[name], kinds[name] = value, kind

    # first pass: where is each label, and what do the `name = number` lines say
    count = 0
    for number, line in lines:
        label, words = split_line(line)
        if label is not None:
            define(label, count, "label", number, line)
        if len(words) == 3 and words[1] == "=":
            if not words[2].isdigit():
                raise AssemblyError(number, line, f"{words[0]} = needs a number, got {words[2]!r}")
            define(words[0], int(words[2]), "name", number, line)
        elif words:
            count += 1

    # second pass: turn each instruction into its number
    program, variables = [], {}
    for number, line in lines:
        _, words = split_line(line)
        if not words or (len(words) == 3 and words[1] == "="):
            continue
        name, args = words[0].upper(), words[1:]
        if name not in INSTRUCTIONS:
            raise AssemblyError(number, line, f"no instruction called {words[0]!r}")
        if name == "NOT":
            if args:
                raise AssemblyError(number, line, "NOT doesn't take a number")
            program.append(encode("NOT"))
            continue
        if len(args) != 1:
            raise AssemblyError(number, line, f"{name} needs exactly one number or name after it")
        arg = args[0]
        if arg.isdigit():
            value = int(arg)
        elif name.startswith("JUMP"):
            if kinds.get(arg) != "label":
                raise AssemblyError(number, line, f"{name} needs a label to jump to, and {arg!r} isn't one")
            value = names[arg]
        elif arg in names:
            value = names[arg]
        elif NAME.match(arg):
            if arg not in variables:
                variables[arg] = VARIABLES_START + len(variables)
            value = variables[arg]
        else:
            raise AssemblyError(number, line, f"{arg!r} is neither a number nor a name")
        if value >= SIZE:
            raise AssemblyError(number, line, f"{value} doesn't fit in 12 bits (0 to {SIZE - 1})")
        program.append(encode(name, value))
    return program
