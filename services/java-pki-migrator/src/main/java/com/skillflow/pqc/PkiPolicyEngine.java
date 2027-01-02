package com.skillflow.pqc;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Collections;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.Map;
import java.util.Set;

/**
 * Enterprise PKI Policy & Legacy SHA-256 Skill Package Upgrade Engine
 * with unified plain-language policy error naming and trace provenance.
 */
public class PkiPolicyEngine {

    public record PrincipalCert(String principalId, String certFingerprint, Set<String> allowedScopes, boolean revoked) {}

    public record UpgradeDecision(
            boolean approved,
            String policyCode,
            String spokenTitle,
            String spokenReason,
            String traceOrigin,
            String targetAlg,
            String targetOid) {}

    private final Map<String, PrincipalCert> registry = new HashMap<>();

    public void registerCert(PrincipalCert cert) {
        registry.put(cert.certFingerprint(), cert);
    }

    public boolean authorize(String certFingerprint, String requiredScope) {
        PrincipalCert cert = registry.get(certFingerprint);
        if (cert == null || cert.revoked()) return false;
        return cert.allowedScopes().contains(requiredScope);
    }

    public UpgradeDecision evaluateLegacyUpgrade(
            String certFingerprint,
            byte[] legacyManifestBytes,
            String expectedLegacySha256Hex,
            int targetMode) throws Exception {
        PrincipalCert cert = registry.get(certFingerprint);
        if (cert == null || cert.revoked()) {
            return new UpgradeDecision(
                    false, "SF-POL-010", "【未登记证书拦截】",
                    "签名所用证书指纹未在可信 PKI 名录登记或已被吊销",
                    "Java PKI 升级中台 → 证书信任锚核验", "", "");
        }
        if (!cert.allowedScopes().contains("skill:upgrade")) {
            return new UpgradeDecision(
                    false, "SF-POL-003", "【越权操作拦截】",
                    "当前身份未获批 skill:upgrade 权限，禁止跨权执行旧包升级",
                    "Java PKI 升级中台 → Scope 权限校验", "", "");
        }
        MessageDigest sha256 = MessageDigest.getInstance("SHA-256");
        String actualHex = HexFormat.of().formatHex(sha256.digest(legacyManifestBytes));
        if (!MessageDigest.isEqual(
                actualHex.getBytes(StandardCharsets.US_ASCII),
                expectedLegacySha256Hex.toLowerCase().getBytes(StandardCharsets.US_ASCII))) {
            return new UpgradeDecision(
                    false, "SF-POL-009", "【旧包防预言机拦截】",
                    "旧版清单 SHA-256 与预期不符，拒绝代签升级为后量子包",
                    "Java PKI 升级中台 → 旧包完整性前置核验", "", "");
        }
        if (targetMode == 1) {
            return new UpgradeDecision(
                    true, "SF-POL-000", "【升级核验放行】",
                    "旧版清单核验一致，批准升级为混合后量子签名信封",
                    "Java PKI 升级中台 → 混合模式签发",
                    "Ed25519+ML-DSA-65", "2.16.840.1.101.3.4.3.18");
        } else if (targetMode == 2) {
            return new UpgradeDecision(
                    true, "SF-POL-000", "【升级核验放行】",
                    "旧版清单核验一致，批准升级为纯后量子归档信封",
                    "Java PKI 升级中台 → 纯后量子模式签发",
                    "SLH-DSA-SHA2-128s", "2.16.840.1.101.3.4.3.20");
        }
        return new UpgradeDecision(
                false, "SF-POL-001", "【密码降级拦截】",
                "目标升级模式不在允许的后量子/混合清单内，禁止降级放行",
                "Java PKI 升级中台 → 算法白名单校验", "", "");
    }

    public Map<String, PrincipalCert> snapshotRegistry() {
        return Collections.unmodifiableMap(registry);
    }
}
