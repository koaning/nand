// Drive nand_core.wasm (nand-core built for wasm32-unknown-unknown) from JavaScript: the AND
// example, a DFF tick, and a timing of a random 2,700-Nand netlist.
//
//   node test-wasm.mjs <path to nand_core.wasm>
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";

const { instance } = await WebAssembly.instantiate(readFileSync(process.argv[2]));
const w = instance.exports;
for (const f of ["memory", "alloc_bytes", "alloc_u32", "settle", "tick"]) assert.ok(w[f], f);

const u32s = (xs) => {
  const p = w.alloc_u32(xs.length);
  new Uint32Array(w.memory.buffer, p, xs.length).set(xs);
  return p;
};
const bytes = (p, n) => new Uint8Array(w.memory.buffer, p, n); // re-make after allocating

// signals: 0 = const 0, 1 = const 1, 2 = a, 3 = b, 4 = nand(a, b), 5 = not(4) = and
const and = [2, 3, 4, 4, 4, 5];
const g = u32s(and), v = w.alloc_bytes(6);
for (const [a, b] of [[0, 0], [0, 1], [1, 0], [1, 1]]) {
  bytes(v, 6).set([0, 1, a, b, 0, 0]);
  w.settle(v, g, and.length / 3);
  assert.equal(bytes(v, 6)[5], a & b, `AND(${a}, ${b})`);
}
console.log("AND example OK");

// tick: two DFFs in a ring (0 -> 1 -> 0) swap their bits, all at the same moment
const d = u32s([2, 3, 3, 2]), s = w.alloc_bytes(4);
bytes(s, 4).set([0, 1, 1, 0]);
w.tick(s, d, 2);
assert.deepEqual([...bytes(s, 4)], [0, 1, 0, 1]);
console.log("tick OK");

// timing: random topologically ordered netlist, 2,700 Nands, 1000 settles
const G = 2700, size = 34 + G, gates = [];
let seed = 1;
const rand = (n) => ((seed = (seed * 1103515245 + 12345) >>> 0) >>> 8) % n;
for (let i = 0; i < G; i++) gates.push(rand(34 + i), rand(34 + i), 34 + i);
const gp = u32s(gates), vp = w.alloc_bytes(size);
bytes(vp, size)[1] = 1;
const t = performance.now();
for (let i = 0; i < 1000; i++) w.settle(vp, gp, G);
console.log(`synthetic ${G} Nands, 1000 settles: ${(performance.now() - t).toFixed(1)} ms`);
