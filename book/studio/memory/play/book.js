// Which view is on screen lives in the address (#/, #/gates, #/gates/and in the unified book;
// #/and in single-chapter local Studio authoring), so the back button works without reloading.
// Whether a level is solved comes from the notebook, through each chapter's `progress` value.
// The DOM is built once and only patched afterwards, so every change can animate.
// Every chapter has the same copy of this file. In single-chapter mode, chapter metadata lives
// on <body> (data-chapter, data-before, data-unit, data-next). In multi-chapter mode, each
// .chapter-group[data-chapter-view] carries its own metadata alongside #contents-view and
// #chapter-view.

// Marimo Studio exports inject <base href="./">, so on .../index.html a relative
// href="#/..." resolves to .../ and reloads the page instead of firing hashchange.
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

const KEY = "nand-book";
const BOOK_TITLE = "From Nand to a computer";
const CHECK = `<svg class="check" viewBox="0 0 16 16" aria-hidden="true"><path d="M3.5 8.5l3 3 6-7"/></svg>`;

const contentsView = document.querySelector("#contents-view");
const chapterView = document.querySelector("#chapter-view");
const chapterLabel = document.querySelector("#chapter-label");
const list = document.querySelector("#level-list");
const multi = Boolean(contentsView);

function makeChapter(meta) {
  const sections = [...meta.sections];
  const starterOf = {};
  for (const section of sections) {
    const pre = section.querySelector(".code-wait");
    if (pre) starterOf[section.dataset.name] = pre.textContent;
  }
  meta.scope.classList.add("chapter-scope");
  return {
    ...meta,
    sections,
    levels: sections.map((el) => el.dataset.level),
    names: sections.map((el) => el.dataset.name),
    progress: [],
    starterOf,
  };
}

const chapters = multi
  ? [...document.querySelectorAll(".chapter-group[data-chapter-view]")].map((group) => makeChapter({
      id: group.dataset.chapterView,
      title: group.dataset.title || group.dataset.chapterView,
      label: group.dataset.label || "",
      before: group.dataset.before || "Nand",
      unit: group.dataset.unit || "chips",
      next: group.dataset.next || "",
      group,
      scope: group,
      sections: group.querySelectorAll(".level"),
      progressHost: document.querySelector(`[data-progress="${group.dataset.chapterView}"]`),
    }))
  : [makeChapter({
      id: document.body.dataset.chapter,
      title: document.title,
      label: "",
      before: document.body.dataset.before || "Nand",
      unit: document.body.dataset.unit || "chips",
      next: document.body.dataset.next || "",
      group: null,
      scope: document.querySelector("#app-shell") || document.body,
      sections: document.querySelectorAll(".level"),
      progressHost: document.querySelector("#progress-data"),
    })];

const chapterById = new Map(chapters.map((ch) => [ch.id, ch]));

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

let listChapter = null;
let items = [];
let lastRouteKey = null;
let wasContents = multi;
let activeChapter = null;
let activeLevelIndex = 0;

// ---- interactive parts glossary modal ----
const dialog = document.querySelector("#glossary-dialog");
let glossary = {};
let selectedPart = null;
let closedNotified = true;

