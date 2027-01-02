use pqc_core::{canonical, PqcEnvelope};

fn main() {
    println!("SkillFlow-PQC v3.0.0 Rust Security Core & Data Engine");
    println!("Supports RFC 8785 JCS, UTF-8/LF CSV alignment, Merkle ZIP trees, and gRPC PQC verification (16MB max frame).");
    let sample = br#"{ "b": 1, "a": 2 }"#;
    let canon = canonical::canonicalize_json(sample).expect("canonicalize");
    println!("Sample JCS: {}", String::from_utf8_lossy(&canon));
    let _ = std::mem::size_of::<PqcEnvelope>();
}
