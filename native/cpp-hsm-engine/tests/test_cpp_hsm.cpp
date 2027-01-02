#include "sf_hsm_engine.hpp"

#include <cassert>
#include <iostream>
#include <string>

int main() {
    std::string seed = "skillflow-hsm-slot-0-root";
    skillflow::hsm::HsmBatchEngine hsm("PKCS11-SLOT-0", std::vector<uint8_t>(seed.begin(), seed.end()));

    std::vector<skillflow::hsm::VerifyJob> jobs;
    for (int i = 0; i < 16; ++i) {
        std::string msg = "skillflow-input-batch-" + std::to_string(i);
        uint8_t d[SF_SHA3_256_LEN];
        assert(sf_sha3_256(reinterpret_cast<const uint8_t*>(msg.data()), msg.size(), d) == SF_OK);
        skillflow::hsm::VerifyJob job;
        job.digest.assign(d, d + SF_SHA3_256_LEN);
        assert(hsm.sign_digest(d, job.classical_sig, job.pqc_sig));
        if (i == 7) job.pqc_sig[0] ^= 0xFF; /* inject tamper */
        jobs.push_back(std::move(job));
    }

    auto res = hsm.verify_batch(jobs, 4);
    assert(res.size() == 16);
    for (int i = 0; i < 16; ++i) {
        if (i == 7) assert(!res[i]);
        else assert(res[i]);
    }
    std::cout << "C++ HSM Engine tests PASSED (16-job multithreaded batch verify + tamper reject)\n";
    return 0;
}
