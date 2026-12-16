// Load the nand_native Pyodide wheel (and optionally the pure-Python nand wheel) in Pyodide
// under node, check the AND example, and time settle against the pure-Python loop.
//
//   node test-pyodide.mjs <dir with node_modules/pyodide> <nand_native wheel | -> [nand wheel]
//
// With "-" instead of the native wheel, only the nand wheel is loaded, to check that it
// falls back to the pure-Python engine.
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";

const [npmDir, nativeWhl, nandWhl] = process.argv.slice(2);
const require = createRequire(path.resolve(npmDir) + "/");
const { loadPyodide } = require("pyodide");

const py = await loadPyodide();
const run = (code) => {
  try {
    return py.runPython(code);
  } catch (e) {
    console.error(e.message);
    process.exit(1);
  }
};
console.log("Pyodide", py.version, "/ Python", run("import sys; sys.version.split()[0]"));

// micropip comes from the CDN; our wheels go through the in-memory file system (emfs:)
await py.loadPackage("micropip");
const install = async (whl) => {
  const dest = "/tmp/" + path.basename(whl);
  py.FS.writeFile(dest, readFileSync(whl));
  await py.runPythonAsync(`import micropip; await micropip.install("emfs:${dest}", deps=False)`);
  console.log("installed", path.basename(whl));
};

if (nativeWhl !== "-") {
  await install(nativeWhl);
  run(`
import nand_native
n = nand_native.Net(6, [2,3,4,4,4,5], [])
for a, b in [(0,0),(0,1),(1,0),(1,1)]:
    v = bytearray([0,1,a,b,0,0]); n.settle(v); assert v[5] == (a & b), (a, b, v[5])
print("AND example OK, nand_native from", nand_native.__file__)
`);

  // micro-benchmark: a random topologically ordered netlist of 2,700 Nands
  run(`
import random, time, nand_native

def bench():
    random.seed(1)
    G, size = 2700, 2 + 32 + 2700
    gates, order = [], []
    for i in range(G):
        o = 34 + i
        a, b = random.randrange(o), random.randrange(o)
        gates += [a, b, o]; order.append((a, b, o))
    net = nand_native.Net(size, gates, [])
    v = bytearray(size); v[1] = 1
    for i in range(2, 34): v[i] = random.getrandbits(1)
    t = time.perf_counter()
    for _ in range(1000): net.settle(v)
    tn = time.perf_counter() - t
    w = list(v)
    t = time.perf_counter()
    for _ in range(100):
        for a, b, o in order: w[o] = 1 - (w[a] & w[b])
    tp = (time.perf_counter() - t) * 10
    assert bytes(w) == bytes(v)
    print(f"synthetic {G} Nands, 1000 settles: native {tn*1000:.1f} ms, python {tp*1000:.0f} ms ({tp/tn:.0f}x)")

bench()
`);
}

if (nandWhl) {
  // nand imports anywidget (for its widgets); marimo's WASM build has it, here get it from PyPI
  await py.runPythonAsync(`import micropip; await micropip.install("anywidget")`);
  await install(nandWhl);
  run(`
import time
import nand.engine as engine
from nand.gates import CPU
s = CPU.sim(); s.step()
print("CPU.sim() OK, nand_native in use:", engine.native is not None)
for label, use in [("native", None), ("python", False)]:
    if label == "native" and engine.native is None: continue
    p = engine.Program(CPU, use_native=use)
    v = p.fresh(); n = 1000 if use is None else 100
    t = time.perf_counter()
    for _ in range(n): p.settle(v); p.tick(v)
    dt = (time.perf_counter() - t) / n
    print(f"CPU ({len(p.order)} Nands) settle+tick, {label}: {dt*1e6:.0f} us each = {dt*1e6:.0f} ms per 1000")
`);
}
