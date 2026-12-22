"""The course: the published book plus accounts (scripts/launch_course.py, course/).

Three layers, from quick to slow:
- the launcher's own steps (fetching the book, adding the script), against a book served
  from a temporary folder;
- the database rules, against a real PocketBase (downloaded once into course/bin/; these are
  skipped when it cannot be downloaded);
- course/account.js in a real browser (skipped when playwright's chromium is not installed).
  The pages are stand-ins that do what book.js does when a level is attempted, so no Python
  has to start in the browser.
"""

import functools
import hashlib
import http.server
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_book  # noqa: E402
import launch_course  # noqa: E402

PASSWORD = "correct-horse-9"


def missing(what):
    """Something a test needs is not installed: skip on a laptop, fail on GitHub (where it is
    always set up, so a skip would mean these tests silently stopped running)."""
    (pytest.fail if os.environ.get("CI") else pytest.skip)(what)


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def write_book(folder, files):
    """A stand-in for the published book: the files, and the list of them."""
    for path, text in files.items():
        (folder / path).parent.mkdir(parents=True, exist_ok=True)
        (folder / path).write_text(text)
    for old in [f for f in folder.rglob("*") if f.is_file() and f.relative_to(folder).as_posix() not in files]:
        old.unlink()
    listed = {path: hashlib.sha256(text.encode()).hexdigest() for path, text in files.items()}
    (folder / build_book.MANIFEST).write_text(json.dumps(listed))


CONTENTS = build_book.PAGE.format(rows=build_book.row(1, "gates", "Gates", "Four gates", True), first="gates", kept=build_book.KEPT)
# What book.js does after an attempt: keep the work in the browser, then say so.
CHAPTER = """<!doctype html><html><body data-chapter="gates"><script>
  window.attempt = (sources, done) => {
    localStorage.setItem("nand-book", JSON.stringify({ ...JSON.parse(localStorage.getItem("nand-book") || "{}"), ...sources }));
    localStorage.setItem("nand-book:gates", JSON.stringify({ done, of: 4, levels: ["Not", "And", "Or", "Xor"] }));
    window.dispatchEvent(new CustomEvent("nand-book:kept", { detail: { chapter: "gates" } }));
  };
</script>
</body></html>"""
BOOK = {"index.html": CONTENTS, "gates/index.html": CHAPTER, "gates/book.js": "// one\n", "gates/fonts.css": "/* fonts */\n"}


@pytest.fixture
def published(tmp_path):
    """A book served over HTTP from a temporary folder: (its folder, its address)."""
    folder = tmp_path / "published"
    folder.mkdir()
    write_book(folder, BOOK)
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(folder))
    handler.log_message = lambda *a: None
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield folder, f"http://127.0.0.1:{server.server_port}/"
    server.shutdown()


@pytest.fixture
def site(tmp_path, monkeypatch):
    """Where the launcher keeps its copy of the book, moved to a temporary folder."""
    monkeypatch.setattr(launch_course, "SITE", tmp_path / "pb_public")
    return tmp_path / "pb_public"


# ---- the launcher's steps ----

def test_fetch_copies_the_published_book(published, site):
    _, address = published
    launch_course.fetch(address)
    assert (site / "gates" / "book.js").read_text() == "// one\n"
    assert (site / "index.html").read_text() == CONTENTS


def test_fetching_again_downloads_only_what_changed(published, site, monkeypatch):
    folder, address = published
    launch_course.fetch(address)
    build_book.add_accounts(site)
    changed = {**BOOK, "gates/book.js": "// two\n", "mux/index.html": CHAPTER}
    del changed["gates/fonts.css"]
    write_book(folder, changed)

    asked = []
    get = launch_course.get
    monkeypatch.setattr(launch_course, "get", lambda url: asked.append(url.removeprefix(address)) or get(url))
    launch_course.fetch(address)

    # the changed file, the new page, and the pages that had the accounts script added to them
    assert sorted(asked) == ["files.json", "gates/book.js", "gates/index.html", "index.html", "mux/index.html"]
    assert (site / "gates" / "book.js").read_text() == "// two\n"
    assert not (site / "gates" / "fonts.css").exists()  # the book dropped it
    assert not (site / "account.js").exists()  # not the book's; add_accounts puts it back
    build_book.add_accounts(site)  # and the pages are fresh, so it can


