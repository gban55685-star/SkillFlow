# SkillFlow-PQC PostgreSQL 术语本体与溯源数据库（v3.2.0）

本目录为完全独立分隔的 **PostgreSQL 16+** 数据库工程，为 SkillFlow-PQC 的 **10 项政策报错、10 项跨语言耦合、10 项核心契约**构建原创中文/英文新名词体系与严格定义，并以有向关系图谱表（`sf_entity_relations`）与递归 CTE 视图打通“契约 → 耦合 → 报错溯源 → 可视索引日志”。

## 目录结构（按职责单分隔）

- `01_schema/`：PostgreSQL Schema、枚举类型、6 张规范化核心表与 GIN/B-Tree 索引
- `02_glossary_terms/`：30 个原创名词词典总表种子数据
- `03_couplings/`：10 项跨语言/跨层耦合定义与失效爆炸半径
- `04_contracts/`：10 项契约实体、线格式与摘要绑定规则
- `05_errors/`：10 项政策口语规范报错（`SF-POL-001`~`SF-POL-010`）与处置建议
- `06_relations/`：32 条有向相互关系边（`ENFORCES` / `TRIGGERS` / `MITIGATES` / `PROPAGATES_TO` 等）
- `07_views_and_queries/`：宽表溯源视图、耦合风险矩阵视图与递归影响半径查询
- `08_scripts/`：`docker-compose.postgres.yml`、`init_postgres.sh` 与离线外键完整性校验器

## 快速启动 PostgreSQL

```bash
docker compose -f 08_scripts/docker-compose.postgres.yml up -d
# 或导入到已有 PostgreSQL 实例：
bash 08_scripts/init_postgres.sh postgresql://user:pass@localhost:5432/skillflow_pqc
```

## 新名词速查表（30 项）

| 编号 | 新名词 | 英文名 | 类别 | 归属层 |
| :--- | :--- | :--- | :--- | :--- |
| `SF-TERM-ERR-01` | **降格僭越** | Cipher-Downgrade Breach | `ERROR` | C / Rust |
| `SF-TERM-ERR-02` | **凭据逾契** | Credential Expiry Fault | `ERROR` | Go / Rust |
| `SF-TERM-ERR-03` | **越界擅权** | Scope Transgression | `ERROR` | Go / Java / Python |
| `SF-TERM-ERR-04` | **旧迹复演** | Nonce Replay Anomaly | `ERROR` | Go / Python |
| `SF-TERM-ERR-05` | **形制失谐** | Schema Alignment Drift | `ERROR` | Rust |
| `SF-TERM-ERR-06` | **血脉断链** | Lineage Chain Break | `ERROR` | Python / Rust |
| `SF-TERM-ERR-07` | **载荷蚀变** | Payload/Script Tamper | `ERROR` | C / Rust |
| `SF-TERM-ERR-08` | **双签失验** | Hybrid Signature Failure | `ERROR` | C / C++ HSM |
| `SF-TERM-ERR-09` | **伪旧诱签** | Legacy Oracle Trap | `ERROR` | Java PKI |
| `SF-TERM-ERR-10` | **无籍孤证** | Untrusted Anchor Reject | `ERROR` | Java PKI / Python |
| `SF-TERM-CPL-01` | **恒时零化桥** | ConstTime-Zeroize FFI Bridge | `COUPLING` | Rust <-> C |
| `SF-TERM-CPL-02` | **硬钥批验桥** | HSM-Batch FFM/FFI Bridge | `COUPLING` | Java/Rust <-> C++ |
| `SF-TERM-CPL-03` | **规整直通桥** | PyO3 Canonical Bridge | `COUPLING` | Python <-> Rust |
| `SF-TERM-CPL-04` | **抗量门户桥** | PQ-TLS mTLS Ingress Bridge | `COUPLING` | Vue/TS/CLI <-> Go |
| `SF-TERM-CPL-05` | **权证核验桥** | Gateway-PKI AuthZ Bridge | `COUPLING` | Go <-> Java |
| `SF-TERM-CPL-06` | **大帧验签桥** | WideFrame gRPC Bridge | `COUPLING` | Go <-> Rust |
| `SF-TERM-CPL-07` | **短码寻址桥** | QR Content-Addressed Bridge | `COUPLING` | QR/Link <-> Go |
| `SF-TERM-CPL-08` | **沙盒验签桥** | Browser-Wasm Verify Bridge | `COUPLING` | Rust Wasm <-> Vue/TS |
| `SF-TERM-CPL-09` | **血缘父链耦** | Parent-Hash Lineage Coupling | `COUPLING` | Pipeline Cross-Stage |
| `SF-TERM-CPL-10` | **契约模版耦** | InputSpec-Workflow Coupling | `COUPLING` | Input <-> Workflow |
| `SF-TERM-CTR-01` | **量敏封缄** | PqcEnvelope | `CONTRACT` | Protobuf / All 8 |
| `SF-TERM-CTR-02` | **主权鉴贴** | CallerAuth | `CONTRACT` | Go / Java / Rust |
| `SF-TERM-CTR-03` | **同规尺规** | CanonicalProfile | `CONTRACT` | Rust / All 8 |
| `SF-TERM-CTR-04` | **域隔封印** | ContextDomain | `CONTRACT` | C / Rust |
| `SF-TERM-CTR-05` | **树根契印** | MerklePackageTree | `CONTRACT` | Rust / Python |
| `SF-TERM-CTR-06` | **缩址玄码** | QrShortLinkToken | `CONTRACT` | Go / Vue / TS |
| `SF-TERM-CTR-07` | **黄金校准集** | GoldenAlignmentVectors | `CONTRACT` | CI / All 8 |
| `SF-TERM-CTR-08` | **密产清单** | CbomManifest | `CONTRACT` | Python / Vue |
| `SF-TERM-CTR-09` | **可视溯源引** | VisualIndexLog | `CONTRACT` | Python / Vue / Postgres |
| `SF-TERM-CTR-10` | **政策口语典** | PolicySpokenCatalog | `CONTRACT` | All 8 / Postgres |
