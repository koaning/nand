class TruthTable:
    def __init__(self, chip, rows):
        self.chip = chip
        self.rows = rows
        self.columns = chip.inputs + chip.outputs

    def __len__(self):
        return len(self.rows)

    def __iter__(self):
        return iter(self.rows)

    def to_markdown(self):
        head = "| " + " | ".join(self.columns) + " |"
        sep = "|" + "---|" * len(self.columns)
        body = ["| " + " | ".join(str(r[c]) for c in self.columns) + " |" for r in self.rows]
        return "\n".join([head, sep, *body])

    def _repr_html_(self):
        n_in = len(self.chip.inputs)
        th = "".join(
            f"<th style='padding:2px 10px;{'border-left:2px solid #888' if i == n_in else ''}'>{c}</th>"
            for i, c in enumerate(self.columns)
        )
        trs = "".join(
            "<tr>"
            + "".join(
                f"<td style='text-align:center;{'border-left:2px solid #888' if i == n_in else ''}'>{r[c]}</td>"
                for i, c in enumerate(self.columns)
            )
            + "</tr>"
            for r in self.rows
        )
        return f"<table style='font-family:monospace'><tr>{th}</tr>{trs}</table>"


class Trace(TruthTable):
    """What a chip did over time: one row per clock cycle, showing the inputs during that
    cycle and the outputs after it."""

    def __init__(self, chip, rows):
        self.chip = chip
        self.rows = rows
        self.columns = ["time"] + chip.inputs + chip.outputs

    def _repr_html_(self):
        n_in = 1 + len(self.chip.inputs)
        sep = "border-left:2px solid #888"
        th = "".join(
            f"<th style='padding:2px 10px;{sep if i in (1, n_in) else ''}'>{c}</th>" for i, c in enumerate(self.columns)
        )
        trs = "".join(
            "<tr>"
            + "".join(
                f"<td style='text-align:center;{sep if i in (1, n_in) else ''}'>{r[c]}</td>"
                for i, c in enumerate(self.columns)
            )
            + "</tr>"
            for r in self.rows
        )
        return f"<table style='font-family:monospace'><tr>{th}</tr>{trs}</table>"
