"""Build the book as a static website that runs entirely in the reader's browser.

    uv run python scripts/build_book.py [output dir, default web-book/]
    python -m http.server --directory web-book 8000

Each chapter is a notebook in book/ with a Marimo Studio view; it is exported with the
Browser runtime (Python runs in the page, through Pyodide). Two things are added on the way:

- The nand package. A page in the browser cannot pip-install from this folder, so the
  wheel (and any extra wheel given with --wheel, such as the Rust engine built for
  Pyodide) is written into a copy of the notebook as text and unpacked when it starts.
- A contents page listing every chapter, with the reader's progress from their browser.

- files.json, a list of every file with its hash, so scripts/launch_course.py can fetch the
  published book and keep a copy up to date.

The course with accounts is this same site plus one script tag per page: see add_accounts()
below, and scripts/launch_course.py which serves it.
"""

import argparse
import base64
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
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

MARK = "    import marimo as mo\n"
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

PAGE = """<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>From Nand to a computer</title>
<link rel="stylesheet" href="{first}/fonts.css">
<style>
  :root {{ --n100: #f5f5f5; --n200: #e5e5e5; --n300: #d4d4d4; --n400: #a3a3a3; --n500: #737373; --n700: #404040; --n900: #171717; --ok: #15803d;
    --mono: "JetBrains Mono", ui-monospace, monospace; --ease-out: cubic-bezier(.23, 1, .32, 1); }}
  * {{ box-sizing: border-box; }}
  html {{ -webkit-font-smoothing: antialiased; }}
  body {{ margin: 0; color: var(--n700); font: 16px/1.65 "Inter", system-ui, sans-serif; letter-spacing: -0.011em; }}
  main {{ max-width: 680px; margin: 0 auto; padding: 72px 24px; }}
  .label {{ margin: 0; font: 500 11px var(--mono); letter-spacing: .04em; text-transform: uppercase; color: var(--n400); }}
  h1 {{ font-size: 36px; font-weight: 600; letter-spacing: -.035em; line-height: 1.1; color: var(--n900); margin: 8px 0 0; }}
  .lede {{ margin: 12px 0 40px; font-size: 17px; color: var(--n500); max-width: 52ch; text-wrap: pretty; }}
  ol {{ list-style: none; margin: 0; padding: 0; box-shadow: 0 0 0 1px rgb(0 0 0 / .08), 0 1px 2px rgb(0 0 0 / .04); border-radius: 12px; overflow: hidden; }}
  li + li {{ box-shadow: inset 0 1px var(--n200); }}
  li > * {{ display: grid; grid-template-columns: 28px 1fr auto; align-items: baseline; gap: 4px 12px; padding: 14px 18px; text-decoration: none; color: inherit; }}
  a {{ transition: background-color .15s ease; }}
  a:active {{ background: var(--n100); }}
  @media (hover: hover) {{ a:hover {{ background: #fafafa; }} a:hover .go {{ transform: translateX(2px); color: var(--n900); }} }}
  .n {{ font: 11px var(--mono); color: var(--n400); }}
  b {{ font-weight: 500; color: var(--n900); }}
  small {{ grid-column: 2; font-size: 14px; color: var(--n500); }}
  .go {{ grid-row: 1 / 3; grid-column: 3; align-self: center; font: 11px var(--mono); color: var(--n400); font-variant-numeric: tabular-nums; transition: transform .2s var(--ease-out), color .15s ease; }}
  .go.done {{ color: var(--ok); }}
  .soon b, .soon small {{ color: var(--n300); }}
  @keyframes enter {{ from {{ opacity: 0; transform: translateY(6px); }} }}
  main > * {{ animation: enter .45s var(--ease-out) backwards; }}
  ol {{ animation-delay: .08s; }}
  @media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; transition: none !important; }} }}
</style>
<main>
  <p class="label">A book you play</p>
  <h1>From Nand to a computer</h1>
  <p class="lede">You start with one tiny part. Level by level you build everything else, until you have a computer that runs your own programs. {kept}</p>
  <ol>
{rows}
  </ol>
</main>
<script>
  function show() {{
    for (const el of document.querySelectorAll("[data-chapter]")) {{
      try {{
        const p = JSON.parse(localStorage.getItem("nand-book:" + el.dataset.chapter));
        if (p) {{ el.textContent = p.done + "/" + p.of; el.classList.toggle("done", p.done === p.of); }}
      }} catch {{}}
    }}
  }}
  show();
  window.addEventListener("nand-book:pulled", show); // an account's progress arrived (course/account.js)
</script>
</html>
"""

KEPT = "Your work is kept in this browser."
KEPT_ACCOUNT = "Your work is kept in this browser, and in your account once you sign in."
ACCOUNT = '<script src="{path}account.js" defer></script>\n'
MANIFEST = "files.json"


def add_accounts(site):
    """Turn a built book into the course: every page also loads course/account.js, which lets
    a reader sign in and keeps their progress on the server. This is the whole difference
    between the two, and it only works when PocketBase serves the site (scripts/launch_course.py)."""
    site = Path(site)
    shutil.copy(ROOT / "course" / "account.js", site / "account.js")
    contents = site / "index.html"
    for page in [contents, *site.glob("*/index.html")]:
        text = page.read_text()
        assert text.count("</body>") <= 1 and "account.js\" defer" not in text, f"{page}: not a freshly built page"
        tag = ACCOUNT.format(path="" if page == contents else "../")
        text = text.replace("</body>", tag + "</body>") if "</body>" in text else text.replace("</html>", tag + "</html>")
        page.write_text(text.replace(KEPT, KEPT_ACCOUNT) if page == contents else text)


def row(i, name, title, blurb, ready):
    inner = f'<span class="n">{i}</span><b>{title}</b>'
    if ready:
        return (f'    <li><a href="{name}/index.html">{inner}<span class="go" data-chapter="{name}">Start →</span>'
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

        shutil.copytree(ROOT / "book", work / "book", ignore=shutil.ignore_patterns("__marimo__", ".artifacts", ".locks"))
        if out.exists():
            shutil.rmtree(out)
        out.mkdir(parents=True)
        ready = []
        for name, *_ in CHAPTERS:
            notebook = work / "book" / f"{name}.py"
            if not notebook.exists():
                continue
            subprocess.run(["uv", "run", "python", ROOT / "scripts" / "fill_view.py", notebook], cwd=ROOT, check=True)
            source = notebook.read_text()
            assert MARK in source, f"{name}.py: expected its first cell to start with 'import marimo as mo'"
            source = source.replace("# requires-python", '# dependencies = ["marimo"]\n# requires-python', 1)
            source = source.replace("@app.cell\ndef _():\n" + MARK, "@app.cell\nasync def _():\n" + MARK + UNPACK.format(wheels=wheels), 1)
            assert "book-packages" in source
            notebook.write_text(source)
            subprocess.run(
                ["uv", "run", "marimo-studio", "view", "export", "play", "--target", notebook, "--output", out / name, "--runtime", "wasm"],
                cwd=ROOT, check=True,
            )
            lighten(out / name)
            ready.append(name)
            print(f"exported {name}")

    rows = "\n".join(row(i, *chapter, chapter[0] in ready) for i, chapter in enumerate(CHAPTERS, 1))
    (out / "index.html").write_text(PAGE.format(rows=rows, first=ready[0], kept=KEPT))
    files = {f.relative_to(out).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(out.rglob("*")) if f.is_file()}
    (out / MANIFEST).write_text(json.dumps(files, indent=0))
    print(f"\nDone. Serve it with:  python -m http.server --directory {out} 8000")


if __name__ == "__main__":
    sys.exit(main())
