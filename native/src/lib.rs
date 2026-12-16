//! Python binding for nand-core. The state `v` stays a Python `bytearray` (one byte per
//! signal), so Python code can keep reading and writing single signals with `v[i]`, and
//! the native calls work on it in place without copying.

use nand_core as core;
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::{PyByteArray, PyList};

fn err(e: String) -> PyErr {
    PyValueError::new_err(e)
}

/// The bytes of a bytearray, to be used without calling back into Python meanwhile.
fn bytes<'a>(v: &'a Bound<'_, PyByteArray>) -> &'a mut [u8] {
    // Safe as long as nothing resizes the bytearray while we hold the slice: we don't run
    // any Python code until we are done with it.
    unsafe { v.as_bytes_mut() }
}

/// A flattened chip: `Net(size, gates, dffs)` with gates as a flat list [a, b, out, ...] in
/// settle order and dffs as a flat list [x, q, ...].
#[pyclass(frozen)]
struct Net(core::Net);

#[pymethods]
impl Net {
    #[new]
    fn new(size: usize, gates: Vec<u32>, dffs: Vec<u32>) -> PyResult<Self> {
        Ok(Net(core::Net::new(size, gates, dffs).map_err(err)?))
    }

    /// Run Nands start..end of the order (default: all of them) on v.
    #[pyo3(signature = (v, start=0, end=None))]
    fn settle(&self, v: &Bound<'_, PyByteArray>, start: usize, end: Option<usize>) -> PyResult<()> {
        self.0.settle(bytes(v), start, end.unwrap_or(usize::MAX)).map_err(err)
    }

    /// The clock edge on v.
    fn tick(&self, v: &Bound<'_, PyByteArray>) -> PyResult<()> {
        self.0.tick(bytes(v)).map_err(err)
    }

    fn __len__(&self) -> usize {
        self.0.len()
    }
}

/// The CPU chip with ROM and RAM: `Computer(net, instruction, in_ram, address, out_ram,
/// write_ram, pc, halt)`, each pin a list of signal indices (write_ram a single one).
#[pyclass(frozen)]
struct Computer(core::Computer);

#[pymethods]
impl Computer {
    #[new]
    #[allow(clippy::too_many_arguments)]
    fn new(
        net: &Net,
        instruction: Vec<u32>,
        in_ram: Vec<u32>,
        address: Vec<u32>,
        out_ram: Vec<u32>,
        write_ram: u32,
        pc: Vec<u32>,
        halt: u32,
    ) -> PyResult<Self> {
        let pins = core::Pins { instruction, in_ram, address, out_ram, write_ram, pc };
        Ok(Computer(core::Computer::new(net.0.clone(), pins, halt).map_err(err)?))
    }

    /// Run up to `limit` ticks on the settled state v, with ROM and RAM as lists of ints.
    /// RAM entries that change are written back into the list. Returns (ticks, stopped).
    fn run(
        &self,
        v: &Bound<'_, PyByteArray>,
        rom: Vec<i64>,
        ram: &Bound<'_, PyList>,
        limit: u64,
    ) -> PyResult<(u64, bool)> {
        // Python reads a number's low 16 bits onto the bus; do the same.
        let rom: Vec<u16> = rom.iter().map(|&w| (w & 0xFFFF) as u16).collect();
        let mut words: Vec<u16> = Vec::with_capacity(ram.len());
        for x in ram.iter() {
            words.push((x.extract::<i64>()? & 0xFFFF) as u16);
        }
        let mut writes = Vec::new();
        let result = self.0.run(bytes(v), &rom, &mut words, limit, |a, x| writes.push((a, x)));
        // Apply the writes in order, so the list ends as if Python had done them.
        for (a, x) in writes {
            ram.set_item(a, x)?;
        }
        result.map_err(err)
    }
}

#[pymodule]
fn nand_native(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_class::<Net>()?;
    m.add_class::<Computer>()?;
    Ok(())
}
