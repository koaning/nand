//! The inner loops of the nand simulator, over plain integer arrays.
//!
//! This is a translation of `src/nand/engine.py` (which stays the readable reference):
//!
//! * `v` is one byte per signal, each 0 or 1.
//! * `gates` is the Nands as a flat list `[a, b, out, a, b, out, ...]`, already in an order
//!   where every Nand comes after the ones it listens to. Settling is one pass:
//!   `v[out] = 1 - (v[a] & v[b])`.
//! * `dffs` is the DFFs as a flat list `[x, q, x, q, ...]`. A clock tick copies every `x`
//!   to its `q`, all at the same moment.
//!
//! No Python and no dependencies, so the same code builds natively (wrapped by PyO3 in the
//! `nand_native` crate) and for `wasm32-unknown-unknown` (see the `wasm` module at the end).

/// A flattened chip: its Nands in order and its DFFs. Indices are checked once, here, so
/// the loops below can run without bounds checks.
#[derive(Clone, Debug)]
pub struct Net {
    pub size: usize,
    pub gates: Vec<u32>,
    pub dffs: Vec<u32>,
}

impl Net {
    pub fn new(size: usize, gates: Vec<u32>, dffs: Vec<u32>) -> Result<Net, String> {
        if !gates.len().is_multiple_of(3) {
            return Err("gates must be triples (a, b, out)".into());
        }
        if !dffs.len().is_multiple_of(2) {
            return Err("dffs must be pairs (x, q)".into());
        }
        if let Some(bad) = gates.iter().chain(dffs.iter()).find(|&&i| i as usize >= size) {
            return Err(format!("signal {bad} is out of range for {size} signals"));
        }
        Ok(Net { size, gates, dffs })
    }

    /// Number of Nands.
    pub fn len(&self) -> usize {
        self.gates.len() / 3
    }

    pub fn is_empty(&self) -> bool {
        self.gates.is_empty()
    }

    fn check(&self, v: &[u8]) -> Result<(), String> {
        if v.len() < self.size {
            return Err(format!("state has {} signals, the chip needs {}", v.len(), self.size));
        }
        Ok(())
    }

    /// Run Nands `start..end` (counted in Nands, not in list entries) of the order. The whole
    /// chip is `0..len()`; a scheduler that interleaves other work can run it in stretches.
    pub fn settle(&self, v: &mut [u8], start: usize, end: usize) -> Result<(), String> {
        self.check(v)?;
        let end = end.min(self.len());
        if start < end {
            // Safe: every index in `gates` is < size <= v.len() (checked in new and check).
            unsafe { settle_unchecked(v, &self.gates[3 * start..3 * end]) };
        }
        Ok(())
    }

    /// The clock edge: every DFF takes in what is on its input.
    pub fn tick(&self, v: &mut [u8]) -> Result<(), String> {
        self.check(v)?;
        // Read all inputs before writing any output: a DFF may feed another directly.
        let seen: Vec<u8> = self.dffs.chunks_exact(2).map(|p| v[p[0] as usize]).collect();
        for (p, bit) in self.dffs.chunks_exact(2).zip(seen) {
            v[p[1] as usize] = bit;
        }
        Ok(())
    }

    /// The Nands (as a flat triple list, still in order) that any of `targets` depends on.
    /// Running only these brings `targets` up to date, provided everything else they listen
    /// to (inputs, DFF outputs) already is.
    pub fn cone(&self, targets: &[u32]) -> Vec<u32> {
        let mut needed = vec![false; self.size];
        for &t in targets {
            needed[t as usize] = true;
        }
        let mut kept = Vec::new();
        for g in self.gates.chunks_exact(3).rev() {
            if needed[g[2] as usize] {
                needed[g[0] as usize] = true;
                needed[g[1] as usize] = true;
                kept.push([g[0], g[1], g[2]]);
            }
        }
        kept.reverse();
        kept.into_iter().flatten().collect()
    }
}

