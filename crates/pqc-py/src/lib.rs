use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;

#[pyfunction]
fn canonicalize_json(raw: &[u8]) -> PyResult<Vec<u8>> {
    pqc_core::canonical::canonicalize_json(raw).map_err(PyValueError::new_err)
}

#[pyfunction]
fn canonicalize_utf8_lf_csv(raw: &[u8]) -> PyResult<Vec<u8>> {
    pqc_core::canonical::canonicalize_utf8_lf_csv(raw).map_err(PyValueError::new_err)
}

#[pyfunction]
fn validate_alg_oid(alg: &str, oid: &str, mode: u32) -> PyResult<bool> {
    Ok(pqc_core::validate_alg_oid(alg, oid, mode).is_ok())
}

#[pymodule]
fn skillflow_pqc_py(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(canonicalize_json, m)?)?;
    m.add_function(wrap_pyfunction!(canonicalize_utf8_lf_csv, m)?)?;
    m.add_function(wrap_pyfunction!(validate_alg_oid, m)?)?;
    Ok(())
}
