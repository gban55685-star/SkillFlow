import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const catalogPath = path.resolve(__dirname, "../../../policy/policy_error_catalog.json");
const CATALOG = JSON.parse(fs.readFileSync(catalogPath, "utf8"));

export function lookupPolicyByCode(code) {
  return CATALOG.find((item) => item.code === code) || null;
}

export function formatSpokenTrace(indexId, code) {
  const entry = lookupPolicyByCode(code);
  if (!entry) return `[${indexId}] [${code}] 【未知策略拦截】`;
  return `[${indexId}] [${entry.code}] ${entry.title} ${entry.spoken} | 溯源: ${entry.origin}`;
}
