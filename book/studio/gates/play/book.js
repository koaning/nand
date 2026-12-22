// Which level is on screen lives in the address (#/and), so the back button works.
// Whether a level is solved comes from the notebook, through the `progress` value.
// The DOM is built once and only patched afterwards, so every change can animate.
// Every chapter has the same copy of this file; what differs is on <body>:
//   data-chapter  the chapter's folder name, for the contents page's progress
//   data-before   the parts the chapter starts with (built in earlier chapters)
//   data-unit     what the tally counts ("gates", "chips")
//   data-next     the next chapter's folder, if it is ready
// Marimo Studio exports inject <base href="./">, so on .../index.html a relative
// href="#/level" resolves to .../ and reloads the page instead of firing hashchange.
if (location.protocol !== "file:" && location.pathname.endsWith("/index.html")) {
  try {
    history.replaceState(history.state, "", location.pathname.slice(0, -"index.html".length) + location.search + location.hash);
  } catch {}
}
document.addEventListener("click", (event) => {
  if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
  const link = event.target?.closest?.('a[href^="#/"]');
  if (!link || link.getAttribute("aria-disabled") === "true") return;
  event.preventDefault();
  location.hash = link.getAttribute("href");
});

const book = document.body.dataset;
const sections = [...document.querySelectorAll(".level")];
const levels = sections.map((el) => el.dataset.level);
const names = sections.map((el) => el.dataset.name);
const list = document.querySelector("#level-list");
let progress = [];

const solved = (i) => Boolean(progress[i]?.solved);
const current = () => {
  const i = levels.indexOf(location.hash.replace("#/", ""));
  return i >= 0 ? i : 0;
};
const CHECK = `<svg class="check" viewBox="0 0 16 16" aria-hidden="true"><path d="M3.5 8.5l3 3 6-7"/></svg>`;

// Set text or HTML only when it changed; a change replays the element's enter animation.
function swap(el, html) {
  if (el.dataset.shown === html) return;
  el.dataset.shown = html;
  el.innerHTML = html;
  el.classList.remove("swap");
  void el.offsetWidth; // restart the animation
  el.classList.add("swap");
}

const pill = document.createElement("i");
pill.className = "pill";
list.append(pill);
const items = levels.map((id, i) => {
  const li = document.createElement("li");
  li.innerHTML = `<a href="#/${id}"><span class="dot"><span class="num">${i + 1}</span>${CHECK}</span>${names[i]}<span class="cost"></span></a>`;
  list.append(li);
  return li;
});

function draw() {
  const now = current();
  sections.forEach((el, i) => { el.hidden = i !== now; });

  items.forEach((li, i) => {
    li.classList.toggle("active", i === now);
    li.classList.toggle("solved", solved(i));
    li.querySelector(".cost").textContent = solved(i) ? `${progress[i].nands} Nand` : "";
  });
  pill.style.transform = `translateY(${items[now].offsetTop}px)`;
  pill.style.height = `${items[now].offsetHeight}px`;

  const done = levels.filter((_, i) => solved(i)).length;
  document.querySelector("#bar-fill").style.transform = `scaleX(${done / levels.length})`;
  document.querySelector("#tally-text").textContent = `${done} of ${levels.length} ${book.unit || "chips"} built`;

  levels.forEach((id, i) => {
    const p = progress[i];
    const section = sections[i];

    // every level is open from the start: earlier gates are always there to use
    const tray = section.querySelector(".parts");
    if (!tray.children.length) {
      tray.innerHTML = [...(book.before || "Nand").split(" ").filter(Boolean), ...names.slice(0, i)]
        .map((n) => `<button type="button" class="part-pill" data-part="${n}" title="Inspect ${n} in glossary">${n}</button>`)
        .join("");
    }

    const score = section.querySelector(".score");
    score.textContent = p?.built ? `${p.right}/${p.total} ${p.sequential ? "ticks" : "rows"}` : "";
    score.classList.toggle("full", solved(i));
    section.querySelector(".scope .muted").textContent = !p?.built
      ? "nothing wired yet"
      : p.dffs
        ? "set inputs and press tick · click a blue part to look inside"
        : "click an input to flip it · click a blue part to look inside";
    const error = section.querySelector(".error");
    const message = p?.error && !p.error.startsWith("Replace the ...") ? p.error : "";
    error.hidden = !message;
    error.textContent = message;

    const verdict = section.querySelector(".verdict");
    verdict.classList.toggle("solved", solved(i));
    const dffs = p?.dffs ? ` and ${p.dffs} DFF${p.dffs === 1 ? "" : "s"}` : "";
    if (p) swap(verdict, solved(i)
      ? `${CHECK}<span>${names[i]} works. It is made of ${p.nands} Nand gate${p.nands === 1 ? "" : "s"}${dffs}.</span>`
      : `<span>${p?.built ? `Not there yet: some ${p.sequential ? "ticks" : "rows"} differ.` : "Fill in the wiring; it is checked as you type."}</span>`);

    const next = section.querySelector(".next");
    const last = i === levels.length - 1;
    const end = last && !book.next; // the last level of the last chapter so far
    next.firstChild.textContent = last ? (end ? "Chapter complete" : "Next chapter") : "Next level";
    next.href = end ? `#/${id}` : last ? `../${book.next}/` : `#/${levels[i + 1]}`;
    next.setAttribute("aria-disabled", String(end));
    next.classList.toggle("quiet", !solved(i));
    next.tabIndex = end ? -1 : 0;
    if (!p) swap(verdict, `<i class="spinner"></i><span>Starting Python in your browser. The first visit takes the longest.</span>`);
  });

  if (dialog?.open) renderGlossary({ dispatch: false });
}

