#!/usr/bin/env bash
# Build the notebooks as a static website that runs entirely in the browser (marimo's
# WebAssembly mode: Python runs in Pyodide), with the Rust engine.
#
#   scripts/build_web.sh [output dir, default web/]
#   python -m http.server --directory web 8000     # then open http://localhost:8000
#
# What ends up in the output dir:
#   index.html                    a list of the notebooks
#   01_gates.html, ...            one page per notebook (marimo export html-wasm)
#   assets/                       marimo's front end, shared by all pages
#   public/wheels/nand-*.whl      the nand package; each page installs it with micropip
#                                 (marimo does this for a PEP 723 "nand @ <wheel>" line,
#                                 which this script adds to a temporary copy of each notebook)
#   public/nand_native.whl        the Rust engine built for Pyodide; nand.engine loads it
#                                 when it is imported, or falls back to the Python loops
#
# Needs: uv, rustup, network (Pyodide's cross-build environment, ~1 GB, is cached in
# ~/.cache/pyodide-build; the rest of the build tools in $NAND_WEB_WORK, default /tmp/nand-web-work).
# Without the native wheel (e.g. NAND_WEB_NATIVE=0) the pages run on the Python loops.
set -euo pipefail

ROOT=$(cd "$(dirname "$0")/.." && pwd)
OUT=$(realpath -m "${1:-$ROOT/web}")
WORK=${NAND_WEB_WORK:-/tmp/nand-web-work}
mkdir -p "$WORK"

# 1. the wheels: nand_native for Pyodide (recipe in native/pyodide/build.sh), nand (pure Python)
rm -rf "$WORK/dist" "$WORK/notebooks" && mkdir -p "$WORK/dist" "$WORK/notebooks"
if [ "${NAND_WEB_NATIVE:-1}" != 0 ]; then
  NAND_PYODIDE_ONLY_WHEEL=1 "$ROOT/native/pyodide/build.sh" "$WORK"
fi
(cd "$ROOT" && uv build -q --wheel --package nand -o "$WORK/dist")
NAND_WHEEL=$(ls "$WORK"/dist/nand-*.whl)

# 2. export each notebook. The copy gets a PEP 723 header that points at the nand wheel;
#    the notebooks themselves stay as they are.
rm -rf "$OUT" && mkdir -p "$OUT"
cd "$ROOT"
for nb in [0-9][0-9]_*.py; do
  { printf '# /// script\n# dependencies = ["nand @ %s"]\n# ///\n' "$NAND_WHEEL"; cat "$nb"; } > "$WORK/notebooks/$nb"
  # (marimo warns that nand is not in Pyodide's lockfile: expected, it comes from the wheel)
  uv run -q marimo export html-wasm "$WORK/notebooks/$nb" -o "$OUT/${nb%.py}.html" --mode run -f 2>&1 >/dev/null \
    | { grep -v -e "not bundled in the Pyodide lockfile" -e "^$" || true; } >&2
  echo "exported $nb"
done
if [ "${NAND_WEB_NATIVE:-1}" != 0 ]; then
  cp "$WORK"/dist/nand_native-*.whl "$OUT/public/nand_native.whl"
fi
rm -f "$OUT/CLAUDE.md"   # marimo's export drops a note for coding agents in here

# 3. a front page
{
  echo '<!doctype html><meta charset="utf-8"><title>nand</title>'
  echo '<style>body{font:18px/1.6 system-ui,sans-serif;max-width:40em;margin:3em auto;padding:0 1em}</style>'
  echo '<h1>Build a computer from NAND gates</h1><p>Each notebook runs in your browser.'
  echo 'The first one takes a little while to start: it downloads Python.</p><ol>'
  for nb in [0-9][0-9]_*.py; do
    name=${nb%.py}
    title=$(echo "${name#*_}" | tr _ ' ')
    echo "<li><a href=\"$name.html\">$title</a></li>"
  done
  echo '</ol>'
} > "$OUT/index.html"

echo
echo "Done. Serve it with:  python -m http.server --directory $OUT 8000"
