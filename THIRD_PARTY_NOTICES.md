# 第三方组件与许可 / Third-Party Notices

[中文](#中文) | [English](#english)

## 中文

下表记录本发行版 Windows 构建目标实际解析的 Cargo 软件包。声明来自锁定版本的软件包元数据；对应目录保留原始版权和许可文本。多选许可原样保留，不为主程序授予任何许可。仓库里没有转存依赖源代码。

| 软件包 | 版本 | 上游许可声明 | 原始文件 |
| --- | --- | --- | --- |
| itoa | 1.0.19 | MIT OR Apache-2.0 | [随包原文](third_party/crates/itoa-1.0.19/) |
| memchr | 2.8.4 | Unlicense OR MIT | [随包原文](third_party/crates/memchr-2.8.4/) |
| qrcode | 0.14.1 | MIT OR Apache-2.0 | [随包原文](third_party/crates/qrcode-0.14.1/) |
| serde_core | 1.0.230 | MIT OR Apache-2.0 | [随包原文](third_party/crates/serde_core-1.0.230/) |
| serde_json | 1.0.157 | MIT OR Apache-2.0 | [随包原文](third_party/crates/serde_json-1.0.157/) |
| zmij | 1.0.23 | MIT | [随包原文](third_party/crates/zmij-1.0.23/) |

SkillFlow-Auto 的 PyO3 扩展在 `rust_pyext/` 中声明了 `pyo3` 与 `serde_json`。这些构建期依赖未把上游源代码转存进本仓库；发布原生扩展或单文件程序时，仍须遵守对应上游许可。

### Windows 构建工具链随附资料

- [Rust 标准库版权与许可资料](third_party/toolchain/rust-standard-library-COPYRIGHT.html)
- [MinGW-w64 版权与许可资料](third_party/toolchain/mingw-w64-Debian-copyright.txt)
- [GCC/MinGW 版权与运行时例外资料](third_party/toolchain/gcc-mingw-w64-Debian-copyright.txt)

同目录的 Debian-common 文本补充其中引用的通用许可证。编译器、系统 DLL 和工具链未作为程序单独分发。

## English

The table below records the Cargo packages actually resolved for this release's Windows build target. The declarations come from the locked package metadata. The matching directories keep the original copyright and license texts. Dual licenses are preserved as published and do not grant any license for the main program. Dependency source code is not vendored in this repository.

| Package | Version | Upstream license | Original files |
| --- | --- | --- | --- |
| itoa | 1.0.19 | MIT OR Apache-2.0 | [Bundled texts](third_party/crates/itoa-1.0.19/) |
| memchr | 2.8.4 | Unlicense OR MIT | [Bundled texts](third_party/crates/memchr-2.8.4/) |
| qrcode | 0.14.1 | MIT OR Apache-2.0 | [Bundled texts](third_party/crates/qrcode-0.14.1/) |
| serde_core | 1.0.230 | MIT OR Apache-2.0 | [Bundled texts](third_party/crates/serde_core-1.0.230/) |
| serde_json | 1.0.157 | MIT OR Apache-2.0 | [Bundled texts](third_party/crates/serde_json-1.0.157/) |
| zmij | 1.0.23 | MIT | [Bundled texts](third_party/crates/zmij-1.0.23/) |

The SkillFlow-Auto PyO3 extension in `rust_pyext/` declares `pyo3` and `serde_json`. Those build-time dependencies are not vendored here. Anyone who redistributes the native extension or a single-file program must still follow the corresponding upstream licenses.

### Windows toolchain notices

- [Rust standard library copyright and license materials](third_party/toolchain/rust-standard-library-COPYRIGHT.html)
- [MinGW-w64 copyright and license materials](third_party/toolchain/mingw-w64-Debian-copyright.txt)
- [GCC/MinGW copyright and runtime exception materials](third_party/toolchain/gcc-mingw-w64-Debian-copyright.txt)

The Debian-common texts in the same directory supply the general licenses referenced above. Compilers, system DLLs, and the toolchain are not distributed as a separate program.