@pytest.mark.parametrize("name", ["../outside.txt", "/etc/outside.txt", "gates/../../outside.txt", "gates\\..\\outside.txt"])
def test_fetch_refuses_file_names_that_leave_the_site(published, site, name):
    folder, address = published
    (folder / build_book.MANIFEST).write_text(json.dumps({name: "0" * 64}))
    with pytest.raises(SystemExit, match="strange file name"):
        launch_course.fetch(address)
    assert not site.exists()


def test_fetch_refuses_a_file_that_differs_from_the_list(published, site):
    folder, address = published
    (folder / "gates" / "book.js").write_text("// tampered\n")
    with pytest.raises(RuntimeError, match="changed while downloading"):
        launch_course.fetch(address)
    assert not (site / "gates" / "book.js").exists()


def test_fetch_says_what_to_do_when_the_book_is_unreachable(site):
    with pytest.raises(SystemExit, match="--build"):
        launch_course.fetch(f"http://127.0.0.1:{free_port()}/")


def test_add_accounts_is_the_whole_difference(published, site):
    _, address = published
    launch_course.fetch(address)
    build_book.add_accounts(site)
    assert (site / "account.js").read_bytes() == (ROOT / "course" / "account.js").read_bytes()
    assert (site / "index.html").read_text() == CONTENTS.replace(build_book.KEPT, build_book.KEPT_ACCOUNT).replace(
        "</html>", '<script src="account.js" defer></script>\n</html>')
    assert (site / "gates" / "index.html").read_text() == CHAPTER.replace("</body>", '<script src="../account.js" defer></script>\n</body>')
    with pytest.raises(AssertionError, match="not a freshly built page"):
        build_book.add_accounts(site)  # twice would load the script twice


def test_a_pocketbase_download_with_the_wrong_hash_is_not_installed(tmp_path, monkeypatch):
    class Response:
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def read(self): return b"not the real archive"

    monkeypatch.setattr(launch_course, "BINARY", tmp_path / "bin" / "pocketbase")
    monkeypatch.setattr(launch_course.urllib.request, "urlopen", lambda url, **kw: Response())
    with pytest.raises(SystemExit, match="hash differs"):
        launch_course.pocketbase()
    assert not (tmp_path / "bin").exists()


def test_every_chapter_has_the_book_js_that_announces_an_attempt():
    for copy in (ROOT / "book" / "studio").glob("*/play/book.js"):
        text = copy.read_text()
        assert 'new CustomEvent("nand-book:kept"' in text and "levels: progress.map" in text, copy


def test_chapter_links_use_directory_urls():
    row = build_book.row(1, "gates", "Gates", "Four gates", True)
    assert 'href="gates/"' in row and "gates/index.html" not in row
    build_book.check_shared()
    chapters = [name for name, *_ in build_book.CHAPTERS if (ROOT / "book" / f"{name}.py").exists()]
    assert chapters
    for name in chapters:
        view = ROOT / "book" / "studio" / name / "play"
        js = (view / "book.js").read_text()
        assert "`../${book.next}/`" in js and "`../${book.next}/index.html`" not in js
        html = (view / "index.html").read_text()
        assert '<a class="book" href="../">' in html and 'href="../index.html"' not in html


# ---- a real PocketBase ----

def call(base, path, body=None, token=None, method=None):
    """One request to the API: (status, answer)."""
    request = urllib.request.Request(
        f"{base}/api/collections/{path}", method=method or ("POST" if body is not None else "GET"),
        data=None if body is None else json.dumps(body).encode(),
        headers={"Content-Type": "application/json", **({"Authorization": token} if token else {})},
    )
    try:
        with urllib.request.urlopen(request) as response:
            return response.status, json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read() or b"{}")