/// The settle loop itself.
///
/// # Safety
/// Every index in `gates` must be < `v.len()`.
#[inline]
pub unsafe fn settle_unchecked(v: &mut [u8], gates: &[u32]) {
    let p = v.as_mut_ptr();
    for g in gates.chunks_exact(3) {
        let (a, b, o) = (g[0] as usize, g[1] as usize, g[2] as usize);
        *p.add(o) = 1 - (*p.add(a) & *p.add(b));
    }
}

/// The value on a group of signals, bit 0 first.
pub fn read(v: &[u8], bits: &[u32]) -> u32 {
    bits.iter().enumerate().fold(0, |acc, (i, &s)| acc | (u32::from(v[s as usize]) << i))
}

/// Put `value` on a group of signals, bit 0 first.
pub fn write(v: &mut [u8], bits: &[u32], value: u32) {
    for (i, &s) in bits.iter().enumerate() {
        v[s as usize] = ((value >> i) & 1) as u8;
    }
}

/// Where the CPU chip's pins are, as signal indices.
#[derive(Clone, Debug)]
pub struct Pins {
    pub instruction: Vec<u32>,
    pub in_ram: Vec<u32>,
    pub address: Vec<u32>,
    pub out_ram: Vec<u32>,
    pub write_ram: u32,
    pub pc: Vec<u32>,
}

/// The CPU chip with ROM and RAM around it: the loop of `machine.Computer.tick`, done here so
/// that many ticks cost one call.
#[derive(Clone, Debug)]
pub struct Computer {
    pub net: Net,
    pub pins: Pins,
    /// A program has stopped when the word at `pc` is `halt | pc` (a jump to itself).
    pub halt: u32,
    pc_cone: Vec<u32>,
    address_cone: Vec<u32>,
}

impl Computer {
    pub fn new(net: Net, pins: Pins, halt: u32) -> Result<Computer, String> {
        let all = pins.instruction.iter().chain(&pins.in_ram).chain(&pins.address);
        let all = all.chain(&pins.out_ram).chain(&pins.pc).chain(std::iter::once(&pins.write_ram));
        if let Some(bad) = all.into_iter().find(|&&i| i as usize >= net.size) {
            return Err(format!("pin signal {bad} is out of range"));
        }
        let pc_cone = net.cone(&pins.pc);
        let address_cone = net.cone(&pins.address);
        Ok(Computer { net, pins, halt, pc_cone, address_cone })
    }

    /// Run up to `limit` ticks, stopping early when the program has stopped (checked before
    /// each tick, like `Computer.run`). `v` must be settled on entry and is settled on exit.
    /// Every RAM write is also reported to `on_write(address, value)`.
    /// Returns (ticks run, stopped).
    ///
    /// Settles per tick: the full one is needed (the DFF inputs depend on everything). Before
    /// it only the Nands leading to `address` run, and after the tick only those leading to
    /// `pc` (none, when pc comes straight out of DFFs). The rest of the chip is stale in
    /// between, but nothing reads it before the next full settle.
    pub fn run(
        &self,
        v: &mut [u8],
        rom: &[u16],
        ram: &mut [u16],
        limit: u64,
        mut on_write: impl FnMut(usize, u16),
    ) -> Result<(u64, bool), String> {
        self.net.check(v)?;
        if rom.is_empty() || ram.is_empty() {
            return Err("ROM and RAM can't be empty".into());
        }
        let p = &self.pins;
        let all = self.net.len();
        let mut ticks = 0;
        let mut stopped = false;
        while ticks < limit {
            let pc = read(v, &p.pc);
            if u32::from(rom[pc as usize % rom.len()]) == self.halt | pc {
                stopped = true;
                break;
            }
            write(v, &p.instruction, u32::from(rom[pc as usize % rom.len()]));
            unsafe { settle_unchecked(v, &self.address_cone) };
            let address = read(v, &p.address) as usize % ram.len();
            write(v, &p.in_ram, u32::from(ram[address]));
            self.net.settle(v, 0, all)?;
            if v[p.write_ram as usize] == 1 {
                let value = read(v, &p.out_ram) as u16;
                ram[address] = value;
                on_write(address, value);
            }
            self.net.tick(v)?;
            unsafe { settle_unchecked(v, &self.pc_cone) };
            ticks += 1;
        }
        if ticks > 0 {
            self.net.settle(v, 0, all)?;
        }
        Ok((ticks, stopped))
    }
}

