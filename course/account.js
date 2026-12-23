// Accounts for the hosted course. Only the course build includes this file
// (scripts/build_book.py add_accounts / scripts/launch_course.py); the plain static book
// never loads it.
//
// The book already keeps a reader's work in the browser's storage (see book.js). This file
// copies that work to the server the page came from (PocketBase) once the reader signs in,
// and syncs changes in place with zero page reloads:
//   on startup / sign-in fetch the account's rows into localStorage and announce "nand-book:pulled"
//                        so Contents redraws and Saved reloads Python editors in place
//   on every attempt     send the chapter's row back (book.js announces it with "nand-book:kept")
//   on sign-out          clear localStorage and announce "nand-book:pulled" with { reset: true }
// Without an account nothing here does anything, and the book works as before.
(() => {
  const KEY = "nand-book"; // the same names book.js uses
  const AUTH = `${KEY}:auth`; // { token, id, email }
  const DIRTY = `${KEY}:unsent`; // chapters changed here that the server has not confirmed yet

  const read = (key) => { try { return JSON.parse(localStorage.getItem(key)); } catch { return null; } };
  const write = (key, value) => { try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* storage is off */ } };
  let auth = read(AUTH);
  const rows = {}; // chapter -> id of its row on the server

  function clearRows() {
    for (const key of Object.keys(rows)) delete rows[key];
  }

  async function api(path, body, method = body ? "POST" : "GET") {
    const response = await fetch(`/api/collections/${path}`, {
      method,
      headers: { "Content-Type": "application/json", ...(auth ? { Authorization: auth.token } : {}) },
      body: body && JSON.stringify(body),
    });
    const answer = await response.json().catch(() => ({}));
    if (!response.ok) throw Object.assign(new Error(answer.message || "Something went wrong."), { status: response.status, fields: answer.data || {} });
    return answer;
  }

  const local = (name) => {
    const summary = read(`${KEY}:${name}`) || {};
    const all = read(KEY) || {};
    const sources = Object.fromEntries((summary.levels || []).filter((level) => level in all).map((level) => [level, all[level]]));
    return { ...summary, sources };
  };

  async function push(name) {
    if (!auth) return;
    write(DIRTY, { ...read(DIRTY), [name]: true });
    try {
      if (rows[name]) await api(`progress/records/${rows[name]}`, { data: local(name) }, "PATCH");
      else rows[name] = (await api("progress/records", { user: auth.id, chapter: name, data: local(name) })).id;
      const unsent = read(DIRTY) || {};
      delete unsent[name];
      write(DIRTY, unsent);
    } catch { /* offline or the server is down: the chapter stays marked and is sent on the next sync */ }
  }

  // Bring the account's work into this browser and update Contents + Python in place.
  async function pull() {
    const { items } = await api("progress/records?perPage=200&skipTotal=1");
    const unsent = read(DIRTY) || {};
    const all = read(KEY) || {};
    let changed = false;
    for (const item of items) {
      rows[item.chapter] = item.id;
      if (unsent[item.chapter]) continue; // this browser has newer work for it
      const { sources = {}, ...summary } = item.data || {};
      for (const [level, source] of Object.entries(sources)) {
        if (all[level] !== source) { all[level] = source; changed = true; }
      }
      write(`${KEY}:${item.chapter}`, summary);
    }
    write(KEY, all);
    window.dispatchEvent(new CustomEvent("nand-book:pulled", { detail: { changed } }));
    // work done here that the account does not have yet: before signing in, or while offline
    const mine = Object.keys(localStorage).filter((key) => key.startsWith(`${KEY}:`)).map((key) => key.slice(KEY.length + 1));
    for (const name of mine) {
      if (read(`${KEY}:${name}`)?.levels && (unsent[name] || !rows[name])) await push(name);
    }
    return changed;
  }

  function forget() {
    for (const key of Object.keys(localStorage)) if (key === KEY || key.startsWith(`${KEY}:`)) localStorage.removeItem(key);
  }

  const synced = !auth ? Promise.resolve() : (async () => {
    try {
      const fresh = await api("users/auth-refresh", {}); // also tells us the sign-in is still good
      auth = { token: fresh.token, id: fresh.record.id, email: fresh.record.email };
      write(AUTH, auth);
      await pull();
    } catch (error) {
      if (error.status === 401 || error.status === 403 || error.status === 404) { // signed out elsewhere, or the account is gone
        auth = null;
        clearRows();
        localStorage.removeItem(AUTH);
      }
    }
  })();

  window.addEventListener("nand-book:kept", (event) => {
    const name = event.detail.chapter;
    if (auth) write(DIRTY, { ...read(DIRTY), [name]: true });
    synced.then(() => push(name));
  });

  // ---- the sign-in corner, mounted on the contents screen ----
  const host = document.querySelector("#contents-view") || document.querySelector(".book-contents") || document.querySelector("main");
  if (!host) return;

  const style = document.createElement("style");
  style.textContent = `
    #contents-view, .book-contents, main { position: relative; }
    .acct { position: absolute; top: 24px; right: 24px; display: flex; align-items: center; gap: 12px; font: 500 11px var(--mono); letter-spacing: .04em; color: var(--n400); }
    .acct button, .acct-form button { font: 500 11px var(--mono); letter-spacing: .04em; text-transform: uppercase; color: var(--n700); background: #fff; border: 0; border-radius: 8px; padding: 7px 11px; cursor: pointer;
      box-shadow: 0 0 0 1px rgb(0 0 0 / .08), 0 1px 2px rgb(0 0 0 / .04); transition: transform .12s var(--ease-out), background-color .15s ease, box-shadow .15s ease; }
    .acct button:active, .acct-form button:active { transform: scale(.97); }
    .acct button:focus-visible, .acct-form button:focus-visible { outline: 2px solid var(--n900); outline-offset: 2px; }
    @media (hover: hover) { .acct button:hover, .acct-form button:hover { background: #fafafa; } }
    .acct-form { margin: auto; width: min(360px, calc(100vw - 32px)); padding: 24px; border: 0; border-radius: 14px; color: var(--n700);
      box-shadow: 0 0 0 1px rgb(0 0 0 / .08), 0 2px 4px rgb(0 0 0 / .04), 0 24px 48px -12px rgb(0 0 0 / .18); }
    .acct-form[open] { animation: acct-in .25s var(--ease-out); }
    .acct-form::backdrop { background: rgb(255 255 255 / .7); backdrop-filter: blur(2px); }
    @keyframes acct-in { from { opacity: 0; transform: translateY(6px) scale(.98); } }
    .acct-form h2 { margin: 6px 0 4px; font-size: 20px; font-weight: 600; letter-spacing: -.02em; color: var(--n900); }
    .acct-form p { margin: 0 0 18px; font-size: 14px; line-height: 1.5; color: var(--n500); }
    .acct-form label { display: block; margin-bottom: 12px; font: 500 11px var(--mono); letter-spacing: .04em; text-transform: uppercase; color: var(--n400); }
    .acct-form input { display: block; width: 100%; margin-top: 6px; padding: 9px 11px; font: 15px "Inter", system-ui, sans-serif; color: var(--n900); border: 0; border-radius: 8px; outline: none;
      box-shadow: 0 0 0 1px var(--n300); transition: box-shadow .15s ease; }
    .acct-form input:focus { box-shadow: 0 0 0 1px var(--n900), 0 0 0 4px rgb(0 0 0 / .06); }
    .acct-form .acct-error { min-height: 21px; margin: 2px 0 12px; font-size: 13.5px; color: #dc2626; }
    .acct-form .acct-row { display: flex; gap: 8px; }
    .acct-form .acct-row button { flex: 1; padding: 10px 11px; }
    .acct-form button.acct-main { background: var(--n900); color: #fff; box-shadow: 0 1px 2px rgb(0 0 0 / .2); }
    @media (hover: hover) { .acct-form button.acct-main:hover { background: var(--n700); } }
    .acct-form button:disabled { opacity: .5; pointer-events: none; }
    @media (max-width: 560px) { .acct { position: static; margin-bottom: 20px; justify-content: flex-end; } }
  `;
  document.head.append(style);

  const corner = document.createElement("div");
  corner.className = "acct";
  host.prepend(corner);

  const dialog = document.createElement("dialog");
  dialog.className = "acct-form";
  dialog.innerHTML = `
    <form method="dialog">
      <span class="label">Your account</span>
      <h2>Keep your progress</h2>
      <p>Sign in and your work follows you to any browser. New here? Fill in both and choose Create account.</p>
      <label>Email<input name="email" type="email" autocomplete="username" required></label>
      <label>Password<input name="password" type="password" autocomplete="current-password" minlength="8" required></label>
      <div class="acct-error" role="alert"></div>
      <div class="acct-row">
        <button type="button" data-do="create">Create account</button>
        <button type="submit" class="acct-main" data-do="signin">Sign in</button>
      </div>
    </form>`;
  document.body.append(dialog);
  const form = dialog.querySelector("form");
  const problem = dialog.querySelector(".acct-error");

  function explain(error, creating) {
    const [field, detail] = Object.entries(error.fields)[0] || [];
    if (detail?.code === "validation_not_unique" || (creating && field === "email" && /unique|invalid/i.test(detail?.message || ""))) return "That email already has an account. Try Sign in.";
    if (detail) return `${field[0].toUpperCase()}${field.slice(1)}: ${detail.message.replace(/\.$/, "").toLowerCase()}.`;
    if (!creating && error.status === 400) return "Wrong email or password.";
    if (error instanceof TypeError) return "Could not reach the server. Try again in a moment.";
    return error.message;
  }

  async function enter(creating) {
    if (!form.reportValidity()) return;
    const email = form.email.value.trim();
    const password = form.password.value;
    const buttons = [...form.querySelectorAll("button")];
    buttons.forEach((button) => { button.disabled = true; });
    problem.textContent = "";
    try {
      if (creating) await api("users/records", { email, password, passwordConfirm: password });
      const answer = await api("users/auth-with-password", { identity: email, password });
      auth = { token: answer.token, id: answer.record.id, email: answer.record.email };
      write(AUTH, auth);
      clearRows();
      await pull();
      buttons.forEach((button) => { button.disabled = false; });
      form.password.value = "";
      dialog.close();
      drawCorner();
    } catch (error) {
      problem.textContent = explain(error, creating);
      buttons.forEach((button) => { button.disabled = false; });
    }
  }
  form.addEventListener("submit", (event) => { event.preventDefault(); enter(false); });
  form.querySelector("[data-do=create]").addEventListener("click", () => enter(true));

  function drawCorner() {
    corner.replaceChildren();
    const button = document.createElement("button");
    button.type = "button";
    if (auth) {
      const who = document.createElement("span");
      who.textContent = auth.email;
      button.textContent = "Sign out";
      button.addEventListener("click", () => {
        auth = null;
        clearRows();
        forget(); // the work is safe in the account; do not leave it for the next person at this browser
        drawCorner();
        window.dispatchEvent(new CustomEvent("nand-book:pulled", { detail: { reset: true } }));
      });
      corner.append(who, button);
    } else {
      button.textContent = "Sign in";
      button.addEventListener("click", () => { problem.textContent = ""; dialog.showModal(); });
      corner.append(button);
    }
  }
  drawCorner();
  synced.then(drawCorner); // the sign-in may have turned out to be stale
})();
