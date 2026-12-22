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
      tray.innerHTML = [...(book.before || "Nand").split(" "), ...names.slice(0, i)].map((n) => `<b>${n}</b>`).join("");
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
