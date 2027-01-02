use serde::{Deserialize, Serialize};
use crate::PqcError;

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct PolicyTrace {
    pub policy_code: &'static str,
    pub spoken_title: &'static str,
    pub spoken_reason: String,
    pub trace_origin: &'static str,
    pub remediation: &'static str,
}

impl PqcError {
    pub fn to_policy_trace(&self) -> PolicyTrace {
        match self {
            PqcError::DowngradeRejected(alg, oid, mode) => PolicyTrace {
                policy_code: "SF-POL-001",
                spoken_title: "【密码降级拦截】",
                spoken_reason: format!("算法({alg})/OID({oid})/模式({mode})不在允许的后量子或混合清单内，禁止降级放行"),
                trace_origin: "Rust 验签核 → 信封头算法校验",
                remediation: "请切换为 Ed25519+ML-DSA-65 或 SLH-DSA-SHA2-128s 后重新签发",
            },
            PqcError::AuthExpired(exp) => PolicyTrace {
                policy_code: "SF-POL-002",
                spoken_title: "【身份凭证过期】",
                spoken_reason: format!("调用方身份令牌已于 {exp} 过期，已按超时拦截"),
                trace_origin: "Rust 验签核 → 有效期校验",
                remediation: "请向 Java PKI 重新申请短期混合证书或刷新会话令牌",
            },
            PqcError::MissingScope(scope) => PolicyTrace {
                policy_code: "SF-POL-003",
                spoken_title: "【越权操作拦截】",
                spoken_reason: format!("当前身份未获批 {scope} 权限，禁止跨权调用"),
                trace_origin: "Rust 验签核 → Scope 权限校验",
                remediation: "请联系管理员在 Java PKI 策略台补授对应 Scope 权限",
            },
            PqcError::SchemaMismatch { expected, actual } => PolicyTrace {
                policy_code: "SF-POL-005",
                spoken_title: "【输入契约不对齐】",
                spoken_reason: format!("期望契约 {expected}，实际收到 {actual}，输入结构未对齐"),
                trace_origin: "Rust 验签核 → Schema 契约对齐校验",
                remediation: "请核对工作流 InputSpec 并按统一规范化配置重新对齐",
            },
            PqcError::InvalidSignature => PolicyTrace {
                policy_code: "SF-POL-008",
                spoken_title: "【签名核验未通过】",
                spoken_reason: "经典或后量子双签名未通过恒定时间校验".into(),
                trace_origin: "Rust 验签核 → C 恒定时间算子",
                remediation: "核对发布者证书指纹是否匹配，确认密钥未损坏或轮换",
            },
            PqcError::CanonicalError(msg) => PolicyTrace {
                policy_code: "SF-POL-005",
                spoken_title: "【输入契约不对齐】",
                spoken_reason: format!("输入规范化失败：{msg}"),
                trace_origin: "Rust 验签核 → 规范化对齐引擎",
                remediation: "请检查输入 UTF-8/JSON/CSV 格式后重新入站",
            },
        }
    }
}
