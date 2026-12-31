//! PyO3 原生 Python 扩展模块（.pyd / .so），零进程启动开销。
//! 直接复用主仓 `src/data_engine.rs` 与 `src/data_cleaner.rs`。

use pyo3::{exceptions::PyValueError, prelude::*};
use serde_json::Value;
use std::{collections::HashMap, path::Path};

#[path = "../../src/data_cleaner.rs"]
mod data_cleaner;
#[path = "../../src/data_engine.rs"]
mod data_engine;

#[pyfunction]
fn validate_package_json(dir: &str) -> PyResult<String> {
    let mut v = data_engine::validate_package(Path::new(dir)).map_err(PyValueError::new_err)?;
    v["engine"] = serde_json::json!("rust-pyo3");
    Ok(v.to_string())
}

#[pyfunction]
fn plan_package_json(dir: &str, choices_json: &str) -> PyResult<String> {
    let parsed: HashMap<String, String> = serde_json::from_str(choices_json)
        .map_err(|e| PyValueError::new_err(format!("invalid choices_json: {e}")))?;
    let mut choices = HashMap::new();
    for (k, v) in parsed {
        let sid = k
            .parse::<usize>()
            .map_err(|e| PyValueError::new_err(format!("invalid step id {k}: {e}")))?;
        choices.insert(sid, v);
    }
    let mut res =
        data_engine::plan_package(Path::new(dir), &choices).map_err(PyValueError::new_err)?;
    res["engine"] = serde_json::json!("rust-pyo3");
    Ok(res.to_string())
}

#[pyfunction]
fn clean_file_json(path: &str, options_json: &str) -> PyResult<String> {
    let v: Value = serde_json::from_str(options_json)
        .map_err(|e| PyValueError::new_err(format!("invalid options_json: {e}")))?;
    let opts = data_cleaner::CleanOptions::from_json(&v);
    let mut res = data_cleaner::clean_file(Path::new(path), &opts).map_err(PyValueError::new_err)?;
    res["engine"] = serde_json::json!("rust-pyo3");
    Ok(res.to_string())
}

#[pyfunction]
fn inspect_db_json(db_path: &str) -> PyResult<String> {
    let mut res = data_engine::inspect_db(Path::new(db_path)).map_err(PyValueError::new_err)?;
    res["engine"] = serde_json::json!("rust-pyo3");
    Ok(res.to_string())
}

#[pymodule]
fn skillflow_rust_ext(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(validate_package_json, m)?)?;
    m.add_function(wrap_pyfunction!(plan_package_json, m)?)?;
    m.add_function(wrap_pyfunction!(clean_file_json, m)?)?;
    m.add_function(wrap_pyfunction!(inspect_db_json, m)?)?;
    Ok(())
}
