# SkillFlow 2.2.0 中文说明

[English](README.en.md) | [返回双语首页](README.md)

SkillFlow 用来编排可独立交付的 AI 技能工作流。2.2.0 保留可视化编辑器，并加入 **SkillFlow-Auto**：Rust 负责外部业务数据清洗与包校验，Python 负责 Prompt 组装、批量处理和目录监听。

## 可视化编辑器

把原 Skill 的完整 ZIP 导入，连接节点和判断分支，再导出**独立工作流 ZIP**。导出的包会保留所需脚本、模板与参考文件，不依赖本机链接或原来的对话。

### 怎么用

- **网页版 / 本地 HTML**：打开编辑器，点「试用示例工作流」；也可导入自己的完整 Skill ZIP。网页模式不需要启动 Rust 服务。关闭网页前先导出 ZIP；日后可导入它恢复画布。编辑器不会自动执行导入的脚本。
- **Windows 桌面版**：解压 Release 附件，运行 `SkillFlow.exe`。编辑器由本机回环服务提供并自动保存。升级前先退出旧版并备份已有数据。这个二进制未签名，若环境不允许运行，可使用随包 HTML 版。
- **交给另一个 AI**：能读取附件的 AI 用完整 ZIP，从顶层 `SKILL.md` 开始；只能聊天的 AI 用其中的 `PROMPT.txt`。原 Skill 要求只输出 JSON、CSV 或固定模板时，最终输出不得附加说明。需要附件、计算或外部操作而目标 AI 没有能力时，它须明确报告未完成，不能以说明替代成品。
- **恢复旧工作流**：2.0 系列完整 ZIP 可重新导入、导出。若旧版当初只保留了 `SKILL.md`，重新导入源 Skill ZIP；丢失的脚本与附件不会凭空重建。

### 恢复本机数据

桌面版启动时会检查本机数据。若 `data.json` 缺失或损坏而备份 `data.bak` 有效，会自动恢复并在编辑器内提示；损坏的原文件另存为 `data.corrupt-*.json`，不会删除。若两者都不可读，程序会报告失败并保持文件原样；手动处理前请先复制整个数据目录。

静态入口是 `docs/index.html`，内容必须与 `ui.html` 一致。

## SkillFlow-Auto

SkillFlow-Auto 是基于本仓库的双形态程序：**CLI 命令行工具** 与 **Windows / Ubuntu 单文件桌面应用**。它只组装 Prompt，不绑定外部 LLM API。

### Rust 层

- `src/data_cleaner.rs`：纯 Rust 外部业务数据清洗，零新增 crate 依赖。
  - **CSV**：RFC 4180 解析、去重、错列检测、可选 PII 脱敏。
  - **日志 `.log`**：去掉 ANSI 转义码，按 `DEBUG` / `INFO` / `WARN` / `ERROR` 过滤，折叠连续重复行。
  - **文档 `.md` / `.txt`**：清除 HTML 标签、段落去重、按字符数分块。
- `src/data_engine.rs`：SHA-256 完整性校验、`manifest.json` 边界核验、`workflow.json` DAG 拓扑与分支验证。
- **双模式桥接**：
  1. PyO3 + maturin 原生扩展（`rust_pyext/`，生成 `.pyd` / `.so`），优先自动加载。
  2. 子进程 CLI + JSON IPC（`src/bin/skillflow-engine.rs` → `skillflow-engine`）。
- 尚未编译 Rust 时，Python 使用同结构的回退实现；需要强制 Rust 后端时加 `--require-rust`。

### Python 层

- 支持单文件 `run`、批量目录 `batch`、目录监听 `watch`。
- 受控执行包内 `scripts/`：先通过 Rust 的 `manifest.json` SHA-256 校验，再在独立超时子进程中执行包内 `scripts/run.py` 与激活模块的 `scripts/*.py`。
- 清洗后的数据与脚本输出会写入最终 `.prompt.md`。
- `desktop_app.py` 提供零依赖桌面界面，可启动原版 SkillFlow 可视化编排器，并操作批量 / 监听任务。
- 判断分支可用 `--choose STEP=LABEL`，或通过 `--rules` 提供关键词 / 正则规则。

