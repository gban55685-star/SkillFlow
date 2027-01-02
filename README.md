# SkillFlow 2.2.0

[中文](README.zh-CN.md) | [English](README.en.md)

SkillFlow 用来编排可独立交付的 AI 技能工作流。2.2.0 在原有可视化编辑器之上，增加了 **SkillFlow-Auto**：用 Rust 清洗外部业务数据，再用 Python 组装 Prompt。

SkillFlow builds portable AI skill workflows. Version 2.2.0 keeps the visual editor and adds **SkillFlow-Auto**: a Rust cleaner for external business data, plus a Python layer that assembles Prompts.

## 中文

### 可视化编辑器

把原 Skill 的完整 ZIP 导入，连接节点和判断分支，再导出**独立工作流 ZIP**。导出包会保留所需脚本、模板与参考文件，不依赖本机链接或原来的对话。

- **网页版 / 本地 HTML**：打开 `ui.html` 或 GitHub Pages 入口 `docs/index.html`，点「试用示例工作流」，也可导入自己的完整 Skill ZIP。网页模式不需要启动 Rust 服务。关闭前先导出 ZIP。编辑器不会自动执行导入的脚本。
- **Windows 桌面版**：解压 Release 附件后运行 `SkillFlow.exe`。编辑器由本机回环服务提供并自动保存。升级前先退出旧版并备份数据。该二进制未签名；若环境不允许运行，可改用随包 HTML 版。
- **交给另一个 AI**：能读取附件时使用完整 ZIP，从顶层 `SKILL.md` 开始；只能聊天时使用其中的 `PROMPT.txt`。原 Skill 要求只输出 JSON、CSV 或固定模板时，最终输出不得附加说明。
- **恢复旧工作流**：2.0 系列完整 ZIP 可重新导入、导出。若旧版只保留了 `SKILL.md`，请重新导入源 Skill ZIP。

### SkillFlow-Auto

SkillFlow-Auto 提供命令行工具和 Windows / Ubuntu 桌面应用，只做 Prompt 组装，不绑定外部 LLM API。

- **Rust 清洗与校验**：`src/data_cleaner.rs` 处理 CSV、`.log`、`.md` / `.txt`；`src/data_engine.rs` 做 SHA-256、`manifest.json` 与 `workflow.json` 校验。
- **双模式桥接**：优先加载 PyO3 扩展 `rust_pyext/`；否则调用 `skillflow-engine`。尚未编译 Rust 时，Python 会使用同结构的回退实现。
- **受控脚本**：先通过清单 SHA-256 校验，再在超时子进程中执行包内 `scripts/`，并把清洗结果与脚本输出写入 `.prompt.md`。
- **批量与监听**：`batch` 处理目录，`watch` 在新文件落盘后自动清洗并组装 Prompt。

