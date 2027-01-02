SET search_path TO sf_pqc, public;

INSERT INTO sf_contracts (term_code, canonical_ref, spec_version, wire_format, digest_bound) VALUES
  ('SF-TERM-CTR-01', 'proto/skillflow_pqc.proto#PqcEnvelope', 'v3.1', 'Protobuf3', TRUE),
  ('SF-TERM-CTR-02', 'proto/skillflow_pqc.proto#CallerAuth', 'v3.1', 'Protobuf3', TRUE),
  ('SF-TERM-CTR-03', 'proto/skillflow_pqc.proto#CanonicalProfile', 'v3.1', 'Enum + Rust Impl', TRUE),
  ('SF-TERM-CTR-04', 'skillflow:v1:kind-<N>', 'v3.1', 'UTF-8 Domain Tag', TRUE),
  ('SF-TERM-CTR-05', 'crates/pqc-core/src/canonical.rs#merkle', 'v3.1', 'SHA3-256 Tree', TRUE),
  ('SF-TERM-CTR-06', 'sf://f/<id>?s=<16>&h=<32>', 'v3.1', 'URI (<120B)', FALSE),
  ('SF-TERM-CTR-07', 'test-vectors/golden_alignment_vectors.json', 'v3.1', 'JSON Test Spec', FALSE),
  ('SF-TERM-CTR-08', 'python_automation/cbom_auditor/auditor.py', 'v3.1', 'JSON CBOM', FALSE),
  ('SF-TERM-CTR-09', 'proto/skillflow_pqc.proto#VisualIndexLogEntry', 'v3.1', 'JSONL + Postgres', TRUE),
  ('SF-TERM-CTR-10', 'policy/policy_error_catalog.json', 'v3.1', 'JSON + Postgres', TRUE)
ON CONFLICT (term_code) DO NOTHING;
