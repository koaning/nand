"""Build the book as one single-page static website that runs in the reader's browser.

    uv run python scripts/build_book.py [output dir, default web-book/]
    python -m http.server --directory web-book 8000

Each chapter is authored as its own notebook in book/ with a Marimo Studio view. This script
merges every ready chapter into one temporary notebook and view, then exports it once with
the Browser runtime (Pyodide) so Python loads once per tab and stays alive across the
contents screen, chapters, and levels:

- The nand package. A page in the browser cannot pip-install from this folder, so the
  wheel (and any extra wheel given with --wheel, such as the Rust engine built for
  Pyodide) is written into the merged notebook once as text and unpacked on start.
- One root index.html hosting the contents screen (#/), every ready chapter (#/<name>),
  and every level (#/<name>/<level>), plus tiny static redirect stubs at <name>/index.html
  for old chapter bookmarks.
- files.json, a list of every file with its hash, so scripts/launch_course.py can fetch the
  published book and keep a copy up to date.

The course with accounts is this same site plus one script tag on index.html: see
add_accounts() below, and scripts/launch_course.py which serves it.
"""

import argparse
import ast
import base64
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# (folder name, title, what you build). A chapter is playable once book/<name>.py exists.
CHAPTERS = [
    ("gates", "Gates", "Not, And, Or and Xor, from one kind of gate"),
    ("mux", "Choosing and buses", "Pick between signals, and handle 16 wires at once"),
    ("alu", "Arithmetic", "Add numbers, then build the part that does all the sums"),
    ("memory", "Memory", "Make a circuit remember a bit, then thousands of them"),
    ("instructions", "Instructions", "Agree on what the numbers in a program mean"),
    ("cpu", "The processor", "Wire the parts into a machine that runs programs"),
    ("assembler", "The assembler", "Write programs as words instead of numbers"),
    ("stack", "The stack", "A small language on top of the machine"),
    ("display", "Seeing numbers", "Digits, a register you can inspect, and a screen"),
]

UNPACK = '''    import sys

    if sys.platform == "emscripten":  # in the browser: unpack the packages that came along
        import base64
        import io
        import zipfile

        import micropip

        for _wheel in {wheels!r}:
            zipfile.ZipFile(io.BytesIO(base64.b64decode(_wheel))).extractall("/tmp/book-packages")
        sys.path.insert(0, "/tmp/book-packages")
        # anywidget is what nand needs and the browser does not have yet
        await micropip.install("anywidget")
'''

MERGED_HEADER = """# /// script
# dependencies = ["marimo"]
# requires-python = ">=3.10,<3.15"
#
# [tool.marimo-studio]
# default = "play"
# ///

import marimo

__generated_with = "0.25.2"
app = marimo.App(width="medium")
"""

SAVE_CELLS = """@app.cell
def save_slot(Saved, mo):
    store = mo.ui.anywidget(Saved())
    store
    return (store,)


@app.cell
def _(mo, store):
    mo.stop(not store.widget.ready)
    saved = dict(store.widget.saved)
    return (saved,)"""

PAGE = """<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>From Nand to a computer</title>
    <link rel="stylesheet" href="./fonts.css">
    <link rel="stylesheet" href="./book.css">
  </head>
  <body>
    <div id="app-shell">
      <div hidden>{progress_spans}</div>
      <div class="unseen"><marimo-cell name="save_slot" data-skeleton="none"></marimo-cell></div>
      <section id="contents-view" class="book-contents">
        <p class="label">A book you play</p>
        <h1>From Nand to a computer</h1>
        <p class="lede">You start with one tiny part. Level by level you build everything else, until you have a computer that runs your own programs. {kept}</p>
        <ol>
{rows}
        </ol>
      </section>
      <div id="chapter-view" class="layout" hidden>
        <nav class="rail" aria-label="Levels">
          <a class="book" href="#/">From Nand to a computer</a>
          <p class="label" id="chapter-label"></p>
          <ol id="level-list"></ol>
          <div class="tally">
            <p id="tally-text"></p>
            <div class="bar"><i id="bar-fill"></i></div>
          </div>
        </nav>
        <main id="chapter-main">
{chapter_groups}
        </main>
      </div>
    </div>
    <script type="module" src="./book.js"></script>
  </body>
</html>
"""

