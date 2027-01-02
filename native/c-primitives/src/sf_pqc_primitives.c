#include "sf_pqc_primitives.h"

#include <string.h>

static const uint64_t KECCAK_RC[24] = {
    0x0000000000000001ULL, 0x0000000000008082ULL, 0x800000000000808aULL,
    0x8000000080008000ULL, 0x000000000000808bULL, 0x0000000080000001ULL,
    0x8000000080008081ULL, 0x8000000000008009ULL, 0x000000000000008aULL,
    0x0000000000000088ULL, 0x0000000080008009ULL, 0x000000008000000aULL,
    0x000000008000808bULL, 0x800000000000008bULL, 0x8000000000008089ULL,
    0x8000000000008003ULL, 0x8000000000008002ULL, 0x8000000000000080ULL,
    0x000000000000800aULL, 0x800000008000000aULL, 0x8000000080008081ULL,
    0x8000000000008080ULL, 0x0000000080000001ULL, 0x8000000080008008ULL
};

static const unsigned int KECCAK_RHO[24] = {
    1,  3,  6, 10, 15, 21, 28, 36, 45, 55,  2, 14,
    27, 41, 56,  8, 25, 43, 62, 18, 39, 61, 20, 44
};

static const unsigned int KECCAK_PI[24] = {
    10,  7, 11, 17, 18,  3,  5, 16,  8, 21, 24,  4,
    15, 23, 19, 13, 12,  2, 20, 14, 22,  9,  6,  1
};

static inline uint64_t rotl64(uint64_t x, unsigned int n) {
    return (x << n) | (x >> (64 - n));
}

static void keccak_f1600(uint64_t st[25]) {
    uint64_t bc[5];
    for (int round = 0; round < 24; round++) {
        for (int i = 0; i < 5; i++) {
            bc[i] = st[i] ^ st[i + 5] ^ st[i + 10] ^ st[i + 15] ^ st[i + 20];
        }
        for (int i = 0; i < 5; i++) {
            uint64_t t = bc[(i + 4) % 5] ^ rotl64(bc[(i + 1) % 5], 1);
            for (int j = 0; j < 25; j += 5) {
                st[j + i] ^= t;
            }
        }
        uint64_t t = st[1];
        for (int i = 0; i < 24; i++) {
            unsigned int j = KECCAK_PI[i];
            bc[0] = st[j];
            st[j] = rotl64(t, KECCAK_RHO[i]);
            t = bc[0];
        }
        for (int j = 0; j < 25; j += 5) {
            for (int i = 0; i < 5; i++) bc[i] = st[j + i];
            for (int i = 0; i < 5; i++) {
                st[j + i] ^= (~bc[(i + 1) % 5]) & bc[(i + 2) % 5];
            }
        }
        st[0] ^= KECCAK_RC[round];
    }
}

typedef struct {
    uint64_t st[25];
    uint8_t buf[136]; /* rate = 1088 bits = 136 bytes for SHA3-256 */
    size_t idx;
} sha3_ctx_t;

static void sha3_init(sha3_ctx_t *ctx) {
    memset(ctx, 0, sizeof(*ctx));
}

static void sha3_absorb_block(sha3_ctx_t *ctx, const uint8_t block[136]) {
    for (int i = 0; i < 17; i++) {
        uint64_t lane = 0;
        for (int b = 0; b < 8; b++) {
            lane |= ((uint64_t)block[i * 8 + b]) << (8 * b);
        }
        ctx->st[i] ^= lane;
    }
    keccak_f1600(ctx->st);
}

static void sha3_update(sha3_ctx_t *ctx, const uint8_t *data, size_t len) {
    size_t pos = 0;
    while (pos < len) {
        size_t take = 136 - ctx->idx;
        if (take > len - pos) take = len - pos;
        memcpy(ctx->buf + ctx->idx, data + pos, take);
        ctx->idx += take;
        pos += take;
        if (ctx->idx == 136) {
            sha3_absorb_block(ctx, ctx->buf);
            ctx->idx = 0;
        }
    }
}