// ---- interactive parts glossary modal ----
const dialog = document.querySelector("#glossary-dialog");
let glossary = {};
let selectedPart = null;

function availableParts() {
  return [...(book.before || "Nand").split(" ").filter(Boolean), ...names.slice(0, current())];
}

function renderGlossary({ dispatch = false } = {}) {
  if (!dialog) return;
  const avail = availableParts();
  let changed = false;
  if (!selectedPart || !avail.includes(selectedPart)) {
    selectedPart = avail[avail.length - 1] || null;
    changed = true;
  }

  const tabsEl = dialog.querySelector(".glossary-tabs");
  const key = avail.join(" ");
  if (tabsEl.dataset.parts !== key) {
    tabsEl.dataset.parts = key;
    tabsEl.innerHTML = avail
      .map((n) => `<button type="button" class="glossary-tab" role="tab" data-part="${n}">${n}</button>`)
      .join("");
  }
  let activeTab = null;
  for (const btn of tabsEl.querySelectorAll(".glossary-tab")) {
    const active = btn.dataset.part === selectedPart;
    btn.classList.toggle("active", active);
    btn.setAttribute("aria-selected", String(active));
    if (active) activeTab = btn;
  }
  activeTab?.scrollIntoView?.({ block: "nearest", inline: "nearest" });

  const entry = (selectedPart && glossary[selectedPart]) || {
    name: selectedPart || "",
    signature: selectedPart || "",
    usage: "",
    summary: "",
    primitive: false,
    sequential: false,
    origin: "reference",
    source: "",
    nands: 0,
    dffs: 0,
  };

  dialog.querySelector("#glossary-title").textContent = entry.name;
  const summaryEl = dialog.querySelector(".glossary-summary");
  summaryEl.textContent = entry.summary || "";
  summaryEl.hidden = !entry.summary;

  dialog.querySelector(".glossary-sig").textContent = entry.signature || "";

  const badgeEl = dialog.querySelector(".glossary-badge");
  const origin = entry.primitive ? "primitive" : entry.origin === "yours" ? "yours" : "reference";
  badgeEl.dataset.origin = origin;
  badgeEl.textContent = origin === "primitive" ? "Primitive" : origin === "yours" ? "Your solution" : "Reference solution";

  const metaEl = dialog.querySelector(".glossary-meta");
  const counts = [];
  if (entry.nands) counts.push(`${entry.nands} Nand`);
  if (entry.dffs) counts.push(`${entry.dffs} DFF`);
  metaEl.textContent = counts.join(" · ");
  metaEl.hidden = !counts.length;

  const usageEl = dialog.querySelector(".glossary-usage");
  if (entry.usage) {
    usageEl.hidden = false;
    usageEl.querySelector("code").textContent = entry.usage;
  } else {
    usageEl.hidden = true;
    usageEl.querySelector("code").textContent = "";
  }

  const hintEl = dialog.querySelector(".glossary-hint");
  if (hintEl) {
    hintEl.textContent = entry.sequential
      ? "set inputs and press tick · click a blue part to look inside"
      : "click inputs or table rows · click a blue part to look inside";
  }

  const codePanel = dialog.querySelector(".glossary-code-panel");
  if (entry.primitive || !entry.source) {
    codePanel.hidden = true;
  } else {
    codePanel.hidden = false;
    dialog.querySelector(".glossary-code-title").textContent =
      origin === "yours" ? "Your solution" : "Reference solution";
    dialog.querySelector(".glossary-code code").textContent = entry.source;
  }

  if ((dispatch || changed) && selectedPart) {
    window.dispatchEvent(new CustomEvent("nand-glossary:select", { detail: { name: selectedPart } }));
  }
}

