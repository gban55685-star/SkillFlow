pub mod policy_error;
pub mod canonical;

use serde::{Deserialize, Serialize};
use sha3::{Digest, Sha3_256};
use thiserror::Error;
use zeroize::ZeroizeOnDrop;

#[derive(Debug, Error)]
pub enum PqcError {
    #[error("algorithm/OID downgrade rejected: alg={0}, oid={1}, mode={2}")]
    DowngradeRejected(String, String, u32),
    #[error("schema alignment mismatch: expected={expected}, actual={actual}")]
    SchemaMismatch { expected: String, actual: String },
    #[error("caller missing required scope: {0}")]
    MissingScope(String),
    #[error("caller auth expired at {0}")]
    AuthExpired(u64),
    #[error("signature verification failed")]
    InvalidSignature,
    #[error("canonicalization failed: {0}")]
    CanonicalError(String),
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct CallerAuth {
    pub principal_id: String,
    pub cert_fingerprint: String,
    pub scopes: Vec<String>,
    pub issued_at_unix: u64,
    pub expires_at_unix: u64,
    pub nonce_hex: String,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct PqcEnvelope {
    pub version: u32,
    pub alg: String,
    pub oid: String,
    pub mode: u32,
    pub kind: u32,
    pub canonical_profile: u32,
    pub schema_id: String,
    pub schema_sha3_256: Vec<u8>,
    pub auth: CallerAuth,
    pub context_domain: Vec<u8>,
    pub parent_envelope_hashes: Vec<Vec<u8>>,
    pub classical_artifact: Vec<u8>,
    pub pqc_artifact: Vec<u8>,
    pub payload_sha3_256: Vec<u8>,
}

#[derive(ZeroizeOnDrop)]
pub struct EphemeralKeySeed(pub Vec<u8>);

pub fn validate_alg_oid(alg: &str, oid: &str, mode: u32) -> Result<(), PqcError> {
    match (mode, alg, oid) {
        (1, "Ed25519+ML-DSA-65", "2.16.840.1.101.3.4.3.18")
        | (1, "X25519+ML-KEM-768", "2.16.840.1.101.3.4.4.2")
        | (2, "ML-DSA-65", "2.16.840.1.101.3.4.3.18")
        | (2, "SLH-DSA-SHA2-128s", "2.16.840.1.101.3.4.3.20") => Ok(()),
        _ => Err(PqcError::DowngradeRejected(alg.into(), oid.into(), mode)),
    }
}

fn update_lp(h: &mut Sha3_256, bytes: &[u8]) {
    h.update((bytes.len() as u32).to_be_bytes());
    h.update(bytes);
}

pub fn build_envelope_digest(env: &PqcEnvelope, canonical_payload: &[u8]) -> Result<Vec<u8>, PqcError> {
    validate_alg_oid(&env.alg, &env.oid, env.mode)?;
    let auth_bytes = canonical::canonicalize_json(
        &serde_json::to_vec(&env.auth).map_err(|e| PqcError::CanonicalError(e.to_string()))?,
    )
    .map_err(PqcError::CanonicalError)?;

    let mut parent_concat = Vec::new();
    for p in &env.parent_envelope_hashes {
        parent_concat.extend_from_slice(p);
    }

    let mut h = Sha3_256::new();
    h.update(b"SF-PQC-ENV-V3");
    h.update(env.version.to_be_bytes());
    update_lp(&mut h, env.alg.as_bytes());
    update_lp(&mut h, env.oid.as_bytes());
    h.update(env.kind.to_be_bytes());
    h.update(env.canonical_profile.to_be_bytes());
    update_lp(&mut h, &env.schema_sha3_256);
    update_lp(&mut h, &auth_bytes);
    update_lp(&mut h, &env.context_domain);
    update_lp(&mut h, &parent_concat);
    update_lp(&mut h, canonical_payload);
    Ok(h.finalize().to_vec())
}

pub fn verify_alignment_and_policy(
    env: &PqcEnvelope,
    expected_schema_id: &str,
    required_scope: &str,
    now_unix: u64,
) -> Result<(), PqcError> {
    validate_alg_oid(&env.alg, &env.oid, env.mode)?;
    if env.schema_id != expected_schema_id {
        return Err(PqcError::SchemaMismatch {
            expected: expected_schema_id.into(),
            actual: env.schema_id.clone(),
        });
    }
    if now_unix > env.auth.expires_at_unix {
        return Err(PqcError::AuthExpired(env.auth.expires_at_unix));
    }
    if !env.auth.scopes.iter().any(|s| s == required_scope) {
        return Err(PqcError::MissingScope(required_scope.into()));
    }
    Ok(())
}
