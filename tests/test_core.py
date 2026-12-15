import pytest

from nand import Nand, Wire, chip


@chip
def Not(a):
    return Nand(a, a)


@chip
def And(a, b):
    return Not(Nand(a, b))


@chip
def Or(a, b):
    return Nand(Not(a), Not(b))


@chip
def Xor(a, b):
    return And(Or(a, b), Nand(a, b))


@chip
def HalfAdder(a, b) -> {"sum": int, "carry": int}:
    return {"sum": Xor(a, b), "carry": And(a, b)}


def test_xor():
    assert Xor(0, 0) == 0
    assert Xor(0, 1) == 1
    assert Xor(1, 0) == 1
    assert Xor(1, 1) == 0


def test_half_adder():
    assert HalfAdder(1, 1) == {"sum": 0, "carry": 1}
    assert HalfAdder(a=1, b=0) == {"sum": 1, "carry": 0}


def test_recording_builds_parts():
    assert [p.chip.name for p in Xor.parts] == ["Or", "Nand", "And"]
    assert Xor.inputs == ["a", "b"]
    assert Xor.outputs == ["out"]


def test_nand_count():
    assert Not.nand_count() == 1
    assert Xor.nand_count() == 6


def test_truth_table():
    tt = HalfAdder.truth_table()
    assert len(tt) == 4
    assert tt.rows[3] == {"a": 1, "b": 1, "sum": 0, "carry": 1}


def test_wires_outside_chip_body_raise():
    with pytest.raises(RuntimeError):
        Not(Wire("x"))


def test_wrong_return_names_raise():
    with pytest.raises(TypeError):
        @chip
        def Bad(a) -> {"x": int}:
            return {"y": a}


def test_checks_collects_everything():
    from nand import checks

    with checks() as check:
        check(Xor(1, 1) == 0)
        check(Xor(1, 1) == 1)  # fails, keeps going
        check(And(1, 1) == 1)
    assert not check
    assert [r.ok for r in check.results] == [True, False, True]
    assert check.failures[0].expr == "Xor(1, 1) == 1"
    assert check.failures[0].calls == [("Xor", {"a": 1, "b": 1}, 0)]
    assert "2/3 checks passed" in repr(check)


def test_checks_in_pytest_style():
    from nand import checks

    with checks() as check:
        for a in (0, 1):
            for b in (0, 1):
                check(HalfAdder(a, b) == {"sum": a ^ b, "carry": a & b})
    assert check


def test_multi_output_attribute_access():
    @chip
    def FullAdder(a, b, c) -> {"sum": int, "carry": int}:
        h1 = HalfAdder(a, b)
        h2 = HalfAdder(h1.sum, c)
        return {"sum": h2.sum, "carry": Or(h1.carry, h2.carry)}

    r = FullAdder(1, 1, 1)
    assert (r.sum, r.carry) == (1, 1)
    assert r["carry"] == 1
    s, c = FullAdder(1, 0, 0)
    assert (s, c) == (1, 0)
    assert FullAdder(0, 1, 1) == {"sum": 0, "carry": 1}
    assert FullAdder(0, 1, 1) == (0, 1)
    assert repr(r) == "(sum=1, carry=1)"
    with pytest.raises(AttributeError, match="outputs are"):
        r.total


# -- buses ---------------------------------------------------------------------

from nand import Bit, Bus  # noqa: E402


@chip
def Not4(a: Bus[4]) -> Bus[4]:
    return [Not(w) for w in a]


@chip
def Add4(a: Bus[4], b: Bus[4]) -> {"sum": Bus[4], "carry": Bit}:
    out, carry = [], 0
    for x, y in zip(a, b):
        h1 = HalfAdder(x, y)
        h2 = HalfAdder(h1.sum, carry)
        out.append(h2.sum)
        carry = Or(h1.carry, h2.carry)
    return {"sum": out, "carry": carry}


