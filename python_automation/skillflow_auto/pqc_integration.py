"""Bridge connecting SkillFlow-Auto 2.2.0 workflow execution with SkillFlow-PQC v3.2.0 envelopes, CBOM & policy logs."""

from __future__ import annotations

import json
import secrets
import time
from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, List, Optional

from .audit_log import VisualAuditLogger
from .ingress import (
    CANONICAL_JCS_RFC8785,
    INPUT_CLEANED_BATCH,
    INPUT_EXECUTION_RESULT,
    CallerAuth,
    SkillFlowInputGate,
    new_nonce_hex,
)
from .pqc_bridge import NativePqcKernel, _locate_c_lib


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def find_policy_catalog() -> Optional[Path]:
    candidate = _repo_root() / "policy" / "policy_error_catalog.json"
    return candidate if candidate.exists() else None


def pqc_status() -> Dict[str, Any]:
    """Return availability of the native PQC C kernel, PyO3 PQC module, and policy error catalog."""
    c_lib: Optional[str] = None
    try:
        c_lib = str(_locate_c_lib())
    except FileNotFoundError:
        c_lib = None

    try:
        import skillflow_pqc_py  # type: ignore  # noqa: F401
        has_pqc_pyo3 = True
    except ImportError:
        has_pqc_pyo3 = False

    catalog_path = find_policy_catalog()
    return {
        "pqc_c_kernel": c_lib,
        "pqc_pyo3_loaded": has_pqc_pyo3,
        "pqc_ready": bool(c_lib or has_pqc_pyo3),
        "policy_catalog": str(catalog_path) if catalog_path else None,
    }


def lookup_policy_code(code: str) -> Dict[str, Any]:
    """Look up a plain-language SF-POL-* error code from policy/policy_error_catalog.json."""
    catalog_path = find_policy_catalog()
    if catalog_path is None:
        return {"ok": False, "error": "policy/policy_error_catalog.json not found"}
    data = json.loads(catalog_path.read_text(encoding="utf-8"))
    entries = data if isinstance(data, list) else data.get("errors", [])
    needle = code.strip().upper()
    for item in entries:
        code_val = str(item.get("code") or item.get("policy_code") or "").upper()
        if code_val == needle:
            return {"ok": True, "policy": item}
    return {
        "ok": False,
        "error": f"policy code not found: {code}",
        "available_codes": [e.get("code") or e.get("policy_code") for e in entries],
    }