static void sha3_final(sha3_ctx_t *ctx, uint8_t out[SF_SHA3_256_LEN]) {
    memset(ctx->buf + ctx->idx, 0, 136 - ctx->idx);
    ctx->buf[ctx->idx] ^= 0x06;
    ctx->buf[135] ^= 0x80;
    sha3_absorb_block(ctx, ctx->buf);
    for (int i = 0; i < 4; i++) {
        uint64_t lane = ctx->st[i];
        for (int b = 0; b < 8; b++) {
            out[i * 8 + b] = (uint8_t)((lane >> (8 * b)) & 0xFF);
        }
    }
    sf_secure_zero(ctx, sizeof(*ctx));
}

static void sha3_update_u32_be(sha3_ctx_t *ctx, uint32_t v) {
    uint8_t b[4] = {
        (uint8_t)((v >> 24) & 0xFF),
        (uint8_t)((v >> 16) & 0xFF),
        (uint8_t)((v >> 8) & 0xFF),
        (uint8_t)(v & 0xFF)
    };
    sha3_update(ctx, b, 4);
}

static void sha3_update_lp(sha3_ctx_t *ctx, const uint8_t *data, size_t len) {
    sha3_update_u32_be(ctx, (uint32_t)len);
    if (len > 0 && data != NULL) {
        sha3_update(ctx, data, len);
    }
}

int sf_ct_memcmp(const uint8_t *a, const uint8_t *b, size_t len) {
    if (!a || !b) return -1;
    volatile uint8_t diff = 0;
    for (size_t i = 0; i < len; i++) {
        diff = (uint8_t)(diff | (a[i] ^ b[i]));
    }
    return (int)diff;
}

void sf_secure_zero(void *ptr, size_t len) {
    if (!ptr || len == 0) return;
    volatile uint8_t *p = (volatile uint8_t *)ptr;
    while (len--) {
        *p++ = 0;
    }
}

int sf_sha3_256(const uint8_t *data, size_t len, uint8_t out[SF_SHA3_256_LEN]) {
    if (!out || (!data && len > 0)) return SF_ERR_INVALID_ARG;
    sha3_ctx_t ctx;
    sha3_init(&ctx);
    sha3_update(&ctx, data, len);
    sha3_final(&ctx, out);
    return SF_OK;
}

int sf_validate_alg_oid(const char *alg, const char *oid, uint32_t mode) {
    if (!alg || !oid) return SF_ERR_INVALID_ARG;
    if (mode == 1) { /* CRYPTO_MODE_HYBRID */
        if (strcmp(alg, "Ed25519+ML-DSA-65") == 0 &&
            strcmp(oid, "2.16.840.1.101.3.4.3.18") == 0) {
            return SF_OK;
        }
        if (strcmp(alg, "X25519+ML-KEM-768") == 0 &&
            strcmp(oid, "2.16.840.1.101.3.4.4.2") == 0) {
            return SF_OK;
        }
    } else if (mode == 2) { /* CRYPTO_MODE_PURE_PQC */
        if (strcmp(alg, "ML-DSA-65") == 0 &&
            strcmp(oid, "2.16.840.1.101.3.4.3.18") == 0) {
            return SF_OK;
        }
        if (strcmp(alg, "SLH-DSA-SHA2-128s") == 0 &&
            strcmp(oid, "2.16.840.1.101.3.4.3.20") == 0) {
            return SF_OK;
        }
    }
    return SF_ERR_DOWNGRADE;
}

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
    uint8_t out_digest[SF_SHA3_256_LEN]) {
    if (!alg || !oid || !out_digest) return SF_ERR_INVALID_ARG;
    sha3_ctx_t ctx;
    sha3_init(&ctx);
    const uint8_t magic[] = "SF-PQC-ENV-V3";
    sha3_update(&ctx, magic, sizeof(magic) - 1);
    sha3_update_u32_be(&ctx, version);
    sha3_update_lp(&ctx, (const uint8_t *)alg, strlen(alg));
    sha3_update_lp(&ctx, (const uint8_t *)oid, strlen(oid));
    sha3_update_u32_be(&ctx, kind);
    sha3_update_u32_be(&ctx, canonical_profile);
    sha3_update_lp(&ctx, schema_sha3_256, schema_sha3_len);
    sha3_update_lp(&ctx, auth_canonical, auth_len);
    sha3_update_lp(&ctx, context_domain, domain_len);
    sha3_update_lp(&ctx, parent_hashes, parent_hashes_len);
    sha3_update_lp(&ctx, canonical_payload, payload_len);
    sha3_final(&ctx, out_digest);
    return SF_OK;
}