可处理的输入扩展名：`.csv`、`.tsv`、`.log`、`.txt`、`.md`、`.json`。

## 安装与打包

若本机尚未安装 Rust / Python / maturin / PyInstaller，可运行引导脚本。加上自动安装参数后，脚本会调用 `winget` / `apt-get` / `rustup` / `pip`。

### Windows x64

```powershell
# 检查环境并构建 Rust CLI、PyO3 扩展和单文件 exe
powershell -ExecutionPolicy Bypass -File scripts\bootstrap_windows.ps1 -Bridge both -BundleExe

# 若缺少 Python 或 Rust，通过 winget 引导安装
powershell -ExecutionPolicy Bypass -File scripts\bootstrap_windows.ps1 -Bridge both -BundleExe -AutoInstall
```

打包完成后，`dist\` 中会生成：

- `skillflow-auto.exe`：单文件命令行程序
- `SkillFlow-Auto-Desktop.exe`：单文件 Windows 桌面应用

### Ubuntu / Linux x64

```bash
bash scripts/bootstrap_ubuntu.sh --bridge both --bundle-exe --auto-install
```

也可手动安装 Python 包：

```bash
python -m pip install -e python_automation
```

需要原生扩展时：

```bash
python -m pip install maturin
maturin develop --release -m rust_pyext/Cargo.toml
```

## 常用 CLI 命令

```bash
# 环境诊断
skillflow-auto env-check

# 启动桌面端
skillflow-auto desktop

# 校验工作流包
skillflow-auto validate examples/meeting-actions.zip

# 单独清洗外部 CSV / 日志 / 文档
skillflow-auto clean ./data/orders.csv --redact-pii
skillflow-auto --bridge pyo3 clean ./data/app.log --min-level WARN

# 单文件：清洗 -> 校验并执行包内 scripts/ -> 组装 Prompt
skillflow-auto run examples/meeting-actions.zip --input-file ./data/notes.md --output-dir ./out

# 批量处理目录
skillflow-auto batch examples/strict-json.zip --input-dir ./inbox --output-dir ./outbox --redact-pii --min-level WARN

# 监听目录，新文件落盘后自动输出 .prompt.md
skillflow-auto watch examples/meeting-actions.zip --input-dir ./inbox --output-dir ./outbox --interval 2
```

查看本地编辑器数据：

```bash
skillflow-auto inspect-db ./data.json
```

## 源码与验证

| 路径 | 内容 |
| --- | --- |
| `ui.html` | 编辑器共用界面 |
| `src/` | Rust 本机服务、数据清洗与校验 |
| `src/bin/skillflow-engine.rs` | 供 Python 调用的 JSON IPC 引擎 |
| `python_automation/` | SkillFlow-Auto Python 包 |
| `rust_pyext/` | PyO3 原生扩展 |
| `scripts/` | 引导安装、构建与打包 |
| `tests/test_automation.py` | Python 自动化测试 |
| `docs/index.html` | GitHub Pages 静态入口，与 `ui.html` 相同 |
| `examples/` | 可导入并脱离原编辑器使用的示例 |
| `THIRD_PARTY_NOTICES.md` | 第三方许可索引 |
| `PUBLISHING.md` | 发布方式与清单 |
| `CHANGELOG.md` | 变更记录 |

编辑器 crate 以 Rust 1.100.1 验证：

```text
cargo build --release --locked
cargo test --locked
```

Python 自动化测试：

```text
python -m pip install -e python_automation
python -m unittest discover -s tests -v
```

Windows 本机编译需对应 Rust 链接工具链。CI 做 Rust 构建、Python 测试及静态文件校验，不会自动发布 Pages、生成 Release 或推送文件。

编辑器 crate 版本仍为 `2.1.0`；SkillFlow-Auto Python 包与 PyO3 扩展版本为 `2.2.0`。

## 许可与发布状态

项目采用 [MIT](LICENSE)，版权署名：Copyright (c) 2026 ban gg。  
第三方许可独立保留，见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

已在 Windows 10 LTSC x64 的隔离数据目录运行并验证桌面启动及工作流基本流程。未测试所有 Windows 版本。可执行文件尚未作公开可信签名，Windows 下载件维持预发布。  
不要将实际工作流数据、附件、密钥或本机缓存提交到公开仓库。
