"""Unified CLI for SkillFlow-Auto (Rust external data cleaning + Python Prompt-assembly automation)."""

from __future__ import annotations

import argparse
import json
import platform
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from .desktop_app import launch_desktop
from .router import BranchRouter
from .rust_bridge import EngineError, RustDataEngine, find_rust_engine
from .pqc_integration import audit_envelope_dir, lookup_policy_code, pqc_status
from .workflow_runner import WorkflowAutomationRunner


def _parse_choices(raw_list: List[str]) -> Dict[int, str]:
    choices: Dict[int, str] = {}
    for item in raw_list:
        if "=" not in item:
            raise ValueError(f"invalid --choose format (expected STEP=LABEL): {item}")
        k, v = item.split("=", 1)
        sid = int(k)
        if sid in choices:
            raise ValueError(f"duplicate branch choice for step {sid}")
        choices[sid] = v
    return choices


def _env_check() -> Dict[str, Any]:
    os_name = platform.system()
    has_cargo = shutil.which("cargo") is not None
    has_rustc = shutil.which("rustc") is not None
    has_maturin = shutil.which("maturin") is not None
    has_pyinstaller = shutil.which("pyinstaller") is not None
    try:
        import skillflow_rust_ext  # type: ignore  # noqa: F401
        has_pyo3 = True
    except ImportError:
        has_pyo3 = False
    cli_bin = find_rust_engine()

    guidance: List[str] = []
    if not has_cargo or not has_rustc:
        if os_name == "Windows":
            guidance.append("安装 Rust 工具链: winget install Rustlang.Rustup (或运行 scripts\\bootstrap_windows.ps1)")
        else:
            guidance.append("安装 Rust 工具链: bash scripts/bootstrap_ubuntu.sh")
    if not has_maturin:
        guidance.append("安装 maturin (PyO3 原生扩展构建): python -m pip install maturin")
    if not has_pyinstaller:
        guidance.append("安装 PyInstaller (单文件 .exe 打包): python -m pip install pyinstaller")

    return {
        "platform": os_name,
        "arch": platform.machine(),
        "python": sys.version.split()[0],
        "rust_cargo": has_cargo,
        "rust_rustc": has_rustc,
        "maturin": has_maturin,
        "pyinstaller": has_pyinstaller,
        "pyo3_extension_loaded": has_pyo3,
        "rust_cli_binary": str(cli_bin) if cli_bin else None,
        "pqc": pqc_status(),
        "install_guidance": guidance,
    }


