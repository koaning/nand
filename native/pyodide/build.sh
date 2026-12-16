#!/usr/bin/env bash
# Build nand_native as a Pyodide 314.0.0 wheel (what marimo's WASM mode runs), build the
# pure-Python nand wheel and nand_core.wasm, and test all three under node.
#
#   native/pyodide/build.sh [work dir, default /tmp/pyodide-work]
#
# Needs: rustup, uv, node/npm, network. Build outputs all go to the work dir.
# With NAND_PYODIDE_ONLY_WHEEL=1 it stops after the nand_native wheel (scripts/build_web.sh).
set -euo pipefail

PYODIDE=314.0.0          # marimo's bundled Pyodide (marimo/_pyodide/pyodide_constraints.py)
PYODIDE_BUILD=0.39.4     # pyodide-build; its `pyodide config` gives emscripten 5.0.3, rust 1.93.0
RUST=1.93.0              # `pyodide config get rust_toolchain` for xbuildenv 314.0.0

HERE=$(cd "$(dirname "$0")" && pwd)
NATIVE=$(dirname "$HERE")
ROOT=$(dirname "$NATIVE")
WORK=${1:-/tmp/pyodide-work}
mkdir -p "$WORK"

# 1. pyodide-build (on Python 3.14, the Python of Pyodide 314), cross-build env, emsdk
[ -x "$WORK/venv/bin/pyodide" ] || {
  uv venv -q --python 3.14 "$WORK/venv"
  VIRTUAL_ENV="$WORK/venv" uv pip install -q "pyodide-build==$PYODIDE_BUILD"
}
source "$WORK/venv/bin/activate"
pyodide xbuildenv install "$PYODIDE"
EMSDK_ENV=$(dirname "$(dirname "$(pyodide config get emscripten_dir)")")/emsdk_env.sh
[ -f "$EMSDK_ENV" ] || pyodide xbuildenv install-emscripten
source "$EMSDK_ENV" >/dev/null 2>&1

# 2. Rust toolchain with the emscripten target (plain stable works too, see README)
rustup toolchain install "$RUST" --profile minimal --target wasm32-unknown-emscripten
rustup target add wasm32-unknown-unknown

# 3. the wheel: pyodide build runs maturin with --target wasm32-unknown-emscripten
rm -rf "$WORK/dist" && mkdir -p "$WORK/dist"
(cd "$NATIVE" && RUSTUP_TOOLCHAIN=$RUST CARGO_TARGET_DIR="$WORK/target" pyodide build -o "$WORK/dist" .)
rm -rf "$NATIVE/.pyodide_build"   # pyodide build leaves its compiler symlinks here
[ "${NAND_PYODIDE_ONLY_WHEEL:-0}" = 1 ] && exit 0

# 4. the pure-Python nand wheel, and nand-core for wasm32-unknown-unknown
(cd "$ROOT" && uv build -q --wheel --package nand -o "$WORK/dist")
(cd "$NATIVE" && CARGO_TARGET_DIR="$WORK/target-wasm" cargo build -q -p nand-core --release --target wasm32-unknown-unknown)
cp "$WORK/target-wasm/wasm32-unknown-unknown/release/nand_core.wasm" "$WORK/dist/"
ls -l "$WORK/dist"

# 5. tests under node
[ -d "$WORK/npm/node_modules/pyodide" ] || {
  mkdir -p "$WORK/npm" && (cd "$WORK/npm" && npm init -y >/dev/null && npm install -q "pyodide@$PYODIDE")
}
node "$HERE/test-wasm.mjs" "$WORK/dist/nand_core.wasm"
node "$HERE/test-pyodide.mjs" "$WORK/npm" "$WORK"/dist/nand_native-*.whl "$WORK"/dist/nand-*.whl
node "$HERE/test-pyodide.mjs" "$WORK/npm" - "$WORK"/dist/nand-*.whl