REDIRECT = """<!doctype html>
<html lang="en">
<meta charset="utf-8">
<title>From Nand to a computer</title>
<meta http-equiv="refresh" content="0; url=../#/{name}">
<script>
  const level = location.hash.replace(/^#\\/?/, "");
  location.replace("../#/{name}" + (level ? "/" + level : ""));
</script>
<p>Moved to <a href="../#/{name}">the book</a>.</p>
</html>
"""

KEPT = "Your work is kept in this browser."
KEPT_ACCOUNT = "Your work is kept in this browser, and in your account once you sign in."
ACCOUNT = '<script src="account.js" defer></script>\n'
MANIFEST = "files.json"


def add_accounts(site):
    """Turn a built book into the course: index.html also loads course/account.js, which lets
    a reader sign in and keeps their progress on the server without reloading the page. This
    is the whole difference between the two, and it only works when PocketBase serves the
    site (scripts/launch_course.py)."""
    site = Path(site)
    shutil.copy(ROOT / "course" / "account.js", site / "account.js")
    contents = site / "index.html"
    text = contents.read_text()
    assert text.count("</body>") <= 1 and 'account.js" defer' not in text, f"{contents}: not a freshly built page"
    assert KEPT in text, f"{contents}: expected {KEPT!r}"
    text = text.replace("</body>", ACCOUNT + "</body>") if "</body>" in text else text.replace("</html>", ACCOUNT + "</html>")
    contents.write_text(text.replace(KEPT, KEPT_ACCOUNT))


def row(i, name, title, blurb, ready):
    inner = f'<span class="n">{i}</span><b>{title}</b>'
    if ready:
        return (f'    <li><a href="#/{name}">{inner}<span class="go" data-chapter="{name}">Start →</span>'
                f"<small>{blurb}</small></a></li>")
    return f'    <li class="soon"><div>{inner}<span class="go">soon</span><small>{blurb}</small></div></li>'


def lighten(site):
    """Studio's own helper code says `import pyarrow` inside a function it only uses for
    data tables. The page reads that as "this notebook needs pyarrow" and downloads it with
    pandas and numpy before starting: 17 MB we never use. Reword the import so it is not
    picked up. (A workaround for marimo-studio 0.4.2; drop it when the export stops doing this.)"""
    for config in site.glob("_marimo-studio/views/*/config"):
        text = config.read_text()
        config.write_text(text.replace('import pyarrow\\n', 'pyarrow = __import__(\\"pyarrow\\")\\n'))


SHARED = ("book.css", "book.js", "fonts.css")  # every chapter's page has the same copy


def check_shared():
    """A Studio page can only use files in its own folder, so each chapter carries a copy of
    the shared files. Stop if one copy was edited and the others were not."""
    views = [ROOT / "book" / "studio" / name / "play" for name, *_ in CHAPTERS if (ROOT / "book" / f"{name}.py").exists()]
    for file in SHARED:
        differ = [v.parent.name for v in views[1:] if (v / file).read_bytes() != (views[0] / file).read_bytes()]
        if differ:
            sys.exit(f"{file} differs between {views[0].parent.name} and {', '.join(differ)}: copy the edited one to every chapter")


def _is_app_cell(node):
    if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        return False
    for dec in node.decorator_list:
        target = dec.func if isinstance(dec, ast.Call) else dec
        if isinstance(target, ast.Attribute) and isinstance(target.value, ast.Name) and target.value.id == "app" and target.attr == "cell":
            return True
    return False


def _returned_names(fn):
    if not fn.body or not isinstance(fn.body[-1], ast.Return) or fn.body[-1].value is None:
        return []
    val = fn.body[-1].value
    if isinstance(val, ast.Name):
        return [val.id]
    if isinstance(val, ast.Tuple):
        return [elt.id for elt in val.elts if isinstance(elt, ast.Name)]
    return []


