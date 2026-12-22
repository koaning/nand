from pathlib import Path

import anywidget
import traitlets

from .core import Chip, Part, Wire, _new_wires, _resolve
from .engine import Sim


TABLE_BITS = 6  # the widget shows a truth table up to 2**6 rows
HISTORY_ROWS = 200  # how much of the tick history the widget shows

_PRIMITIVE_VIEWS: dict[Chip, Chip] = {}


def _viewable(c: Chip) -> Chip:
    """Wrap a primitive (Nand, DFF) in a cached 1-part composite so ChipView can draw it."""
    if not c.is_primitive:
        return c
    wrapped = _PRIMITIVE_VIEWS.get(c)
    if wrapped is None:
        in_wires = {n: _new_wires(n, c.widths[n]) for n in c.inputs}
        out_wires = {n: _new_wires(None, c.widths[n]) for n in c.outputs}
        wrapped = Chip(
            c.name, c.inputs, c.outputs, [Part(c, in_wires, out_wires)],
            in_wires=in_wires, out_wires=out_wires, widths=c.widths,
        )
        _PRIMITIVE_VIEWS[c] = wrapped
    return wrapped


def _bits(w):
    """The wires on a pin, each followed through any drive() to the wire that carries the value."""
    return [_resolve(x) for x in ([w] if isinstance(w, Wire) else w)]


def _label(idx, full):
    """Which bits of a bus an edge uses: "" for all of them, "[3]", "[0..7]"."""
    if idx == list(range(full)):
        return ""
    if len(idx) == 1:
        return f"[{idx[0]}]"
    if idx == list(range(idx[0], idx[-1] + 1)):
        return f"[{idx[0]}..{idx[-1]}]"
    return "[…]"


def chip_graph(chip):
    """Netlist -> nodes/edges with a simple layered (column) layout.

    A net is everything driven by one output pin (or one input of the chip); a bus pin
    drives one net that is as wide as the pin. An edge runs from a net to a pin that uses
    it, wholly or partly: `src_bits` says which bits of the net it takes, `dst_bits` which
    bits of the destination pin they fill (both empty when it is simply all of them).
    """
    nodes, edges, col = [], [], {}
    nets = {}  # net id -> {"width", "wires": [wire ids]} or {"width", "value"} for a constant
    src = {}  # wire id -> (node id, pin, net id, bit index in the net)

    def drive(nid, pin, wires):
        net = len(nets)
        nets[net] = {"width": len(wires), "wires": [w.id for w in wires]}
        for i, w in enumerate(wires):
            src[w.id] = (nid, pin, net, i)

    def const(value, width, dst_bits):
        nid, net = f"const{len(nodes)}", len(nets)
        nodes.append({"id": nid, "kind": "in", "const": True, "value": value, "label": "",
                      "width": width, "ins": [], "outs": ["out"], "col": 0})
        col[nid] = 0
        nets[net] = {"width": width, "value": value}
        return {"src": (nid, "out"), "wire": net, "src_bits": "", "dst_bits": dst_bits}

    def connect(nid, pin, wires):
        """Edges into one pin, one per net it draws from."""
        n = len(wires)
        consts = [getattr(w, "const", None) for w in wires]
        found = []
        if all(c is not None for c in consts):
            found.append(const(sum(c << i for i, c in enumerate(consts)), n, ""))
        else:
            groups = {}
            for i, (w, c) in enumerate(zip(wires, consts)):
                groups.setdefault(("const", c) if c is not None else src[w.id][:3], []).append(i)
            for key, idx in groups.items():
                if key[0] == "const":
                    found.append(const(key[1], 1, _label(idx, n)))
                else:
                    took = [src[wires[i].id][3] for i in idx]
                    found.append({"src": key[:2], "wire": key[2], "dst_bits": _label(idx, n),
                                  "src_bits": _label(took, nets[key[2]]["width"])})
        for e in found:
            edges.append(e | {"dst": (nid, pin)})

    for n in chip.inputs:
        nid = f"in:{n}"
        nodes.append({"id": nid, "kind": "in", "label": n, "width": chip.widths[n],
                      "ins": [], "outs": ["out"], "col": 0})
        drive(nid, "out", _bits(chip.in_wires[n]))
        col[nid] = 0
    # every part's outputs first: with feedback a part can listen to one that comes after it
    for i, p in enumerate(chip.parts):
        for pin, w in p.outs.items():
            drive(f"p{i}", pin, _bits(w))
    for i, p in enumerate(chip.parts):
        nid = f"p{i}"
        node = {"id": nid, "kind": "part", "label": p.chip.name, "index": i,
                "primitive": p.chip.is_primitive, "ins": list(p.ins), "outs": list(p.outs)}
        nodes.append(node)
        first = len(edges)
        for pin, w in p.ins.items():
            connect(nid, pin, _bits(w))
        # a wire coming from this part or a later one goes backwards: it doesn't push the
        # part to the right, and the frontend routes it around the outside
        ahead = 0
        for e in edges[first:]:
            if e["src"][0] in col:
                ahead = max(ahead, col[e["src"][0]])
            else:
                e["back"] = True
        col[nid] = node["col"] = 1 + ahead
    outs = []
    for n, w in chip.out_wires.items():
        nid = f"out:{n}"
        node = {"id": nid, "kind": "out", "label": n, "width": chip.widths[n], "ins": ["in"], "outs": []}
        nodes.append(node)
        outs.append(node)
        connect(nid, "in", _bits(w))
    last = 1 + max(col.values())
    for node in outs:
        node["col"] = last
    return {"name": chip.name, "nodes": nodes, "edges": edges, "nets": nets}


