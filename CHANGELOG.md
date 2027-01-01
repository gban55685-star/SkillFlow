# 变更记录 / Changelog

[中文](#中文) | [English](#english)

## 中文

### 2.2.0

- 新增 SkillFlow-Auto：Rust 外部业务数据清洗、包校验，以及 Python Prompt 组装。
- 支持 CSV、日志和文档清洗，可选 PII 脱敏、日志级别过滤与段落去重。
- 提供 PyO3 原生扩展与 `skillflow-engine` JSON IPC 两种桥接；Rust 尚未编译时使用同结构 Python 回退。
- 支持单文件 `run`、目录 `batch`、目录 `watch`，以及受 SHA-256 清单约束的包内脚本执行。
- 增加 Windows / Ubuntu 引导脚本、桌面界面、示例命令和 Python 自动化测试。
- 桌面版启动时从有效本地备份恢复缺失或损坏的数据文件；保留损坏的原文件，并在编辑器内提示。
- 主数据和备份均不可读时提示失败，不覆盖原文件。
- 修复 Windows 引导脚本无法运行，以及单文件程序无法启动或执行包内脚本的问题。
- 文档改为中英双语：`README.md`、`README.zh-CN.md`、`README.en.md`。

### 2.1.0

- 静态托管可用，包括 GitHub Pages 的仓库子路径；不再错误请求 `/api/db`。
- Windows 本机服务仅监听回环地址。链接和二维码限本机，跨设备分享改用便携 ZIP。
- 保留完整的 Skill 工作流出包、重新导入和按原 Skill 严格输出。
- 补充源码仓库说明、Pages 入口、构建检查与 Windows 发布资料。

## English

### 2.2.0

- Added SkillFlow-Auto: Rust cleaning of external business data, package validation, and Python Prompt assembly.
- CSV, log, and document cleaning, with optional PII redaction, log-level filtering, and paragraph deduplication.
- Dual bridge through the PyO3 native extension and `skillflow-engine` JSON IPC; a schema-identical Python fallback is used when Rust is not compiled yet.
- Single-file `run`, directory `batch`, directory `watch`, and package-script execution gated by the SHA-256 manifest.
- Windows / Ubuntu bootstrap scripts, a desktop UI, example commands, and Python automation tests.
- On startup, the desktop build restores a missing or corrupt data file from a valid local backup, keeps the corrupt original, and shows a notice in the editor.
- If both the data file and its backup are unreadable, startup reports the failure and leaves the files untouched.
- Fixed the Windows bootstrap script failing to run, and single-file programs failing to start or run package scripts.
- Documentation is now bilingual: `README.md`, `README.zh-CN.md`, and `README.en.md`.

### 2.1.0

- Static hosting works, including GitHub Pages repository subpaths; the editor no longer requests `/api/db` by mistake.
- The Windows local service listens on loopback only. Links and QR codes stay on-device; cross-device sharing uses a portable ZIP.
- Complete Skill workflow export, re-import, and strict output required by the original Skill are preserved.
- Added source-repository notes, the Pages entry, build checks, and Windows publishing materials.
