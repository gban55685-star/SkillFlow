#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
mkdir -p "$ROOT/build"

echo "==> [1/7] Building & testing C constant-time primitives (libsf_pqc.so)"
gcc -O2 -Wall -Wextra -fPIC -shared \
  -I"$ROOT/native/c-primitives/include" \
  "$ROOT/native/c-primitives/src/sf_pqc_primitives.c" \
  -o "$ROOT/build/libsf_pqc.so"
gcc -O2 -Wall -Wextra \
  -I"$ROOT/native/c-primitives/include" \
  "$ROOT/native/c-primitives/src/sf_pqc_primitives.c" \
  "$ROOT/native/c-primitives/tests/test_c_primitives.c" \
  -o "$ROOT/build/test_c_primitives"
"$ROOT/build/test_c_primitives"

echo "==> [2/7] Building & testing C++ HSM batch verifier engine"
g++ -O2 -std=c++20 -Wall -Wextra -pthread \
  -I"$ROOT/native/c-primitives/include" \
  -I"$ROOT/native/cpp-hsm-engine/include" \
  "$ROOT/native/c-primitives/src/sf_pqc_primitives.c" \
  "$ROOT/native/cpp-hsm-engine/src/sf_hsm_engine.cpp" \
  "$ROOT/native/cpp-hsm-engine/tests/test_cpp_hsm.cpp" \
  -o "$ROOT/build/test_cpp_hsm"
"$ROOT/build/test_cpp_hsm"

echo "==> [3/7] Compiling & testing Java PKI Policy & Legacy Migrator"
mkdir -p "$ROOT/build/java-classes"
javac -d "$ROOT/build/java-classes" \
  "$ROOT/services/java-pki-migrator/src/main/java/com/skillflow/pqc/PkiPolicyEngine.java" \
  "$ROOT/services/java-pki-migrator/src/test/java/com/skillflow/pqc/PkiPolicySelfTest.java"
java -cp "$ROOT/build/java-classes" com.skillflow.pqc.PkiPolicySelfTest

echo "==> [4/7] Running TypeScript/Node SDK canonical alignment & policy catalog tests"
node "$ROOT/packages/ts-pqc-sdk/tests/sdk_alignment.test.mjs"

echo "==> [5/7] Running Python PQC end-to-end, visual indexed logging & adversarial suite"
python3 "$ROOT/python_automation/tests/test_end_to_end.py"

echo "==> [6/7] Validating PostgreSQL Ontology & Provenance Database (30 terms, 32 relations)"
python3 "$ROOT/database/sf-pqc-postgres-ontology/08_scripts/validate_ontology.py"

echo "==> [7/7] Running original SkillFlow-Auto 2.2.0 suite + Unified PQC integration suite"
PYTHONPATH="$ROOT/python_automation${PYTHONPATH:+:$PYTHONPATH}" python3 -m unittest discover -s "$ROOT/tests" -p "test_*.py" -v

echo "==> ALL 7 UNIFIED SKILLFLOW + PQC SUITES PASSED!"