class ChipView(anywidget.AnyWidget):
    _esm = Path(__file__).with_name("widget.js")
    _css = Path(__file__).with_name("widget.css")

    graph = traitlets.Dict().tag(sync=True)
    crumbs = traitlets.List().tag(sync=True)
    columns = traitlets.List().tag(sync=True)
    n_inputs = traitlets.Int().tag(sync=True)
    rows = traitlets.List().tag(sync=True)
    nand_count = traitlets.Int().tag(sync=True)
    dff_count = traitlets.Int().tag(sync=True)
    time = traitlets.Int().tag(sync=True)  # clock cycles so far; only moves for chips with a DFF
    # one row per tick so far: [time, inputs during that cycle..., outputs after it...]
    history = traitlets.List().tag(sync=True)
    values = traitlets.Dict().tag(sync=True)  # input pin -> number (set from JS)
    wire_values = traitlets.Dict().tag(sync=True)  # net id -> number (computed here)

    plain = traitlets.Bool(False).tag(sync=True)
    glossary = traitlets.Bool(False).tag(sync=True)

    def __init__(self, chip, values=None, table=True, plain=False, catalog: dict[str, Chip] | None = None, **kw):
        """`values` sets the inputs the view starts with, e.g. {"a": 1, "sel": 1}.
        `table=False` leaves the truth table out, for pages that show their own.
        `plain=True` drops the frame and the line of tips, for pages that supply both.
        `catalog` enables glossary part-switching by name."""
        super().__init__(plain=plain, glossary=catalog is not None, **kw)
        self._table = table
        self._catalog = dict(catalog) if catalog is not None else None
        chip = _viewable(chip)
        unknown = set(values or {}) - set(chip.inputs)
        if unknown:
            raise TypeError(f"{chip.name} has no inputs named {sorted(unknown)}; inputs are {chip.inputs}")
        # One running simulation per level. Looking inside a part starts a new one for that
        # part, with the inputs and the memory it had at that moment; the level above is
        # kept as it was for the way back.
        self._sims = [Sim(chip)]
        self._histories = [[]]  # one per level, like _sims
        self._load(values)
        self.on_msg(self._on_msg)

    @property
    def sim(self):
        return self._sims[-1]

    @property
    def chip(self):
        return self.sim.chip

    def _load(self, values=None):
        c = self.chip
        graph = chip_graph(c)
        self._nets = graph.pop("nets")
        graph["widths"] = {str(k): n["width"] for k, n in self._nets.items()}
        if self._table and not c.is_sequential and c.input_bits <= TABLE_BITS:
            tt = c.truth_table()
            rows = [[r[k] for k in tt.columns] for r in tt.rows]
        else:
            rows = []
        self.crumbs = [s.chip.name for s in self._sims]
        self.columns = c.inputs + c.outputs
        self.n_inputs = len(c.inputs)
        self.rows = rows
        self.nand_count = c.nand_count()
        self.dff_count = c.dff_count()
        # hold_sync: the frontend must never see the new graph with the old chip's values
        with self.hold_sync():
            self.graph = graph
            self.values = dict(self.sim.inputs) | c._ints(values or {})
            self._propagate(None)

    @traitlets.observe("values")
    def _propagate(self, change):
        c = self.chip
        try:
            self.sim.peek(**{n: int(self.values.get(n, 0)) for n in c.inputs})
        except (TypeError, ValueError):
            return
        self._publish()

    def _publish(self):
        env = self.sim.wire_values()
        wv = {}
        for k, net in self._nets.items():
            if "value" in net:
                wv[str(k)] = net["value"]
            else:
                wv[str(k)] = sum(env.get(w, 0) << i for i, w in enumerate(net["wires"]))
        # the frontend reads an output's value from here too, keyed by its node id
        with self.hold_sync():
            self.wire_values = wv | {f"out:{n}": v for n, v in self.sim._outs().items()}
            self.time = self.sim.time
            self.history = [list(r) for r in self._histories[-1][-HISTORY_ROWS:]]

    def _on_msg(self, _, msg, buffers):
        if "drill" in msg:
            i = msg["drill"]
            part = self.chip.parts[i]
            if not part.chip.is_primitive:
                env = self.sim.wire_values()
                inner = Sim(part.chip)
                inner.restore(self.sim.stored(*self.sim._p.part_dffs[i]))
                inner.time = self.sim.time
                self._sims.append(inner)
                self._histories.append([])
                bit = lambda w: w.const if w.const is not None else env[w.id]  # noqa: E731
                self._load({pin: sum(bit(w) << k for k, w in enumerate(_bits(ws))) for pin, ws in part.ins.items()})
        elif "up" in msg:
            keep = msg["up"] + 1
            if keep < len(self._sims):
                self._sims, self._histories = self._sims[:keep], self._histories[:keep]
                self._load()
        elif "tick" in msg:
            sim = self.sim
            sim.step()
            outs = sim._outs()
            self._histories[-1].append(
                [sim.time] + [sim.inputs[n] for n in sim.chip.inputs] + [outs[n] for n in sim.chip.outputs]
            )
            self._publish()
        elif "reset" in msg:
            inputs = dict(self.sim.inputs)
            self._histories[-1].clear()
            self.sim.reset()
            self.sim.peek(**inputs)
            self._publish()
        elif "select" in msg and self._catalog:
            target = self._catalog.get(msg["select"])
            if target is not None:
                self._sims = [Sim(_viewable(target))]
                self._histories = [[]]
                self._load()
