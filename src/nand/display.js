// Seven-segment digits. Bit 0 of a digit's pattern is bar a, ..., bit 6 is bar g, bit 7
// the dot. Everything is redrawn from the model on each change: it is a handful of nodes.
const NS = "http://www.w3.org/2000/svg";
const svgEl = (tag, attrs = {}, parent) => {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  if (parent) parent.appendChild(e);
  return e;
};
const div = (cls, parent, text) => {
  const e = document.createElement("div");
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text;
  if (parent) parent.appendChild(e);
  return e;
};

// One digit, before the slant. Bars are hexagons: pointed ends, so neighbours meet
// at a mitre like on a real display.
const W = 74, H = 112, L = 14, R = 54, TOP = 10, MID = 56, BOT = 102, T = 4.6, GAP = 1.4;
const hbar = (x0, x1, y) =>
  [[x0, y], [x0 + T, y - T], [x1 - T, y - T], [x1, y], [x1 - T, y + T], [x0 + T, y + T]];
const vbar = (y0, y1, x) =>
  [[x, y0], [x + T, y0 + T], [x + T, y1 - T], [x, y1], [x - T, y1 - T], [x - T, y0 + T]];
const BARS = [
  ["a", hbar(L + GAP, R - GAP, TOP)],
  ["b", vbar(TOP + GAP, MID - GAP, R)],
  ["c", vbar(MID + GAP, BOT - GAP, R)],
  ["d", hbar(L + GAP, R - GAP, BOT)],
  ["e", vbar(MID + GAP, BOT - GAP, L)],
  ["f", vbar(TOP + GAP, MID - GAP, L)],
  ["g", hbar(L + GAP, R - GAP, MID)],
];
const centre = (pts) => [
  pts.reduce((s, p) => s + p[0], 0) / pts.length,
  pts.reduce((s, p) => s + p[1], 0) / pts.length,
];

function drawDigit(parent, p, { scale, letters, onToggle }) {
  const svg = svgEl("svg", {
    width: W * scale, height: H * scale, viewBox: `0 0 ${W} ${H}`, class: "ssd-digit",
  }, parent);
  // a slight forward slant, like most real displays
  const g = svgEl("g", { transform: "translate(11,0) skewX(-7)" }, svg);
  const bit = (i, shape, label, at) => {
    const on = (p >> i) & 1;
    const cls = `ssd-bar ${on ? "on" : "off"}${onToggle ? " click" : ""}`;
    if (onToggle) shape.addEventListener("click", () => onToggle(i));
    shape.setAttribute("class", cls);
    const title = svgEl("title", {}, shape);
    title.textContent = `${label}: ${on ? "lit" : "dark"} (bit ${i})`;
    if (letters) {
      const t = svgEl("text", { x: at[0], y: at[1] + 3, class: `ssd-letter ${on ? "on" : "off"}` }, g);
      t.textContent = label;
    }
  };
  BARS.forEach(([name, pts], i) => {
    const shape = svgEl("polygon", { points: pts.map((q) => q.join(",")).join(" ") }, g);
    bit(i, shape, name, centre(pts));
  });
  const dot = svgEl("circle", { cx: R + 11, cy: BOT, r: 4.6 }, g);
  bit(7, dot, "dp", [R + 11, BOT - 8]);
  return svg;
}

const BIT_NAMES = ["a", "b", "c", "d", "e", "f", "g", "dp"];

