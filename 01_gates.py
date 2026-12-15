import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo
    from nand import Bit, ChipView, Nand, checks, chip

    return Bit, ChipView, Nand, checks, chip, mo


@app.cell
def _(Bit, Nand, chip):
    @chip
    def Not(a: Bit) -> Bit:
        return Nand(a, a)

    @chip
    def And(a: Bit, b: Bit) -> Bit:
        return Not(Nand(a, b))

    @chip
    def Or(a: Bit, b: Bit) -> Bit:
        return Nand(Not(a), Not(b))

    @chip
    def Xor(a: Bit, b: Bit) -> Bit:
        return And(Or(a, b), Nand(a, b))

    @chip
    def HalfAdder(a: Bit, b: Bit) -> {"sum": Bit, "carry": Bit}:
        return {"sum": Xor(a, b), "carry": And(a, b)}

    @chip
    def FullAdder(a: Bit, b: Bit, c: Bit) -> {"sum": Bit, "carry": Bit}:
        h1 = HalfAdder(a, b)
        h2 = HalfAdder(h1.sum, c)
        return {"sum": h2.sum, "carry": Or(h1.carry, h2.carry)}

    return FullAdder, Xor


@app.cell
def _(Xor):
    Xor(1, 0), Xor.nand_count(), Xor.parts


@app.cell
def _(ChipView, Xor, mo):
    xor_view = mo.ui.anywidget(ChipView(Xor))
    xor_view


@app.cell
def _(ChipView, FullAdder, mo):
    fa_view = mo.ui.anywidget(ChipView(FullAdder))
    fa_view


@app.cell
def _(FullAdder, Xor, checks):
    with checks("my gates") as check:
        check(Xor(0, 0) == 0)
        check(Xor(0, 1) == 1)
        check(Xor(1, 1) == 0)
        # check(And(1, 0) == 1, "deliberately wrong")
        for a in (0, 1):
            for b in (0, 1):
                for c in (0, 1):
                    check(FullAdder(a, b, c).carry == (a + b + c) // 2)
        check(FullAdder(1, 1, 0) == {"sum": 1, "carry": 1}, "also wrong")
    check


@app.cell
def _(FullAdder, Xor):
    def test_xor():
        assert Xor(0, 0) == 0
        assert Xor(0, 1) == 1
        assert Xor(1, 0) == 1
        assert Xor(1, 1) == 0

    def test_full_adder():
        for a in (0, 1):
            for b in (0, 1):
                for c in (0, 1):
                    total = a + b + c
                    assert FullAdder(a, b, c) == {"sum": total % 2, "carry": total // 2}


if __name__ == "__main__":
    app.run()
