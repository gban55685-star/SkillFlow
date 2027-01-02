import { lookupPolicyByCode, formatSpokenTrace } from "../src/policyErrors.mjs";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { canonicalizeJsonJcs, canonicalizeUtf8LfCsv, buildQrShortLink } from "../src/canonical.mjs";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const vectorsPath = path.resolve(__dirname, "../../../test-vectors/golden_alignment_vectors.json");
const vectors = JSON.parse(fs.readFileSync(vectorsPath, "utf8"));

assert.equal(canonicalizeJsonJcs(vectors.json_input.raw), vectors.json_input.expected_canonical);
assert.equal(canonicalizeUtf8LfCsv(vectors.csv_input.raw), vectors.csv_input.expected_canonical);

const qr = buildQrShortLink("wf9a2c", "a".repeat(64), "b".repeat(64));
assert.ok(qr.startsWith("sf://f/wf9a2c?s=") && qr.length < 120);

console.log("TypeScript/Node SDK alignment tests PASSED (JCS + CSV BOM/CRLF + QR short link <120B)");

const pol = lookupPolicyByCode("SF-POL-007");
assert.equal(pol.title, "【内容或脚本篡改拦截】");
assert.ok(formatSpokenTrace("SF-IDX-0007", "SF-POL-007").includes("Merkle"));
