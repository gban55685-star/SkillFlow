"""Visual Indexed Logger & Plain-Language Policy Error Provenance Registry."""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, List, Optional


@dataclass(frozen=True)
class PolicyTrace:
    policy_code: str
    spoken_title: str
    spoken_reason: str
    trace_origin: str
    remediation: str


POLICY_MAP: Dict[str, PolicyTrace] = {
    "downgrade_rejected": PolicyTrace(
        "SF-POL-001",
        "【密码降级拦截】",
        "算法或 OID 不在允许的后量子/混合清单内，禁止降级放行",
        "C/Rust 单一密码内核 → 信封头算法校验",
        "请切换为 Ed25519+ML-DSA-65 或 SLH-DSA-SHA2-128s 后重新签发",
    ),
    "auth_expired": PolicyTrace(
        "SF-POL-002",
        "【身份凭证过期】",
        "调用方身份令牌已超过有效期，已按超时拦截",
        "Go 鉴权网关 / Rust 验签核 → 有效期校验",
        "请向 Java PKI 重新申请短期混合证书或刷新会话令牌",
    ),
    "missing_scope": PolicyTrace(
        "SF-POL-003",
        "【越权操作拦截】",
        "当前身份未获批该操作权限，禁止跨权调用",
        "Go 网关 / Java PKI / Python 门禁 → Scope 权限校验",
        "请联系管理员在 Java PKI 策略台补授对应 Scope 权限",
    ),
    "nonce_replayed": PolicyTrace(
        "SF-POL-004",
        "【重放攻击拦截】",
        "检测到重复使用的防重放 Nonce，疑似旧请求回放",
        "Go 鉴权网关 / Python 入站门禁 → Nonce 滑窗去重",
        "请重新生成 16 字节随机 Nonce 并重新签名提交",
    ),
    "schema_id_mismatch": PolicyTrace(
        "SF-POL-005",
        "【输入契约不对齐】",
        "提交数据的 Schema 标识与目标工作流声明不一致",
        "Rust 验签核 → Schema 契约对齐校验",
        "请核对工作流 InputSpec 并按统一规范化配置重新对齐",
    ),
    "schema_hash_mismatch": PolicyTrace(
        "SF-POL-005",
        "【输入契约不对齐】",
        "提交数据的 Schema 摘要与目标工作流声明不一致",
        "Rust 验签核 → Schema 摘要对齐校验",
        "请同步最新工作流 Schema 定义后重新签封输入",
    ),
    "parent_chain_broken": PolicyTrace(
        "SF-POL-006",
        "【血缘父链断裂】",
        "当前输入缺少合法的上游父信封哈希，无法溯源可信来源",
        "Python 编排层 / Rust 验签核 → 父哈希链校验",
        "请先完成上游输入的入站签封并将父哈希写入信封",
    ),
    "payload_or_header_tampered": PolicyTrace(
        "SF-POL-007",
        "【内容或脚本篡改拦截】",
        "规范化摘要与签名信封不符，数据文件或 scripts/ 已被改动",
        "C/Rust 密码内核 → 规范化摘要与 Merkle 树校验",
        "立即中止执行并排查包来源，禁止运行未重签的脚本",
    ),
    "signature_invalid": PolicyTrace(
        "SF-POL-008",
        "【签名核验未通过】",
        "经典或后量子双签名未通过恒定时间校验",
        "C 恒定时间算子 / C++ HSM 批量验签",
        "核对发布者证书指纹是否匹配，确认密钥未损坏或轮换",
    ),
    "untrusted_cert": PolicyTrace(
        "SF-POL-010",
        "【未登记证书拦截】",
        "签名所用证书指纹未在可信 PKI 名录登记或已被吊销",
        "Java PKI / Python 门禁 → 证书信任锚核验",
        "请先在 Java PKI 登记有效混合证书并同步信任锚",
    ),
}


def resolve_policy_trace(reason_key: str, detail: str = "") -> PolicyTrace:
    base_key = reason_key.split(":", 1)[0]
    base = POLICY_MAP.get(base_key)
    if base is None:
        return PolicyTrace(
            "SF-POL-999",
            "【未知策略拦截】",
            f"触发未归类策略拦截：{reason_key}",
            "SkillFlow 全局门禁",
            "请查看完整索引日志排查上下文",
        )
    if detail:
        return PolicyTrace(
            base.policy_code,
            base.spoken_title,
            f"{base.spoken_reason}（{detail}）",
            base.trace_origin,
            base.remediation,
        )
    return base


@dataclass
class VisualIndexLogEntry:
    index_id: str
    trace_id: str
    timestamp_unix: int
    stage: str
    outcome: str
    principal_id: str
    schema_id: str
    alg: str
    envelope_hash_prefix: str
    parent_hash_prefixes: List[str]
    policy_trace: Optional[PolicyTrace] = None

    def format_visual_line(self) -> str:
        badge = "PASS " if self.outcome == "PASS" else "BLOCK"
        chain = f" ← {','.join(self.parent_hash_prefixes)}" if self.parent_hash_prefixes else ""
        head = (
            f"[{self.index_id}] [{badge}] [{self.stage:<7}] "
            f"主体={self.principal_id} | 契约={self.schema_id} | 算法={self.alg} | "
            f"信封={self.envelope_hash_prefix}{chain}"
        )
        if self.policy_trace is None:
            return f"{head} | [SF-POL-000] 【校验放行】"
        pt = self.policy_trace
        return (
            f"{head}\n"
            f"    └─ {pt.policy_code} {pt.spoken_title} {pt.spoken_reason}\n"
            f"       溯源: {pt.trace_origin} | 处置: {pt.remediation}"
        )


class VisualAuditLogger:
    """In-memory + JSONL visual indexed logger for SkillFlow-PQC."""

    def __init__(self, trace_id: str = "trace-default", jsonl_path: Optional[Path] = None) -> None:
        self.trace_id = trace_id
        self.jsonl_path = jsonl_path
        self._seq = 0
        self.entries: List[VisualIndexLogEntry] = []

    def record(
        self,
        *,
        stage: str,
        outcome: str,
        principal_id: str,
        schema_id: str,
        alg: str,
        envelope_hash_hex: str,
        parent_hashes_hex: Optional[List[str]] = None,
        policy_trace: Optional[PolicyTrace] = None,
        now_unix: Optional[int] = None,
    ) -> VisualIndexLogEntry:
        self._seq += 1
        entry = VisualIndexLogEntry(
            index_id=f"SF-IDX-{self._seq:04d}",
            trace_id=self.trace_id,
            timestamp_unix=now_unix if now_unix is not None else int(time.time()),
            stage=stage,
            outcome=outcome,
            principal_id=principal_id,
            schema_id=schema_id,
            alg=alg,
            envelope_hash_prefix=envelope_hash_hex[:12],
            parent_hash_prefixes=[h[:12] for h in (parent_hashes_hex or [])],
            policy_trace=policy_trace,
        )
        self.entries.append(entry)
        if self.jsonl_path is not None:
            self.jsonl_path.parent.mkdir(parents=True, exist_ok=True)
            with self.jsonl_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(asdict(entry), ensure_ascii=False) + "\n")
        return entry

    def render_index_view(self) -> str:
        return "\n".join(e.format_visual_line() for e in self.entries)

    def find_by_policy_code(self, code: str) -> List[VisualIndexLogEntry]:
        return [e for e in self.entries if e.policy_trace and e.policy_trace.policy_code == code]