Windows x64：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\bootstrap_windows.ps1 -Bridge both -BundleExe
```

Ubuntu / Linux x64：

```bash
bash scripts/bootstrap_ubuntu.sh --bridge both --bundle-exe
```

常用命令：

```bash
skillflow-auto env-check
skillflow-auto desktop
skillflow-auto clean ./data/orders.csv --redact-pii
skillflow-auto run examples/meeting-actions.zip --input-file ./data/notes.md --output-dir ./out
skillflow-auto batch examples/strict-json.zip --input-dir ./inbox --output-dir ./outbox --redact-pii --min-level WARN
skillflow-auto watch examples/meeting-actions.zip --input-dir ./inbox --output-dir ./outbox --interval 2
```

完整中文说明见 [README.zh-CN.md](README.zh-CN.md)。

## English

### Visual editor

Import a complete Skill ZIP, connect nodes and decision branches, then export a **standalone workflow ZIP**. The exported package keeps the required scripts, templates, and reference files, and does not depend on local links or the original conversation.

- **Web / local HTML**: Open `ui.html` or the GitHub Pages entry `docs/index.html`, then click the sample-workflow action, or import your own complete Skill ZIP. Web mode does not need the Rust service. Export a ZIP before closing the page. The editor does not execute imported scripts.
- **Windows desktop**: Unzip the Release asset and run `SkillFlow.exe`. The editor is served on the local loopback interface and saves automatically. Quit the old build and back up data before upgrading. The binary is unsigned; if the environment blocks it, use the bundled HTML editor.
- **Hand-off to another AI**: If the target AI can read attachments, give it the complete ZIP and start from the top-level `SKILL.md`. If it can only chat, use `PROMPT.txt`. When the original Skill requires JSON, CSV, or a fixed template only, the final output must not add extra commentary.
- **Restore older workflows**: Complete 2.0-series ZIPs can be imported and exported again. If an older export kept only `SKILL.md`, re-import the source Skill ZIP.

### SkillFlow-Auto

SkillFlow-Auto ships as a CLI and as Windows / Ubuntu desktop apps. It assembles Prompts only and does not bind to an external LLM API.

- **Rust cleaning and validation**: `src/data_cleaner.rs` handles CSV, `.log`, and `.md` / `.txt`. `src/data_engine.rs` checks SHA-256, `manifest.json`, and `workflow.json`.
- **Dual bridge**: Prefer the PyO3 extension in `rust_pyext/`; otherwise call `skillflow-engine`. If Rust is not compiled yet, Python uses a schema-identical fallback.
- **Controlled scripts**: After manifest SHA-256 checks, package `scripts/` run in a timed subprocess. Cleaned data and script output are written into `.prompt.md`.
- **Batch and watch**: `batch` processes a directory; `watch` cleans new files and assembles Prompts as they arrive.

Windows x64:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\bootstrap_windows.ps1 -Bridge both -BundleExe
```

Ubuntu / Linux x64:

```bash
bash scripts/bootstrap_ubuntu.sh --bridge both --bundle-exe
```

Common commands:

```bash
skillflow-auto env-check
skillflow-auto desktop
skillflow-auto clean ./data/orders.csv --redact-pii
skillflow-auto run examples/meeting-actions.zip --input-file ./data/notes.md --output-dir ./out
skillflow-auto batch examples/strict-json.zip --input-dir ./inbox --output-dir ./outbox --redact-pii --min-level WARN
skillflow-auto watch examples/meeting-actions.zip --input-dir ./inbox --output-dir ./outbox --interval 2
```

Full English documentation: [README.en.md](README.en.md).

## 源码与验证 / Source and checks

| 路径 / Path | 内容 / Contents |
| --- | --- |
| `ui.html` | 编辑器共用界面 / Shared editor UI |
| `src/` | Rust 本机服务、数据清洗与校验 / Local Rust service, cleaning, and validation |
| `src/bin/skillflow-engine.rs` | 供 Python 调用的 JSON IPC 引擎 / JSON IPC engine used by Python |
| `python_automation/` | SkillFlow-Auto Python 包 / SkillFlow-Auto Python package |
| `rust_pyext/` | PyO3 原生扩展 / Native PyO3 extension |
| `scripts/` | 引导安装、构建与打包 / Bootstrap, build, and packaging |
| `tests/` | Python 自动化测试 / Python automation tests |
| `docs/index.html` | GitHub Pages 静态入口，与 `ui.html` 相同 / Pages entry, identical to `ui.html` |
| `examples/` | 可导入并脱离原编辑器使用的示例 / Importable standalone examples |
| `THIRD_PARTY_NOTICES.md` | 第三方许可索引 / Third-party license index |
| `PUBLISHING.md` | 发布方式与清单 / Publishing checklist |
| `CHANGELOG.md` | 中英变更记录 / Bilingual changelog |

编辑器 crate 以 Rust 1.100.1 验证：

The editor crate is verified with Rust 1.100.1:

```text
cargo build --release --locked
cargo test --locked
```

Python 自动化测试：

Python automation tests:

```text
python -m pip install -e python_automation
python -m unittest discover -s tests -v
```

Windows 本机编译需对应 Rust 链接工具链。CI 做 Rust 构建、Python 测试及静态文件校验，不会自动发布 Pages、生成 Release 或推送文件。

A matching Rust linker toolchain is required for local Windows builds. CI builds Rust, runs the Python tests, and checks static files. It does not publish Pages, create Releases, or push files.

## 许可与发布状态 / License and release status

项目采用 [MIT](LICENSE)，版权署名：Copyright (c) 2026 ban gg。  
第三方许可独立保留，见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

