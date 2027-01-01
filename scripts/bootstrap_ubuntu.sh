#!/usr/bin/env bash
# SkillFlow-Auto Ubuntu (Linux x64) 零环境自动引导安装与封装脚本
# 用法: bash scripts/bootstrap_ubuntu.sh [--bridge cli|pyo3|both] [--bundle-exe] [--auto-install]
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

BRIDGE="both"
BUNDLE_EXE=0
AUTO_INSTALL=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --bridge) BRIDGE="$2"; shift 2 ;;
    --bundle-exe) BUNDLE_EXE=1; shift ;;
    --auto-install) AUTO_INSTALL=1; shift ;;
    *) echo "Unknown arg: $1"; exit 1 ;;
  esac
done

echo "=== SkillFlow-Auto Ubuntu x64 环境检查与构建 ==="

# 1. 检查 Python3 / venv / pip / build-essential / tk
if ! command -v python3 >/dev/null 2>&1 || ! python3 -m venv --help >/dev/null 2>&1 || ! command -v cc >/dev/null 2>&1; then
  echo "[WARN] 缺少 python3 / python3-venv / build-essential。"
  if [[ "$AUTO_INSTALL" -eq 1 ]]; then
    echo "[INSTALL] 正在通过 apt-get 安装基础环境..."
    sudo apt-get update
    sudo apt-get install -y python3 python3-pip python3-venv python3-tk build-essential curl
  else
    echo "请运行: sudo apt-get update && sudo apt-get install -y python3 python3-pip python3-venv python3-tk build-essential curl"
    echo "或附加 --auto-install 参数自动安装。"
    exit 1
  fi
fi

# 2. 检查 Rust 工具链
if ! command -v cargo >/dev/null 2>&1; then
  if [[ -f "$HOME/.cargo/env" ]]; then
    # shellcheck disable=SC1091
    source "$HOME/.cargo/env"
  fi
fi

if ! command -v cargo >/dev/null 2>&1; then
  echo "[WARN] 未检测到 Rust (cargo/rustc)。"
  if [[ "$AUTO_INSTALL" -eq 1 ]]; then
    echo "[INSTALL] 正在通过 rustup 安装 Rust 工具链..."
    curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y
    # shellcheck disable=SC1091
    source "$HOME/.cargo/env"
  else
    echo "请安装 Rust: curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh"
    echo "或附加 --auto-install 参数自动安装。"
    exit 1
  fi
fi

# 3. 隔离虚拟环境与 pip 工具安装
if [[ ! -d ".venv" ]]; then
  python3 -m venv .venv
fi
VENV_PY="$ROOT/.venv/bin/python"
"$VENV_PY" -m pip install --upgrade pip "setuptools>=68"
if [[ "$BRIDGE" == "pyo3" || "$BRIDGE" == "both" ]]; then
  "$VENV_PY" -m pip install maturin
fi
if [[ "$BUNDLE_EXE" -eq 1 ]]; then
  "$VENV_PY" -m pip install pyinstaller
fi

# 4. 执行构建与测试
BUILD_ARGS=(scripts/build_program.py --bridge-build "$BRIDGE")
if [[ "$BUNDLE_EXE" -eq 1 ]]; then
  BUILD_ARGS+=(--bundle-exe)
fi
"$VENV_PY" "${BUILD_ARGS[@]}"
"$VENV_PY" -m pip install -e python_automation --no-build-isolation --no-deps

echo "[DONE] Ubuntu 构建完成！可用命令: .venv/bin/skillflow-auto --help"
