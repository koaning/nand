const NS = "http://www.w3.org/2000/svg";
const el = (tag, attrs = {}, parent) => {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  if (parent) parent.appendChild(e);
  return e;
};

// Grid rule: every node top sits on a multiple of G. Wires LEAVE a node on whole grid
// lines (top + k*G) and ENTER a part on half grid lines (top + (k+0.5)*G). So two
// different wires can never run along the same horizontal line in a channel, and a
// junction dot can never be mistaken for a crossing.
const G = 22, BOX_W = 76, IO_W = 28, LANE = 16, DENSE_LANE = 11, MIN_GAP = 56;

// Parts with several outputs (or >2 inputs) get a header row for their name, so the
// pin labels don't collide with it.
const header = (n) => (n.kind === "part" && (n.outs.length > 1 || n.ins.length > 2) ? G : 0);
const nodeH = (n) =>
  n.kind === "part" ? header(n) + G * Math.max(n.ins.length, n.outs.length + 0.5)
  : n.kind === "in" || n.kind === "out" ? 2 * G
  : G; // "dummy"
// box width fits the name (13px mono ≈ 8px/char) and a pin label on each side
const pinLen = (pins) => Math.max(0, ...pins.map((p) => p.length));
// an input/output is a circle for one bit, a wider pill showing the number for a bus
const ioW = (n) => ((n.width || 1) > 1 ? 2 * IO_W : IO_W);
const nodeW = (n) => n.kind === "dummy" ? 0 : n.kind !== "part" ? ioW(n)
  : Math.max(BOX_W, n.label.length * 8 + 24, (pinLen(n.ins) + pinLen(n.outs)) * 6 + 24);

// centre of an input/output circle. Both sit on a whole grid line: an output receives a
// single wire, so it can line up exactly with the pin feeding it (a dead-straight line);
// no other wire in that channel can share the line, since inputs are entered on half lines.
const ioCenter = (p) => ({ x: p.x + ioW(p.n) / 2, y: p.y + G });

function pinXY(p, pin, side) {
  const n = p.n;
  if (n.kind === "in") return { x: p.x + ioW(n) - 1, y: ioCenter(p).y };
  if (n.kind === "out") return { x: p.x + 1, y: ioCenter(p).y };
  const list = side === "in" ? n.ins : n.outs;
  const k = list.indexOf(pin);
  const top = p.y + header(n);
  return side === "in" ? { x: p.x, y: top + (k + 0.5) * G } : { x: p.x + nodeW(n), y: top + (k + 1) * G };
}

// Polyline -> path with small arcs at the corners (same trick as wigglystuff's WidgetFlow).
const CORNER = 8;
function roundedPath(pts) {
  const dist = (p, q) => Math.hypot(q.x - p.x, q.y - p.y);
  const dir = (p, q) => { const L = dist(p, q) || 1; return [(q.x - p.x) / L, (q.y - p.y) / L]; };
  let d = `M${pts[0].x},${pts[0].y}`;
  for (let i = 1; i < pts.length - 1; i++) {
    const [p, c, n] = [pts[i - 1], pts[i], pts[i + 1]];
    const r = Math.min(CORNER, dist(p, c) / 2, dist(c, n) / 2);
    const u = dir(p, c), v = dir(c, n);
    d += ` L${c.x - u[0] * r},${c.y - u[1] * r} Q${c.x},${c.y} ${c.x + v[0] * r},${c.y + v[1] * r}`;
  }
  const last = pts[pts.length - 1];
  return `${d} L${last.x},${last.y}`;
}

