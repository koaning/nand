"""Every level of the book can be solved, and the grader says so."""

import importlib.util
from pathlib import Path

import pytest

from nand import DFF, ChipView, Nand, gates
from nand.core import Chip
from nand.levels import PART_NOTES, Editor, chip_signature, chip_usage, glossary_data, part_name

BOOK = Path(__file__).resolve().parent.parent / "book"

# what a reader might write for each level, using only the parts that level allows
SOLUTIONS = {
    "Not": """
def Not(a):
    return Nand(a, a)
""",
    "And": """
def And(a, b):
    return Not(Nand(a, b))
""",
    "Or": """
def Or(a, b):
    return Nand(Not(a), Not(b))
""",
    "Xor": """
def Xor(a, b):
    return And(Or(a, b), Nand(a, b))
""",
    "Mux": """
def Mux(a, b, sel):
    return Nand(Nand(a, Not(sel)), Nand(b, sel))
""",
    "DMux": """
def DMux(x, sel):
    return {'a': And(x, Not(sel)), 'b': And(x, sel)}
""",
    "Not16": """
def Not16(a: Bus[16]) -> Bus[16]:
    return [Not(w) for w in a]
""",
    "And16": """
def And16(a: Bus[16], b: Bus[16]) -> Bus[16]:
    return [And(x, y) for x, y in zip(a, b)]
""",
    "Mux16": """
def Mux16(a: Bus[16], b: Bus[16], sel) -> Bus[16]:
    return [Mux(x, y, sel) for x, y in zip(a, b)]
""",
    "Or8Way": """
def Or8Way(a: Bus[8]):
    low = Or(Or(a[0], a[1]), Or(a[2], a[3]))
    high = Or(Or(a[4], a[5]), Or(a[6], a[7]))
    return Or(low, high)
""",
    "HalfAdder": """
def HalfAdder(a, b):
    return {'sum': Xor(a, b), 'carry': And(a, b)}
""",
    "FullAdder": """
def FullAdder(a, b, c):
    first = HalfAdder(a, b)
    second = HalfAdder(first.sum, c)
    return {"sum": second.sum, "carry": Or(first.carry, second.carry)}
""",
    "Add16": """
def Add16(a: Bus[16], b: Bus[16]) -> Bus[16]:
    out, carry = [], 0
    for i in range(16):
        step = FullAdder(a[i], b[i], carry)
        out.append(step.sum)
        carry = step.carry
    return out
""",
    "Inc16": """
def Inc16(a: Bus[16]) -> Bus[16]:
    return Add16(a, 1)
""",
    "IsZero16": """
def IsZero16(a: Bus[16]):
    return Not(Or(Or8Way(a[:8]), Or8Way(a[8:])))
""",
    "Prep": """
def Prep(a: Bus[16], zero, negate) -> Bus[16]:
    zeroed = Mux16(a, 0, zero)
    return Mux16(zeroed, Not16(zeroed), negate)
""",
    "ALU": """
def ALU(x: Bus[16], y: Bus[16], zx, nx, zy, ny, f, no) -> {"out": Bus[16], "zr": Bit, "ng": Bit}:
    a = Prep(x, zx, nx)
    b = Prep(y, zy, ny)
    result = Mux16(And16(a, b), Add16(a, b), f)
    out = Mux16(result, Not16(result), no)
    return {"out": out, "zr": IsZero16(out), "ng": out[15]}
""",
    "BitRegister": """
def BitRegister(x, load):
    out = Wire()
    out.drive(DFF(Mux(out, x, load)))
    return out
""",
    "Register": """
def Register(x: Bus[16], load) -> Bus[16]:
    return [BitRegister(b, load) for b in x]
""",
    "DMux8Way": """
def DMux8Way(x, sel: Bus[3]) -> Bus[8]:
    def split(w, s):
        if not s:
            return [w]
        half = DMux(w, s[-1])
        return split(half.a, s[:-1]) + split(half.b, s[:-1])
    return split(x, sel)
""",
    "Mux4Way16": """
def Mux4Way16(a: Bus[16], b: Bus[16], c: Bus[16], d: Bus[16], sel: Bus[2]) -> Bus[16]:
    return Mux16(Mux16(a, b, sel[0]), Mux16(c, d, sel[0]), sel[1])
""",
    "Mux8Way16": """
def Mux8Way16(
    a: Bus[16], b: Bus[16], c: Bus[16], d: Bus[16],
    e: Bus[16], f: Bus[16], g: Bus[16], h: Bus[16], sel: Bus[3],
) -> Bus[16]:
    return Mux16(Mux4Way16(a, b, c, d, sel[:2]), Mux4Way16(e, f, g, h, sel[:2]), sel[2])
""",
    "RAM8": """
def RAM8(x: Bus[16], load, address: Bus[3]) -> Bus[16]:
    loads = DMux8Way(load, address)
    registers = [Register(x, one_load) for one_load in loads]
    return Mux8Way16(*registers, address)
""",
    "RAM64": """
def RAM64(x: Bus[16], load, address: Bus[6]) -> Bus[16]:
    loads = DMux8Way(load, address[3:])
    rams = [RAM8(x, one_load, address[:3]) for one_load in loads]
    return Mux8Way16(*rams, address[3:])
""",
    "PC": """
def PC(x: Bus[16], load, inc, reset) -> Bus[16]:
    out = Bus.new(16)
    counted = Mux16(out, Inc16(out), inc)
    jumped = Mux16(counted, x, load)
    cleared = Mux16(jumped, 0, reset)
    out.drive(Register(cleared, 1))
    return out
""",
}


