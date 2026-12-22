# nand

Build a computer out of NAND gates, one marimo notebook at a time (`01_gates.py` …
`08_stack.py`), with the `nand` Python library underneath.

```sh
uv run marimo edit        # open the notebooks
uv run pytest             # run the tests
```

## The simulator and its optional native engine

`src/nand/engine.py` flattens a chip into Nands and DFFs and runs it with two small
Python loops (`settle` and `tick`). Those loops are the reference and always work,
including in the browser (marimo's WebAssembly mode).

`native/` holds the same two loops in Rust, plus the CPU's whole tick loop with ROM and RAM:

- `native/core` (`nand-core`): plain Rust, no dependencies, works on integer arrays.
  Builds natively and for `wasm32-unknown-unknown` (it exports a tiny C ABI for JavaScript).
- `native/` (`nand-native`, Python module `nand_native`): the PyO3 binding, built with maturin.

It is a separate package in the same uv workspace, installed by the `native` dependency
group, which is on by default. So with Rust (`cargo`) installed, `uv sync`, `uv run pytest`
and `uv run marimo edit` build and use it without anything extra; it is rebuilt when the Rust
code changes. The `nand` package itself stays pure Python.

- No Rust? `uv sync --no-group native` (and `uv run --no-group native ...`): everything runs
  on the Python loops.
- Force the Python loops while the native engine is installed: `NAND_ENGINE=python`.
  Per chip: `engine.Program(chip, use_native=False)`.
- Which one is in use: `nand.engine.native` is the module, or `None`.

What it changes, on the 2,687-Nand CPU (`uv run python native/bench.py`):

| | Python | native |
|---|---|---|
| one settle of the CPU | ~114 µs | ~3.4 µs |
| `Computer.tick()` | ~2,300 ticks/s | ~17,000 ticks/s |
| `Computer.run()` | ~2,300 ticks/s | ~235,000 ticks/s |

`Computer.run()` hands the whole loop to Rust (`nand_native.Computer`), so there is no
Python work per tick. `tests/test_native.py` checks that both engines leave every signal of
every library chip identical, step by step, and on whole programs.

`Program.settle(v, start, end)` can run just a stretch of the Nand order, so a scheduler can
interleave other work (e.g. fast black-box parts) between native stretches.

See `native/pyodide/README.md` for building the native engine for the browser.

## The notebooks in the browser

The notebooks also run with no Python installed: marimo's WebAssembly mode runs Python
inside the browser (with Pyodide), and the Rust engine comes along as a Pyodide build.

```sh
scripts/build_web.sh                              # -> web/ (about 1 minute; not committed)
python -m http.server --directory web 8000        # then open http://localhost:8000
```

How it fits together:

- `scripts/build_web.sh` builds two wheels: `nand` (pure Python) and `nand_native` for
  Pyodide (the recipe in `native/pyodide/build.sh`; needs `rustup`, and downloads Pyodide's
  build tools the first time). Then it runs `marimo export html-wasm` on each notebook.
- The notebooks themselves are not changed. The script exports a temporary copy of each one
  with a PEP 723 header, `dependencies = ["nand @ <the wheel>"]`. For such a line marimo
  copies the wheel to `web/public/wheels/` and installs it with micropip when the page opens.
- The Rust engine goes to `web/public/nand_native.whl`. When `nand.engine` is imported in
  the browser and `nand_native` isn't installed, it fetches that file, unpacks it and
  imports it. If anything goes wrong (no such file, a Pyodide it wasn't built for) it
  uses the Python loops instead; the browser console says which one it took
  (`nand: using the native engine ...` or `... using the Python loops`).
  `NAND_WEB_NATIVE=0 scripts/build_web.sh` makes an export without it.
- The pages load Pyodide and marimo's packages from the internet (cdn.jsdelivr.net).

In headless Chromium on this VM, `Computer.run()` on the CPU chip runs at about
**235,000 ticks/s** with the native engine and **1,750 ticks/s** on the Python loops.

`scripts/check_notebooks.py` opens every notebook in headless Chromium and works through
its widgets. It clicks chip inputs and table rows, types bus numbers, ticks the clock,
opens parts, moves sliders, picks from dropdowns, edits programs and plays the display.
Each action has to change the page, and no cell may raise an error. It works on the export
and on local marimo:

```sh
uv run playwright install chromium                                # once
uv run python scripts/check_notebooks.py web --speed              # the export in web/
uv run python scripts/check_notebooks.py web --no-native          # the same, Python loops only
uv run python scripts/check_notebooks.py run                      # `marimo run`
uv run python scripts/check_notebooks.py edit                     # `marimo edit`
uv run python scripts/check_notebooks.py web --shots shots/browser  # screenshots, before/after
```

## The book as a course with accounts

The book (`book/`, built by `scripts/build_book.py`) is exported as one single-page Marimo
Studio WebAssembly site: Python/Pyodide loads once per tab (pre-warming in the background on
the contents screen) and stays alive across chapters and levels, keeping a reader's work in
their browser. To run it for your own group of readers, with sign-in and progress stored per
reader, you need a machine with Python 3 (a laptop, a VM) and:

```sh
git clone https://github.com/koaning/nand && cd nand
python3 scripts/launch_course.py                    # serves the course on port 8000
python3 scripts/launch_course.py admin you@example.com a-long-password
```

The course is the published single-page book plus accounts, and nothing else. The first command
downloads [PocketBase](https://pocketbase.io) (a single program that is the web server, the
sign-in and the database at once) and a copy of the published book, adds one script to
`index.html`, and serves it. Start it again and it fetches whatever changed in the published
book, so the course keeps up with the public version by itself. The second command makes you an
admin of the dashboard at `/_/`, where your readers and their progress are listed.

- `--build` serves the book built from this folder instead (needs `uv`), for changes that are
  not published yet. `--book URL` points at another published copy, such as a fork's.
  `--offline` serves the copy from last time.
- Everything the course knows is in `course/pb_data/` (one SQLite database). Back up that
  folder; moving it to another machine moves the course.
- `course/account.js` is the script added to `index.html`: the sign-in corner on the contents
  screen, copying the browser's saved work to the account and back, and reloading Python editors
  in place on sign-in and sign-out without reloading the page. `course/pb_migrations/` creates
  the `progress` table: one row per reader per chapter, which only that reader can read or change.
- Anyone who can open the page can create an account. For a closed group, turn sign-ups off
  in the dashboard (Collections > users > API rules > Create) and add readers there yourself.
- Progress is reported by the reader's browser (that is where the levels are checked), so it
  is a bookmark, not proof: do not hand out grades on it.
- Password reset by email needs a mail server: set one in the dashboard under Settings.
- Put HTTPS in front of it before readers type passwords over the internet. On an exe.dev VM
  the proxy does that: `ssh exe.dev share port <vm> 8000`, then `ssh exe.dev share set-public <vm>`.
