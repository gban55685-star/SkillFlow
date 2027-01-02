#ifndef SF_PQC_PRIMITIVES_H
#define SF_PQC_PRIMITIVES_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define SF_SHA3_256_LEN 32
#define SF_OK 0
#define SF_ERR_INVALID_ARG -1
#define SF_ERR_DOWNGRADE -2
#define SF_ERR_SIG_INVALID -3

/* Constant-time comparison: returns 0 if equal, non-zero otherwise. */
int sf_ct_memcmp(const uint8_t *a, const uint8_t *b, size_t len);

/* Explicit zeroization immune to dead-store elimination. */
void sf_secure_zero(void *ptr, size_t len);

/* FIPS 202 SHA3-256 (Keccak-f[1600], 0x06 domain suffix). */
int sf_sha3_256(const uint8_t *data, size_t len, uint8_t out[SF_SHA3_256_LEN]);

/* Validate algorithm + OID + mode against strict anti-downgrade allowlist. */
int sf_validate_alg_oid(const char *alg, const char *oid, uint32_t mode);

/*
 * Length-prefixed canonical envelope digest binding:
 * SHA3-256(version || alg || oid || kind || canonical_profile ||
 *          schema_sha3_256 || auth_canonical || context_domain ||
 *          parent_hashes_concat || canonical_payload)
 */
int sf_build_envelope_digest(
    uint32_t version,
    const char *alg,
    const char *oid,
    uint32_t kind,
    uint32_t canonical_profile,
    const uint8_t *schema_sha3_256,
    size_t schema_sha3_len,
    const uint8_t *auth_canonical,
    size_t auth_len,
    const uint8_t *context_domain,
    size_t domain_len,
    const uint8_t *parent_hashes,
    size_t parent_hashes_len,
    const uint8_t *canonical_payload,
    size_t payload_len,
    uint8_t out_digest[SF_SHA3_256_LEN]);

/*
 * Hybrid signature verification hook.
 * When compiled with -DSF_USE_LIBOQS / -DSF_USE_OPENSSL35, delegates directly
 * to liboqs ML-DSA-65 / SLH-DSA + OpenSSL Ed25519.
 * In portable self-test mode, verifies deterministic keyed SHA3-256MAC artifacts
 * using constant-time comparison so the full 8-language pipeline can be CI-tested.
 */
int sf_hybrid_sign_portable(
    const uint8_t *key_seed,
    size_t key_seed_len,
    const uint8_t digest[SF_SHA3_256_LEN],
    uint8_t out_classical[32],
    uint8_t out_pqc[64]);

int sf_hybrid_verify_portable(
    const uint8_t *key_seed,
    size_t key_seed_len,
    const uint8_t digest[SF_SHA3_256_LEN],
    const uint8_t *classical_sig,
    size_t classical_len,
    const uint8_t *pqc_sig,
    size_t pqc_len);

/* Return unified plain-language policy code & provenance label for C status codes. */
const char *sf_policy_label(int status_code);

#ifdef __cplusplus
}
#endif

#endif /* SF_PQC_PRIMITIVES_H */