def _is_setup_cell(fn):
    return any(isinstance(stmt, ast.Import) and any(alias.name == "marimo" for alias in stmt.names) for stmt in fn.body)


class _PrefixChapter(ast.NodeTransformer):
    """Prefix every reference, parameter, and return of a chapter's marimo globals."""

    def __init__(self, prefix: str, globals_set: set[str]):
        self.prefix = prefix
        self.globals_set = globals_set

    def visit_arg(self, node: ast.arg):
        if node.arg in self.globals_set:
            node.arg = f"{self.prefix}{node.arg}"
        return self.generic_visit(node)

    def visit_Name(self, node: ast.Name):
        if node.id in self.globals_set:
            node.id = f"{self.prefix}{node.id}"
        return node


def merge_notebooks(book_dir: Path, ready: list[str], wheels: list[str]) -> str:
    """Combine every ready chapter notebook into one marimo notebook with prefixed chapter globals."""
    plain_imports: list[tuple[str, str | None]] = []
    from_imports: dict[tuple[str | None, int], set[tuple[str, str | None]]] = {}
    setup_returns: set[str] = set()
    chapter_cells: list[str] = []

    for name in ready:
        tree = ast.parse((book_dir / f"{name}.py").read_text(), filename=f"{name}.py")
        cells = [node for node in tree.body if _is_app_cell(node)]
        remaining = []
        for fn in cells:
            if _is_setup_cell(fn):
                for stmt in fn.body:
                    if isinstance(stmt, ast.Import):
                        for alias in stmt.names:
                            if alias.name == "marimo":
                                continue
                            pair = (alias.name, alias.asname)
                            if pair not in plain_imports:
                                plain_imports.append(pair)
                    elif isinstance(stmt, ast.ImportFrom):
                        bucket = from_imports.setdefault((stmt.module, stmt.level), set())
                        for alias in stmt.names:
                            bucket.add((alias.name, alias.asname))
                setup_returns.update(_returned_names(fn))
                continue
            ret = _returned_names(fn)
            if fn.name == "save_slot" or ret == ["store"] or ret == ["saved"]:
                continue
            remaining.append(fn)

        chapter_globals = {sym for fn in remaining for sym in _returned_names(fn)}
        renamer = _PrefixChapter(f"{name}_", chapter_globals)
        for fn in remaining:
            fn = renamer.visit(fn)
            if fn.name != "_":
                fn.name = f"{name}_{fn.name}"
            ast.fix_missing_locations(fn)
            chapter_cells.append(ast.unparse(fn))

    setup_lines = ["@app.cell", "async def _():", "    import marimo as mo", UNPACK.format(wheels=wheels).rstrip("\n")]
    for mod, asname in plain_imports:
        setup_lines.append(f"    import {mod} as {asname}" if asname else f"    import {mod}")
    for (mod, level), aliases in from_imports.items():
        dots = "." * level
        names = ", ".join(f"{n} as {a}" if a else n for n, a in sorted(aliases))
        setup_lines.append(f"    from {dots}{mod or ''} import {names}")
    setup_lines.append("")
    sorted_returns = sorted(setup_returns)
    setup_lines.append(f"    return ({sorted_returns[0]},)" if len(sorted_returns) == 1 else f"    return {', '.join(sorted_returns)}")
    setup_cell = "\n".join(setup_lines)

    parts = [MERGED_HEADER.rstrip("\n"), setup_cell, SAVE_CELLS, *chapter_cells, 'if __name__ == "__main__":\n    app.run()\n']
    return "\n\n\n".join(parts)


