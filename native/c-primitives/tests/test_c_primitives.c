#include "sf_pqc_primitives.h"

#include <assert.h>
#include <stdio.h>
#include <string.h>

static void to_hex(const uint8_t *buf, size_t n, char *out) {
    static const char hex[] = "0123456789abcdef";
    for (size_t i = 0; i < n; i++) {
        out[i * 2] = hex[(buf[i] >> 4) & 0xF];
        out[i * 2 + 1] = hex[buf[i] & 0xF];
    }
    out[n * 2] = '\0';
}

int main(void) {
    /* 1. NIST FIPS 202 empty-string SHA3-256 KAT */
    uint8_t digest[SF_SHA3_256_LEN];
    char hex[65];
    assert(sf_sha3_256((const uint8_t *)"", 0, digest) == SF_OK);
    to_hex(digest, 32, hex);
    assert(strcmp(hex, "a7ffc6f8bf1ed76651c14756a061d662f580ff4de43b49fa82d80a4b80f8434a") == 0);

    /* 2. Anti-downgrade allowlist */
    assert(sf_validate_alg_oid("Ed25519+ML-DSA-65", "2.16.840.1.101.3.4.3.18", 1) == SF_OK);
    assert(sf_validate_alg_oid("SLH-DSA-SHA2-128s", "2.16.840.1.101.3.4.3.20", 2) == SF_OK);
    assert(sf_validate_alg_oid("SHA256-ONLY", "1.2.3.4", 1) == SF_ERR_DOWNGRADE);
    assert(sf_validate_alg_oid("Ed25519+ML-DSA-65", "2.16.840.1.101.3.4.3.20", 1) == SF_ERR_DOWNGRADE);

    /* 3. Hybrid sign & verify + tamper detection */
    const uint8_t key[] = "skillflow-hsm-root-key-v3";
    uint8_t c_sig[32], p_sig[64];
    assert(sf_hybrid_sign_portable(key, sizeof(key) - 1, digest, c_sig, p_sig) == SF_OK);
    assert(sf_hybrid_verify_portable(key, sizeof(key) - 1, digest, c_sig, 32, p_sig, 64) == SF_OK);
    p_sig[17] ^= 0x01;
    assert(sf_hybrid_verify_portable(key, sizeof(key) - 1, digest, c_sig, 32, p_sig, 64) == SF_ERR_SIG_INVALID);

    /* 4. Secure zeroization */
    sf_secure_zero(c_sig, sizeof(c_sig));
    for (size_t i = 0; i < sizeof(c_sig); i++) assert(c_sig[i] == 0);

    printf("C primitives tests PASSED (SHA3-256 KAT + downgrade + hybrid sign/verify + zeroize)\n");
    return 0;
}
