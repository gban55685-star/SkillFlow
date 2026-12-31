# GitHub 发布顺序 / GitHub publishing order

[中文](#中文) | [English](#english)

## 中文

### 1. 许可和发布范围

主程序许可已由作者确认：MIT，版权署名 ban gg。提交时保留仓库顶层 `LICENSE` 和全部第三方许可。不要提交真实业务工作流和访问凭据；尚未授权发布的第三方素材不要加进仓库。

### 2. 提交源码

把发布包内容提交到仓库根目录，保留隐藏文件夹 `.github/` 和文件 `docs/.nojekyll`。同时提交 2.2.0 新增的 `python_automation/`、`rust_pyext/`、`scripts/`、`tests/` 与 Rust 引擎源码。不要把整个发布准备包、个人数据或本机编译目录提交进源码仓库。Release 文件独立放在 Releases。

首次推送后检查 CI 状态。CI 会构建 Rust、运行 Python 测试，并核对 `docs/index.html` 与 `ui.html` 一致。

### 3. 启用 GitHub Pages

在仓库 **Settings → Pages**，发布源选择 **Deploy from a branch**，选择主分支和 **/docs**，保存。用 GitHub 显示的站点 URL 访问，不需要额外后端。如果只有私用权限，先不公开 Pages，也不要假定 Pages 的可见性与私有仓库相同。

本版的静态页和桌面版共用编辑器。静态页不调用本机服务；工作流通过下载和重新导入 ZIP 持久化，关闭前请导出。样例无业务数据。若开发时修改 `ui.html`，务必同步复制为 `docs/index.html`；CI 会检查内容一致。

官方步骤：  
https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site

### 4. 发下载包

在 Releases 创建 `v2.2.0`。如继续提供 Windows 编辑器包，上传对应 ZIP 和 SHA-256 文件，并先选择 **This is a pre-release**：已在 Windows 10 LTSC x64 的隔离数据目录运行并验证桌面启动及工作流基本流程。未测试所有 Windows 版本。EXE 尚无公开可信代码签名。先不要邀请下载者绕过安全提示。

SkillFlow-Auto 的单文件程序可由 `scripts/bootstrap_windows.ps1 -Bridge both -BundleExe` 或 `scripts/bootstrap_ubuntu.sh --bridge both --bundle-exe` 生成。Windows 解压后先用示例试一次导入、导出、关闭重开；可信签名完成并通过校验之前仍建议标为预发布。若不运行 EXE，可用单页离线版，或用发布后的 Pages。

## English

### 1. License and publishing scope

The author has confirmed the MIT license for the main program, with copyright attributed to ban gg. Keep the top-level `LICENSE` and every third-party license file. Do not commit real business workflows or credentials, and do not add third-party material that is not cleared for publication.

### 2. Commit the source

Commit the release contents at the repository root, including the hidden `.github/` folder and `docs/.nojekyll`. Also commit the 2.2.0 additions: `python_automation/`, `rust_pyext/`, `scripts/`, `tests/`, and the Rust engine sources. Do not commit the packaging workspace, personal data, or local build directories. Keep Release files on the Releases page.

Check CI after the first push. CI builds Rust, runs the Python tests, and verifies that `docs/index.html` matches `ui.html`.

### 3. Enable GitHub Pages

In **Settings → Pages**, set the source to **Deploy from a branch**, choose the default branch and **/docs**, then save. Open the site URL shown by GitHub; no extra backend is required. If the repository is private-only, leave Pages unpublished, and do not assume Pages visibility matches a private repository.

The static page and the desktop build share the same editor. The static page does not call the local service. Persist workflows by downloading and re-importing a ZIP, and export before closing. Samples contain no business data. If `ui.html` changes, copy it to `docs/index.html`; CI checks that the two files match.

Official steps:  
https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site

### 4. Publish download packages

Create Release `v2.2.0`. If a Windows editor package is still provided, upload the ZIP and SHA-256 file, and mark the release as **This is a pre-release**: desktop startup and the basic workflow were verified on Windows 10 LTSC x64 with an isolated data directory. Not every Windows version has been tested. The EXE has no public trusted code signature. Do not ask downloaders to bypass security prompts.

SkillFlow-Auto single-file programs can be built with `scripts/bootstrap_windows.ps1 -Bridge both -BundleExe` or `scripts/bootstrap_ubuntu.sh --bridge both --bundle-exe`. After unzipping on Windows, try import, export, close, and reopen with a sample. Keep the pre-release flag until trusted signing and verification are complete. If the EXE cannot run, use the single-page offline editor or the published Pages site.