function availableParts() {
  if (!activeChapter) return [];
  const all = [...(activeChapter.before || "Nand").split(" ").filter(Boolean), ...activeChapter.names.slice(0, activeLevelIndex)];
  return Object.keys(glossary).length ? all.filter((n) => Object.hasOwn(glossary, n)) : all;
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

function buildList(ch) {
  listChapter = ch;
  list.replaceChildren(pill);
  items = ch.levels.map((id, i) => {
    const li = document.createElement("li");
    const href = multi ? `#/${ch.id}/${id}` : `#/${id}`;
    li.innerHTML = `<a href="${href}"><span class="dot"><span class="num">${i + 1}</span>${CHECK}</span>${ch.names[i]}<span class="cost"></span></a>`;
    list.append(li);
    return li;
  });
}

function parseRoute() {
  if (!multi) {
    const ch = chapters[0];
    const i = ch.levels.indexOf(location.hash.replace("#/", ""));
    return { view: "chapter", chapter: ch, levelIndex: i >= 0 ? i : 0 };
  }
  const raw = location.hash.replace(/^#\/?/, "");
  if (!raw) return { view: "contents" };
  const [chId, lvlId] = raw.split("/");
  const ch = chapterById.get(chId);
  if (!ch) return { view: "contents" };
  const i = ch.levels.indexOf(lvlId || "");
  return { view: "chapter", chapter: ch, levelIndex: i >= 0 ? i : 0 };
}

function drawContents() {
  if (!contentsView) return;
  for (const el of contentsView.querySelectorAll("[data-chapter]")) {
    let p = null;
    try { p = JSON.parse(localStorage.getItem(`${KEY}:${el.dataset.chapter}`)); } catch {}
    if (p && typeof p.done === "number" && typeof p.of === "number") {
      el.textContent = `${p.done}/${p.of}`;
      el.classList.toggle("done", p.done === p.of);
    } else {
      el.textContent = "Start →";
      el.classList.remove("done");
    }
  }
}

function draw() {
  const route = parseRoute();
  const routeKey = route.view === "contents" ? "contents" : `${route.chapter.id}/${route.chapter.levels[route.levelIndex]}`;
  const routeChanged = lastRouteKey !== null && lastRouteKey !== routeKey;
  lastRouteKey = routeKey;

  if (route.view === "contents") {
    activeChapter = null;
    closeGlossary();
    contentsView.hidden = false;
    chapterView.hidden = true;
    document.title = BOOK_TITLE;
    drawContents();
    wasContents = true;
    if (routeChanged) window.scrollTo(0, 0);
    return;
  }

  const ch = route.chapter;
  const now = route.levelIndex;
  activeChapter = ch;
  activeLevelIndex = now;
  const solved = (i) => Boolean(ch.progress[i]?.solved);
  const chapterSwitched = listChapter !== ch;

  if (multi) {
    contentsView.hidden = true;
    chapterView.hidden = false;
    chapters.forEach((other) => { other.group.hidden = other !== ch; });
    if (chapterLabel) chapterLabel.textContent = ch.label;
    document.title = `${BOOK_TITLE} · ${ch.title}`;
  }

  if (chapterSwitched) buildList(ch);

  ch.sections.forEach((el, i) => { el.hidden = i !== now; });

  items.forEach((li, i) => {
    li.classList.toggle("active", i === now);
    li.classList.toggle("solved", solved(i));
    li.querySelector(".cost").textContent = solved(i) ? `${ch.progress[i].nands} Nand` : "";
  });

  const snapPill = chapterSwitched || wasContents;
  if (snapPill) pill.style.transition = "none";
  pill.style.transform = `translateY(${items[now].offsetTop}px)`;
  pill.style.height = `${items[now].offsetHeight}px`;
  if (snapPill) {
    void pill.offsetHeight;
    pill.style.transition = "";
  }
  wasContents = false;

  const done = ch.levels.filter((_, i) => solved(i)).length;
  document.querySelector("#bar-fill").style.transform = `scaleX(${done / ch.levels.length})`;
  document.querySelector("#tally-text").textContent = `${done} of ${ch.levels.length} ${ch.unit || "chips"} built`;

  ch.levels.forEach((id, i) => {
    const p = ch.progress[i];
    const section = ch.sections[i];

    // every level is open from the start: earlier gates are always there to use
    const tray = section.querySelector(".parts");
    if (!tray.children.length) {
      const hasGlossary = Object.keys(glossary).length > 0;
      tray.innerHTML = [...(ch.before || "Nand").split(" ").filter(Boolean), ...ch.names.slice(0, i)]
        .map((n) => (!hasGlossary || Object.hasOwn(glossary, n))
          ? `<button type="button" class="part-pill" data-part="${n}" title="Inspect ${n} in glossary">${n}</button>`
          : `<b>${n}</b>`)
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
      ? `${CHECK}<span>${ch.names[i]} works. It is made of ${p.nands} Nand gate${p.nands === 1 ? "" : "s"}${dffs}.</span>`
      : `<span>${p?.built ? `Not there yet: some ${p.sequential ? "ticks" : "rows"} differ.` : "Fill in the wiring; it is checked as you type."}</span>`);

    const next = section.querySelector(".next");
    const last = i === ch.levels.length - 1;
    const end = last && !ch.next; // the last level of the last chapter so far
    next.firstChild.textContent = last ? (end ? "Chapter complete" : "Next chapter") : "Next level";
    if (multi) {
      next.href = end ? `#/${ch.id}/${id}` : last ? `#/${ch.next}` : `#/${ch.id}/${ch.levels[i + 1]}`;
    } else {
      next.href = end ? `#/${id}` : last ? `../${ch.next}/` : `#/${ch.levels[i + 1]}`;
    }
    next.setAttribute("aria-disabled", String(end));
    next.classList.toggle("quiet", !solved(i));
    next.tabIndex = end ? -1 : 0;
    if (!p) swap(verdict, `<i class="spinner"></i><span>Starting Python in your browser. The first visit takes the longest.</span>`);
  });

  if (dialog?.open) renderGlossary({ dispatch: false });
  if (routeChanged) window.scrollTo(0, 0);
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

// Every real edit is kept in this browser, so a reload (or another chapter) finds it again.
function keep(ch) {
  const { progress } = ch;
  try {
    const saved = JSON.parse(localStorage.getItem(KEY) || "{}");
    for (const p of progress) saved[p.name] = p.source;
    localStorage.setItem(KEY, JSON.stringify(saved));
    localStorage.setItem(`${KEY}:${ch.id}`, JSON.stringify({
      done: progress.filter((p) => p.solved).length,
      of: progress.length,
      levels: progress.map((p) => p.name),
    }));
  } catch { /* storage switched off: the book still works, it just forgets */ }
  // the hosted course listens for this, to copy the work to the reader's account (course/account.js)
  window.dispatchEvent(new CustomEvent("nand-book:kept", { detail: { chapter: ch.id } }));
}

function take(ch, value) {
  for (const p of value) {
    if (ch.starterOf[p.name] === undefined) ch.starterOf[p.name] = p.source;
  }
  ch.progress = value;
  ch.scope.classList.remove("waking"); // Python has answered for this chapter: it is live
  let stored = {};
  try { stored = JSON.parse(localStorage.getItem(KEY) || "{}"); } catch {}
  if (ch.progress.some((p) => p.source !== (stored[p.name] || ch.starterOf[p.name]))) {
    keep(ch);
  }
  draw();
}

for (const ch of chapters) {
  const host = ch.progressHost;
  if (!host) continue;
  host.addEventListener("marimo-value-updated", (event) => take(ch, event.detail.value));
  if (host.marimoValue !== undefined) {
    take(ch, host.marimoValue);
  } else {
    // Python is still starting: say so on the two panels that need it, the editor and the chip
    ch.scope.classList.add("waking");
    for (const section of ch.sections) {
      for (const panel of section.querySelectorAll(".work .panel:not(.goal), .scope")) {
        const badge = document.createElement("div");
        badge.className = "wait";
        badge.innerHTML = `<i class="spinner"></i><span>Starting Python…</span>`;
        panel.append(badge);
      }
    }
  }
}

window.addEventListener("hashchange", draw);
window.addEventListener("resize", draw);
window.addEventListener("nand-book:pulled", drawContents);
window.addEventListener("nand-book:kept", drawContents);
document.fonts?.ready.then(draw); // the pill is measured, and the font changes the measure
draw();
requestAnimationFrame(() => document.documentElement.classList.add("ready")); // no slide-in on first paint
