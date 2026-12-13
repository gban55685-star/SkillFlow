# GitHub 发布顺序

## 1. 许可和发布范围

主程序许可已由作者确认：MIT，版权署名 ban gg。提交时保留仓库顶层 LICENSE 和全部第三方许可。不要提交真实业务工作流和访问凭据；尚未授权发布的第三方素材不要加进仓库。

## 2. 提交源码

把发布包内 repository/ 的**内容**提交到仓库根目录，保留隐藏文件夹 .github/ 和文件 docs/.nojekyll。不要把整个发布准备包、个人数据或本机编译目录提交进源码仓库。Release 文件独立放在 Releases。

首次推送后检查 CI 状态。本发布包在本地验证了对应构建命令及配置语法；尚未在你的 GitHub 仓库运行远程 CI。

## 3. 启用 GitHub Pages

在仓库 **Settings → Pages**，发布源选择 **Deploy from a branch**，选择你的主分支和 **/docs**，保存。用 GitHub 显示的站点 URL 访问，不需要额外后端。如果只有私用权限，先不公开 Pages，也不要假定 Pages 的可见性与私有仓库相同。

本版的静态页和桌面版共用编辑器。静态页不调用本机服务；工作流通过下载和重新导入 ZIP 持久化，关闭前请导出。样例无业务数据。编辑界面已在模拟仓库子路径实际验收，真正的 GitHub 站点尚未部署。

若开发时修改 ui.html，务必同步复制为 docs/index.html；CI 会检查内容一致。

官方步骤：
https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site

## 4. 发 Windows 下载包

在 Releases 创建 v2.1.0，粘贴发布包中的 RELEASE_NOTES.md，上传 release-assets/ 内的 Windows ZIP 和 SHA-256 文件。先选择 **This is a pre-release**：已在 Windows 10 LTSC x64 的隔离数据目录运行并验证桌面启动及工作流基本流程。未测试所有 Windows 版本。 EXE 尚无公开可信代码签名。先不要邀请下载者绕过安全提示。

Windows 解压后先用示例试一次导入、导出、关闭重开；可信签名完成并通过校验之前仍建议标为预发布。若不运行 EXE，可用 ZIP 中的单页离线版，或用发布后的 Pages。
