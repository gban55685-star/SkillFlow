package com.skillflow.pqc;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.Set;

public class PkiPolicySelfTest {
    public static void main(String[] args) throws Exception {
        PkiPolicyEngine engine = new PkiPolicyEngine();
        engine.registerCert(new PkiPolicyEngine.PrincipalCert(
                "release-bot@skillflow", "fp-hybrid-001", Set.of("skill:publish", "skill:upgrade"), false));
        engine.registerCert(new PkiPolicyEngine.PrincipalCert(
                "watch-agent@edge", "fp-watch-002", Set.of("data:ingest"), false));

        byte[] legacyManifest = "{\"name\":\"meeting-actions\",\"version\":\"2.2.0\"}".getBytes(StandardCharsets.UTF_8);
        String legacyHash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(legacyManifest));

        var ok = engine.evaluateLegacyUpgrade("fp-hybrid-001", legacyManifest, legacyHash, 1);
        if (!ok.approved() || !"SF-POL-000".equals(ok.policyCode())) {
            throw new AssertionError("Expected hybrid upgrade approval");
        }
        var tampered = engine.evaluateLegacyUpgrade("fp-hybrid-001", legacyManifest, "00".repeat(32), 1);
        if (tampered.approved() || !"SF-POL-009".equals(tampered.policyCode()) || !tampered.spokenTitle().contains("旧包防预言机拦截")) {
            throw new AssertionError("Expected SF-POL-009 policy error on tampered legacy hash");
        }
        var unauth = engine.evaluateLegacyUpgrade("fp-watch-002", legacyManifest, legacyHash, 1);
        if (unauth.approved() || !"SF-POL-003".equals(unauth.policyCode()) || !unauth.spokenTitle().contains("越权操作拦截")) {
            throw new AssertionError("Expected SF-POL-003 policy error for watch-agent");
        }
        System.out.println("Java PKI & Migrator tests PASSED (SF-POL-000 / SF-POL-003 / SF-POL-009 policy provenance)");
    }
}