def extract_chapter_group(name: str, title: str, html: str, ready_set: set[str]) -> str:
    """Pull a chapter's <section class="level"> blocks and metadata into a .chapter-group wrapper."""
    body_m = re.search(r"<body([^>]*)>", html)
    assert body_m, f"{name}: missing <body>"
    attrs = dict(re.findall(r'data-(\w+)="([^"]*)"', body_m.group(1)))
    label_m = re.search(r'<nav class="rail"[^>]*>.*?<p class="label">([^<]+)</p>', html, re.S)
    label = label_m.group(1) if label_m else title
    sections = re.findall(r'<section class="level"[^>]*>.*?</section>', html, re.S)
    assert sections, f"{name}: expected at least one <section class=\"level\">"
    rewritten = [re.sub(r'(<marimo-cell\b[^>]*\bname=")([^"]+)(")', rf'\1{name}_\2\3', section) for section in sections]
    nxt = attrs.get("next", "")
    next_attr = f' data-next="{escape(nxt, quote=True)}"' if nxt and nxt in ready_set else ""
    return (
        f'<div class="chapter-group chapter-scope waking" data-chapter-view="{escape(name, quote=True)}" '
        f'data-title="{escape(title, quote=True)}" data-label="{escape(label, quote=True)}" '
        f'data-before="{escape(attrs.get("before", "Nand"), quote=True)}" '
        f'data-unit="{escape(attrs.get("unit", "chips"), quote=True)}"{next_attr} hidden>\n'
        + "\n".join(rewritten)
        + "\n</div>"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("out", nargs="?", default=ROOT / "web-book", type=Path)
    parser.add_argument("--wheel", action="append", default=[], type=Path, help="extra wheel to ship, e.g. nand_native for Pyodide")
    args = parser.parse_args()
    out = args.out.resolve()
    check_shared()

    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        subprocess.run(["uv", "build", "-q", "--wheel", "--package", "nand", "-o", work / "dist"], cwd=ROOT, check=True)
        wheels = [base64.b64encode(w.read_bytes()).decode() for w in [*(work / "dist").glob("nand-*.whl"), *args.wheel]]

        book_dir = work / "book"
        shutil.copytree(ROOT / "book", book_dir, ignore=shutil.ignore_patterns("__marimo__", ".artifacts", ".locks"))
        ready = []
        ready_meta = []
        for name, title, blurb in CHAPTERS:
            notebook = book_dir / f"{name}.py"
            if not notebook.exists():
                continue
            subprocess.run(["uv", "run", "python", ROOT / "scripts" / "fill_view.py", notebook], cwd=ROOT, check=True)
            ready.append(name)
            ready_meta.append((name, title, blurb))
        assert ready, "No ready chapters found in book/"
        ready_set = set(ready)

        merged_notebook = book_dir / "book.py"
        merged_notebook.write_text(merge_notebooks(book_dir, ready, wheels))

        merged_view = book_dir / "studio" / "book" / "play"
        merged_view.mkdir(parents=True, exist_ok=True)
        first_view = book_dir / "studio" / ready[0] / "play"
        for asset in ("view.toml", *SHARED):
            shutil.copy(first_view / asset, merged_view / asset)

        progress_spans = "".join(f'<span data-progress="{name}" hidden mo-value="{name}_progress"></span>' for name in ready)
        rows = "\n".join(row(i, *chapter, chapter[0] in ready_set) for i, chapter in enumerate(CHAPTERS, 1))
        chapter_groups = "\n".join(
            extract_chapter_group(name, title, (book_dir / "studio" / name / "play" / "index.html").read_text(), ready_set)
            for name, title, _ in ready_meta
        )
        (merged_view / "index.html").write_text(
            PAGE.format(progress_spans=progress_spans, rows=rows, kept=KEPT, chapter_groups=chapter_groups)
        )

        if out.exists():
            shutil.rmtree(out)
        out.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            ["uv", "run", "marimo-studio", "view", "export", "play", "--target", merged_notebook, "--output", out, "--runtime", "wasm"],
            cwd=ROOT, check=True,
        )
        lighten(out)
        print(f"exported unified book ({', '.join(ready)})")

    for name in ready:
        stub = out / name / "index.html"
        stub.parent.mkdir(parents=True, exist_ok=True)
        stub.write_text(REDIRECT.format(name=name))

    files = {f.relative_to(out).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(out.rglob("*")) if f.is_file()}
    (out / MANIFEST).write_text(json.dumps(files, indent=0))
    print(f"\nDone. Serve it with:  python -m http.server --directory {out} 8000")


if __name__ == "__main__":
    sys.exit(main())
