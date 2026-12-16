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
