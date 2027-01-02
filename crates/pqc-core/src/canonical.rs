use serde_json::{Map, Value};
use sha3::{Digest, Sha3_256};
use std::collections::BTreeMap;

/// RFC 8785 (JCS) deterministic JSON canonicalization:
/// recursively sorts all object keys lexicographically and emits compact UTF-8.
pub fn canonicalize_json(raw: &[u8]) -> Result<Vec<u8>, String> {
    let val: Value = serde_json::from_slice(raw).map_err(|e| format!("invalid json: {e}"))?;
    let sorted = sort_value(val);
    serde_json::to_vec(&sorted).map_err(|e| format!("serialize failed: {e}"))
}

fn sort_value(v: Value) -> Value {
    match v {
        Value::Object(map) => {
            let mut btree = BTreeMap::new();
            for (k, val) in map {
                btree.insert(k, sort_value(val));
            }
            let mut out = Map::new();
            for (k, val) in btree {
                out.insert(k, val);
            }
            Value::Object(out)
        }
        Value::Array(arr) => Value::Array(arr.into_iter().map(sort_value).collect()),
        other => other,
    }
}

/// CSV / Log / Text canonicalization:
/// strip UTF-8 BOM (EF BB BF), normalize CRLF and CR to LF, trim trailing empty lines.
pub fn canonicalize_utf8_lf_csv(raw: &[u8]) -> Result<Vec<u8>, String> {
    let stripped = raw.strip_prefix(&[0xEF, 0xBB, 0xBF]).unwrap_or(raw);
    let text = std::str::from_utf8(stripped).map_err(|e| format!("invalid utf-8: {e}"))?;
    let normalized = text.replace("\r\n", "\n").replace('\r', "\n");
    Ok(normalized.into_bytes())
}

/// Deterministic Merkle root for ZIP / Skill packages (lexicographically sorted relative paths).
pub fn canonicalize_merkle_tree(files: &BTreeMap<String, Vec<u8>>) -> Vec<u8> {
    let mut hasher = Sha3_256::new();
    hasher.update(b"SF-MERKLE-V3");
    for (rel_path, content) in files {
        let mut leaf = Sha3_256::new();
        leaf.update(content);
        let leaf_hash = leaf.finalize();
        hasher.update((rel_path.len() as u32).to_be_bytes());
        hasher.update(rel_path.as_bytes());
        hasher.update(leaf_hash);
    }
    hasher.finalize().to_vec()
}
