# Development and technical details

This file covers the internals of the simulator, the optional Rust backend, WebAssembly builds, and automated browser checks. For an overview of the widgets, the book, and running a course, see [README.md](README.md).

## Running tests

```sh
uv run pytest
```

If you do not have Rust (`cargo`) installed, skip the optional native group:

```sh
uv sync --no-group native
uv run --no-group native pytest
```

## The simulator and its optional native engine

`src/nand/engine.py` flattens a chip into `Nand` and `DFF` parts and runs it with two small Python loops (`settle` and `tick`). Those loops are the reference implementation and always work, including in the browser under Pyodide.

`native/` holds the same two loops in Rust, plus the CPU tick loop with ROM and RAM:

- `native/core` (`nand-core`). Plain Rust with no dependencies, working on integer arrays. Builds natively and for `wasm32-unknown-unknown` (exports a small C ABI for JavaScript).
- `native/` (`nand-native`, Python module `nand_native`). The PyO3 binding, built with maturin.

`nand-native` is a separate package in the same uv workspace, installed by the `native` dependency group (enabled by default). With `cargo` installed, `uv sync`, `uv run pytest`, and `uv run marimo edit` build and use it automatically, and rebuild when the Rust code changes. The `nand` package itself stays pure Python.

- Without Rust, run `uv sync --no-group native` and `uv run --no-group native ...` to stay on the Python loops.
- Force the Python loops even when the native engine is installed by setting `NAND_ENGINE=python`, or per chip with `engine.Program(chip, use_native=False)`.
- Check which engine is active via `nand.engine.native` (the module, or `None`).

Measured on the 2,687-Nand CPU (`uv run python native/bench.py`):

| | Python | native |
|---|---|---|
| one settle of the CPU | ~114 µs | ~3.4 µs |
| `Computer.tick()` | ~2,300 ticks/s | ~17,000 ticks/s |
| `Computer.run()` | ~2,300 ticks/s | ~235,000 ticks/s |

`Computer.run()` hands the whole loop to Rust (`nand_native.Computer`), avoiding Python work per tick. `tests/test_native.py` verifies that both engines produce identical signals on every library chip, step by step, and on full programs.

`Program.settle(v, start, end)` can run a slice of the Nand order so a scheduler can interleave other work between native stretches.

See [native/pyodide/README.md](native/pyodide/README.md) for building the native engine for the browser.

## Building the interactive book

Each chapter in `book/` is a marimo notebook paired with a Marimo Studio view under `book/studio/<chapter>/play/`. `scripts/build_book.py` merges every ready chapter into one temporary notebook and exports it as a single-page WebAssembly site:

```sh
uv run python scripts/build_book.py web-book
python3 -m http.server --directory web-book 8000
```

Python and Pyodide load once per tab (pre-warming on the contents screen) and stay alive as readers move between chapters and levels. Every push to `main` runs tests and publishes this build to GitHub Pages via `.github/workflows/pages.yml`.

### Course launcher options

`scripts/launch_course.py` downloads PocketBase into `course/bin/`, fetches the published book into `course/pb_public/`, injects `course/account.js` into `index.html`, and creates the `progress` collection from `course/pb_migrations/`. Useful flags during development:

- `--build` serves a local build from `book/` instead of fetching the published site (needs `uv`).
- `--book URL` fetches from another published copy, such as a fork.
- `--offline` serves whatever was fetched last time.

## Exporting the standalone notebooks to the browser

The nine root notebooks (`01_gates.py` to `09_display.py`) can also be exported as standalone WebAssembly pages with Pyodide and the Rust engine:

```sh
scripts/build_web.sh                              # -> web/ (about 1 minute; not committed)
python3 -m http.server --directory web 8000       # then open http://localhost:8000
```

How `scripts/build_web.sh` works:

- Builds two wheels: `nand` (pure Python) and `nand_native` for Pyodide (using `native/pyodide/build.sh`, which needs `rustup` and downloads Pyodide's build tools the first time).
- Exports a temporary copy of each notebook with a PEP 723 header (`dependencies = ["nand @ <the wheel>"]`) via `marimo export html-wasm`. The source notebooks stay untouched.
- Copies `nand_native.whl` to `web/public/nand_native.whl`. When `nand.engine` is imported in the browser, it fetches and unpacks that wheel, or falls back to the Python loops and logs which engine it picked in the browser console. Pass `NAND_WEB_NATIVE=0` to skip the Rust wheel.
- The exported pages load Pyodide and marimo's packages from `cdn.jsdelivr.net`.

In headless Chromium, `Computer.run()` on the CPU runs at about 235,000 ticks/s with the native wheel and 1,750 ticks/s on the Python loops.

## Automated browser checks

`scripts/check_notebooks.py` opens every root notebook in headless Chromium and exercises its widgets: clicking chip inputs and table rows, typing bus numbers, ticking the clock, opening sub-chips, moving sliders, editing programs, and running the display. Each action must update the page without raising an error.

```sh
uv run playwright install chromium                                # once
uv run python scripts/check_notebooks.py web --speed              # exported site in web/
uv run python scripts/check_notebooks.py web --no-native          # same, Python loops only
uv run python scripts/check_notebooks.py run                      # `marimo run`
uv run python scripts/check_notebooks.py edit                     # `marimo edit`
uv run python scripts/check_notebooks.py web --shots shots/browser  # before/after screenshots
```
