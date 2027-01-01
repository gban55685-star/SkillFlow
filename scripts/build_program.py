"""Cross-platform build, dual-bridge (CLI + PyO3) compilation, verification, and PyInstaller bundler."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(cmd: list[str], cwd: Path = ROOT) -> None:
    print(f"[BUILD] {' '.join(cmd)}")
    subprocess.run(cmd, cwd=cwd, check=True)


def use_current_python_env() -> None:
    """Expose tools installed next to this interpreter (maturin, pyinstaller) without venv activation."""
    os.environ["PATH"] = str(Path(sys.executable).parent) + os.pathsep + os.environ.get("PATH", "")
    if sys.prefix != sys.base_prefix:
        os.environ["VIRTUAL_ENV"] = sys.prefix


def check_static_ui() -> None:
    ui = (ROOT / "ui.html").read_bytes()
    docs = (ROOT / "docs" / "index.html").read_bytes()
    if ui != docs:
        raise RuntimeError("docs/index.html does not match ui.html")
    print("[CHECK] ui.html == docs/index.html OK")


def build_rust_cli() -> None:
    if shutil.which("cargo") is None:
        raise RuntimeError("cargo not found. Run scripts/bootstrap_windows.ps1 or scripts/bootstrap_ubuntu.sh.")
    run(["cargo", "test", "--locked"])
    run(["cargo", "build", "--release", "--locked"])

    bin_dir = ROOT / "bin"
    bin_dir.mkdir(exist_ok=True)
    ext = ".exe" if os.name == "nt" else ""
    for name in ("skillflow", "skillflow-engine"):
        src = ROOT / "target" / "release" / f"{name}{ext}"
        if src.is_file():
            dst = bin_dir / f"{name}{ext}"
            shutil.copy2(src, dst)
            print(f"[DIST] Copied {src.name} -> {dst}")


def build_rust_pyo3() -> None:
    if shutil.which("maturin") is None:
        raise RuntimeError("maturin not found. Install via `python -m pip install maturin`.")
    run(["maturin", "develop", "--release", "-m", str(ROOT / "rust_pyext" / "Cargo.toml")])


def run_python_tests(require_rust: bool) -> None:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "python_automation")
    if require_rust:
        env["SKILLFLOW_TEST_REQUIRE_RUST"] = "1"
    print("[TEST] Running Python workflow automation & cleaning test suite...")
    subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
        cwd=ROOT,
        env=env,
        check=True,
    )


def bundle_pyinstaller() -> None:
    if shutil.which("pyinstaller") is None:
        raise RuntimeError("pyinstaller not found. Install via `python -m pip install pyinstaller`.")
    ext = ".exe" if os.name == "nt" else ""
    sep = ";" if os.name == "nt" else ":"
    add_bins = []
    for name in ("skillflow-engine", "skillflow"):
        b = ROOT / "bin" / f"{name}{ext}"
        if b.is_file():
            add_bins.extend(["--add-binary", f"{b}{sep}bin"])

    # 1. Single-file CLI executable
    _bundle_onefile("skillflow-auto", "skillflow_auto.cli", "main", add_bins)

    # 2. Single-file Desktop GUI executable (windowed on Windows)
    desktop_flags = ["--windowed"] if os.name == "nt" else []
    _bundle_onefile(
        "SkillFlow-Auto-Desktop",
        "skillflow_auto.desktop_app",
        "launch_desktop",
        [*desktop_flags, *add_bins, "--add-data", f"{ROOT / 'ui.html'}{sep}."],
    )


def _bundle_onefile(name: str, module: str, func: str, flags: list[str]) -> None:
    # Package modules use relative imports, so PyInstaller needs an entry script outside the package.
    launcher = ROOT / "scripts" / "_bundle_entry.py"
    launcher.write_text(
        "from skillflow_auto.script_runner import run_embedded_script\n"
        f"from {module} import {func}\n"
        f"raise SystemExit(0 if run_embedded_script() else {func}())\n",
        encoding="utf-8",
    )
    try:
        run(
            [
                "pyinstaller",
                "--onefile",
                "--clean",
                "--noconfirm",
                "--name",
                name,
                "--paths",
                str(ROOT / "python_automation"),
                *flags,
                str(launcher),
            ]
        )
    finally:
        launcher.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-rust", action="store_true", help="Skip Rust CLI and PyO3 builds")
    parser.add_argument("--bridge-build", choices=("cli", "pyo3", "both"), default="both")
    parser.add_argument("--bundle-exe", action="store_true", help="Bundle single-file CLI & Desktop GUI via PyInstaller")
    args = parser.parse_args()

    use_current_python_env()
    check_static_ui()
    if not args.skip_rust:
        if args.bridge_build in ("cli", "both"):
            build_rust_cli()
        if args.bridge_build in ("pyo3", "both"):
            build_rust_pyo3()
    run_python_tests(require_rust=not args.skip_rust)
    if args.bundle_exe:
        bundle_pyinstaller()
    print("[DONE] SkillFlow-Auto build & verification complete.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
