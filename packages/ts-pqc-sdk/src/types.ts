export type CryptoMode = 1 | 2;
export type InputKind = 1 | 2 | 3 | 4 | 5;
export type CanonicalProfile = 1 | 2 | 3 | 4;

export interface CallerAuth {
  principal_id: string;
  cert_fingerprint: string;
  scopes: string[];
  issued_at_unix: number;
  expires_at_unix: number;
  nonce_hex: string;
}

export interface PqcEnvelope {
  version: number;
  alg: "Ed25519+ML-DSA-65" | "X25519+ML-KEM-768" | "ML-DSA-65" | "SLH-DSA-SHA2-128s";
  oid: string;
  mode: CryptoMode;
  kind: InputKind;
  canonical_profile: CanonicalProfile;
  schema_id: string;
  schema_sha3_256_hex: string;
  auth: CallerAuth;
  context_domain: string;
  parent_envelope_hashes_hex: string[];
  classical_artifact_hex: string;
  pqc_artifact_hex: string;
  payload_sha3_256_hex: string;
}
