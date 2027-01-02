# SkillFlow-PQC 报错分析与可视索引日志排查帮助手册（v3.2）

本手册用于配合 **SkillFlow-PQC** 的可视索引日志（`SF-IDX-xxxx`）、政策口语错误码（`SF-POL-001`~`SF-POL-010`）及 PostgreSQL 术语溯源库，帮助开发者、运维与审计人员在数秒内定位拦截根因并完成处置。

## 1. 如何读懂一条可视索引日志

终端输出与 `build/audit_index.jsonl`、PostgreSQL `sf_pqc.sf_visual_audit_logs` 采用同一套字段结构：

```text
[SF-IDX-0009] [BLOCK] [VERIFY ] 主体=publisher | 契约=skillflow.pkg.v3 | 算法=Ed25519+ML-DSA-65 | 信封=28f9a08d690b ← ab53ec707469
    └─ SF-POL-007 【内容或脚本篡改拦截】 规范化摘要与签名信封不符，数据文件或 scripts/ 已被改动
       溯源: C/Rust 密码内核 → 规范化摘要与 Merkle 树校验 | 处置: 立即中止执行并排查包来源，禁止运行未重签的脚本
```

| 字段位置 | 示例 | 含义与排查作用 |
| :--- | :--- | :--- |
| 索引号 | `SF-IDX-0009` | 全局递增索引，可在 Vue 控制台、`audit_index.jsonl` 或数据库主键中秒级精确定位 |
| 判定徽章 | `PASS` / `BLOCK` | 放行或熔断拦截；`BLOCK` 行下方必附带政策码、口语标题、溯源与处置 |
| 执行阶段 | `INGRESS` / `ALIGN` / `VERIFY` / `EXEC` / `UPGRADE` | 锁定出错处于入站签封、规范化对齐、核心验签、脚本执行还是旧包升级阶段 |
| 血缘父链 | `28f9a08d690b ← ab53ec707469` | 当前信封摘要前 12 位及其上游父信封前缀，用于向上反查原始数据来源 |
| 政策溯源 | `SF-POL-007 【内容或脚本篡改拦截】` | 统一跨 8 语言的政策口语错误命名，直接指向具体失效耦合桥与修复动作 |

## 2. 十大政策报错、新名词与溯源速查表

| 政策码 | 新名词（中 / 英） | 级别 | 政策口语标题 | 触发耦合桥 | 精准溯源位置 | 处置动作 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `SF-POL-001` | **降格僭越** (Cipher-Downgrade Breach) | `CRITICAL` | 【密码降级拦截】 | 恒时零化桥 | C/Rust 单一密码内核 → 算法白名单 | 切换为 `Ed25519+ML-DSA-65` 或 `SLH-DSA-SHA2-128s` 后重签 |
| `SF-POL-002` | **凭据逾契** (Credential Expiry Fault) | `HIGH` | 【身份凭证过期】 | 抗量门户桥 | Go 鉴权网关 / Rust 验签核 → 有效期校验 | 向 Java PKI 刷新短期混合证书或重新签发会话令牌 |
| `SF-POL-003` | **越界擅权** (Scope Transgression) | `HIGH` | 【越权操作拦截】 | 权证核验桥 | Go / Java PKI / Python 门禁 → Scope 校验 | 在 Java PKI 策略台核实角色并补授所需 Scope（如 `script:exec`） |
| `SF-POL-004` | **旧迹复演** (Nonce Replay Anomaly) | `HIGH` | 【重放攻击拦截】 | 抗量门户桥 | Go 网关 / Python 门禁 → Nonce 滑窗去重 | 重新生成 16 字节随机 Nonce 并重新签名提交，排查客户端重试逻辑 |
| `SF-POL-005` | **形制失谐** (Schema Alignment Drift) | `MEDIUM` | 【输入契约不对齐】 | 契约模版耦 | Rust 验签核 → Schema 与规范化对齐校验 | 核对目标 `workflow.json` 的 `InputSpec`，跑黄金测试集检查 BOM/CRLF/键序 |
| `SF-POL-006` | **血脉断链** (Lineage Chain Break) | `HIGH` | 【血缘父链断裂】 | 血缘父链耦 | Python 编排层 / Rust 验签核 → 父哈希链校验 | 先对上游原始输入做入站签封，并将上游摘要写入 `parent_envelope_hashes` |
| `SF-POL-007` | **载荷蚀变** (Payload/Script Tamper) | `CRITICAL` | 【内容或脚本篡改拦截】 | 规整直通桥 | C/Rust 内核 → 规范化摘要与 Merkle 树校验 | 立即中止执行，用 `git diff` 或 ZIP 树比对定位被改动的数据或 `scripts/` |
| `SF-POL-008` | **双签失验** (Hybrid Signature Failure) | `CRITICAL` | 【签名核验未通过】 | 恒时零化桥 / 硬钥批验桥 | C `sf_ct_memcmp` / C++ HSM 批量验签 | 核对发布者证书指纹与 HSM 槽位密钥是否一致或发生轮换 |
| `SF-POL-009` | **伪旧诱签** (Legacy Oracle Trap) | `CRITICAL` | 【旧包防预言机拦截】 | 硬钥批验桥 | Java PKI 升级中台 → 旧包 SHA-256 前置核验 | 拒绝升级，核查旧版 `manifest.json` 原始来源与历史摘要凭据 |
| `SF-POL-010` | **无籍孤证** (Untrusted Anchor Reject) | `HIGH` | 【未登记证书拦截】 | 权证核验桥 | Java PKI / Python 门禁 → 信任锚核验 | 在 Java PKI 登记有效混合证书并同步信任锚至网关与本地门禁 |