/// A C ABI for `wasm32-unknown-unknown`, to drive the core from JavaScript without Python:
///
/// ```js
/// const {exports: w} = await WebAssembly.instantiate(bytes);
/// const v = w.alloc_bytes(size), g = w.alloc_u32(gates.length);
/// new Uint32Array(w.memory.buffer, g, gates.length).set(gates);
/// w.settle(v, g, gates.length / 3);          // then read new Uint8Array(w.memory.buffer, v, size)
/// ```
#[cfg(target_arch = "wasm32")]
pub mod wasm {
    #[no_mangle]
    pub extern "C" fn alloc_bytes(n: usize) -> *mut u8 {
        Box::leak(vec![0u8; n].into_boxed_slice()).as_mut_ptr()
    }

    #[no_mangle]
    pub extern "C" fn alloc_u32(n: usize) -> *mut u32 {
        Box::leak(vec![0u32; n].into_boxed_slice()).as_mut_ptr()
    }

    /// # Safety
    /// `v` must hold every signal named in the `n` triples at `gates`.
    #[no_mangle]
    pub unsafe extern "C" fn settle(v: *mut u8, gates: *const u32, n: usize) {
        let gates = core::slice::from_raw_parts(gates, 3 * n);
        let p = v;
        for g in gates.chunks_exact(3) {
            *p.add(g[2] as usize) = 1 - (*p.add(g[0] as usize) & *p.add(g[1] as usize));
        }
    }

    /// # Safety
    /// `v` must hold every signal named in the `n` pairs at `dffs`.
    #[no_mangle]
    pub unsafe extern "C" fn tick(v: *mut u8, dffs: *const u32, n: usize) {
        let dffs = core::slice::from_raw_parts(dffs, 2 * n);
        let seen: Vec<u8> = dffs.chunks_exact(2).map(|p| *v.add(p[0] as usize)).collect();
        for (p, bit) in dffs.chunks_exact(2).zip(seen) {
            *v.add(p[1] as usize) = bit;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    // signals: 0 = const 0, 1 = const 1, 2 = a, 3 = b, 4 = nand(a, b), 5 = not(4) = and
    fn and_net() -> Net {
        Net::new(6, vec![2, 3, 4, 4, 4, 5], vec![]).unwrap()
    }

    #[test]
    fn and_gate() {
        let net = and_net();
        for (a, b) in [(0, 0), (0, 1), (1, 0), (1, 1)] {
            let mut v = vec![0, 1, a, b, 0, 0];
            net.settle(&mut v, 0, net.len()).unwrap();
            assert_eq!(v[5], a & b);
        }
    }

    #[test]
    fn settle_in_stretches_is_the_same() {
        let net = and_net();
        let mut v = vec![0, 1, 1, 1, 0, 0];
        net.settle(&mut v, 0, 1).unwrap();
        assert_eq!(v[4], 0);
        net.settle(&mut v, 1, 2).unwrap();
        assert_eq!(v[5], 1);
    }

    #[test]
    fn rejects_bad_indices_and_short_state() {
        assert!(Net::new(3, vec![0, 1, 3], vec![]).is_err());
        assert!(and_net().settle(&mut [0, 1], 0, 2).is_err());
    }

    #[test]
    fn dffs_swap() {
        // two DFFs feeding each other: 2 -> 3 -> 2
        let net = Net::new(4, vec![], vec![2, 3, 3, 2]).unwrap();
        let mut v = vec![0, 1, 1, 0];
        net.tick(&mut v).unwrap();
        assert_eq!(v, [0, 1, 0, 1]);
    }

    #[test]
    fn cone_keeps_only_what_the_target_needs() {
        let net = Net::new(8, vec![2, 3, 4, 4, 4, 5, 2, 2, 6, 6, 6, 7], vec![]).unwrap();
        assert_eq!(net.cone(&[5]), vec![2, 3, 4, 4, 4, 5]);
        assert_eq!(net.cone(&[6]), vec![2, 2, 6]);
        assert_eq!(net.cone(&[2]), Vec::<u32>::new());
    }
}
