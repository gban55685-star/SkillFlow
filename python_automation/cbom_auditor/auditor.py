"""CBOM (Cryptographic Bill of Materials) scanner for SkillFlow-PQC artifacts."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

PQC_READY_ALGS = {
    "Ed25519+ML-DSA-65",
    "X25519+ML-KEM-768",
    "ML-DSA-65",
    "SLH-DSA-SHA2-128s",
}


def scan_envelopes(envelopes: List[Dict[str, Any]]) -> Dict[str, Any]:
    total = len(envelopes)
    pqc_ready = 0
    findings = []
    for idx, env in enumerate(envelopes):
        alg = env.get("alg", "UNKNOWN")
        oid = env.get("oid", "")
        is_ready = alg in PQC_READY_ALGS
        if is_ready:
            pqc_ready += 1
        findings.append({
            "index": idx,
            "schema_id": env.get("schema_id"),
            "alg": alg,
            "oid": oid,
            "pqc_ready": is_ready,
        })
    coverage = round((pqc_ready / total) * 100.0, 2) if total else 100.0
    return {
        "cbom_version": "1.0",
        "total_artifacts": total,
        "pqc_ready_count": pqc_ready,
        "pqc_coverage_percent": coverage,
        "findings": findings,
    }


if __name__ == "__main__":
    sample = [{"schema_id": "skillflow.csv.v1", "alg": "Ed25519+ML-DSA-65", "oid": "2.16.840.1.101.3.4.3.18"}]
    print(json.dumps(scan_envelopes(sample), indent=2, ensure_ascii=False))