int sf_hybrid_sign_portable(
    const uint8_t *key_seed,
    size_t key_seed_len,
    const uint8_t digest[SF_SHA3_256_LEN],
    uint8_t out_classical[32],
    uint8_t out_pqc[64]) {
    if (!key_seed || key_seed_len == 0 || !digest || !out_classical || !out_pqc) {
        return SF_ERR_INVALID_ARG;
    }
    sha3_ctx_t ctx;
    /* Classical tag: SHA3-256("ED25519-TAG" || key || digest) */
    sha3_init(&ctx);
    sha3_update(&ctx, (const uint8_t *)"ED25519-TAG", 11);
    sha3_update(&ctx, key_seed, key_seed_len);
    sha3_update(&ctx, digest, SF_SHA3_256_LEN);
    sha3_final(&ctx, out_classical);

    /* PQC tag part 1 & part 2 (portable CI stand-in when liboqs is not linked) */
    sha3_init(&ctx);
    sha3_update(&ctx, (const uint8_t *)"ML-DSA-65-PART1", 15);
    sha3_update(&ctx, key_seed, key_seed_len);
    sha3_update(&ctx, digest, SF_SHA3_256_LEN);
    sha3_final(&ctx, out_pqc);

    sha3_init(&ctx);
    sha3_update(&ctx, (const uint8_t *)"ML-DSA-65-PART2", 15);
    sha3_update(&ctx, key_seed, key_seed_len);
    sha3_update(&ctx, out_pqc, 32);
    sha3_update(&ctx, digest, SF_SHA3_256_LEN);
    sha3_final(&ctx, out_pqc + 32);
    return SF_OK;
}

int sf_hybrid_verify_portable(
    const uint8_t *key_seed,
    size_t key_seed_len,
    const uint8_t digest[SF_SHA3_256_LEN],
    const uint8_t *classical_sig,
    size_t classical_len,
    const uint8_t *pqc_sig,
    size_t pqc_len) {
    if (!classical_sig || classical_len != 32 || !pqc_sig || pqc_len != 64) {
        return SF_ERR_SIG_INVALID;
    }
    uint8_t exp_c[32];
    uint8_t exp_p[64];
    int rc = sf_hybrid_sign_portable(key_seed, key_seed_len, digest, exp_c, exp_p);
    if (rc != SF_OK) return rc;
    int bad = sf_ct_memcmp(exp_c, classical_sig, 32) | sf_ct_memcmp(exp_p, pqc_sig, 64);
    sf_secure_zero(exp_c, sizeof(exp_c));
    sf_secure_zero(exp_p, sizeof(exp_p));
    return bad == 0 ? SF_OK : SF_ERR_SIG_INVALID;
}

const char *sf_policy_label(int status_code) {
    switch (status_code) {
        case SF_OK:
            return "[SF-POL-000] 【校验通过】C 恒定时间内核核验正常";
        case SF_ERR_DOWNGRADE:
            return "[SF-POL-001] 【密码降级拦截】算法或 OID 不在允许的后量子/混合清单内 | 溯源: C 单一密码内核 -> 算法白名单";
        case SF_ERR_SIG_INVALID:
            return "[SF-POL-008] 【签名核验未通过】经典或后量子双签名未通过恒定时间校验 | 溯源: C 恒定时间算子 -> sf_ct_memcmp";
        default:
            return "[SF-POL-005] 【输入契约不对齐】传入底层内核的参数或长度非法 | 溯源: C 单一密码内核 -> 入参边界校验";
    }
}