let closedNotified = true;
function notifyClose() {
  if (closedNotified) return;
  closedNotified = true;
  window.dispatchEvent(new CustomEvent("nand-glossary:close"));
}

function closeGlossary() {
  if (dialog?.open) dialog.close();
  notifyClose();
}

function openGlossary(partName) {
  if (!dialog) return;
  const avail = availableParts();
  if (!avail.length) return;
  if (partName && avail.includes(partName)) selectedPart = partName;
  else if (!selectedPart || !avail.includes(selectedPart)) selectedPart = avail[avail.length - 1];
  if (!dialog.open) {
    closedNotified = false;
    dialog.showModal();
  }
  renderGlossary({ dispatch: true });
}

if (dialog) {
  try {
    glossary = JSON.parse(document.querySelector("#glossary-data")?.textContent || "{}") || {};
  } catch {
    glossary = {};
  }

  const glossaryHost = document.querySelector("#glossary-live");
  const takeGlossary = (value) => {
    if (!value || typeof value !== "object") return;
    glossary = value;
    if (dialog.open) renderGlossary({ dispatch: false });
  };
  if (glossaryHost) {
    glossaryHost.addEventListener("marimo-value-updated", (event) => takeGlossary(event.detail.value));
    if (glossaryHost.marimoValue !== undefined) takeGlossary(glossaryHost.marimoValue);
  }

  document.querySelector("#glossary-open")?.addEventListener("click", () => {
    const avail = availableParts();
    const target = selectedPart && avail.includes(selectedPart) ? selectedPart : avail[avail.length - 1];
    openGlossary(target);
  });

  document.addEventListener("click", (event) => {
    const partPill = event.target?.closest?.(".part-pill[data-part]");
    if (!partPill) return;
    const name = partPill.dataset.part;
    if (availableParts().includes(name)) openGlossary(name);
  });

  dialog.querySelector(".glossary-tabs")?.addEventListener("click", (event) => {
    const tab = event.target?.closest?.("button[data-part]");
    if (!tab) return;
    selectedPart = tab.dataset.part;
    renderGlossary({ dispatch: true });
  });

  dialog.querySelector(".glossary-close")?.addEventListener("click", closeGlossary);
  dialog.addEventListener("click", (event) => {
    if (event.target === dialog) closeGlossary();
  });
  dialog.addEventListener("cancel", notifyClose);
  dialog.addEventListener("close", notifyClose);

  window.addEventListener("nand-glossary:ready", () => {
    if (dialog.open && selectedPart) {
      window.dispatchEvent(new CustomEvent("nand-glossary:select", { detail: { name: selectedPart } }));
    }
  });
}

const host = document.querySelector("#progress-data");
// Every attempt is kept in this browser, so a reload (or the next chapter) finds it again.
const KEY = "nand-book";
function keep() {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY) || "{}");
    for (const p of progress) saved[p.name] = p.source;
    localStorage.setItem(KEY, JSON.stringify(saved));
    localStorage.setItem(`${KEY}:${book.chapter}`, JSON.stringify({ done: progress.filter((p) => p.solved).length, of: progress.length, levels: progress.map((p) => p.name) }));
  } catch { /* storage switched off: the book still works, it just forgets */ }
  // the hosted course listens for this, to copy the work to the reader's account (course/account.js)
  window.dispatchEvent(new CustomEvent("nand-book:kept", { detail: { chapter: book.chapter } }));
}
const take = (value) => {
  progress = value;
  document.documentElement.classList.remove("waking"); // Python has answered: the page is live
  keep();
  draw();
};
host.addEventListener("marimo-value-updated", (event) => take(event.detail.value));
if (host.marimoValue !== undefined) take(host.marimoValue);
else {
  // Python is still starting: say so on the two panels that need it, the editor and the chip
  document.documentElement.classList.add("waking");
  for (const section of sections) {
    for (const panel of section.querySelectorAll(".work .panel:not(.goal), .scope")) {
      const badge = document.createElement("div");
      badge.className = "wait";
      badge.innerHTML = `<i class="spinner"></i><span>Starting Python…</span>`;
      panel.append(badge);
    }
  }
}
window.addEventListener("hashchange", draw);
window.addEventListener("resize", draw);
document.fonts?.ready.then(draw); // the pill is measured, and the font changes the measure
draw();
requestAnimationFrame(() => document.documentElement.classList.add("ready")); // no slide-in on first paint
