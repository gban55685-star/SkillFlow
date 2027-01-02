"""Authenticated, signed, and schema-aligned input ingress & execution gate with visual indexed logging."""
from __future__ import annotations

import json
import secrets
from dataclasses import dataclass, asdict
from typing import Dict, List, Optional, Set, Tuple

from .audit_log import PolicyTrace, VisualAuditLogger, resolve_policy_trace
from .pqc_bridge import (
    NativePqcKernel,
    canonicalize_json_jcs,
    canonicalize_utf8_lf_csv,
    canonicalize_merkle_tree,
)

INPUT_SKILL_PACKAGE = 1
INPUT_RAW_DATA = 2
INPUT_RUNTIME_COMMAND = 3
INPUT_CLEANED_BATCH = 4
INPUT_EXECUTION_RESULT = 5

CANONICAL_JCS_RFC8785 = 1
CANONICAL_UTF8_LF_CSV = 2
CANONICAL_MERKLE_TREE = 3


@dataclass
class CallerAuth:
    principal_id: str
    cert_fingerprint: str
    scopes: List[str]
    issued_at_unix: int
    expires_at_unix: int
    nonce_hex: str

    def canonical_bytes(self) -> bytes:
        return canonicalize_json_jcs(json.dumps(asdict(self)).encode("utf-8"))


@dataclass
class PqcEnvelope:
    version: int
    alg: str
    oid: str
    mode: int
    kind: int
    canonical_profile: int
    schema_id: str
    schema_sha3_256_hex: str
    auth: CallerAuth
    context_domain: str
    parent_envelope_hashes_hex: List[str]
    classical_artifact_hex: str
    pqc_artifact_hex: str
    payload_sha3_256_hex: str


@dataclass
class GateResult:
    ok: bool
    index_id: str
    policy_code: str
    policy_trace: Optional[PolicyTrace]