@pytest.fixture(scope="module")
def course(tmp_path_factory):
    """PocketBase with the course's tables, an empty database, serving the stand-in book with accounts."""
    try:
        program = launch_course.pocketbase()
    except (OSError, SystemExit) as error:
        missing(f"PocketBase is not here and could not be downloaded: {error}")
    folder = tmp_path_factory.mktemp("course")
    write_book(folder / "site", BOOK)
    build_book.add_accounts(folder / "site")
    port = free_port()
    server = subprocess.Popen(
        [program, "serve", "--http", f"127.0.0.1:{port}", "--dir", folder / "data", "--publicDir", folder / "site",
         "--migrationsDir", ROOT / "course" / "pb_migrations", "--indexFallback=false"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    base = f"http://127.0.0.1:{port}"
    try:
        for _ in range(100):
            try:
                urllib.request.urlopen(f"{base}/api/health")
                break
            except OSError:
                time.sleep(0.1)
        else:
            pytest.fail("PocketBase did not start")
        yield base
    finally:
        server.terminate()
        server.wait()


_count = iter(range(10**6))


def reader(base):
    """A new account: (token, id, email)."""
    email = f"reader{next(_count)}@example.com"
    status, _ = call(base, "users/records", {"email": email, "password": PASSWORD, "passwordConfirm": PASSWORD})
    assert status == 200
    status, answer = call(base, "users/auth-with-password", {"identity": email, "password": PASSWORD})
    assert status == 200
    return answer["token"], answer["record"]["id"], email


def test_a_reader_keeps_their_own_progress(course):
    token, me, _ = reader(course)
    data = {"sources": {"Not": "def Not(a): ..."}, "done": 1, "of": 4}
    status, row = call(course, "progress/records", {"user": me, "chapter": "gates", "data": data}, token)
    assert status == 200
    status, _ = call(course, f"progress/records/{row['id']}", {"data": {**data, "done": 2}}, token, "PATCH")
    assert status == 200
    status, listed = call(course, "progress/records", token=token)
    assert [(r["chapter"], r["data"]["done"]) for r in listed["items"]] == [("gates", 2)]
    # one row per chapter
    assert call(course, "progress/records", {"user": me, "chapter": "gates", "data": {}}, token)[0] == 400


def test_nobody_else_can_see_or_change_it(course):
    token, me, _ = reader(course)
    other, them, _ = reader(course)
    _, row = call(course, "progress/records", {"user": me, "chapter": "gates", "data": {"done": 1}}, token)
    path = f"progress/records/{row['id']}"

    for visitor in (other, None):  # another reader, and someone not signed in
        assert call(course, "progress/records", token=visitor)[1]["items"] == []
        assert call(course, path, token=visitor)[0] == 404
        assert call(course, path, {"data": {"done": 4}}, visitor, "PATCH")[0] == 404
        assert call(course, path, token=visitor, method="DELETE")[0] == 404
    assert call(course, "progress/records", {"user": me, "chapter": "mux", "data": {}}, other)[0] == 400  # a row in my name
    assert call(course, "progress/records", {"user": me, "chapter": "mux", "data": {}})[0] == 400  # without signing in
    assert call(course, path, {"user": them}, token, "PATCH")[0] == 404  # handing my row to someone else
    assert call(course, path, token=token)[1]["data"] == {"done": 1}


def test_readers_cannot_list_each_other(course):
    token, me, _ = reader(course)
    reader(course)
    assert [r["id"] for r in call(course, "users/records", token=token)[1]["items"]] == [me]
    assert call(course, "users/records")[1]["items"] == []


# ---- account.js in a browser ----

@pytest.fixture(scope="module")
def browser():
    sync_api = pytest.importorskip("playwright.sync_api")
    with sync_api.sync_playwright() as p:
        try:
            chromium = p.chromium.launch()
        except sync_api.Error as error:
            missing(f"chromium is not installed for playwright: {str(error).splitlines()[0]}")
        yield chromium
        chromium.close()


def visitor(browser, base):
    """A fresh browser, with nothing stored, on the contents page."""
    page = browser.new_context().new_page()
    page.goto(base)
    return page


def enter(page, email, password=PASSWORD, create=False):
    if not page.locator(".acct-form").is_visible():
        page.click(".acct button")
    page.fill("input[name=email]", email)
    page.fill("input[name=password]", password)
    page.click("[data-do=create]" if create else "[data-do=signin]")


def new_email():
    return f"browser{next(_count)}@example.com"


NOT = "def Not(a):\n    return Nand(a, a)\n"


def stored(page, key):
    return json.loads(page.evaluate("key => localStorage.getItem(key)", key) or "null")


def test_progress_follows_a_reader_to_another_browser(browser, course):
    email = new_email()
    first = visitor(browser, course)
    enter(first, email, create=True)
    first.wait_for_selector(".acct span")
    assert first.text_content(".acct span") == email
    assert "in your account" in first.text_content(".lede")

    first.goto(f"{course}/gates/index.html")
    with first.expect_response(lambda r: "progress/records" in r.url and r.request.method == "POST"):
        first.evaluate("src => attempt({ Not: src }, 1)", NOT)

    second = visitor(browser, course)
    assert second.text_content("[data-chapter=gates]") == "Start →"
    enter(second, email)
    second.wait_for_selector(".acct span")
    assert second.text_content("[data-chapter=gates]") == "1/4"
    assert stored(second, "nand-book") == {"Not": NOT}

    # later work in the first browser reaches the second on its next page load, chapter pages included
    with first.expect_response(lambda r: "progress/records/" in r.url and r.request.method == "PATCH"):
        first.evaluate("attempt({ And: 'def And(a, b): ...' }, 2)")
    second.goto(f"{course}/gates/index.html")
    second.wait_for_function("JSON.parse(localStorage.getItem('nand-book') || '{}').And")
    assert stored(second, "nand-book:gates")["done"] == 2
    second.goto(course)
    second.wait_for_function("document.querySelector('[data-chapter=gates]').textContent === '2/4'")


def test_work_done_before_signing_in_goes_to_the_new_account(browser, course):
    email = new_email()
    page = visitor(browser, course)
    page.goto(f"{course}/gates/index.html")
    page.evaluate("src => attempt({ Not: src }, 1)", NOT)  # nobody is signed in: it only stays in the browser
    page.goto(course)
    enter(page, email, create=True)
    page.wait_for_selector(".acct span")

    other = visitor(browser, course)
    enter(other, email)
    other.wait_for_selector(".acct span")
    assert other.text_content("[data-chapter=gates]") == "1/4"


def test_signing_out_leaves_nothing_in_the_browser(browser, course):
    page = visitor(browser, course)
    enter(page, new_email(), create=True)
    page.wait_for_selector(".acct span")
    page.goto(f"{course}/gates/index.html")
    with page.expect_response(lambda r: "progress/records" in r.url):
        page.evaluate("src => attempt({ Not: src }, 1)", NOT)
    page.goto(course)
    page.click(".acct button")
    page.wait_for_selector(".acct button:has-text('Sign in')")
    assert page.evaluate("Object.keys(localStorage)") == []
    assert page.text_content("[data-chapter=gates]") == "Start →"


def test_sign_in_mistakes_are_explained(browser, course):
    email = new_email()
    page = visitor(browser, course)
    enter(page, email)  # no such account yet
    page.wait_for_function("document.querySelector('.acct-error').textContent")
    assert page.text_content(".acct-error") == "Wrong email or password."
    assert stored(page, "nand-book:auth") is None

    enter(page, email, create=True)
    page.wait_for_selector(".acct span")

    again = visitor(browser, course)
    enter(again, email, "a-different-password", create=True)
    again.wait_for_function("document.querySelector('.acct-error').textContent")
    assert again.text_content(".acct-error") == "That email already has an account. Try Sign in."


def test_a_sign_in_that_is_no_longer_valid_is_dropped(browser, course):
    page = visitor(browser, course)
    page.evaluate("localStorage.setItem('nand-book:auth', JSON.stringify({ token: 'made-up', id: 'x', email: 'ghost@example.com' }))")
    page.reload()
    page.wait_for_selector(".acct button:has-text('Sign in')")
    assert stored(page, "nand-book:auth") is None


def test_work_done_while_offline_is_sent_later_and_not_overwritten(browser, course):
    page = visitor(browser, course)
    enter(page, new_email(), create=True)
    page.wait_for_selector(".acct span")
    page.goto(f"{course}/gates/index.html")
    with page.expect_response(lambda r: "progress/records" in r.url and r.request.method == "POST"):
        page.evaluate("attempt({ Not: 'first try' }, 0)")

    page.context.set_offline(True)
    page.evaluate("src => attempt({ Not: src }, 1)", NOT)
    page.wait_for_function("JSON.parse(localStorage.getItem('nand-book:unsent') || '{}').gates")
    page.context.set_offline(False)

    # the next page load must send the newer work, not bring the account's older copy back
    with page.expect_response(lambda r: "progress/records/" in r.url and r.request.method == "PATCH"):
        page.reload()
    page.wait_for_function("!JSON.parse(localStorage.getItem('nand-book:unsent') || '{}').gates")
    assert stored(page, "nand-book") == {"Not": NOT}
    token = stored(page, "nand-book:auth")["token"]
    assert call(course, "progress/records", token=token)[1]["items"][0]["data"]["sources"] == {"Not": NOT}


def test_chapter_directory_url_works_with_pocketbase(browser, course):
    with urllib.request.urlopen(f"{course}/gates/") as response:
        assert response.status == 200
        body = response.read().decode()
        assert 'data-chapter="gates"' in body
        assert '<script src="../account.js" defer></script>' in body

    page = visitor(browser, course)
    enter(page, new_email(), create=True)
    page.wait_for_selector(".acct span")
    page.click('a[href="gates/"]')
    page.wait_for_url(f"{course}/gates/")
    assert page.evaluate("document.body.dataset.chapter") == "gates"
    with page.expect_response(lambda r: "progress/records" in r.url and r.request.method == "POST"):
        page.evaluate("src => attempt({ Not: src }, 1)", NOT)


def _chapter_page_with_base_href():
    levels = "\n".join(
        f"""
        <section class="level" data-level="{lid}" data-name="{name}" hidden>
          <span class="parts"></span>
          <span class="score"></span>
          <div class="scope"><span class="muted"></span></div>
          <p class="error" hidden></p>
          <div class="verdict"></div>
          <a class="next" href="#">Next level</a>
        </section>"""
        for lid, name in (("not", "Not"), ("and", "And"), ("or", "Or"))
    )
    return f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <base href="./">
  </head>
  <body data-chapter="gates" data-before="Nand" data-unit="gates" data-next="mux">
    <nav>
      <a class="book" href="../">Contents</a>
      <ol id="level-list"></ol>
      <p id="tally-text"></p>
      <i id="bar-fill"></i>
    </nav>
    <span id="progress-data" hidden></span>
    {levels}
    <script type="module" src="./book.js"></script>
  </body>
</html>"""


def test_in_chapter_level_links_do_not_reload_with_base_href(browser, tmp_path):
    folder = tmp_path / "book"
    folder.mkdir()
    (folder / "index.html").write_text(CONTENTS)
    (folder / "gates").mkdir()
    (folder / "gates" / "index.html").write_text(_chapter_page_with_base_href())
    (folder / "gates" / "book.js").write_bytes((ROOT / "book" / "studio" / "gates" / "play" / "book.js").read_bytes())

    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(folder))
    handler.log_message = lambda *a: None
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}/"

    def expect_level(page, level, expected_hash):
        page.wait_for_function(
            "([lvl, h]) => location.hash === h && document.querySelector('.level:not([hidden])')?.dataset.level === lvl",
            arg=[level, expected_hash],
        )

    try:
        # 1. Navigate from the contents page by clicking the gates link
        ctx1 = browser.new_context()
        page = ctx1.new_page()
        page.goto(base)
        page.click('a[href="gates/"]')
        page.wait_for_selector('section.level[data-level="not"]:not([hidden])')
        assert page.url.endswith("/gates/")
        loads = []
        page.on("load", lambda: loads.append(page.url))
        page.evaluate("window.__boot = 'alive'")

        page.click('#level-list a[href="#/and"]')
        expect_level(page, "and", "#/and")
        assert loads == []
        assert page.evaluate("window.__boot") == "alive"

        page.click('section.level[data-level="and"] .next')
        expect_level(page, "or", "#/or")
        assert loads == []
        assert page.evaluate("window.__boot") == "alive"
        ctx1.close()

        # 2. Direct visit to /gates/index.html normalizes without reloading and supports go_back()
        ctx2 = browser.new_context()
        page = ctx2.new_page()
        loads = []
        page.on("load", lambda: loads.append(page.url))
        page.goto(f"{base}gates/index.html")
        page.wait_for_selector('section.level[data-level="not"]:not([hidden])')
        assert len(loads) == 1
        assert page.url.endswith("/gates/")
        loads.clear()
        page.evaluate("window.__boot = 'alive'")

        page.click('#level-list a[href="#/and"]')
        expect_level(page, "and", "#/and")
        assert loads == []
        assert page.evaluate("window.__boot") == "alive"

        page.click('section.level[data-level="and"] .next')
        expect_level(page, "or", "#/or")
        assert loads == []
        assert page.evaluate("window.__boot") == "alive"

        page.go_back()
        expect_level(page, "and", "#/and")
        assert loads == []
        assert page.evaluate("window.__boot") == "alive"
        ctx2.close()

        # 3. Direct visit to /gates/index.html when history.replaceState throws still switches in-page
        ctx3 = browser.new_context()
        page = ctx3.new_page()
        page.add_init_script("history.replaceState = () => { throw new DOMException('blocked', 'SecurityError'); };")
        page.goto(f"{base}gates/index.html")
        page.wait_for_selector('section.level[data-level="not"]:not([hidden])')
        assert page.url.endswith("/gates/index.html")
        loads = []
        page.on("load", lambda: loads.append(page.url))
        page.evaluate("window.__boot = 'alive'")

        page.click('#level-list a[href="#/and"]')
        expect_level(page, "and", "#/and")
        assert loads == []
        assert page.evaluate("window.__boot") == "alive"
        ctx3.close()
    finally:
        server.shutdown()


def test_every_chapter_page_has_glossary_markup_and_static_data():
    build_book.check_shared()
    chapters = [name for name, *_ in build_book.CHAPTERS if (ROOT / "book" / f"{name}.py").exists()]
    assert chapters == ["gates", "mux", "alu", "memory"]
    for name in chapters:
        html = (ROOT / "book" / "studio" / name / "play" / "index.html").read_text()
        assert 'id="glossary-open"' in html
        assert 'id="glossary-dialog"' in html
        assert '<marimo-cell name="glossary_chip"' in html
        assert 'mo-value="glossary"' in html
        m = re.search(r'<script id="glossary-data" type="application/json">(.*?)</script>', html, re.S)
        assert m, f"{name}: missing #glossary-data"
        data = json.loads(m.group(1))
        assert "Nand" in data and data["Nand"]["origin"] == "primitive"
        before = re.search(r'data-before="([^"]+)"', html).group(1).split()
        level_names = re.findall(r'<section class="level"[^>]*data-name="([^"]+)"', html)
        assert list(data.keys()) == before + level_names[:-1]


def test_parts_glossary_modal_in_browser(browser, tmp_path):
    serve_root = tmp_path / "site"
    mem_dir = serve_root / "memory"
    mem_dir.mkdir(parents=True)
    src_dir = ROOT / "book" / "studio" / "memory" / "play"
    for fname in ("index.html", "book.js", "book.css", "fonts.css"):
        (mem_dir / fname).write_bytes((src_dir / fname).read_bytes())

    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(serve_root))
    handler.log_message = lambda *a: None
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"

    try:
        ctx = browser.new_context(viewport={"width": 1280, "height": 860})
        page = ctx.new_page()
        page.add_init_script("""
          window.__events = [];
          window.addEventListener("nand-glossary:select", (e) => window.__events.push(["select", e.detail?.name]));
          window.addEventListener("nand-glossary:close", () => window.__events.push(["close"]));
        """)
        page.goto(f"{base}/memory/#/dmux8way")
        page.wait_for_selector('section.level[data-level="dmux8way"]:not([hidden])')

        # Sidebar button and clickable part pills exist
        assert page.locator("#glossary-open").is_visible()
        dmux_pill = page.locator('section.level[data-level="dmux8way"] .part-pill[data-part="DMux"]')
        assert dmux_pill.is_visible()

        # Click DMux pill -> modal opens directly to DMux
        dmux_pill.click()
        page.wait_for_selector("#glossary-dialog[open]")
        assert page.text_content("#glossary-title") == "DMux"
        assert "DMux(x: Bit, sel: Bit)" in page.text_content(".glossary-sig")
        usage = page.locator(".glossary-usage")
        assert usage.is_visible()
        usage_text = usage.text_content()
        assert ".a" in usage_text and ".b" in usage_text
        assert page.locator(".glossary-code-panel").is_visible()
        assert "def DMux(" in page.text_content(".glossary-code")

        events = page.evaluate("window.__events")
        assert events[-1] == ["select", "DMux"]

        # Tabs show only the 12 earlier parts (Nand through Register), never DMux8Way or later
        tabs = page.locator(".glossary-tabs .glossary-tab").all_text_contents()
        assert tabs == [
            "Nand", "DFF", "Not", "And", "Or", "Xor", "Mux", "DMux", "Mux16", "Inc16",
            "BitRegister", "Register",
        ]
        assert "DMux8Way" not in tabs and "PC" not in tabs

        # Switch to BitRegister (sequential built chip)
        page.click('.glossary-tabs .glossary-tab[data-part="BitRegister"]')
        assert page.text_content("#glossary-title") == "BitRegister"
        assert page.locator(".glossary-code-panel").is_visible()
        assert "def BitRegister(" in page.text_content(".glossary-code")
        assert "tick" in page.text_content(".glossary-hint")
        assert page.evaluate("window.__events")[-1] == ["select", "BitRegister"]

        # Switch to DFF (primitive) -> hides code panel
        page.click('.glossary-tabs .glossary-tab[data-part="DFF"]')
        assert page.text_content("#glossary-title") == "DFF"
        assert page.text_content(".glossary-badge") == "Primitive"
        assert not page.locator(".glossary-code-panel").is_visible()
        assert page.evaluate("window.__events")[-1] == ["select", "DFF"]

        # Close via close button -> dispatches close
        page.click(".glossary-close")
        assert not page.locator("#glossary-dialog").evaluate("el => el.open")
        assert page.evaluate("window.__events")[-1] == ["close"]

        # Reopen via sidebar button -> reopens on last inspected part (DFF)
        page.click("#glossary-open")
        page.wait_for_selector("#glossary-dialog[open]")
        assert page.text_content("#glossary-title") == "DFF"

        # Close via Escape -> dispatches close
        page.keyboard.press("Escape")
        assert not page.locator("#glossary-dialog").evaluate("el => el.open")
        assert page.evaluate("window.__events")[-1] == ["close"]

        # Navigate to #/bitregister -> tabs shrink to BEFORE parts only (no BitRegister or Register)
        page.click('#level-list a[href="#/bitregister"]')
        page.wait_for_selector('section.level[data-level="bitregister"]:not([hidden])')
        page.click("#glossary-open")
        page.wait_for_selector("#glossary-dialog[open]")
        tabs_first = page.locator(".glossary-tabs .glossary-tab").all_text_contents()
        assert tabs_first == ["Nand", "DFF", "Not", "And", "Or", "Xor", "Mux", "DMux", "Mux16", "Inc16"]
        assert "BitRegister" not in tabs_first and "Register" not in tabs_first
        ctx.close()
    finally:
        server.shutdown()
