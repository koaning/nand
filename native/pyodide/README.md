# nand_native in the browser (Pyodide) and as plain WebAssembly

Result: **it works.** `nand_native` builds as a Pyodide wheel, loads in Pyodide 314.0.0
(the version marimo's WASM mode bundles), and runs. The pure-Python `nand` wheel loads too,
with and without `nand_native`, and falls back to the Python loops when it is missing.
`nand-core` also builds for `wasm32-unknown-unknown` and its C ABI works from JavaScript.

Run everything (about 1 minute once the downloads are cached):

    native/pyodide/build.sh /tmp/pyodide-work     # outputs in /tmp/pyodide-work/dist

## Versions

| What | Version | Where it comes from |
|---|---|---|
| Pyodide | 314.0.0 | `PYODIDE_VERSION` in `marimo/_pyodide/pyodide_constraints.py`; `pyodide/v314.0.0` in marimo's `_static/assets/worker-*.js` |
| Python in Pyodide | 3.14.2 | `pyodide xbuildenv search`, and `sys.version` in Pyodide |
| Emscripten | 5.0.3 | `pyodide config get emscripten_version` |
| pyodide-build | 0.39.4 (pyodide-cli 0.5.0) | latest on PyPI; xbuildenv 314.x needs >= 0.26.0 |
| Rust | 1.93.0 + `wasm32-unknown-emscripten` | `pyodide config get rust_toolchain`. Stable 1.100.0 also built a working wheel. No nightly needed. |
| PyO3 / maturin | 0.27.2 / >=1.9 | native/Cargo.toml, native/pyproject.toml (unchanged) |
| npm `pyodide` | 314.0.0 | for the node tests |

`pyodide config` also sets `RUSTFLAGS="-C link-arg=-sSIDE_MODULE=2"` and the ABI tag
`pyemscripten_2026_0`; `pyodide build` passes these on to maturin by itself, so nothing in
Cargo.toml or pyproject.toml had to change. `rust_emscripten_target_url` is empty for 314,
i.e. the stock rustup `wasm32-unknown-emscripten` target is used.

## The steps by hand

    uv venv --python 3.14 /tmp/pyodide-work/venv
    VIRTUAL_ENV=/tmp/pyodide-work/venv uv pip install pyodide-build==0.39.4
    source /tmp/pyodide-work/venv/bin/activate
    pyodide xbuildenv install 314.0.0          # into ~/.cache/pyodide-build
    pyodide xbuildenv install-emscripten       # emsdk 5.0.3 next to it (~40 s)
    source ~/.cache/pyodide-build/.pyodide-xbuildenv-*/314.0.0/emsdk/emsdk_env.sh
    rustup toolchain install 1.93.0 --profile minimal --target wasm32-unknown-emscripten
    cd native
    RUSTUP_TOOLCHAIN=1.93.0 CARGO_TARGET_DIR=/tmp/pyodide-work/target \
        pyodide build -o /tmp/pyodide-work/dist .
    rm -rf .pyodide_build                      # pyodide build leaves compiler symlinks here

Output: `nand_native-0.1.0-cp312-abi3-pyemscripten_2026_0_wasm32.whl`, **62 KB**
(Rust build ~12 s). The abi3 tag is accepted by Pyodide's micropip 0.11.1.

Plain WebAssembly (no Python, for driving the core from JavaScript):

    rustup target add wasm32-unknown-unknown
    cd native && cargo build -p nand-core --release --target wasm32-unknown-unknown
    node pyodide/test-wasm.mjs target/wasm32-unknown-unknown/release/nand_core.wasm

`nand_core.wasm` is **21 KB** and exports `memory`, `alloc_bytes`, `alloc_u32`, `settle`, `tick`.

## Loading in Pyodide

`scripts/build_web.sh` (see the main README) uses this wheel in the exported notebooks.

`test-pyodide.mjs` writes the wheel into Pyodide's in-memory file system and runs
`micropip.install("emfs:/tmp/<wheel>", deps=False)`. In a browser / marimo notebook the same
works with an http(s) URL to the wheel (the server must send CORS headers), e.g.
`await micropip.install("https://.../nand_native-...whl")`. The `nand` wheel imports
`anywidget`; marimo's WASM build provides it, under node the test fetches it from PyPI.

## Timings (this VM, node 24, Pyodide 314.0.0)

| | native | pure Python | |
|---|---|---|---|
| random 2,700-Nand netlist, 1000 settles (in Pyodide) | 2.4-2.6 ms | 180-200 ms | ~75x |
| `CPU` chip (2,687 Nands), 1000 x (settle + tick) via `nand.engine.Program` | 5 ms | 180-320 ms | ~40-60x |
| random 2,700-Nand netlist, 1000 settles, `nand_core.wasm` from JS | 3.3-4.6 ms | | |

(The Python numbers are noisy, ±50 % from run to run.)

## What went wrong on the way

Nothing blocking. Two small things:

- `pyodide build` creates `native/.pyodide_build/` (compiler symlinks, with its own
  .gitignore). build.sh deletes it afterwards.
- The first `import nand` in Pyodide failed with `ModuleNotFoundError: No module named
  'anywidget'` because the wheel was installed with `deps=False`; installing `anywidget`
  with micropip first fixed it.

## Files

- `build.sh`: the whole recipe, with versions pinned, plus the tests.
- `test-pyodide.mjs`: loads the wheels in Pyodide under node, checks the AND example,
  benchmarks. `node test-pyodide.mjs <npm dir> <nand_native wheel | -> [nand wheel]`.
- `test-wasm.mjs`: drives `nand_core.wasm` from JavaScript (AND example, DFF tick, timing).