// Layered layout with orthogonal (straight, right-angled) wires.
// - Wires turn in the vertical "channel" between two columns; each wire gets its own lane.
// - A wire that skips columns gets a reserved slot ("dummy" node) in every column it
//   passes, so it runs straight through instead of under or behind boxes.
function layout(graph) {
  const nodes = graph.nodes.map((n) => ({ ...n }));
  const byId = Object.fromEntries(nodes.map((n) => [n.id, n]));
  const ncols = Math.max(...nodes.map((n) => n.col)) + 1;

  // 1. split long edges into one segment per channel, via dummy nodes
  const segs = [];
  for (const e of graph.edges) {
    if (e.back) continue;   // feedback: routed around the outside, see step 6b
    let src = { node: e.src[0], pin: e.src[1] };
    const d = byId[e.dst[0]].col;
    for (let c = byId[e.src[0]].col + 1; c < d; c++) {
      const id = `d${e.wire}:${c}`;
      if (!byId[id]) {
        byId[id] = { id, kind: "dummy", col: c, ins: [], outs: [] };
        nodes.push(byId[id]);
        segs.push({ wire: e.wire, src, dst: { node: id } });
      }
      src = { node: id };
    }
    segs.push({ wire: e.wire, src, dst: { node: e.dst[0], pin: e.dst[1] } });
  }

  const cols = Array.from({ length: ncols }, () => []);
  for (const n of nodes) cols[n.col].push(n);
  const h = nodeH, w = nodeW;
  const snap = (y) => Math.ceil(y / G - 1e-9) * G;

  // 2. lanes per channel (channel g is between column g and g+1); one lane per wire
  const lanes = Array.from({ length: ncols }, () => new Map());
  for (const sg of segs) {
    const g = byId[sg.src.node].col;
    sg.lane = lanes[g].get(sg.wire) || lanes[g].set(sg.wire, { ys: [] }).get(sg.wire);
  }

  // 3. x: channels widen when they hold many lanes. This is a first guess with a lane for
  //    every wire; once the heights are known (step 5) only wires that actually turn get one.
  const colW = cols.map((ns) => Math.max(...ns.map(w)));
  const gapW = lanes.map((m) => Math.max(MIN_GAP, (m.size + 1) * LANE));
  // room on the left for the longest input name, on the right for the longest output name
  const labelW = (kind) => 8 * Math.max(0, ...nodes.filter((n) => n.kind === kind).map((n) => (n.label || "").length));
  const colX = [Math.max(40, labelW("in") + 14)];
  const placeColumnsX = () => {
    for (let c = 1; c < ncols; c++) colX[c] = colX[c - 1] + colW[c - 1] + gapW[c - 1];
  };
  placeColumnsX();

  // 4. y. Goals, in order: wires as straight as possible, groups vertically centred on what
  //    they connect to, everything on the grid.
  //    - each node "wants" the y that lines its input pins up with their sources
  //    - for each ordering of a column, place the nodes as close to their wants as possible
  //      without overlapping (isotonic regression = centred compromise), keep the cheapest
  //    - then re-centre the inputs on what they feed and do it once more
  const pos = {};
  const xy = (end, side) => {
    const p = pos[end.node];
    if (p.n.kind !== "dummy") return pinXY(p, end.pin, side);
    // A dummy carries a wire through a column. If it lines up exactly with its source it
    // is one straight line. Otherwise it is entered on a half line and leaves on the same
    // line, unless that collides with another wire, then it steps to the whole line below.
    return side === "in" ? { x: colX[p.n.col], y: p.y + G / 2 }
      : { x: colX[p.n.col] + colW[p.n.col], y: p.y + (p.n.step ? G : G / 2) };
  };
  const into = {}, from = {};
  for (const sg of segs) {
    (into[sg.dst.node] ||= []).push(sg);
    (from[sg.src.node] ||= []).push(sg);
  }
  const inOffset = (n, pin) =>
    n.kind === "dummy" ? G / 2 : n.kind === "out" ? G : pinXY({ x: 0, y: 0, h: h(n), n }, pin, "in").y;
  // vertical room a node needs before the next one starts. Boxes keep a grid cell between
  // them; a dummy (just a wire) only needs its own cell, i.e. half a cell either side.
  // Circles already include their margins, so they and dummies need no extra gap.
  const bottom = (n, y) => (n.kind === "dummy" ? y + G : snap(y + h(n)));
  const gapAfter = (prev, n) => (prev.kind === "part" && n.kind === "part" ? G : 0);

  // nodes in a fixed order -> tops closest (least squares) to their wants, no overlaps
  function pack(order, wants) {
    let off = 0;
    const blocks = [];
    const step = (i) => bottom(order[i], 0) + (order[i + 1] ? gapAfter(order[i], order[i + 1]) : 0);
    order.forEach((n, i) => {
      blocks.push({ sum: wants[i] - off, cnt: 1 });
      off += step(i);
      while (blocks.length > 1 && blocks.at(-2).sum / blocks.at(-2).cnt > blocks.at(-1).sum / blocks.at(-1).cnt) {
        const b = blocks.pop();
        blocks.at(-1).sum += b.sum;
        blocks.at(-1).cnt += b.cnt;
      }
    });
    const z = blocks.flatMap((b) => Array(b.cnt).fill(b.sum / b.cnt));
    const ys = [];
    off = 0;
    order.forEach((n, i) => {
      const ideal = z[i] + off;
      off += step(i);
      const prev = order[i - 1];
      const min = prev ? bottom(prev, ys[i - 1]) + gapAfter(prev, n) : -Infinity;
      // a dummy may sit off-grid to line up exactly with its source
      const exact = n.kind === "dummy" && Math.abs(ideal - wants[i]) < 1e-6 && wants[i] >= min;
      ys.push(exact ? wants[i] : Math.max(Math.round(ideal / G) * G, snap(min)));
    });
    return ys;
  }

  function* orderings(items) {
    if (items.length <= 1) { yield items.slice(); return; }
    for (let i = 0; i < items.length; i++)
      for (const rest of orderings([...items.slice(0, i), ...items.slice(i + 1)])) yield [items[i], ...rest];
  }

  function placeColumn(c) {
    const ns = cols[c];
    const want = new Map(ns.map((n) => {
      const ins = into[n.id] || [];
      const w = ins.reduce((t, sg) => t + xy(sg.src, "out").y - inOffset(n, sg.dst.pin), 0) / (ins.length || 1);
      return [n, w];
    }));
    const sorted = [...ns].sort((a, b) => want.get(a) - want.get(b));
    const candidates = ns.length <= 6 ? [sorted, ...orderings(ns)] : [sorted];
    const costOf = (order, ys) => {
      let cost = 0;
      order.forEach((n, i) => {
        for (const sg of into[n.id] || []) cost += Math.abs(xy(sg.src, "out").y - (ys[i] + inOffset(n, sg.dst.pin)));
      });
      return cost;
    };
    const feasible = (order, ys) => order.every((n, i) =>
      i === 0 || ys[i] >= bottom(order[i - 1], ys[i - 1]) + gapAfter(order[i - 1], n) - 1e-6);
    // dummies go exactly on their source line when there is room, else stay put
    const settleDummies = (order, ys) => {
      order.forEach((n, i) => {
        if (n.kind !== "dummy") return;
        const old = ys[i];
        ys[i] = want.get(n);
        if (!feasible(order, ys)) ys[i] = old;
      });
      return ys;
    };
    // local search: nudge one box a grid cell up/down at a time while that lowers the cost
    const improve = (order, ys) => {
      let cost = costOf(order, ys);
      for (let iter = 0, better = true; better && iter < 50; iter++) {
        better = false;
        for (let i = 0; i < order.length; i++) {
          if (order[i].kind === "dummy") continue;
          for (const d of [-G, G]) {
            const trial = ys.slice();
            trial[i] += d;
            if (!feasible(order, trial)) {
              // let dummies make room, if they can
              order.forEach((n, j) => { if (n.kind === "dummy") trial[j] = Math.round(trial[j] / G) * G; });
              if (!feasible(order, trial)) continue;
            }
            settleDummies(order, trial);
            if (!feasible(order, trial)) continue;
            const c2 = costOf(order, trial);
            if (c2 < cost - 1e-6) { ys = trial; cost = c2; better = true; }
          }
        }
      }
      return { ys, cost };
    };
    let best = null;
    for (const order of candidates) {
      const { ys, cost } = improve(order, settleDummies(order, pack(order, order.map((n) => want.get(n)))));
      if (!best || cost < best.cost - 1e-6) best = { cost, order, ys };
    }
    best.order.forEach((n, i) => {
      pos[n.id] = { x: colX[c] + (n.kind === "part" ? (colW[c] - w(n)) / 2 : 0), y: best.ys[i], h: h(n), n };
    });
    cols[c] = best.order;
  }

  // inputs: first simply stacked, later centred on the pins they feed (declared order kept)
  cols[0].forEach((n, i) => { pos[n.id] = { x: colX[0], y: i * h(n), h: h(n), n }; });
  for (let pass = 0; pass < 2; pass++) {
    if (pass > 0) {
      const wants = cols[0].map((n) => {
        const outs = from[n.id] || [];
        return outs.reduce((t, sg) => t + xy(sg.dst, "in").y - G, 0) / (outs.length || 1);
      });
      pack(cols[0], wants).forEach((y, i) => { pos[cols[0][i].id].y = y; });
    }
    for (let c = 1; c < ncols; c++) placeColumn(c);
  }
  straighten();

  // An input whose wire goes to exactly one pin (possibly through dummies) is moved, with its
  // dummies, to that pin's exact height: a dead-straight wire. Only if nothing overlaps and no
  // other wire runs along that line in any channel it crosses.
  function straighten() {
    // one input moving can make room for another, so repeat (both directions) until stable
    for (let round = 0, moved = true; moved && round < 6; round++) {
      moved = false;
      for (const n of round % 2 ? [...cols[0]] : [...cols[0]].reverse()) moved = straightenOne(n) || moved;
    }
  }
  function straightenOne(n) {
    {
      const chain = [n];
      let sg = (from[n.id] || []).length === 1 ? from[n.id][0] : null;
      while (sg && pos[sg.dst.node].n.kind === "dummy") {
        const d = pos[sg.dst.node].n;
        chain.push(d);
        sg = (from[d.id] || []).length === 1 ? from[d.id][0] : null;
      }
      if (!sg) return false;
      const Y = xy(sg.dst, "in").y;
      if (Math.abs(xy({ node: n.id }, "out").y - Y) < 1e-6) return false;   // already straight
      const newTop = (m) => (m.kind === "dummy" ? Y - G / 2 : Y - G);
      const fits = chain.every((m) => {
        const col = cols[m.col], i = col.indexOf(m), y = newTop(m);
        const prev = col[i - 1], next = col[i + 1];
        return (!prev || bottom(prev, pos[prev.id].y) + gapAfter(prev, m) <= y + 1e-6)
          && (!next || bottom(m, y) + gapAfter(m, next) <= pos[next.id].y + 1e-6);
      });
      const channels = chain.map((m) => m.col);
      const clash = segs.some((o) => o.wire !== sg.wire && channels.includes(byId[o.src.node].col)
        && [xy(o.src, "out").y, xy(o.dst, "in").y].some((y) => Math.abs(y - Y) < 1));
      if (!fits || clash) return false;
      for (const m of chain) pos[m.id].y = newTop(m);
      return true;
    }
  }
  const top = Math.min(...Object.values(pos).map((p) => p.y));
  for (const p of Object.values(pos)) p.y += G - top;
  const H = Math.max(...Object.values(pos).map((p) => p.y + p.h));

  // 5. route each segment: horizontal -> lane -> horizontal
  // which dummies must step: their half line equals another wire's arrival in the next channel
  const arrivals = segs.filter((sg) => pos[sg.dst.node].n.kind !== "dummy")
    .map((sg) => ({ col: byId[sg.dst.node].col, wire: sg.wire, y: xy(sg.dst, "in").y }));
  for (const n of nodes) if (n.kind === "dummy") {
    const y = pos[n.id].y + G / 2, wire = Number(n.id.slice(1).split(":")[0]);
    n.step = arrivals.some((a) => a.col === n.col + 1 && a.wire !== wire && Math.abs(a.y - y) < 1);
  }
  for (const sg of segs) {
    const ya = xy(sg.src, "out").y;
    sg.lane.ys.push(ya, xy(sg.dst, "in").y);
    sg.lane.sortY ??= ya;
  }
  // A wire that runs dead straight through a channel never uses its lane, so only the
  // wires that turn count towards the channel's width. Then the columns move to match.
  const turns = (l) => Math.max(...l.ys) - Math.min(...l.ys) > 1e-6;
  // Very crowded channels pack their lanes a little closer.
  lanes.forEach((m, g) => {
    const k = [...m.values()].filter(turns).length;
    gapW[g] = Math.max(MIN_GAP, (k + 1) * (k > 10 ? DENSE_LANE : LANE));
  });
  placeColumnsX();
  for (const p of Object.values(pos)) {
    const c = p.n.col;
    p.x = colX[c] + (p.n.kind === "part" ? (colW[c] - w(p.n)) / 2 : 0);
  }
  for (const sg of segs) {
    sg.a = xy(sg.src, "out");
    sg.b = xy(sg.dst, "in");
  }
  lanes.forEach((m, g) => {
    [...m.values()].filter(turns).sort((p, q) => p.sortY - q.sortY)
      .forEach((l, i, arr) => { l.x = colX[g] + colW[g] + ((i + 1) * gapW[g]) / (arr.length + 1); });
  });
  const routes = segs.map((sg) => ({
    wire: sg.wire,
    d: roundedPath(sg.a.y === sg.b.y ? [sg.a, sg.b]
      : [sg.a, { x: sg.lane.x, y: sg.a.y }, { x: sg.lane.x, y: sg.b.y }, sg.b]),
  }));
  for (const n of nodes) if (n.kind === "dummy") {   // run through the column, with a half-step
    const p = pos[n.id], a = xy({ node: n.id }, "in"), b = xy({ node: n.id }, "out"), xm = (a.x + b.x) / 2;
    routes.push({
      wire: Number(n.id.slice(1).split(":")[0]),
      d: roundedPath(a.y === b.y ? [a, b] : [a, { x: xm, y: a.y }, { x: xm, y: b.y }, b]),
    });
  }

  // 6. junction dots where a wire branches off its lane
  const dots = [];
  for (const sg of segs) {
    const l = sg.lane;
    if (l.done) continue;
    l.done = true;
    const ys = [...new Set(l.ys)], lo = Math.min(...ys), hi = Math.max(...ys);
    for (const y of ys) if (y > lo && y < hi) dots.push({ x: l.x, y, wire: sg.wire });
  }

  // 6b. feedback wires. They run against the flow, so they leave their pin, drop below
  //     everything else, travel back left and come up in front of the pin they feed.
  let below = H + G;
  const sharedNet = new Set(segs.map((sg) => sg.wire));
  graph.edges.filter((e) => e.back).forEach((e, k) => {
    const a = pinXY(pos[e.src[0]], e.src[1], "out"), b = pinXY(pos[e.dst[0]], e.dst[1], "in");
    const xa = a.x + 16 + 8 * k, xb = b.x - 16 - 8 * k;
    below += 10;
    routes.push({ wire: e.wire, d: roundedPath([a, { x: xa, y: a.y }, { x: xa, y: below }, { x: xb, y: below }, { x: xb, y: b.y }, b]) });
    if (sharedNet.has(e.wire)) dots.push({ x: xa, y: a.y, wire: e.wire });
    sharedNet.add(e.wire);
  });
  const backRoom = below - (H + G) ? below - (H + G) + 10 : 0;

  // 7. a wire that carries only part of a bus says which bits: at the end where it arrives
  //    the bits it takes from its source, at the end where it leaves the bits it fills.
  const labels = [];
  for (const e of graph.edges) {
    if (e.src_bits) {
      const q = pinXY(pos[e.dst[0]], e.dst[1], "in");
      labels.push({ x: q.x - 3, y: q.y - 4, anchor: "end", text: e.src_bits });
    }
    if (e.dst_bits) {
      const q = pinXY(pos[e.src[0]], e.src[1], "out");
      labels.push({ x: q.x + 3, y: q.y - 4, anchor: "start", text: e.dst_bits });
    }
  }

  const W = colX[ncols - 1] + colW[ncols - 1] + Math.max(80, labelW("out") + 16);
  return { pos, routes, dots, labels, W, H: H + G + backRoom };
}