This project is licensed under [MIT](LICENSE). Copyright (c) 2026 ban gg.  
Third-party licenses remain separate; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

已在 Windows 10 LTSC x64 的隔离数据目录运行并验证桌面启动及工作流基本流程。未测试所有 Windows 版本。可执行文件尚未作公开可信签名，Windows 下载件维持预发布。  
不要将实际工作流数据、附件、密钥或本机缓存提交到公开仓库。

Desktop startup and the basic workflow were verified on Windows 10 LTSC x64 with an isolated data directory. Not every Windows version has been tested. The executables are not publicly trusted-signed, so Windows downloads remain pre-releases.  
Do not commit real workflow data, attachments, secrets, or local caches to the public repository.

---

## SkillFlow-PQC Unified v3.2.0 融合层（完整保留 2.2.0 原有架构）

本仓库在 **100% 保留原有 SkillFlow 2.2.0 可视化编辑器（`ui.html` / `docs/index.html` / `src/`）、Rust 清洗与校验引擎（`src/bin/skillflow-engine.rs`）、PyO3 扩展（`rust_pyext/`）、`skillflow-auto` CLI / 桌面端及一键打包脚本** 的基础上，无缝融合了 **SkillFlow-PQC v3.2.0** 后量子安全与溯源体系：

### 新增融合模块

| 路径 | 职责说明 |
| --- | --- |
| `proto/`、`buf.yaml`、`buf.gen.yaml` | 唯一 Protobuf 契约源（`PqcEnvelope`、`CallerAuth`、`VisualIndexLogEntry`） |
| `policy/policy_error_catalog.json` | 跨 8 语言共享政策口语错误辞典（`SF-POL-001`~`SF-POL-010`） |
| `test-vectors/golden_alignment_vectors.json` | 跨 8 语言黄金对齐测试向量 |
| `native/c-primitives/` & `native/cpp-hsm-engine/` | C 恒定时间密码原语（`libsf_pqc.so`、FIPS 202 SHA3-256）与 C++ PKCS#11 HSM 批量验签引擎 |
| `crates/` | Rust PQC Workspace 成员（`pqc-core`、`skillflow-pqc-engine`、`pqc-py`、`pqc-wasm`），与根目录 `skillflow` 2.2.0 共存无冲突 |
| `services/go-pqtls-gateway/` & `services/java-pki-migrator/` | Go 后量子 mTLS/防重放网关与 Java PKI 权限/旧包迁移策略引擎 |
| `packages/ts-pqc-sdk/` & `apps/vue-skillflow-console/` | TypeScript/Node 规范化 SDK 与 Vue 3 + Pinia 治理控制台 |
| `database/sf-pqc-postgres-ontology/` | PostgreSQL 16+ 术语本体与报错溯源关系库（30 术语 / 32 关系边） |
| `python_automation/skillflow_auto/{pqc_bridge,ingress,audit_log,pqc_integration}.py` | 与 `WorkflowAutomationRunner` 及 `skillflow-auto` CLI 打通的后量子签封与可视索引日志 |
| `docs/SkillFlow-PQC-报错分析与日志排查帮助.md` & `.mm` | 报错分析手册与思维导图（与原有 `docs/index.html` 共存） |

### 融合 CLI 与全栈验证

```bash
# 一键运行全部 7 项验证（C / C++ / Java / Node / Python PQC / Postgres 本体库 / 原有 2.2.0 + 融合集成测试）
bash scripts/verify_all.sh

# 检查 PQC 原生内核与策略辞典状态
skillflow-auto pqc-check

# 查询 SF-POL 政策口语报错溯源
skillflow-auto pqc-policy SF-POL-001

# 在原有工作流 Prompt 组装基础上开启后量子信封签封与可视索引审计日志
skillflow-auto run examples/meeting-actions.zip --input-file ./data/notes.md --output-dir ./out --pqc-seal

# 对产出目录执行 CBOM 后量子覆盖率审计
skillflow-auto pqc-audit ./out

# 启动 PostgreSQL 16+ 术语本体与溯源数据库
docker compose -f database/sf-pqc-postgres-ontology/08_scripts/docker-compose.postgres.yml up -d
```
