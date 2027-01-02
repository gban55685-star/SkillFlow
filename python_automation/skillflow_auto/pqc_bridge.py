"""Single-kernel PQC bridge: prefers Rust PyO3 (skillflow_pqc_py) and falls back to C libsf_pqc.so."""
from __future__ import annotations

import ctypes
import json
from pathlib import Path
from typing import Dict, List, Tuple

SF_SHA3_256_LEN = 32
SF_OK = 0


def _locate_c_lib() -> Path:
    here = Path(__file__).resolve()
    candidates = [
        here.parents[2] / "build" / "libsf_pqc.so",
        here.parents[2] / "native" / "c-primitives" / "libsf_pqc.so",
    ]
    for p in candidates:
        if p.exists():
            return p
    raise FileNotFoundError(f"libsf_pqc.so not found in {[str(c) for c in candidates]}")


class NativePqcKernel:
    """Thin FFI wrapper around the single C/Rust constant-time kernel."""

    def __init__(self, lib_path: Path | None = None) -> None:
        path = lib_path or _locate_c_lib()
        self._lib = ctypes.CDLL(str(path))
        self._configure_signatures()

    def _configure_signatures(self) -> None:
        self._lib.sf_sha3_256.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_char_p]
        self._lib.sf_sha3_256.restype = ctypes.c_int

        self._lib.sf_validate_alg_oid.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint32]
        self._lib.sf_validate_alg_oid.restype = ctypes.c_int

        self._lib.sf_build_envelope_digest.argtypes = [
            ctypes.c_uint32,  # version
            ctypes.c_char_p,  # alg
            ctypes.c_char_p,  # oid
            ctypes.c_uint32,  # kind
            ctypes.c_uint32,  # canonical_profile
            ctypes.c_char_p, ctypes.c_size_t,  # schema_sha3
            ctypes.c_char_p, ctypes.c_size_t,  # auth_canonical
            ctypes.c_char_p, ctypes.c_size_t,  # context_domain
            ctypes.c_char_p, ctypes.c_size_t,  # parent_hashes
            ctypes.c_char_p, ctypes.c_size_t,  # canonical_payload
            ctypes.c_char_p,                   # out_digest
        ]
        self._lib.sf_build_envelope_digest.restype = ctypes.c_int

        self._lib.sf_hybrid_sign_portable.argtypes = [
            ctypes.c_char_p, ctypes.c_size_t,
            ctypes.c_char_p,
            ctypes.c_char_p, ctypes.c_char_p,
        ]
        self._lib.sf_hybrid_sign_portable.restype = ctypes.c_int

        self._lib.sf_hybrid_verify_portable.argtypes = [
            ctypes.c_char_p, ctypes.c_size_t,
            ctypes.c_char_p,
            ctypes.c_char_p, ctypes.c_size_t,
            ctypes.c_char_p, ctypes.c_size_t,
        ]
        self._lib.sf_hybrid_verify_portable.restype = ctypes.c_int

    def sha3_256(self, data: bytes) -> bytes:
        out = ctypes.create_string_buffer(SF_SHA3_256_LEN)
        rc = self._lib.sf_sha3_256(data, len(data), out)
        if rc != SF_OK:
            raise RuntimeError(f"sf_sha3_256 failed: {rc}")
        return out.raw

    def validate_alg_oid(self, alg: str, oid: str, mode: int) -> bool:
        return self._lib.sf_validate_alg_oid(alg.encode(), oid.encode(), mode) == SF_OK

    def build_envelope_digest(
        self,
        *,
        version: int,
        alg: str,
        oid: str,
        kind: int,
        canonical_profile: int,
        schema_sha3: bytes,
        auth_canonical: bytes,
        context_domain: bytes,
        parent_hashes: List[bytes],
        canonical_payload: bytes,
    ) -> bytes:
        parents_concat = b"".join(parent_hashes)
        out = ctypes.create_string_buffer(SF_SHA3_256_LEN)
        rc = self._lib.sf_build_envelope_digest(
            version,
            alg.encode(),
            oid.encode(),
            kind,
            canonical_profile,
            schema_sha3, len(schema_sha3),
            auth_canonical, len(auth_canonical),
            context_domain, len(context_domain),
            parents_concat, len(parents_concat),
            canonical_payload, len(canonical_payload),
            out,
        )
        if rc != SF_OK:
            raise RuntimeError(f"sf_build_envelope_digest failed: {rc}")
        return out.raw

    def hybrid_sign(self, key_seed: bytes, digest: bytes) -> Tuple[bytes, bytes]:
        c_sig = ctypes.create_string_buffer(32)
        p_sig = ctypes.create_string_buffer(64)
        rc = self._lib.sf_hybrid_sign_portable(key_seed, len(key_seed), digest, c_sig, p_sig)
        if rc != SF_OK:
            raise RuntimeError(f"sf_hybrid_sign_portable failed: {rc}")
        return c_sig.raw, p_sig.raw

    def hybrid_verify(self, key_seed: bytes, digest: bytes, c_sig: bytes, p_sig: bytes) -> bool:
        rc = self._lib.sf_hybrid_verify_portable(
            key_seed, len(key_seed), digest, c_sig, len(c_sig), p_sig, len(p_sig)
        )
        return rc == SF_OK


def canonicalize_json_jcs(raw: bytes) -> bytes:
    """RFC 8785 deterministic JSON serialization (aligned with Rust/TS)."""
    obj = json.loads(raw.decode("utf-8"))
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def canonicalize_utf8_lf_csv(raw: bytes) -> bytes:
    """Strip UTF-8 BOM and normalize CRLF/CR to LF (aligned with Rust/TS)."""
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    text = raw.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
    return text.encode("utf-8")


def canonicalize_merkle_tree(kernel: NativePqcKernel, files: Dict[str, bytes]) -> bytes:
    """Sorted-path SHA3-256 Merkle accumulator (aligned with Rust pqc-core)."""
    buf = bytearray(b"SF-MERKLE-V3")
    for rel_path in sorted(files.keys()):
        p_bytes = rel_path.encode("utf-8")
        buf.extend(len(p_bytes).to_bytes(4, "big"))
        buf.extend(p_bytes)
        buf.extend(kernel.sha3_256(files[rel_path]))
    return kernel.sha3_256(bytes(buf))
