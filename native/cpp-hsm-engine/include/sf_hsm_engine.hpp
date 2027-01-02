#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

extern "C" {
#include "sf_pqc_primitives.h"
}

namespace skillflow::hsm {

class SecureKeyBuffer {
public:
    explicit SecureKeyBuffer(std::vector<uint8_t> bytes) : bytes_(std::move(bytes)) {}
    ~SecureKeyBuffer() {
        if (!bytes_.empty()) {
            sf_secure_zero(bytes_.data(), bytes_.size());
        }
    }
    SecureKeyBuffer(const SecureKeyBuffer&) = delete;
    SecureKeyBuffer& operator=(const SecureKeyBuffer&) = delete;

    const uint8_t* data() const { return bytes_.data(); }
    size_t size() const { return bytes_.size(); }

private:
    std::vector<uint8_t> bytes_;
};

struct VerifyJob {
    std::vector<uint8_t> digest;
    std::vector<uint8_t> classical_sig;
    std::vector<uint8_t> pqc_sig;
};

class HsmBatchEngine {
public:
    explicit HsmBatchEngine(std::string slot_label, std::vector<uint8_t> root_key);

    bool sign_digest(
        const uint8_t digest[SF_SHA3_256_LEN],
        std::vector<uint8_t>& out_classical,
        std::vector<uint8_t>& out_pqc) const;

    /* Verifies a batch of input envelopes across worker threads. */
    std::vector<bool> verify_batch(const std::vector<VerifyJob>& jobs, size_t threads = 4) const;

    const std::string& slot_label() const { return slot_label_; }

private:
    std::string slot_label_;
    SecureKeyBuffer key_;
};

} // namespace skillflow::hsm