def seal_workflow_artifacts(
    workflow_slug: str,
    cleaned_data: Dict[str, Any],
    assembled_prompt: str,
    output_dir: Optional[Path] = None,
    stem: str = "workflow",
    principal_id: str = "skillflow-auto",
    key_bytes: Optional[bytes] = None,
) -> Dict[str, Any]:
    """Seal cleaned data and assembled Prompt with a chained PQC envelope + visual indexed audit log."""
    kernel = NativePqcKernel()
    cert_fp = "fp-local-skillflow-auto"
    secret_key = key_bytes or secrets.token_bytes(32)
    audit_jsonl = (Path(output_dir) / f"{stem}.audit.jsonl") if output_dir is not None else None
    audit_logger = VisualAuditLogger(trace_id=f"sf-run-{workflow_slug or stem}", jsonl_path=audit_jsonl)
    gate = SkillFlowInputGate(kernel=kernel, key_registry={cert_fp: secret_key}, audit_logger=audit_logger)

    now = int(time.time())
    auth_clean = CallerAuth(
        principal_id=principal_id,
        cert_fingerprint=cert_fp,
        scopes=["data:clean", "prompt:assemble"],
        issued_at_unix=now - 5,
        expires_at_unix=now + 600,
        nonce_hex=new_nonce_hex(),
    )
    cleaned_payload = json.dumps(
        {
            "workflow_slug": workflow_slug,
            "data_type": cleaned_data.get("data_type", "doc"),
            "stats": cleaned_data.get("stats", {}),
            "cleaned_text": cleaned_data.get("cleaned_text", ""),
        },
        ensure_ascii=False,
    ).encode("utf-8")

    clean_schema = f"skillflow.cleaned.{cleaned_data.get('data_type', 'doc')}.v1"
    clean_schema_spec = json.dumps({"schema": clean_schema, "kind": "cleaned_batch"}).encode("utf-8")
    clean_env = gate.sign_input(
        auth=auth_clean,
        kind=INPUT_CLEANED_BATCH,
        canonical_profile=CANONICAL_JCS_RFC8785,
        schema_id=clean_schema,
        schema_spec_bytes=clean_schema_spec,
        raw_payload=cleaned_payload,
    )
    clean_ver = gate.verify_and_align(
        envelope=clean_env,
        raw_payload=cleaned_payload,
        expected_schema_id=clean_schema,
        expected_schema_spec_bytes=clean_schema_spec,
        required_scope="data:clean",
        now_unix=now,
    )
    if not clean_ver.ok:
        raise RuntimeError(f"PQC clean-batch verification failed: {clean_ver.policy_code}")

    auth_prompt = CallerAuth(
        principal_id=principal_id,
        cert_fingerprint=cert_fp,
        scopes=["data:clean", "prompt:assemble"],
        issued_at_unix=now - 5,
        expires_at_unix=now + 600,
        nonce_hex=new_nonce_hex(),
    )
    prompt_payload = json.dumps(
        {
            "workflow_slug": workflow_slug,
            "prompt_chars": len(assembled_prompt),
            "prompt": assembled_prompt,
        },
        ensure_ascii=False,
    ).encode("utf-8")
    prompt_schema = "skillflow.prompt.assembled.v1"
    prompt_schema_spec = json.dumps({"schema": prompt_schema, "kind": "execution_result"}).encode("utf-8")
    prompt_env = gate.sign_input(
        auth=auth_prompt,
        kind=INPUT_EXECUTION_RESULT,
        canonical_profile=CANONICAL_JCS_RFC8785,
        schema_id=prompt_schema,
        schema_spec_bytes=prompt_schema_spec,
        raw_payload=prompt_payload,
        parent_hashes_hex=[clean_env.payload_sha3_256_hex],
    )
    prompt_ver = gate.verify_and_align(
        envelope=prompt_env,
        raw_payload=prompt_payload,
        expected_schema_id=prompt_schema,
        expected_schema_spec_bytes=prompt_schema_spec,
        required_scope="prompt:assemble",
        now_unix=now,
        required_parent_hashes_hex=[clean_env.payload_sha3_256_hex],
    )
    if not prompt_ver.ok:
        raise RuntimeError(f"PQC prompt-assembly verification failed: {prompt_ver.policy_code}")

    bundle = {
        "format": "skillflow-pqc-bundle/v3.2",
        "trace_id": audit_logger.trace_id,
        "envelopes": [asdict(clean_env), asdict(prompt_env)],
        "audit_indices": [clean_ver.index_id, prompt_ver.index_id],
    }
    envelope_path: Optional[str] = None
    if output_dir is not None:
        env_file = Path(output_dir) / f"{stem}.pqc_envelope.json"
        env_file.write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")
        envelope_path = str(env_file)

    return {
        "ok": True,
        "alg": prompt_env.alg,
        "oid": prompt_env.oid,
        "trace_id": audit_logger.trace_id,
        "cleaned_payload_sha3_256": clean_env.payload_sha3_256_hex,
        "prompt_payload_sha3_256": prompt_env.payload_sha3_256_hex,
        "parent_chain_verified": True,
        "audit_indices": [clean_ver.index_id, prompt_ver.index_id],
        "envelope_file": envelope_path,
        "audit_log_file": str(audit_jsonl) if audit_jsonl is not None else None,
    }


def audit_envelope_dir(target_dir: Path) -> Dict[str, Any]:
    """Scan all *.pqc_envelope.json files under target_dir with the CBOM auditor."""
    from cbom_auditor.auditor import scan_envelopes

    target_dir = Path(target_dir)
    envelopes: List[Dict[str, Any]] = []
    scanned_files: List[str] = []
    for fpath in sorted(target_dir.rglob("*.pqc_envelope.json")):
        data = json.loads(fpath.read_text(encoding="utf-8"))
        scanned_files.append(str(fpath))
        if isinstance(data, dict) and isinstance(data.get("envelopes"), list):
            envelopes.extend(data["envelopes"])
        elif isinstance(data, dict) and "alg" in data:
            envelopes.append(data)
    report = scan_envelopes(envelopes)
    report["scanned_files"] = scanned_files
    return report
