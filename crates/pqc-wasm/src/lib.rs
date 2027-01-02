use wasm_bindgen::prelude::*;

/// Browser-side canonicalization & verification only (no long-term signing keys in Wasm).
#[wasm_bindgen]
pub fn canonicalize_json_str(input: &str) -> Result<String, JsValue> {
    let bytes = pqc_core::canonical::canonicalize_json(input.as_bytes())
        .map_err(|e| JsValue::from_str(&e))?;
    String::from_utf8(bytes).map_err(|e| JsValue::from_str(&e.to_string()))
}

#[wasm_bindgen]
pub fn validate_alg_oid_wasm(alg: &str, oid: &str, mode: u32) -> bool {
    pqc_core::validate_alg_oid(alg, oid, mode).is_ok()
}