def chapter(name):
    spec = importlib.util.spec_from_file_location(name, BOOK / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    _, defs = module.app.run()  # stops before the editors (no browser), after LEVELS
    return defs.get("BEFORE", [Nand]), defs["LEVELS"]


@pytest.mark.parametrize("name", ["gates", "mux", "alu", "memory"])
def test_every_level_solves(name):
    before, levels = chapter(name)
    parts = {part_name(c): c for c in before}
    for level in levels.values():
        start = level.attempt(level.starter(list(parts.values())), parts)
        assert not start.solved and start.error == "Replace the ... with your wiring.", (level.name, start.error)
        got = level.attempt("from parts import *\n" + SOLUTIONS[level.name], parts)
        assert got.solved, (level.name, got.error, got.rows)
        parts[level.name] = getattr(gates, level.name)


def test_wrong_answers_are_marked():
    _, levels = chapter("alu")
    got = levels["HalfAdder"].attempt("def HalfAdder(a, b): return {'sum': a, 'carry': b}", {})
    assert got.chip and not got.solved and 0 < got.right < len(got.rows)
    assert "off" in got._repr_html_()
    wrong_shape = levels["Add16"].attempt("def Add16(a: Bit, b): return b", {})
    assert wrong_shape.error == "a should be a Bus[16]."


def test_sequential_grading_and_errors():
    before, levels = chapter("memory")
    parts = {part_name(c): c for c in before}
    bit_reg = levels["BitRegister"]

    # Combinational pass-through fails with partial ticks and marks wrong cells
    passthrough = bit_reg.attempt("def BitRegister(x, load): return x", parts)
    assert passthrough.chip and not passthrough.solved
    assert 0 < passthrough.right < len(passthrough.rows)
    assert passthrough.dffs == 0
    html = passthrough._repr_html_()
    assert "off" in html and "<th>t</th>" in html and "class='tick'" in html

    # DFF ignoring load also fails with partial ticks and reports 1 DFF
    no_load = bit_reg.attempt("from parts import DFF\ndef BitRegister(x, load): return DFF(x)", parts)
    assert no_load.chip and not no_load.solved
    assert 0 < no_load.right < len(no_load.rows)
    assert no_load.status()["dffs"] == 1
    assert no_load.status()["sequential"] is True
    assert "off" in no_load._repr_html_()

    # Feedback loop without a DFF produces a clean error message
    loop = bit_reg.attempt(
        "from parts import Mux\ndef BitRegister(x, load):\n    out = Wire()\n    out.drive(Mux(out, x, load))\n    return out\n",
        parts,
    )
    assert loop.chip is None and not loop.solved
    assert "DFF" in loop.error

    # Undriven Wire() produces a clean error message
    undriven = bit_reg.attempt("def BitRegister(x, load):\n    out = Wire()\n    return out\n", parts)
    assert undriven.chip is None and not undriven.solved
    assert "drive" in undriven.error

    # Solved BitRegister and combinational DMux8Way report accurate dffs and sequential flags
    solved_bit = bit_reg.attempt("from parts import *\n" + SOLUTIONS["BitRegister"], parts)
    assert solved_bit.solved
    assert solved_bit.status()["dffs"] == 1
    assert solved_bit.status()["sequential"] is True

    dmux = levels["DMux8Way"].attempt("from parts import *\n" + SOLUTIONS["DMux8Way"], parts)
    assert dmux.solved
    assert dmux.status()["dffs"] == 0
    assert dmux.status()["sequential"] is False
    assert "<th>t</th>" not in dmux._repr_html_()

    # PC with wrong priority order (load after reset, or inc after load) fails
    pc_parts = parts | {"Register": gates.Register}
    bad_reset = levels["PC"].attempt(
        "from parts import *\n"
        "def PC(x: Bus[16], load, inc, reset) -> Bus[16]:\n"
        "    out = Bus.new(16)\n"
        "    counted = Mux16(out, Inc16(out), inc)\n"
        "    cleared = Mux16(counted, 0, reset)\n"
        "    jumped = Mux16(cleared, x, load)\n"
        "    out.drive(Register(jumped, 1))\n"
        "    return out\n",
        pc_parts,
    )
    assert bad_reset.chip and not bad_reset.solved
    assert 0 < bad_reset.right < len(bad_reset.rows)

    bad_inc = levels["PC"].attempt(
        "from parts import *\n"
        "def PC(x: Bus[16], load, inc, reset) -> Bus[16]:\n"
        "    out = Bus.new(16)\n"
        "    jumped = Mux16(out, x, load)\n"
        "    counted = Mux16(jumped, Inc16(out), inc)\n"
        "    cleared = Mux16(counted, 0, reset)\n"
        "    out.drive(Register(cleared, 1))\n"
        "    return out\n",
        pc_parts,
    )
    assert bad_inc.chip and not bad_inc.solved
    assert 0 < bad_inc.right < len(bad_inc.rows)

    # RAM64 ignoring inner slot (address[:3]) or outer bank (address[3:]) must fail
    ram64_parts = parts | {"DMux8Way": gates.DMux8Way, "Mux8Way16": gates.Mux8Way16, "RAM8": gates.RAM8}
    bad_slot = levels["RAM64"].attempt(
        "from parts import *\n"
        "def RAM64(x: Bus[16], load, address: Bus[6]) -> Bus[16]:\n"
        "    loads = DMux8Way(load, address[3:])\n"
        "    rams = [RAM8(x, one_load, 0) for one_load in loads]\n"
        "    return Mux8Way16(*rams, address[3:])\n",
        ram64_parts,
    )
    assert bad_slot.chip and not bad_slot.solved
    assert 0 < bad_slot.right < len(bad_slot.rows)

    bad_bank = levels["RAM64"].attempt(
        "from parts import *\n"
        "def RAM64(x: Bus[16], load, address: Bus[6]) -> Bus[16]:\n"
        "    return RAM8(x, load, address[:3])\n",
        ram64_parts,
    )
    assert bad_bank.chip and not bad_bank.solved
    assert 0 < bad_bank.right < len(bad_bank.rows)


def test_chip_source_captured_cleanly():
    assert Nand.source == ""
    assert DFF.source == ""
    for c in (gates.DMux, gates.Mux, gates.BitRegister):
        assert c.source.startswith(f"def {c.name}("), c.source
        assert "@chip" not in c.source


def test_chip_view_supports_primitives_and_catalog_switching():
    nand_view = ChipView(Nand)
    assert nand_view.glossary is False
    assert nand_view.crumbs == ["Nand"]
    assert len(nand_view.rows) == 4
    assert nand_view.nand_count == 1 and nand_view.dff_count == 0
    assert nand_view.wire_values["out:out"] == 1
    nand_view.values = {"a": 1, "b": 1}
    assert nand_view.wire_values["out:out"] == 0

    dff_view = ChipView(DFF)
    assert dff_view.crumbs == ["DFF"]
    assert dff_view.dff_count == 1
    assert dff_view.rows == []
    assert dff_view.wire_values["out:out"] == 0
    dff_view.values = {"x": 1}
    dff_view._on_msg(None, {"tick": 1}, [])
    assert dff_view.wire_values["out:out"] == 1
    assert dff_view.time == 1
    assert dff_view.history == [[1, 1, 1]]

    catalog = {"Nand": Nand, "DFF": DFF, "DMux": gates.DMux, "BitRegister": gates.BitRegister}
    view = ChipView(Nand, catalog=catalog)
    assert view.glossary is True
    assert view.crumbs == ["Nand"]
    assert len(view.rows) == 4

    view._on_msg(None, {"select": "BitRegister"}, [])
    assert view.graph["name"] == "BitRegister"
    assert view.crumbs == ["BitRegister"]
    assert view.dff_count == 1
    assert view.rows == []
    view.values = {"x": 1, "load": 1}
    view._on_msg(None, {"tick": 1}, [])
    assert len(view.history) == 1

    # Switching resets history and updates graph/rows/dff_count
    view._on_msg(None, {"select": "DMux"}, [])
    assert view.graph["name"] == "DMux"
    assert view.crumbs == ["DMux"]
    assert view.dff_count == 0
    assert len(view.rows) == 4
    assert view.history == []

    view._on_msg(None, {"select": "DFF"}, [])
    assert view.graph["name"] == "DFF"
    assert view.crumbs == ["DFF"]
    assert view.dff_count == 1
    assert view.history == []


@pytest.mark.parametrize("name", ["gates", "mux", "alu", "memory"])
def test_glossary_data_static_for_every_chapter(name):
    before, levels = chapter(name)
    earlier_levels = list(levels.keys())[:-1]
    chips, entries = glossary_data(before, levels=earlier_levels)
    expected = [c.name for c in before if isinstance(c, Chip)] + earlier_levels
    assert list(chips.keys()) == expected
    assert list(entries.keys()) == expected
    assert "Wire" not in entries
    for entry_name, meta in entries.items():
        assert meta["name"] == entry_name
        assert meta["signature"] == chip_signature(chips[entry_name])
        assert meta["summary"] == PART_NOTES[entry_name]
        assert meta["summary"] != ""
        if chips[entry_name].is_primitive:
            assert meta["origin"] == "primitive"
            assert meta["source"] == ""
        else:
            assert meta["origin"] == "reference"
            assert f"def {entry_name}(" in meta["source"]
        assert isinstance(meta["nands"], int)
        assert isinstance(meta["dffs"], int)


def test_glossary_usage_and_saved_reconstruction():
    for multi in (gates.DMux, gates.HalfAdder, gates.FullAdder, gates.ALU):
        usage = chip_usage(multi)
        assert multi.name in usage
        for out_name in multi.outputs:
            assert f".{out_name}" in usage
    assert chip_usage(gates.Not) == ""
    assert chip_usage(gates.Mux16) == ""

    before, levels = chapter("memory")
    # Valid saved solutions including cross-chapter Inc16 calling Add16 (not in memory BEFORE)
    valid_saved = {
        "Not": "from parts import Nand\n" + SOLUTIONS["Not"],
        "DMux": "from parts import And, Not\n" + SOLUTIONS["DMux"],
        "Inc16": "from parts import Add16\n" + SOLUTIONS["Inc16"],
    }
    bit_attempt = levels["BitRegister"].attempt(
        "from parts import DFF, Mux\n" + SOLUTIONS["BitRegister"],
        {part_name(c): c for c in before},
    )
    reg_attempt = levels["Register"].attempt(levels["Register"].starter(before), {part_name(c): c for c in before})
    chips, entries = glossary_data(before, attempts=(bit_attempt, reg_attempt), saved=valid_saved)

    assert entries["Nand"]["origin"] == "primitive"
    assert entries["DFF"]["origin"] == "primitive"
    assert "Wire" not in entries
    assert entries["Not"]["origin"] == "yours"
    assert chips["Not"] is not gates.Not
    assert entries["DMux"]["origin"] == "yours"
    assert entries["Inc16"]["origin"] == "yours"
    assert chips["Inc16"] is not gates.Inc16
    assert entries["BitRegister"]["origin"] == "yours"
    assert chips["BitRegister"] is bit_attempt.chip
    assert entries["Register"]["origin"] == "reference"
    assert chips["Register"] is gates.Register
    assert entries["Mux"]["origin"] == "reference"

    # Invalid saved code falls back cleanly to reference without raising
    bad_saved = {
        "Not": "from parts import Nand\ndef Not(a: Bit) -> Bit:\n    return ...\n",  # incomplete
        "And": "def And(a, b):\n    return (\n",  # syntax error
        "Or": "def Or(x, y): return Nand(x, y)\n",  # wrong pin names
        "Xor": "def Xor(a, b): return a\n",  # functionally wrong
        "Mux16": "def Mux16(a: Bit, b: Bit, sel: Bit) -> Bit: return a\n",  # wrong widths
        "Inc16": "def Inc16(a: Bus[16]) -> Bus[16]: return a\n",  # functionally wrong wide chip
    }
    _, fallback = glossary_data(before, attempts=(), saved=bad_saved)
    for entry_name in bad_saved:
        assert fallback[entry_name]["origin"] == "reference", entry_name
        assert f"def {entry_name}(" in fallback[entry_name]["source"]


def test_memory_starter_imports_wire():
    before, levels = chapter("memory")
    parts = {part_name(c): c for c in before}
    bit_reg = levels["BitRegister"]

    starter = bit_reg.starter(before)
    import_header = starter.split("\n\ndef ")[0]
    assert "Wire" in import_header
    start = bit_reg.attempt(starter, parts)
    assert not start.solved and start.error == "Replace the ... with your wiring."

    # Explicit import of Wire from parts passes
    explicit = bit_reg.attempt("from parts import DFF, Mux, Wire\n" + SOLUTIONS["BitRegister"], parts)
    assert explicit.solved, (explicit.error, explicit.rows)

    # Backward compatibility: previously saved solutions omitting Wire from imports still pass
    compat = bit_reg.attempt("from parts import DFF, Mux\n" + SOLUTIONS["BitRegister"], parts)
    assert compat.solved, (compat.error, compat.rows)

    # Editor registers Wire with empty input pins for autocomplete
    editor = Editor(parts=before)
    assert editor.parts["Wire"] == []


@pytest.mark.parametrize("name", ["gates", "mux", "alu"])
def test_earlier_chapters_do_not_import_wire(name):
    before, levels = chapter(name)
    parts = list(before)
    for level in levels.values():
        import_header = level.starter(parts).split("\n\ndef ")[0]
        assert "Wire" not in import_header
        parts.append(getattr(gates, level.name))


def test_editor_esm_checks_syntax_tree_for_comments_and_strings():
    assert "syntaxTree" in Editor._esm
    assert '"Comment"' in Editor._esm
    assert '"String"' in Editor._esm
