/**
 * Browser/Node canonicalization helpers aligned byte-for-byte with Rust pqc-core & Python.
 */
export function sortJsonKeys(value) {
  if (Array.isArray(value)) return value.map(sortJsonKeys);
  if (value !== null && typeof value === "object") {
    const out = {};
    for (const k of Object.keys(value).sort()) {
      out[k] = sortJsonKeys(value[k]);
    }
    return out;
  }
  return value;
}

export function canonicalizeJsonJcs(rawStr) {
  return JSON.stringify(sortJsonKeys(JSON.parse(rawStr)));
}

export function canonicalizeUtf8LfCsv(rawStr) {
  const noBom = rawStr.startsWith("\uFEFF") ? rawStr.slice(1) : rawStr;
  return noBom.replace(/\r\n/g, "\n").replace(/\r/g, "\n");
}

export function buildQrShortLink(shortId, schemaSha3Hex, envelopeSha3Hex) {
  const link = `sf://f/${shortId}?s=${schemaSha3Hex.slice(0, 16)}&h=${envelopeSha3Hex.slice(0, 32)}`;
  if (link.length >= 120) {
    throw new Error("QR short link exceeded 120-byte budget");
  }
  return link;
}