class SkillFlowInputGate:
    """Authenticates, canonicalizes, signs, and verifies every SkillFlow input with indexed provenance."""

    def __init__(
        self,
        kernel: NativePqcKernel,
        key_registry: Dict[str, bytes],
        audit_logger: Optional[VisualAuditLogger] = None,
    ) -> None:
        self.kernel = kernel
        self.key_registry = key_registry
        self.audit = audit_logger or VisualAuditLogger(trace_id="sf-trace-main")
        self._seen_nonces: Set[str] = set()

    def canonicalize(self, profile: int, raw_payload: bytes, files: Optional[Dict[str, bytes]] = None) -> bytes:
        if profile == CANONICAL_JCS_RFC8785:
            return canonicalize_json_jcs(raw_payload)
        if profile == CANONICAL_UTF8_LF_CSV:
            return canonicalize_utf8_lf_csv(raw_payload)
        if profile == CANONICAL_MERKLE_TREE:
            if files is None:
                raise ValueError("files dict required for CANONICAL_MERKLE_TREE")
            return canonicalize_merkle_tree(self.kernel, files)
        raise ValueError(f"unsupported canonical profile: {profile}")

    def sign_input(
        self,
        *,
        auth: CallerAuth,
        kind: int,
        canonical_profile: int,
        schema_id: str,
        schema_spec_bytes: bytes,
        raw_payload: bytes,
        files: Optional[Dict[str, bytes]] = None,
        parent_hashes_hex: Optional[List[str]] = None,
        alg: str = "Ed25519+ML-DSA-65",
        oid: str = "2.16.840.1.101.3.4.3.18",
        mode: int = 1,
    ) -> PqcEnvelope:
        if not self.kernel.validate_alg_oid(alg, oid, mode):
            pt = resolve_policy_trace("downgrade_rejected", f"alg={alg}, oid={oid}")
            self.audit.record(
                stage="INGRESS", outcome="BLOCK", principal_id=auth.principal_id,
                schema_id=schema_id, alg=alg, envelope_hash_hex="0" * 64,
                parent_hashes_hex=parent_hashes_hex, policy_trace=pt,
            )
            raise ValueError(f"{pt.policy_code} {pt.spoken_title}: {pt.spoken_reason}")

        key_seed = self.key_registry.get(auth.cert_fingerprint)
        if not key_seed:
            pt = resolve_policy_trace("untrusted_cert", f"cert={auth.cert_fingerprint}")
            self.audit.record(
                stage="INGRESS", outcome="BLOCK", principal_id=auth.principal_id,
                schema_id=schema_id, alg=alg, envelope_hash_hex="0" * 64,
                parent_hashes_hex=parent_hashes_hex, policy_trace=pt,
            )
            raise PermissionError(f"{pt.policy_code} {pt.spoken_title}: {pt.spoken_reason}")

        schema_sha3 = self.kernel.sha3_256(canonicalize_json_jcs(schema_spec_bytes))
        canon_payload = self.canonicalize(canonical_profile, raw_payload, files)
        domain = f"skillflow:v1:kind-{kind}"
        parents = [bytes.fromhex(h) for h in (parent_hashes_hex or [])]

        digest = self.kernel.build_envelope_digest(
            version=3,
            alg=alg,
            oid=oid,
            kind=kind,
            canonical_profile=canonical_profile,
            schema_sha3=schema_sha3,
            auth_canonical=auth.canonical_bytes(),
            context_domain=domain.encode("utf-8"),
            parent_hashes=parents,
            canonical_payload=canon_payload,
        )
        c_sig, p_sig = self.kernel.hybrid_sign(key_seed, digest)
        env = PqcEnvelope(
            version=3,
            alg=alg,
            oid=oid,
            mode=mode,
            kind=kind,
            canonical_profile=canonical_profile,
            schema_id=schema_id,
            schema_sha3_256_hex=schema_sha3.hex(),
            auth=auth,
            context_domain=domain,
            parent_envelope_hashes_hex=list(parent_hashes_hex or []),
            classical_artifact_hex=c_sig.hex(),
            pqc_artifact_hex=p_sig.hex(),
            payload_sha3_256_hex=digest.hex(),
        )
        self.audit.record(
            stage="INGRESS", outcome="PASS", principal_id=auth.principal_id,
            schema_id=schema_id, alg=alg, envelope_hash_hex=env.payload_sha3_256_hex,
            parent_hashes_hex=env.parent_envelope_hashes_hex,
        )
        return env

    def _block(self, env: PqcEnvelope, reason_key: str, detail: str, now_unix: int) -> GateResult:
        pt = resolve_policy_trace(reason_key, detail)
        entry = self.audit.record(
            stage="VERIFY", outcome="BLOCK", principal_id=env.auth.principal_id,
            schema_id=env.schema_id, alg=env.alg, envelope_hash_hex=env.payload_sha3_256_hex,
            parent_hashes_hex=env.parent_envelope_hashes_hex, policy_trace=pt, now_unix=now_unix,
        )
        return GateResult(False, entry.index_id, pt.policy_code, pt)

    def verify_and_align(
        self,
        *,
        envelope: PqcEnvelope,
        raw_payload: bytes,
        expected_schema_id: str,
        expected_schema_spec_bytes: bytes,
        required_scope: str,
        now_unix: int,
        files: Optional[Dict[str, bytes]] = None,
        required_parent_hashes_hex: Optional[List[str]] = None,
        enforce_nonce_unique: bool = True,
    ) -> GateResult:
        if not self.kernel.validate_alg_oid(envelope.alg, envelope.oid, envelope.mode):
            return self._block(envelope, "downgrade_rejected", f"alg={envelope.alg}", now_unix)
        if now_unix > envelope.auth.expires_at_unix:
            return self._block(envelope, "auth_expired", f"exp={envelope.auth.expires_at_unix}", now_unix)
        if required_scope not in envelope.auth.scopes:
            return self._block(envelope, "missing_scope", f"需要权限 {required_scope}", now_unix)
        if envelope.schema_id != expected_schema_id:
            return self._block(envelope, "schema_id_mismatch", f"期望={expected_schema_id}, 实际={envelope.schema_id}", now_unix)

        expected_schema_sha3 = self.kernel.sha3_256(canonicalize_json_jcs(expected_schema_spec_bytes))
        if envelope.schema_sha3_256_hex != expected_schema_sha3.hex():
            return self._block(envelope, "schema_hash_mismatch", "Schema 哈希不一致", now_unix)

        if required_parent_hashes_hex is not None:
            for req_p in required_parent_hashes_hex:
                if req_p not in envelope.parent_envelope_hashes_hex:
                    return self._block(envelope, "parent_chain_broken", f"缺失父哈希 {req_p[:12]}", now_unix)

        nonce_key = f"{envelope.auth.principal_id}:{envelope.auth.nonce_hex}"
        if enforce_nonce_unique and nonce_key in self._seen_nonces:
            return self._block(envelope, "nonce_replayed", f"nonce={envelope.auth.nonce_hex[:10]}", now_unix)

        key_seed = self.key_registry.get(envelope.auth.cert_fingerprint)
        if not key_seed:
            return self._block(envelope, "untrusted_cert", f"cert={envelope.auth.cert_fingerprint}", now_unix)

        canon_payload = self.canonicalize(envelope.canonical_profile, raw_payload, files)
        digest = self.kernel.build_envelope_digest(
            version=envelope.version,
            alg=envelope.alg,
            oid=envelope.oid,
            kind=envelope.kind,
            canonical_profile=envelope.canonical_profile,
            schema_sha3=bytes.fromhex(envelope.schema_sha3_256_hex),
            auth_canonical=envelope.auth.canonical_bytes(),
            context_domain=envelope.context_domain.encode("utf-8"),
            parent_hashes=[bytes.fromhex(h) for h in envelope.parent_envelope_hashes_hex],
            canonical_payload=canon_payload,
        )
        if digest.hex() != envelope.payload_sha3_256_hex:
            return self._block(envelope, "payload_or_header_tampered", "摘要重算不一致", now_unix)

        ok = self.kernel.hybrid_verify(
            key_seed,
            digest,
            bytes.fromhex(envelope.classical_artifact_hex),
            bytes.fromhex(envelope.pqc_artifact_hex),
        )
        if not ok:
            return self._block(envelope, "signature_invalid", "恒定时间双签比对失败", now_unix)

        if enforce_nonce_unique:
            self._seen_nonces.add(nonce_key)
        entry = self.audit.record(
            stage="VERIFY", outcome="PASS", principal_id=envelope.auth.principal_id,
            schema_id=envelope.schema_id, alg=envelope.alg, envelope_hash_hex=envelope.payload_sha3_256_hex,
            parent_hashes_hex=envelope.parent_envelope_hashes_hex, now_unix=now_unix,
        )
        return GateResult(True, entry.index_id, "SF-POL-000", None)


def build_qr_short_link(short_id: str, envelope: PqcEnvelope) -> str:
    return f"sf://f/{short_id}?s={envelope.schema_sha3_256_hex[:16]}&h={envelope.payload_sha3_256_hex[:32]}"


def new_nonce_hex() -> str:
    return secrets.token_hex(16)
