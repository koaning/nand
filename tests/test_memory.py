"""Chips that remember: DFF, wires driven later, and stepping a simulation."""

import pytest

from nand import DFF, Bit, Bus, ChipView, Wire, checks, chip
from nand.gates import And, Inc16, Mux, Mux16, Not
from nand.widget import chip_graph


@chip
def BitRegister(x: Bit, load: Bit) -> Bit:
    out = Wire()
    out.drive(DFF(Mux(out, x, load)))
    return out


@chip
def Register(x: Bus[16], load: Bit) -> Bus[16]:
    return [BitRegister(b, load) for b in x]


@chip
def Counter(inc: Bit) -> Bus[16]:
    out = Bus.new(16)
    out.drive(Register(Mux16(out, Inc16(out), inc), 1))
    return out


def test_dff_gives_back_its_input_one_tick_later():
    d = DFF.sim()
    assert d.peek(x=1) == 0  # nothing has ticked yet
    assert d.step() == 1
    assert d.step(x=0) == 0
    assert (DFF.nand_count(), DFF.dff_count(), DFF.is_sequential) == (0, 1, True)


def test_step_keeps_inputs_and_counts_time():
    r = Register.sim()
    assert (r.out, r.time) == (0, 0)
    assert r.step(x=5, load=1) == 5
    assert r.step(load=0, x=9) == 5
    assert r.step() == 5
    assert (r.out, r.time, r.inputs) == (5, 3, {"x": 9, "load": 0})
    assert repr(r.out) == "0b0000_0000_0000_0101"
    assert r.peek(load=1) == 5 and r.time == 3  # looking doesn't tick
    assert r.step() == 9
    r.reset()
    assert (r.out, r.time, r.inputs) == (0, 0, {"x": 0, "load": 0})
    with pytest.raises(TypeError, match="no inputs named"):
        r.step(y=1)
    with pytest.raises(AttributeError, match="outputs are"):
        r.nope


def test_two_sims_do_not_share_memory():
    a, b = Register.sim(), Register.sim()
    a.step(x=7, load=1)
    assert (a.out, b.out) == (7, 0)


def test_a_bus_can_feed_back():
    c = Counter.sim()
    assert [int(c.step(inc=1)) for _ in range(3)] == [1, 2, 3]
    assert c.step(inc=0) == 3
    assert (Counter.dff_count(), Counter.is_sequential, Register.is_sequential, Mux.is_sequential) == (16, True, True, False)


def test_a_chip_that_remembers_cannot_be_called():
    with pytest.raises(TypeError, match=r"Register\.sim\(\)"):
        Register(5, 1)
    with pytest.raises(ValueError, match="trace"):
        Register.truth_table()
    assert "Register" in Register._repr_html_()


def test_plain_chips_can_be_stepped_too():
    m = Mux.sim()
    assert m.step(a=1, b=0, sel=0) == 1
    assert m.peek(sel=1) == 0


def test_trace():
    t = BitRegister.trace([{"x": 1, "load": 1}, {"load": 0}, {"x": 0}, {"load": 1}])
    assert t.columns == ["time", "x", "load", "out"]
    assert [r["out"] for r in t] == [1, 1, 1, 0]
    assert t.rows[2] == {"time": 3, "x": 0, "load": 0, "out": 1}
    assert "<table" in t._repr_html_() and "| time |" in t.to_markdown()


def test_a_loop_without_a_dff_is_refused():
    with pytest.raises(TypeError, match=r"loop that doesn't pass through a DFF.*Not \(part 1\), And \(part 2\)"):
        @chip
        def Chase(a: Bit) -> Bit:
            w = Wire()
            w.drive(And(Not(w), a))
            return w


def test_drive_mistakes_are_explained():
    with pytest.raises(TypeError, match="nothing drives it"):
        @chip
        def Forgot(a: Bit) -> Bit:
            return And(a, Wire())

    with pytest.raises(TypeError, match="already has a driver"):
        @chip
        def Input(a: Bit) -> Bit:
            a.drive(Not(a))
            return a

    with pytest.raises(TypeError, match="only one driver"):
        @chip
        def Twice(a: Bit) -> Bit:
            w = Wire()
            w.drive(a)
            w.drive(Not(a))
            return w

    with pytest.raises(TypeError, match="drive itself"):
        @chip
        def Self(a: Bit) -> Bit:
            w = Wire()
            w.drive(w)
            return w

    with pytest.raises(RuntimeError):
        Wire().drive(1)


def test_a_made_wire_can_simply_rename():
    @chip
    def Pass(a: Bit) -> {"same": Bit, "one": Bit}:
        w, k = Wire(), Wire()
        w.drive(a)
        k.drive(1)
        return {"same": w, "one": k}

    assert Pass(0) == (0, 1) and Pass(1) == (1, 1)


def test_checks_report_steps():
    with checks() as check:
        r = Register.sim()
        check(r.step(x=5, load=1) == 6)
    assert "Register.step(x=0b0000_0000_0000_0101, load=1) → 0b0000_0000_0000_0101" in repr(check)


def test_widget_graph_marks_the_wire_that_runs_backwards():
    g = chip_graph(BitRegister)
    assert [n["label"] for n in g["nodes"] if n["kind"] == "part"] == ["Mux", "DFF"]
    back = [e for e in g["edges"] if e.get("back")]
    assert [(e["src"], e["dst"]) for e in back] == [(("p1", "out"), ("p0", "a"))]
    cols = {n["label"]: n["col"] for n in g["nodes"]}
    assert (cols["Mux"], cols["DFF"], cols["out"]) == (1, 2, 3)


def test_widget_ticks_and_looks_inside_with_memory():
    view = ChipView(Register)
    assert (view.dff_count, view.time, view.rows) == (16, 0, [])
    view.values = {"x": 5, "load": 1}
    assert view.wire_values["out:out"] == 0
    view._on_msg(None, {"tick": 1}, [])
    assert (view.wire_values["out:out"], view.time) == (5, 1)
    assert view.history == [[1, 5, 1, 5]]  # time, x, load, out

    view._on_msg(None, {"drill": 2}, [])  # bit 2 of 5 is 1
    assert view.crumbs == ["Register", "BitRegister"]
    assert view.values == {"x": 1, "load": 1}
    assert (view.wire_values["out:out"], view.time) == (1, 1)  # it kept what it had stored
    view.values = {"x": 0, "load": 1}
    view._on_msg(None, {"tick": 1}, [])
    assert view.wire_values["out:out"] == 0

    assert view.history == [[2, 0, 1, 0]]  # the copy inside has its own history
    view._on_msg(None, {"up": 0}, [])  # the level above is as we left it
    assert (view.crumbs, view.values, view.wire_values["out:out"], view.time) == (["Register"], {"x": 5, "load": 1}, 5, 1)
    assert view.history == [[1, 5, 1, 5]]
    view.values = {"x": 6, "load": 1}
    view._on_msg(None, {"tick": 1}, [])
    assert view.history == [[1, 5, 1, 5], [2, 6, 1, 6]]
    view.values = {"x": 5, "load": 1}
    view._on_msg(None, {"reset": 1}, [])
    assert (view.wire_values["out:out"], view.time, view.values) == (0, 0, {"x": 5, "load": 1})
    assert view.history == []


def test_plain_chip_views_still_have_a_table_and_no_clock():
    view = ChipView(Mux)
    assert (view.dff_count, len(view.rows)) == (0, 8)
