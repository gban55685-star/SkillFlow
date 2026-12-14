# SkillFlow 2.1.0

[English documentation](README.en.md)

一个在浏览器里编排 AI 技能的工具。把原 Skill 的完整 ZIP 导入，连接节点和判断分支，再导出**独立工作流 ZIP**。导出的包会保留所需脚本、模板与参考文件，不依赖本机链接或原来的对话。

## 怎么用

- **网页版 / 本地 HTML**：打开编辑器，点「试用示例工作流」；也可导入自己的完整 Skill ZIP。网页模式不需要启动 Rust 服务。关闭网页前先导出 ZIP；日后可导入它恢复画布。编辑器不会自动执行导入的脚本。
- **Windows 桌面版**：解压 Release 附件，运行 SkillFlow.exe。编辑器由本机回环服务提供并自动保存。升级前先退出旧版并备份已有数据。这个二进制未签名，若环境不允许运行，可使用随包 HTML 版。
- **交给另一个 AI**：能读取附件的 AI 用完整 ZIP，从顶层 SKILL.md 开始；只能聊天的 AI 用其中的 PROMPT.txt。原 Skill 要求只输出 JSON、CSV 或固定模板时，最终输出不得附加说明。需要附件、计算或外部操作而目标 AI 没有能力时，它须明确报告未完成，不能以说明替代成品。
- **恢复旧工作流**：2.0 系列完整 ZIP 可重新导入、导出。若旧版当初只保留了 SKILL.md，重新导入源 Skill ZIP；丢失的脚本与附件不会凭空重建。

## 源码与验证

| 路径 | 内容 |
| --- | --- |
| ui.html | 编辑器共用界面 |
| src/ | Rust 本机服务 |
| docs/index.html | GitHub Pages 静态入口，与 ui.html 相同 |
| examples/ | 可导入并脱离原编辑器使用的示例 |
| THIRD_PARTY_NOTICES.md | 第三方许可索引 |
| PUBLISHING.md | 发布方式与清单 |

以 Rust 1.100.1 验证：

    cargo build --release --locked
    cargo test --locked

Windows 本机编译需对应 Rust 链接工具链。CI 只做构建及静态文件校验，不会自动发布 Pages、生成 Release 或推送文件。

## 许可与发布状态

项目采用 [MIT](LICENSE)，版权署名：Copyright (c) 2026 ban gg。
第三方许可独立保留，见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

已在 Windows 10 LTSC x64 的隔离数据目录运行并验证桌面启动及工作流基本流程。未测试所有 Windows 版本。 可执行文件尚未作公开可信签名，Windows 下载件维持预发布。
不要将实际工作流数据、附件、密钥或本机缓存提交到公开仓库。
