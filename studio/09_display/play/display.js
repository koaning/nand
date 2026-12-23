// Hash-routed step navigation for the "Seeing numbers" Studio view.
// Intercepts #/... links so <base href="./"> in Studio exports never reloads the page.
if (location.protocol !== "file:" && location.pathname.endsWith("/index.html")) {
  try {
    history.replaceState(
      history.state,
      "",
      location.pathname.slice(0, -"index.html".length) + location.search + location.hash,
    );
  } catch {}
}

document.addEventListener("click", (event) => {
  if (
    event.defaultPrevented ||
    event.button !== 0 ||
    event.metaKey ||
    event.ctrlKey ||
    event.shiftKey ||
    event.altKey
  ) {
    return;
  }
  const link = event.target?.closest?.('a[href^="#/"]');
  if (!link) return;
  event.preventDefault();
  location.hash = link.getAttribute("href");
});

const sections = [...document.querySelectorAll(".step[data-step]")];
const list = document.querySelector("#step-list");
const tallyText = document.querySelector("#tally-text");
const barFill = document.querySelector("#bar-fill");
const shell = document.querySelector("#app-shell");

const steps = sections.map((section, index) => ({
  id: section.dataset.step,
  title: section.dataset.title,
  index,
  section,
}));

const byId = new Map(steps.map((s) => [s.id, s]));
const visited = new Set();

const pill = document.createElement("div");
pill.className = "pill";
pill.setAttribute("aria-hidden", "true");
list.append(pill);

const items = steps.map((step) => {
  const li = document.createElement("li");
  const a = document.createElement("a");
  a.href = `#/${step.id}`;
  a.innerHTML = `<span class="num">${step.index + 1}</span><span>${step.title}</span>`;
  li.append(a);
  list.append(li);
  return li;
});

function movePill(li) {
  if (!li) return;
  pill.style.transform = `translateY(${li.offsetTop}px)`;
  pill.style.height = `${li.offsetHeight}px`;
}

function updateTally(activeIndex) {
  const count = visited.size;
  if (tallyText) {
    tallyText.textContent = `${count} of ${steps.length} sections viewed`;
  }
  if (barFill) {
    barFill.style.transform = `scaleX(${Math.max(count / steps.length, (activeIndex + 1) / steps.length)})`;
  }
}

let active = null;

function show(id, { scroll = true } = {}) {
  const step = byId.get(id) || steps[0];
  if (!step) return;
  active = step;
  visited.add(step.id);

  for (const s of steps) {
    const isCurrent = s === step;
    s.section.hidden = !isCurrent;
    items[s.index].classList.toggle("active", isCurrent);
    items[s.index].classList.toggle("visited", visited.has(s.id));
    items[s.index].querySelector("a").setAttribute("aria-current", isCurrent ? "step" : "false");
  }

  movePill(items[step.index]);
  updateTally(step.index);
  document.title = `Seeing numbers · ${step.title}`;

  if (scroll) {
    window.scrollTo({ top: 0, behavior: "instant" });
  }
  // Let embedded editors/widgets measure after becoming visible.
  requestAnimationFrame(() => window.dispatchEvent(new Event("resize")));
}

function fromHash() {
  const raw = location.hash.replace(/^#\/?/, "").trim();
  return byId.has(raw) ? raw : steps[0]?.id;
}

window.addEventListener("hashchange", () => show(fromHash()));
window.addEventListener("resize", () => {
  if (active) movePill(items[active.index]);
});

// Alt+Left / Alt+Right steps between sections without interfering with editors or sliders.
window.addEventListener("keydown", (event) => {
  if (!event.altKey || event.metaKey || event.ctrlKey || event.shiftKey || !active) return;
  if (event.key === "ArrowRight" && active.index + 1 < steps.length) {
    event.preventDefault();
    location.hash = `#/${steps[active.index + 1].id}`;
  } else if (event.key === "ArrowLeft" && active.index > 0) {
    event.preventDefault();
    location.hash = `#/${steps[active.index - 1].id}`;
  }
});

show(fromHash(), { scroll: false });
requestAnimationFrame(() => {
  document.body.classList.add("ready");
  shell?.setAttribute("data-ready", "");
});
