"""End-to-end + adversarial verification for SkillFlow-PQC v3.1.0 (Visual Index Log + Policy Provenance)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python_automation"))

from skillflow_auto.audit_log import VisualAuditLogger
from skillflow_auto.pqc_bridge import NativePqcKernel, canonicalize_json_jcs, canonicalize_utf8_lf_csv
from skillflow_auto.ingress import (
    CallerAuth,
    SkillFlowInputGate,
    INPUT_RAW_DATA,
    INPUT_CLEANED_BATCH,
    INPUT_SKILL_PACKAGE,
    CANONICAL_JCS_RFC8785,
    CANONICAL_UTF8_LF_CSV,
    CANONICAL_MERKLE_TREE,
    build_qr_short_link,
    new_nonce_hex,
)
from cbom_auditor.auditor import scan_envelopes


def main() -> None:
    kernel = NativePqcKernel()
    vectors = json.loads((ROOT / "test-vectors" / "golden_alignment_vectors.json").read_text("utf-8"))
    jsonl_out = ROOT / "build" / "audit_index.jsonl"
    if jsonl_out.exists():
        jsonl_out.unlink()

    audit_logger = VisualAuditLogger(trace_id="sf-e2e-v31", jsonl_path=jsonl_out)

    # 1. Cross-language Golden Vector SHA3-256 alignment via C kernel
    j_canon = canonicalize_json_jcs(vectors["json_input"]["raw"].encode("utf-8"))
    assert j_canon.decode("utf-8") == vectors["json_input"]["expected_canonical"]
    assert kernel.sha3_256(j_canon).hex() == vectors["json_input"]["expected_sha3_256_hex"]

    c_canon = canonicalize_utf8_lf_csv(vectors["csv_input"]["raw"].encode("utf-8"))
    assert c_canon.decode("utf-8") == vectors["csv_input"]["expected_canonical"]
    assert kernel.sha3_256(c_canon).hex() == vectors["csv_input"]["expected_sha3_256_hex"]

    key_registry = {
        "fp-watch-001": b"watch-agent-hybrid-seed-32bytes!",
        "fp-engine-002": b"rust-engine-hybrid-seed-32bytes!",
        "fp-publisher-003": b"publisher-hybrid-seed-32bytes!!",
    }
    gate = SkillFlowInputGate(kernel, key_registry, audit_logger=audit_logger)
    csv_schema = b'{"type":"csv","columns":["id","name","amount"]}'
    now = 1_800_000_000

    # 2a. Sign & verify aligned CSV input
    raw_auth = CallerAuth("watch-agent", "fp-watch-001", ["data:ingest"], now - 10, now + 300, new_nonce_hex())
    raw_env = gate.sign_input(
        auth=raw_auth, kind=INPUT_RAW_DATA, canonical_profile=CANONICAL_UTF8_LF_CSV,
        schema_id="skillflow.csv.v1", schema_spec_bytes=csv_schema,
        raw_payload=vectors["csv_input"]["raw"].encode("utf-8"),
    )
    res_ok = gate.verify_and_align(
        envelope=raw_env, raw_payload=vectors["csv_input"]["expected_canonical"].encode("utf-8"),
        expected_schema_id="skillflow.csv.v1", expected_schema_spec_bytes=csv_schema,
        required_scope="data:ingest", now_unix=now,
    )
    assert res_ok.ok and res_ok.policy_code == "SF-POL-000" and res_ok.index_id == "SF-IDX-0002"

    # 2b. Adversarial: replay nonce -> SF-POL-004 【重放攻击拦截】
    res_replay = gate.verify_and_align(
        envelope=raw_env, raw_payload=vectors["csv_input"]["expected_canonical"].encode("utf-8"),
        expected_schema_id="skillflow.csv.v1", expected_schema_spec_bytes=csv_schema,
        required_scope="data:ingest", now_unix=now,
    )
    assert not res_replay.ok and res_replay.policy_code == "SF-POL-004"
    assert res_replay.policy_trace and "重放攻击拦截" in res_replay.policy_trace.spoken_title

    # 2c. Adversarial: scope escalation -> SF-POL-003 【越权操作拦截】
    res_scope = gate.verify_and_align(
        envelope=raw_env, raw_payload=vectors["csv_input"]["expected_canonical"].encode("utf-8"),
        expected_schema_id="skillflow.csv.v1", expected_schema_spec_bytes=csv_schema,
        required_scope="script:exec", now_unix=now, enforce_nonce_unique=False,
    )
    assert not res_scope.ok and res_scope.policy_code == "SF-POL-003"
    assert res_scope.policy_trace and "越权操作拦截" in res_scope.policy_trace.spoken_title

    # 2d. Adversarial: algorithm downgrade -> SF-POL-001 【密码降级拦截】
    downgraded = raw_env.__class__(**{**raw_env.__dict__, "alg": "SHA256-ONLY"})
    res_dg = gate.verify_and_align(
        envelope=downgraded, raw_payload=vectors["csv_input"]["expected_canonical"].encode("utf-8"),
        expected_schema_id="skillflow.csv.v1", expected_schema_spec_bytes=csv_schema,
        required_scope="data:ingest", now_unix=now, enforce_nonce_unique=False,
    )
    assert not res_dg.ok and res_dg.policy_code == "SF-POL-001"
    assert res_dg.policy_trace and "密码降级拦截" in res_dg.policy_trace.spoken_title

    # 3. Parent-hash chaining: RAW_INPUT -> CLEANED_BATCH
    clean_auth = CallerAuth("skillflow-engine", "fp-engine-002", ["data:clean"], now - 5, now + 300, new_nonce_hex())
    clean_env = gate.sign_input(
        auth=clean_auth, kind=INPUT_CLEANED_BATCH, canonical_profile=CANONICAL_JCS_RFC8785,
        schema_id="skillflow.cleaned.v1", schema_spec_bytes=b'{"type":"cleaned_rows"}',
        raw_payload=b'{"rows":2,"total":350}', parent_hashes_hex=[raw_env.payload_sha3_256_hex],
    )
    res_chain = gate.verify_and_align(
        envelope=clean_env, raw_payload=b'{ "total": 350, "rows": 2 }',
        expected_schema_id="skillflow.cleaned.v1", expected_schema_spec_bytes=b'{"type":"cleaned_rows"}',
        required_scope="data:clean", now_unix=now, required_parent_hashes_hex=[raw_env.payload_sha3_256_hex],
    )
    assert res_chain.ok

    # 4. Controlled scripts/ Merkle tamper -> SF-POL-007 【内容或脚本篡改拦截】
    pkg_files = {
        "manifest.json": b'{"name":"meeting-actions"}',
        "workflow.json": b'{"nodes":["clean","prompt"]}',
        "scripts/clean.py": b'print("safe clean")\n',
    }
    pkg_auth = CallerAuth("publisher", "fp-publisher-003", ["skill:publish", "script:exec"], now - 5, now + 300, new_nonce_hex())
    pkg_env = gate.sign_input(
        auth=pkg_auth, kind=INPUT_SKILL_PACKAGE, canonical_profile=CANONICAL_MERKLE_TREE,
        schema_id="skillflow.pkg.v3", schema_spec_bytes=b'{"type":"skill_zip"}',
        raw_payload=b"", files=pkg_files,
    )
    assert len(build_qr_short_link("mtg01", pkg_env)) < 120

    tampered_files = dict(pkg_files)
    tampered_files["scripts/clean.py"] = b'import os; os.system("evil")\n'
    res_tamper = gate.verify_and_align(
        envelope=pkg_env, raw_payload=b"", files=tampered_files,
        expected_schema_id="skillflow.pkg.v3", expected_schema_spec_bytes=b'{"type":"skill_zip"}',
        required_scope="script:exec", now_unix=now, enforce_nonce_unique=False,
    )
    assert not res_tamper.ok and res_tamper.policy_code == "SF-POL-007"
    assert res_tamper.policy_trace and "内容或脚本篡改拦截" in res_tamper.policy_trace.spoken_title

    # 5. Verify Visual Indexed Audit Log + JSONL persistence + CBOM 100%
    assert jsonl_out.exists()
    lines = jsonl_out.read_text("utf-8").strip().splitlines()
    assert len(lines) == len(audit_logger.entries) >= 8
    assert len(audit_logger.find_by_policy_code("SF-POL-007")) == 1
    assert scan_envelopes([raw_env.__dict__, clean_env.__dict__, pkg_env.__dict__])["pqc_coverage_percent"] == 100.0

    print("\n--- SkillFlow-PQC 可视索引日志抽样 ---")
    print(audit_logger.render_index_view())
    print("---------------------------------------")
    print("Python End-to-End, Visual Indexed Logging & Policy Provenance tests PASSED!")


if __name__ == "__main__":
    main()