function render({ model, el }) {
  let timer = null;
  let frame = 0;
  const root = div("ssd", el);
  const row = div("ssd-row", root);
  const player = div("ssd-player", root);
  const frameLabel = div("ssd-frame-label", root);
  const caption = div("ssd-caption", root);
  let slider = null, playBtn = null;

  const stop = () => { if (timer) { clearInterval(timer); timer = null; } };
  const frames = () => model.get("frames") || [];

  function drawDigits() {
    row.innerHTML = "";
    const fr = frames();
    const digits = fr.length ? fr[Math.min(frame, fr.length - 1)] : model.get("digits");
    const scale = model.get("scale") || 1;
    const editable = model.get("editable") && !fr.length;
    const nSwitch = model.get("switches");
    const word = model.get("word");
    const labels = model.get("labels") || [];
    const perDigit = nSwitch && digits.length ? Math.ceil(nSwitch / digits.length) : 0;

    digits.forEach((p, d) => {
      const col = div("ssd-col", row);
      if (perDigit) {
        const sw = div("ssd-switches", col);
        const hi = (digits.length - d) * perDigit - 1;
        for (let k = hi; k > hi - perDigit && k >= 0; k--) {
          const on = (word >> k) & 1;
          const s = div(`ssd-switch ${on ? "on" : "off"}`, sw, String(on));
          s.title = `bit ${k}: click to flip`;
          s.addEventListener("click", () => {
            model.set("word", model.get("word") ^ (1 << k));
            model.save_changes();
          });
        }
        div("ssd-switch-label", col, `bits ${hi}–${hi - perDigit + 1}`);
      }
      const panel = div("ssd-panel", col);
      if (d === 0) panel.classList.add("first");
      if (d === digits.length - 1) panel.classList.add("last");
      const onToggle = editable ? (i) => {
        const next = [...model.get("digits")];
        next[d] ^= 1 << i;
        model.set("digits", next);
        model.save_changes();
      } : null;
      drawDigit(panel, p, { scale, letters: model.get("letters"), onToggle });
      if (model.get("bits")) {
        const bits = div("ssd-bits", col);
        for (let i = 7; i >= 0; i--) {
          const on = (p >> i) & 1;
          const cell = div("ssd-bitcell", bits);
          div("ssd-bitname", cell, BIT_NAMES[i]);
          const b = div(`ssd-bit ${on ? "on" : "off"}${onToggle ? " click" : ""}`, cell, String(on));
          if (onToggle) b.addEventListener("click", () => onToggle(i));
        }
      }
      if (labels[d]) div("ssd-label", col, labels[d]);
    });
  }

  function showFrame() {
    drawDigits();
    const fr = frames();
    if (!fr.length) return;
    slider.value = frame;
    playBtn.textContent = timer ? "❚❚ pause" : "▶ play";
    playBtn.classList.toggle("on", !!timer);
    frameLabel.textContent = (model.get("frame_labels") || [])[frame] || `frame ${frame}`;
  }

  let speedMs = 60;
  const go = () => {
    stop();
    timer = setInterval(() => {
      if (frame >= frames().length - 1) { stop(); showFrame(); return; }
      frame += 1;
      showFrame();
    }, speedMs);
  };

  function drawPlayer() {
    stop();
    frame = 0;
    player.innerHTML = "";
    const fr = frames();
    player.style.display = frameLabel.style.display = fr.length ? "" : "none";
    if (!fr.length) return;
    playBtn = document.createElement("button");
    playBtn.className = "ssd-btn";
    player.appendChild(playBtn);
    const back = document.createElement("button");
    back.textContent = "⏮";
    back.title = "back to the start";
    back.className = "ssd-btn";
    player.appendChild(back);
    slider = document.createElement("input");
    Object.assign(slider, { type: "range", min: 0, max: fr.length - 1, value: 0 });
    slider.className = "ssd-slider";
    player.appendChild(slider);
    const speed = document.createElement("select");
    speed.className = "ssd-speed";
    for (const [label, ms] of [["slow", 250], ["medium", 60], ["fast", 15]]) {
      const o = document.createElement("option");
      o.value = ms; o.textContent = label;
      if (ms === speedMs) o.selected = true;
      speed.appendChild(o);
    }
    player.appendChild(speed);
    playBtn.addEventListener("click", () => {
      if (timer) stop();
      else { if (frame >= frames().length - 1) frame = 0; go(); }
      showFrame();
    });
    back.addEventListener("click", () => { stop(); frame = 0; showFrame(); });
    slider.addEventListener("input", () => { stop(); frame = +slider.value; showFrame(); });
    speed.addEventListener("change", () => { speedMs = +speed.value; if (timer) go(); });
  }

  const drawCaption = () => {
    caption.textContent = model.get("caption") || "";
    caption.style.display = model.get("caption") ? "" : "none";
  };

  drawPlayer();
  showFrame();
  drawCaption();
  for (const name of ["digits", "word", "switches", "bits", "letters", "labels", "scale", "editable"]) {
    model.on(`change:${name}`, drawDigits);
  }
  model.on("change:caption", drawCaption);
  model.on("change:frames", () => { drawPlayer(); showFrame(); });
  return () => stop();
}

export default { render };