def _add_clean_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--data-type", choices=("auto", "csv", "log", "doc"), default="auto")
    p.add_argument("--min-level", choices=("DEBUG", "INFO", "WARN", "ERROR"), default="DEBUG")
    p.add_argument("--redact-pii", action="store_true", help="Mask emails and 11+ digit numbers")
    p.add_argument("--no-dedup", action="store_true", help="Disable deduplication")
    p.add_argument("--max-chars", type=int, default=4000, help="Document chunk size in characters")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="skillflow-auto",
        description="SkillFlow-Auto 2.2.0: Rust CSV/Log/Doc cleaner + Python Prompt-assembly workflow automation",
    )
    parser.add_argument("--bridge", choices=("auto", "pyo3", "cli"), default="auto", help="Rust bridge mode")
    parser.add_argument("--require-rust", action="store_true", help="Fail if neither PyO3 nor Rust CLI is available")
    parser.add_argument("--engine-bin", type=Path, default=None, help="Explicit path to compiled `skillflow-engine`")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("env-check", help="Check Python/Rust/PyO3/PyInstaller environment and print setup guidance")
    sub.add_parser("desktop", help="Launch the SkillFlow-Auto desktop GUI application")

    p_val = sub.add_parser("validate", help="Validate a SkillFlow ZIP or directory")
    p_val.add_argument("package", type=Path)

    p_clean = sub.add_parser("clean", help="Clean an external CSV, log, or document file via Rust engine")
    p_clean.add_argument("input_file", type=Path)
    _add_clean_args(p_clean)

    p_run = sub.add_parser("run", help="Clean one input file, run verified scripts/, and assemble final Prompt")
    p_run.add_argument("package", type=Path)
    p_run.add_argument("--input-file", type=Path, required=True)
    p_run.add_argument("--choose", action="append", default=[], metavar="STEP=LABEL")
    p_run.add_argument("--rules", type=Path, default=None)
    p_run.add_argument("--no-scripts", action="store_true", help="Disable executing verified package scripts/")
    p_run.add_argument("--script-timeout", type=int, default=30)
    p_run.add_argument("--output-dir", type=Path, default=None)
    p_run.add_argument("--pqc-seal", action="store_true", help="Seal cleaned data and assembled Prompt with PQC envelope & visual audit log")
    _add_clean_args(p_run)

    p_batch = sub.add_parser("batch", help="Batch-clean a directory of CSV/log/doc files and assemble Prompts")
    p_batch.add_argument("package", type=Path)
    p_batch.add_argument("--input-dir", type=Path, required=True)
    p_batch.add_argument("--output-dir", type=Path, required=True)
    p_batch.add_argument("--choose", action="append", default=[], metavar="STEP=LABEL")
    p_batch.add_argument("--rules", type=Path, default=None)
    p_batch.add_argument("--no-scripts", action="store_true")
    p_batch.add_argument("--script-timeout", type=int, default=30)
    p_batch.add_argument("--pqc-seal", action="store_true", help="Seal each batch output with PQC envelope & visual audit log")
    _add_clean_args(p_batch)

    p_watch = sub.add_parser("watch", help="Watch a directory and auto-clean + assemble Prompts on file arrival")
    p_watch.add_argument("package", type=Path)
    p_watch.add_argument("--input-dir", type=Path, required=True)
    p_watch.add_argument("--output-dir", type=Path, required=True)
    p_watch.add_argument("--interval", type=float, default=2.0)
    p_watch.add_argument("--choose", action="append", default=[], metavar="STEP=LABEL")
    p_watch.add_argument("--rules", type=Path, default=None)
    p_watch.add_argument("--no-scripts", action="store_true")
    p_watch.add_argument("--script-timeout", type=int, default=30)
    _add_clean_args(p_watch)

    p_db = sub.add_parser("inspect-db", help="Inspect SkillFlow local data.json")
    p_db.add_argument("db_path", type=Path)

    sub.add_parser("pqc-check", help="Check SkillFlow-PQC native C kernel, PyO3 module, and policy catalog")

    p_pol = sub.add_parser("pqc-policy", help="Look up a plain-language SF-POL-* policy error code")
    p_pol.add_argument("code", type=str)

    p_aud = sub.add_parser("pqc-audit", help="Run CBOM auditor on *.pqc_envelope.json files in a directory")
    p_aud.add_argument("target_dir", type=Path)
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "env-check":
            print(json.dumps(_env_check(), ensure_ascii=False, indent=2))
            return 0
        if args.command == "desktop":
            return launch_desktop()
        if args.command == "pqc-check":
            print(json.dumps(pqc_status(), ensure_ascii=False, indent=2))
            return 0
        if args.command == "pqc-policy":
            res = lookup_policy_code(args.code)
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0 if res.get("ok") else 1
        if args.command == "pqc-audit":
            print(json.dumps(audit_envelope_dir(args.target_dir), ensure_ascii=False, indent=2))
            return 0

        engine = RustDataEngine(
            bridge=args.bridge,
            binary_path=args.engine_bin,
            require_rust=args.require_rust,
        )

        if args.command == "validate":
            print(json.dumps(engine.validate_package(args.package), ensure_ascii=False, indent=2))
            return 0

        if args.command == "clean":
            res = engine.clean_file(
                args.input_file,
                data_type=args.data_type,
                min_level=args.min_level,
                redact_pii=args.redact_pii,
                dedup=not args.no_dedup,
                max_chars=args.max_chars,
            )
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0

        if args.command == "inspect-db":
            print(json.dumps(engine.inspect_db(args.db_path), ensure_ascii=False, indent=2))
            return 0

        clean_opts = {
            "data_type": args.data_type,
            "min_level": args.min_level,
            "redact_pii": args.redact_pii,
            "dedup": not args.no_dedup,
            "max_chars": args.max_chars,
        }
        router = BranchRouter.from_rule_file(args.rules, explicit_choices=_parse_choices(args.choose))
        runner = WorkflowAutomationRunner(
            engine=engine,
            router=router,
            allow_scripts=not args.no_scripts,
            script_timeout=args.script_timeout,
            clean_options=clean_opts,
            pqc_seal=bool(getattr(args, "pqc_seal", False)),
        )

        if args.command == "run":
            rep = runner.process_file(args.package, args.input_file, output_dir=args.output_dir)
            print(json.dumps(rep, ensure_ascii=False, indent=2))
            return 0 if rep["ok"] else 1

        if args.command == "batch":
            summary = runner.run_batch(args.package, args.input_dir, args.output_dir)
            print(json.dumps(summary, ensure_ascii=False, indent=2))
            return 0 if summary["ok"] else 1

        if args.command == "watch":
            print(f"[WATCH] engine={engine.backend_name} input={args.input_dir} output={args.output_dir}", flush=True)
            runner.watch_directory(
                args.package,
                args.input_dir,
                args.output_dir,
                interval_sec=args.interval,
                on_event=lambda msg: print(msg, flush=True),
            )
            return 0

    except (EngineError, ValueError, OSError, RuntimeError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
