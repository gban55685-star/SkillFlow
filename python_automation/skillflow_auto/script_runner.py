"""Controlled execution of verified SkillFlow package `scripts/`."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional


def run_package_scripts(
    pkg_dir: Path,
    active_modules: List[str],
    cleaned_data_file: Optional[Path] = None,
    timeout_sec: int = 30,
) -> List[Dict[str, Any]]:
    """Run verified Python scripts bundled in the SkillFlow package.

    Executes:
    1. Top-level `scripts/run.py --check` (if present, official SkillFlow self-check)
    2. Any Python scripts under active modules' `references/modules/<key>/scripts/*.py`

    Always called AFTER `manifest.json` SHA-256 verification.
    """
    results: List[Dict[str, Any]] = []
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    if cleaned_data_file is not None:
        env["SKILLFLOW_CLEANED_DATA_FILE"] = str(cleaned_data_file)

    top_run = pkg_dir / "scripts" / "run.py"
    if top_run.is_file():
        results.append(
            _exec_one(
                cmd=[sys.executable, str(top_run), "--check"],
                rel_path="scripts/run.py --check",
                cwd=pkg_dir,
                env=env,
                timeout_sec=timeout_sec,
            )
        )

    for mod_key in active_modules:
        mod_scripts_dir = pkg_dir / "references" / "modules" / mod_key / "scripts"
        if not mod_scripts_dir.is_dir():
            continue
        for script_path in sorted(mod_scripts_dir.glob("*.py")):
            rel = script_path.relative_to(pkg_dir).as_posix()
            cmd = [sys.executable, str(script_path)]
            if cleaned_data_file is not None:
                cmd.append(str(cleaned_data_file))
            results.append(
                _exec_one(
                    cmd=cmd,
                    rel_path=rel,
                    cwd=pkg_dir,
                    env=env,
                    timeout_sec=timeout_sec,
                )
            )
    return results


def _exec_one(
    cmd: List[str],
    rel_path: str,
    cwd: Path,
    env: Dict[str, str],
    timeout_sec: int,
) -> Dict[str, Any]:
    try:
        proc = subprocess.run(
            cmd,
            cwd=cwd,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_sec,
            check=False,
        )
        return {
            "script": rel_path,
            "ok": proc.returncode == 0,
            "returncode": proc.returncode,
            "stdout": proc.stdout.strip(),
            "stderr": proc.stderr.strip(),
        }
    except subprocess.TimeoutExpired:
        return {
            "script": rel_path,
            "ok": False,
            "returncode": -1,
            "stdout": "",
            "stderr": f"script timed out after {timeout_sec}s",
        }
    except OSError as exc:
        return {
            "script": rel_path,
            "ok": False,
            "returncode": -1,
            "stdout": "",
            "stderr": str(exc),
        }
