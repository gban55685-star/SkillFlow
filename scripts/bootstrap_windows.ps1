<#
.SYNOPSIS
  SkillFlow-Auto Windows x64 零环境自动引导安装与封装脚本。
  支持自动检测/安装 Python、Rust 工具链、maturin (PyO3) 与 PyInstaller (单文件 .exe)。
.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\bootstrap_windows.ps1 -Bridge both -BundleExe
#>
param(
    [ValidateSet("cli", "pyo3", "both")]
    [string]$Bridge = "both",
    [switch]$BundleExe,
    [switch]$AutoInstall
)

$ErrorActionPreference = "Stop"

# PowerShell 5.1 不会因外部命令失败而停止，需自行检查退出码。
function Invoke-Checked {
    param([string]$Exe, [string[]]$Arguments)
    & $Exe @Arguments
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[ERROR] 命令失败 (code=$LASTEXITCODE): $Exe $($Arguments -join ' ')" -ForegroundColor Red
        exit 1
    }
}

$Root = Resolve-Path "$PSScriptRoot\.."
Set-Location $Root

Write-Host "=== SkillFlow-Auto Windows x64 环境检查与构建 ===" -ForegroundColor Cyan

# 1. 检查 Python
$Python = Get-Command python -ErrorAction SilentlyContinue
if (-not $Python) {
    Write-Warning "未检测到 Python 3.9+。"
    if ($AutoInstall -and (Get-Command winget -ErrorAction SilentlyContinue)) {
        Write-Host "[INSTALL] 正在通过 winget 安装 Python 3.12..."
        winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
        Write-Host "请重新打开终端后再次运行本脚本。" -ForegroundColor Yellow
        exit 0
    } else {
        Write-Host "请先安装 Python 3.12: winget install -e --id Python.Python.3.12 或 https://www.python.org/downloads/" -ForegroundColor Yellow
        exit 1
    }
}

# 2. 检查 Rust 工具链
$Cargo = Get-Command cargo -ErrorAction SilentlyContinue
if (-not $Cargo) {
    Write-Warning "未检测到 Rust (cargo/rustc)。"
    if ($AutoInstall -and (Get-Command winget -ErrorAction SilentlyContinue)) {
        Write-Host "[INSTALL] 正在通过 winget 安装 Rustup..."
        winget install -e --id Rustlang.Rustup --accept-package-agreements --accept-source-agreements
        Write-Host "注意：Windows 编译 Rust 需 Visual Studio C++ Build Tools。安装完成后请重开终端再运行本脚本。" -ForegroundColor Yellow
        exit 0
    } else {
        Write-Host "请安装 Rust: winget install -e --id Rustlang.Rustup (或访问 https://rustup.rs/)" -ForegroundColor Yellow
        Write-Host "也可加 -AutoInstall 参数自动引导安装。" -ForegroundColor Yellow
        exit 1
    }
}

# 3. 创建隔离虚拟环境并通过 pip 安装构建依赖
if (-not (Test-Path ".venv")) {
    Write-Host "[VENV] 创建 .venv 虚拟环境..."
    Invoke-Checked python @("-m", "venv", ".venv")
}
$VenvPy = "$Root\.venv\Scripts\python.exe"
Invoke-Checked $VenvPy @("-m", "pip", "install", "--upgrade", "pip", "setuptools>=77")
if ($Bridge -in @("pyo3", "both")) {
    Invoke-Checked $VenvPy @("-m", "pip", "install", "maturin")
}
if ($BundleExe) {
    Invoke-Checked $VenvPy @("-m", "pip", "install", "pyinstaller")
}

# 4. 执行统一构建、测试与可选单文件 .exe 打包
$BuildArgs = @("scripts\build_program.py", "--bridge-build", $Bridge)
if ($BundleExe) { $BuildArgs += "--bundle-exe" }
Invoke-Checked $VenvPy $BuildArgs

Invoke-Checked $VenvPy @("-m", "pip", "install", "-e", "python_automation", "--no-build-isolation", "--no-deps")
Write-Host "`n[DONE] Windows 构建完成！可用命令：.venv\Scripts\skillflow-auto.exe --help" -ForegroundColor Green
if ($BundleExe) {
    Write-Host "[DIST] 单文件桌面版与命令行版已输出到 dist\ 目录。" -ForegroundColor Green
}