function render({ model, el: root }) {
  root.classList.add("nand-view");
  root.classList.toggle("nv-plain", Boolean(model.get("plain")));
  root.innerHTML = `
    <div class="nv-head"><span class="nv-crumbs"></span><span><button class="nv-zoom"></button><span class="nv-meta"></span></span></div>
    <div class="nv-body">
      <div class="nv-diagram"></div>
      <div class="nv-table"></div>
    </div>
    <div class="nv-clock">
      <button class="nv-tick" title="let one clock cycle pass">tick ▸</button>
      <button class="nv-play" title="keep ticking, twice a second">play ▸▸</button>
      <span class="nv-time"></span>
      <button class="nv-reset" title="forget everything, time back to 0">reset</button>
    </div>
    <div class="nv-buses"></div>
    <div class="nv-hint"></div>`;
  const crumbs = root.querySelector(".nv-crumbs");
  const meta = root.querySelector(".nv-meta");
  const diag = root.querySelector(".nv-diagram");
  const table = root.querySelector(".nv-table");
  const buses = root.querySelector(".nv-buses");
  const hint = root.querySelector(".nv-hint");
  const clock = root.querySelector(".nv-clock");
  clock.querySelector(".nv-tick").onclick = () => model.send({ tick: 1 });
  // play: tick twice a second until pressed again (or until the view goes away)
  const playBtn = clock.querySelector(".nv-play");
  let playing = null;
  const stop = () => { clearInterval(playing); playing = null; playBtn.textContent = "play ▸▸"; playBtn.classList.remove("on"); };
  playBtn.onclick = () => {
    if (playing) return stop();
    playBtn.textContent = "pause ❚❚";
    playBtn.classList.add("on");
    playing = setInterval(() => (root.isConnected ? model.send({ tick: 1 }) : stop()), 500);
  };
  clock.querySelector(".nv-reset").onclick = () => { stop(); model.send({ reset: 1 }); };
  const drawClock = () => {
    clock.style.display = model.get("dff_count") ? "flex" : "none";
    clock.querySelector(".nv-time").textContent = `time ${model.get("time")}`;
  };
  const busInputs = () => model.get("graph").nodes.filter((n) => n.kind === "in" && !n.const && n.width > 1);

  const setInputs = (vals) => { model.set("values", vals); model.save_changes(); };

  function drawCrumbs() {
    crumbs.innerHTML = "";
    model.get("crumbs").forEach((c, i, arr) => {
      const s = document.createElement("span");
      s.textContent = c;
      s.className = i < arr.length - 1 ? "nv-crumb link" : "nv-crumb";
      if (i < arr.length - 1) s.onclick = () => model.send({ up: i });
      crumbs.appendChild(s);
      if (i < arr.length - 1) crumbs.append(" › ");
    });
    const dffs = model.get("dff_count");
    meta.textContent = `${model.get("nand_count")} Nand` + (dffs ? ` · ${dffs} DFF` : "");
  }

  // A diagram wider than the page is shrunk to fit, so nothing scrolls sideways. In a
  // plain view (a page around it, like the book) a tall diagram is shrunk to FIT_HEIGHT
  // as well. The zoom button (only shown then) switches to full size, scrolling inside.
  const FIT_HEIGHT = 520;
  const zoomBtn = root.querySelector(".nv-zoom");
  let fullSize = false;
  zoomBtn.onclick = () => { fullSize = !fullSize; applyZoom(); };
  function applyZoom() {
    const svg = diag.querySelector("svg");
    if (!svg) return;
    const fitTall = Boolean(model.get("plain")) && !fullSize;
    svg.style.maxWidth = fullSize ? "none" : "100%";
    svg.style.maxHeight = fitTall ? `${FIT_HEIGHT}px` : "none";
    svg.style.width = fitTall ? "auto" : "";
    svg.style.height = fullSize ? "" : "auto";
    const tooWide = Number(svg.getAttribute("width")) > diag.clientWidth + 1;
    const tooTall = Boolean(model.get("plain")) && Number(svg.getAttribute("height")) > FIT_HEIGHT + 1;
    zoomBtn.style.display = tooWide || tooTall ? "" : "none";
    zoomBtn.textContent = fullSize ? "fit to width" : "full size";
  }
  if (typeof ResizeObserver !== "undefined") new ResizeObserver(applyZoom).observe(root);

  let lastOpen = 0;
  function drawDiagram() {
    const g = model.get("graph");
    const wv = model.get("wire_values");
    const vals = model.get("values");
    const { pos, routes, dots, labels, W, H } = layout(g);
    const bus = (wire) => (g.widths[wire] > 1 ? " bus" : "");
    diag.innerHTML = "";
    const svg = el("svg", { width: W, height: H, viewBox: `0 0 ${W} ${H}` }, diag);

    // One group per net (a wire with all its branches). Each net is drawn on a white
    // casing, so where two different nets cross, the one on top visibly breaks the one
    // below: a crossing can't be mistaken for a junction. Lit nets go last, on top.
    // Hovering a net colours all of it (see the css), to follow one wire through a crowd.
    const nets = new Map();
    const net = (wire) => nets.get(wire) || nets.set(wire, { wire, routes: [], dots: [] }).get(wire);
    for (const r of routes) net(r.wire).routes.push(r);
    for (const d of dots) net(d.wire).dots.push(d);
    for (const n of [...nets.values()].sort((p, q) => (wv[p.wire] ? 1 : 0) - (wv[q.wire] ? 1 : 0))) {
      const state = (wv[n.wire] ? "on" : "off") + bus(n.wire);
      const gNet = el("g", { class: "nv-net" }, svg);
      for (const r of n.routes) el("path", { d: r.d, class: "nv-casing" + bus(n.wire) }, gNet);
      for (const r of n.routes) el("path", { d: r.d, class: "nv-wire " + state }, gNet);
      for (const d of n.dots)
        el("circle", { cx: d.x, cy: d.y, r: bus(n.wire) ? 4.5 : 3.5, class: "nv-dot " + state }, gNet);
    }
    for (const l of labels)
      el("text", { x: l.x, y: l.y, class: "nv-bits", "text-anchor": l.anchor }, svg).textContent = l.text;
    for (const p of Object.values(pos)) {
      const n = p.n;
      if (n.kind === "dummy") continue;
      const gEl = el("g", {}, svg);
      if (n.kind === "in" || n.kind === "out") {
        const v = n.const ? n.value : n.kind === "in" ? (vals[n.label] ?? 0) : (wv[n.id] ?? 0);
        const c = ioCenter(p);
        const cls = `nv-io ${n.kind} ${v ? "on" : "off"}${n.const ? " const" : ""}`;
        if (n.width > 1)
          el("rect", { x: p.x + 1, y: c.y - 13, width: ioW(n) - 2, height: 26, rx: 13, class: cls }, gEl);
        else el("circle", { cx: c.x, cy: c.y, r: 13, class: cls }, gEl);
        const t = el("text", { x: c.x, y: c.y + 5, class: "nv-io-val" }, gEl);
        t.textContent = v;
        const l = el("text", {
          x: n.kind === "in" ? p.x - 4 : p.x + ioW(n) + 4, y: c.y + 4,
          class: "nv-io-label", "text-anchor": n.kind === "in" ? "end" : "start",
        }, gEl);
        l.textContent = n.label;
        if (n.kind === "in" && !n.const) {
          gEl.style.cursor = "pointer";
          gEl.onclick = n.width > 1
            ? () => buses.querySelector(`input[data-pin="${n.label}"]`)?.select()
            : () => setInputs({ ...vals, [n.label]: 1 - vals[n.label] });
        }
      } else {
        el("rect", {
          x: p.x, y: p.y, width: nodeW(n), height: p.h, rx: 6,
          class: "nv-part " + (n.primitive ? "prim" : "comp") + (n.label === "DFF" ? " dff" : ""),
        }, gEl);
        const ty = header(n) ? p.y + G / 2 + 6 : p.y + p.h / 2 + 4;
        const t = el("text", { x: p.x + nodeW(n) / 2, y: ty, class: "nv-part-label" }, gEl);
        t.textContent = n.label;
        if (!n.primitive) {
          gEl.style.cursor = "zoom-in";
          gEl.classList.add("nv-open");
          // one click opens it. The pause stops a double-click from also opening whatever
          // part happens to be under the pointer in the new diagram.
          gEl.onclick = () => {
            if (Date.now() - lastOpen < 500) return;
            lastOpen = Date.now();
            model.send({ drill: n.index });
          };
        }
        for (const pin of n.ins) {
          const q = pinXY(p, pin, "in");
          if (n.ins.length > 1 || pin !== "in") {
            const pt = el("text", { x: q.x + 4, y: q.y + 3, class: "nv-pin" }, gEl);
            pt.textContent = pin;
          }
        }
        if (n.outs.length > 1) for (const pin of n.outs) {
          const q = pinXY(p, pin, "out");
          const pt = el("text", { x: q.x - 4, y: q.y + 3, class: "nv-pin", "text-anchor": "end" }, gEl);
          pt.textContent = pin;
        }
      }
    }
  }

  // A bus shows as a number in the diagram, so below it every bus input and output is
  // spelled out in bits too. An input also gets a box: it can't be toggled with a click.
  const bitsOf = (v, width) => {
    const d = Math.trunc(v || 0).toString(2).padStart(width, "0");
    const head = d.length % 4;
    return "0b" + [...(head ? [d.slice(0, head)] : []), ...(d.slice(head).match(/.{4}/g) || [])].join("_");
  };
  const signedOf = (v, width) => (v >= 2 ** (width - 1) ? v - 2 ** width : v);
  function drawBuses() {
    const vals = model.get("values");
    const ins = busInputs();
    const outs = model.get("graph").nodes.filter((n) => n.kind === "out" && n.width > 1);
    buses.innerHTML = "";
    for (const n of [...ins, ...outs]) {
      const row = document.createElement("label");
      row.dataset.node = n.id;
      row.dataset.width = n.width;
      const name = document.createElement("span");
      name.className = "nv-bus-name";
      name.textContent = `${n.label} =`;
      row.append(name);
      if (n.kind === "in") {
        const max = 2 ** n.width - 1;
        const inp = document.createElement("input");
        Object.assign(inp, { type: "number", min: 0, max, value: vals[n.label] ?? 0 });
        inp.dataset.pin = n.label;
        // negative numbers wrap around, so -1 is all ones (two's complement)
        inp.onchange = () => {
          const v = Math.trunc(Number(inp.value) || 0);
          setInputs({ ...model.get("values"), [n.label]: ((v % (max + 1)) + max + 1) % (max + 1) });
        };
        row.append(inp);
      } else {
        const num = document.createElement("span");
        num.className = "nv-bus-num";
        row.append(num);
      }
      for (const cls of ["nv-bus-bits", "nv-bus-signed"]) {
        const sp = document.createElement("span");
        sp.className = cls;
        row.append(sp);
      }
      buses.append(row);
    }
    const tips = ["click a 0/1 input to toggle"];
    if (model.get("dff_count")) tips.unshift("tick lets one clock cycle pass");
    if (ins.length) tips.push("type a number for a bus input");
    if (model.get("rows").length) tips.push("click a table row");
    tips.push("click a blue chip to look inside");
    hint.textContent = tips.join(" · ");
    syncBuses();
  }
  function syncBuses() {
    const vals = model.get("values");
    const wv = model.get("wire_values");
    for (const row of buses.children) {
      const width = Number(row.dataset.width);
      const inp = row.querySelector("input");
      const v = inp ? (vals[inp.dataset.pin] ?? 0) : (wv[row.dataset.node] ?? 0);
      if (inp && document.activeElement !== inp) inp.value = v;
      if (!inp) row.querySelector(".nv-bus-num").textContent = v;
      row.querySelector(".nv-bus-bits").textContent = bitsOf(v, width);
      const sg = signedOf(v, width);
      row.querySelector(".nv-bus-signed").textContent = sg < 0 ? `signed ${sg}` : "";
    }
  }

  // A chip that remembers has no truth table. In its place: what happened at each tick so
  // far, newest at the bottom. The inputs are the ones during that cycle, the outputs the
  // ones after it.
  function drawHistory() {
    const cols = ["time", ...model.get("columns")];
    const k = model.get("n_inputs") + 1;
    const rows = model.get("history");
    const box = document.createElement("div");
    box.className = "nv-history";
    const t = document.createElement("table");
    const hr = t.createTHead().insertRow();
    cols.forEach((c, i) => {
      const th = document.createElement("th");
      th.textContent = c;
      if (i === 1 || i === k) th.className = "sep";
      hr.appendChild(th);
    });
    const body = t.createTBody();
    rows.forEach((r, n) => {
      const tr = body.insertRow();
      if (n === rows.length - 1) tr.className = "cur";
      r.forEach((v, i) => {
        const td = tr.insertCell();
        td.textContent = v;
        td.className = (i === 1 || i === k ? "sep " : "") + (i === 0 ? "time" : v ? "one" : "zero");
      });
    });
    box.appendChild(t);
    if (!rows.length) {
      const empty = document.createElement("div");
      empty.className = "nv-history-empty";
      empty.textContent = "press tick: each one adds a row here";
      box.appendChild(empty);
    }
    table.innerHTML = "";
    table.appendChild(box);
    box.scrollTop = box.scrollHeight;
  }

  function drawTable() {
    if (model.get("dff_count")) return drawHistory();
    const cols = model.get("columns");
    const k = model.get("n_inputs");
    const vals = model.get("values");
    const rows = model.get("rows");
    const t = document.createElement("table");
    const hr = t.insertRow();
    cols.forEach((c, i) => {
      const th = document.createElement("th");
      th.textContent = c;
      if (i === k) th.className = "sep";
      hr.appendChild(th);
    });
    for (const r of rows) {
      const tr = t.insertRow();
      const match = cols.slice(0, k).every((c, i) => vals[c] === r[i]);
      if (match) tr.className = "cur";
      r.forEach((v, i) => {
        const td = tr.insertCell();
        td.textContent = v;
        td.className = (i === k ? "sep " : "") + (v ? "one" : "zero");
      });
      tr.onclick = () => setInputs(Object.fromEntries(cols.slice(0, k).map((c, i) => [c, r[i]])));
    }
    table.innerHTML = "";
    if (rows.length) table.appendChild(t);
  }

  const all = () => { stop(); drawCrumbs(); drawDiagram(); drawTable(); drawBuses(); drawClock(); applyZoom(); };
  all();
  model.on("change:graph", all);
  model.on("change:crumbs", drawCrumbs);
  model.on("change:nand_count", drawCrumbs);
  model.on("change:dff_count", () => { drawCrumbs(); drawClock(); });
  model.on("change:time", drawClock);
  model.on("change:history", drawTable);
  model.on("change:wire_values", () => { drawDiagram(); applyZoom(); drawTable(); syncBuses(); });
  model.on("change:values", () => { drawTable(); syncBuses(); });
  model.on("change:rows", () => { drawTable(); drawBuses(); });
}

export default { render };