## 3. 高频场景排查剧本

### 场景 A：自动化 `watch` 跑 CSV 清洗时报 `SF-POL-005` 或 `SF-POL-007`

1. 先按索引号在 `build/audit_index.jsonl` 中过滤对应记录，确认 `stage` 是 `ALIGN` 还是 `VERIFY`。
2. 若为 `SF-POL-005`（**形制失谐**）：检查 CSV 表头列序是否与 `workflow.json` 的 `InputSpec` 一致，确认调用方使用的是 `CANONICAL_UTF8_LF_CSV`（去 BOM、CRLF 转 LF）。
3. 若为 `SF-POL-007`（**载荷蚀变**）：检查落盘后是否有外部编辑器改写了文件，或运行 `node packages/ts-pqc-sdk/tests/sdk_alignment.test.mjs` 与 `python3 python_automation/tests/test_end_to_end.py` 校验黄金向量。

### 场景 B：受控 `scripts/` 执行被拦截（`SF-POL-003` / `SF-POL-007`）

1. 若报 `SF-POL-003`（**越界擅权**）：确认调用方不是仅具备 `data:ingest` 的普通采集 Agent，执行脚本必须持有 `script:exec` 权限证书。
2. 若报 `SF-POL-007`（**载荷蚀变**）：说明 ZIP 内 `manifest.json`、`workflow.json` 或 `scripts/` 中至少有一个文件在签发后被修改，严禁绕过门禁手动执行，必须由发布者审计后重新走混合签名流程。

### 场景 C：使用 PostgreSQL 溯源库反查影响半径

```sql
-- 1. 按政策码查完整口语溯源、触发耦合与化解契约
SELECT * FROM sf_pqc.v_error_full_provenance WHERE policy_code = 'SF-POL-007';

-- 2. 按可视索引号反查某次拦截并关联政策辞典
SELECT l.index_id, l.stage, l.principal_id, l.envelope_hash_prefix,
       e.spoken_title, e.trace_origin, e.remediation
FROM sf_pqc.sf_visual_audit_logs l
JOIN sf_pqc.sf_policy_errors e ON e.policy_code = l.policy_code
WHERE l.index_id = 'SF-IDX-0009';
```

## 4. 报错溯源思维导图（Mermaid 版）

```mermaid
mindmap
  root(("SkillFlow-PQC 报错分析与日志溯源"))
    ("1. 可视索引日志 SF-IDX")
      ("阶段标识：INGRESS / ALIGN / VERIFY / EXEC / UPGRADE")
      ("状态徽章：PASS 放行 / BLOCK 熔断")
      ("血缘父链：当前信封 ← 上游父信封")
      ("检索入口：终端 / audit_index.jsonl / Vue 控制台 / Postgres")
    ("2. 身份与权限类拦截")
      ("SF-POL-002 凭据逾契：令牌过期 → 刷新 Java PKI 短期证书")
      ("SF-POL-003 越界擅权：缺失 Scope → 核实并补授权限")
      ("SF-POL-004 旧迹复演：Nonce 重复 → 重新生成 16B 随机数")
      ("SF-POL-010 无籍孤证：证书未登记/吊销 → 同步 PKI 信任锚")
    ("3. 契约与血缘对齐类拦截")
      ("SF-POL-005 形制失谐：Schema/编码漂移 → 对齐 InputSpec 与同规尺规")
      ("SF-POL-006 血脉断链：缺父信封哈希 → 补齐上游入站签封")
    ("4. 密码与完整性类拦截")
      ("SF-POL-001 降格僭越：非法算法/OID → 切换混合/纯 PQC 套件")
      ("SF-POL-007 载荷蚀变：数据或 scripts/ 篡改 → 立即中止并比对 Merkle 树")
      ("SF-POL-008 双签失验：Ed25519/ML-DSA 失配 → 核查 HSM 密钥与指纹")
      ("SF-POL-009 伪旧诱签：旧版 SHA-256 不符 → 拒绝代签防预言机")
```