def test_bus_pins_take_and_give_numbers():
    assert Not4(0b0101) == 0b1010
    assert Not4.widths == {"a": 4, "out": 4}
    assert repr(Not4) == "<chip Not4(a[4]) -> out[4]>"
    for a in range(16):
        for b in range(16):
            assert Add4(a, b) == {"sum": (a + b) % 16, "carry": (a + b) // 16}


def test_bus_values_wrap_to_the_pin_width():
    assert Not4(-1) == 0  # -1 is 1111 in two's complement
    assert Not4(16) == 15


def test_bus_bit_zero_is_least_significant():
    @chip
    def Low(a: Bus[4]) -> Bit:
        return a[0]

    assert (Low(1), Low(8)) == (1, 0)
    assert Low([1, 0, 0, 0]) == 1


def test_bus_slicing_and_joining():
    @chip
    def Swap(a: Bus[4]) -> Bus[4]:
        assert isinstance(a[2:], Bus) and len(a) == 4
        return a[2:] + a[:2]

    assert Swap(0b0111) == 0b1101
    assert Swap.nand_count() == 0


def test_constants_in_a_chip_body():
    @chip
    def Inc4(a: Bus[4]) -> Bus[4]:
        return Add4(a, 1).sum

    @chip
    def High(a: Bit) -> Bit:
        return Or(a, 1)

    assert [Inc4(a) for a in (0, 6, 15)] == [1, 7, 0]
    assert (High(0), High(1)) == (1, 1)


def test_width_mismatches_are_explained():
    with pytest.raises(TypeError, match="Not4.a is 4 bits wide but got 2 bits"):
        @chip
        def Bad(a: Bus[2]) -> Bus[4]:
            return Not4(a)

    with pytest.raises(TypeError, match="single bit but got a 4-bit bus"):
        @chip
        def Bad2(a: Bus[4]) -> Bit:
            return Not(a)

    with pytest.raises(TypeError, match="output out is 4 bits wide but got 3 bits"):
        @chip
        def Bad3(a: Bus[4]) -> Bus[4]:
            return a[:3]

    with pytest.raises(TypeError, match="no inputs named"):
        Not4(b=1)


def test_truth_table_with_buses_and_its_limit():
    tt = Not4.truth_table()
    assert len(tt) == 16
    assert tt.rows[5] == {"a": 5, "out": 10}

    @chip
    def Not16(a: Bus[16]) -> Bus[16]:
        return [Not(w) for w in a]

    with pytest.raises(ValueError, match="too many for a truth table"):
        Not16.truth_table()
    assert "Not16" in Not16._repr_html_()


def test_widget_graph_draws_a_bus_as_one_net():
    from nand.widget import ChipView, chip_graph

    @chip
    def Inc4(a: Bus[4]) -> Bus[4]:
        return Add4(a, 1).sum

    g = chip_graph(Inc4)
    assert [(n["kind"], n.get("width")) for n in g["nodes"]] == [("in", 4), ("part", None), ("in", 4), ("out", 4)]
    assert all(e["src_bits"] == e["dst_bits"] == "" for e in g["edges"])
    assert len(g["edges"]) == 3  # a -> Add4.a, constant 1 -> Add4.b, Add4.sum -> out

    inner = chip_graph(Not4)  # every Not takes one bit of a and fills one bit of out
    assert sorted(e["src_bits"] for e in inner["edges"] if e["dst"][1] == "a") == ["[0]", "[1]", "[2]", "[3]"]
    assert sorted(e["dst_bits"] for e in inner["edges"] if e["dst"][0] == "out:out") == ["[0]", "[1]", "[2]", "[3]"]
    assert len({e["wire"] for e in inner["edges"] if e["dst"][1] == "a"}) == 1

    view = ChipView(Inc4)
    view.values = {"a": 6}
    assert view.wire_values["out:out"] == 7
    assert view.rows and len(view.rows) == 16
    view._on_msg(None, {"drill": 0}, [])
    assert view.crumbs == ["Inc4", "Add4"]
    assert view.rows == []  # 8 input bits: no table
    assert view.values == {"a": 6, "b": 1}  # drilling in keeps what the part was seeing
    assert view.wire_values["out:sum"] == 7
    view._on_msg(None, {"up": 0}, [])
    assert (view.crumbs, view.values) == (["Inc4"], {"a": 6})


def test_a_bus_value_shows_its_bits():
    from nand import Bits

    v = Not4(0b0101)
    assert isinstance(v, Bits) and repr(v) == "0b1010"
    assert repr(Bits(8, 16)) == "0b0000_0000_0000_1000"
    assert repr(Bits(5, 6)) == "0b00_0101"
    assert eval(repr(Bits(1234, 16))) == 1234
    assert v == 10 and v == 0b1010 and v != 11
    assert v == [0, 1, 0, 1]  # bit 0 first
    assert (v[0], v[1], len(v), list(v)) == (0, 1, 4, [0, 1, 0, 1])
    assert v[1:] == Bits(0b101, 3)
    assert (int(v), bin(v), f"{v:04b}", f"{v}") == (10, "0b1010", "1010", "0b1010")
    assert (Bits(0xFFFF, 16).signed, Bits(5, 16).signed, Not4(0).signed) == (-1, 5, -1)
    assert Not4(v) == 0b0101  # a bus value goes straight back into a chip
    assert Add4(a=3, b=4).sum == 7 and Add4(3, 4).carry == 0  # single bits stay 0/1
    assert {Bits(3, 4): "x"}[3] == "x"


def test_a_bus_value_refuses_to_compute():
    v = Not4(0)
    for attempt in (lambda: v + 1, lambda: 1 + v, lambda: v - 1, lambda: v & 1, lambda: ~v,
                    lambda: v << 1, lambda: -v, lambda: v * 2, lambda: v + v):
        with pytest.raises(TypeError, match="computing is what chips are for"):
            attempt()
    assert int(v) + 1 == 16
    with pytest.raises(AttributeError):
        v.value = 3
    with pytest.raises(TypeError, match="Not4.a is 4 bits wide but got 3 bits"):
        Not4(v[1:])


def test_failed_checks_show_bus_values_as_bits():
    from nand import checks

    with checks() as check:
        check(Not4(0b0101) == 0)
    assert "Not4(a=0b0101) → 0b1010" in repr(check)
