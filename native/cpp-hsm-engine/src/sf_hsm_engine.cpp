#include "sf_hsm_engine.hpp"

#include <algorithm>
#include <thread>

namespace skillflow::hsm {

HsmBatchEngine::HsmBatchEngine(std::string slot_label, std::vector<uint8_t> root_key)
    : slot_label_(std::move(slot_label)), key_(std::move(root_key)) {}

bool HsmBatchEngine::sign_digest(
    const uint8_t digest[SF_SHA3_256_LEN],
    std::vector<uint8_t>& out_classical,
    std::vector<uint8_t>& out_pqc) const {
    out_classical.resize(32);
    out_pqc.resize(64);
    return sf_hybrid_sign_portable(
               key_.data(), key_.size(), digest, out_classical.data(), out_pqc.data()) == SF_OK;
}

std::vector<bool> HsmBatchEngine::verify_batch(const std::vector<VerifyJob>& jobs, size_t threads) const {
    std::vector<uint8_t> raw_results(jobs.size(), 0);
    if (jobs.empty()) return {};

    size_t worker_count = std::max<size_t>(1, std::min(threads, jobs.size()));
    std::vector<std::thread> pool;
    pool.reserve(worker_count);

    for (size_t t = 0; t < worker_count; ++t) {
        pool.emplace_back([&, t]() {
            for (size_t i = t; i < jobs.size(); i += worker_count) {
                const auto& j = jobs[i];
                if (j.digest.size() != SF_SHA3_256_LEN) continue;
                int rc = sf_hybrid_verify_portable(
                    key_.data(), key_.size(), j.digest.data(),
                    j.classical_sig.data(), j.classical_sig.size(),
                    j.pqc_sig.data(), j.pqc_sig.size());
                raw_results[i] = (rc == SF_OK) ? 1 : 0;
            }
        });
    }
    for (auto& th : pool) th.join();

    std::vector<bool> results(jobs.size());
    for (size_t i = 0; i < jobs.size(); ++i) results[i] = (raw_results[i] == 1);
    return results;
}

} // namespace skillflow::hsm
