"""The stack language: the translated programs must do what the reference does."""

import random

import pytest

from nand.assembler import assemble
from nand.machine import Computer, signed
from nand.stack import COMMANDS, StackError, StackMachine, run_translated, translate


def reference(text):
    s = StackMachine(text)
    s.run()
    return s.stack, s.variables


def agree(text, computer=None):
    kwargs = {"computer": computer} if computer else {}
    stack, variables, _ = run_translated(text, **kwargs)
    return (stack, variables) == reference(text)


def number(v):
    """Stack text that pushes v, which may be negative."""
    return f"push {-v}\nneg" if v < 0 else f"push {v}"


VALUES = [0, 1, 5, 4095, -1, -3, -4095]


def test_every_command_on_pairs_of_numbers():
    for command in ("add", "sub", "and", "or", "eq", "lt", "gt"):
        for x in VALUES:
            for y in VALUES:
                assert agree(f"{number(x)}\n{number(y)}\n{command}"), (command, x, y)
    for command in ("neg", "not"):
        for x in VALUES:
            assert agree(f"{number(x)}\n{command}"), (command, x)


def test_true_is_minus_one_and_false_is_zero():
    assert reference("push 2\npush 3\nlt\npush 2\npush 3\ngt\npush 4\npush 4\neq")[0] == [0xFFFF, 0, 0xFFFF]


def test_push_pop_and_variables():
    text = "push 7\npop x\npush x\npush x\nadd\npop y\npush y"
    stack, variables, _ = run_translated(text)
    assert stack == [14] and variables == {"x": 7, "y": 14}


SUM = """
push 10
pop n
push 0
pop total
label loop
push n
if-goto body
goto done
label body
push total
push n
add
pop total
push n
push 1
sub
pop n
goto loop
label done
"""

LARGER = """
push 7
pop a
push 19
pop b
push a
push b
lt
if-goto b_wins
push a
pop larger
goto end
label b_wins
push b
pop larger
label end
"""


def test_examples():
    assert run_translated(SUM)[1]["total"] == 55
    assert run_translated(LARGER)[1]["larger"] == 19
    assert run_translated(LARGER.replace("19", "3"))[1]["larger"] == 7
    assert agree(SUM) and agree(LARGER)


def expression(rng, depth):
    """A random expression as (stack text, its value as a Python number)."""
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


def test_random_expressions():
    rng = random.Random(8)
    for _ in range(60):
        text, value = expression(rng, 4)
        stack, _, _ = run_translated(text)
        assert [signed(v) for v in stack] == [value] and agree(text), text


def test_on_the_cpu_chip():
    text = "push 5\npush 3\nadd\npush 2\nsub\npush 6\npush 6\neq"
    assert agree(text, computer=Computer)


@pytest.mark.parametrize("text, line", [
    ("push 1\npusj 2", 2),
    ("push 5000", 1),
    ("add 3", 1),
    ("goto nowhere", 1),
    ("label a\nlabel a", 2),
    ("pop 3", 1),
    ("push sp", 1),
    ("label x\npush x", 2),
])
def test_mistakes(text, line):
    with pytest.raises(StackError, match=f"line {line}:"):
        translate(text)


def test_empty_stack_in_the_reference():
    with pytest.raises(StackError, match="empty"):
        StackMachine("push 1\nadd").run()


def test_translation_assembles_for_every_command():
    for command, words in COMMANDS.items():
        text = "label a\n" + (f"{command} a" if command in ("label", "goto", "if-goto") else
                             f"{command} x" if words else command)
        if command == "label":
            text = "label b"
        assemble(translate(text))
