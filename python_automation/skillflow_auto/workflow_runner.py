"""Workflow automation orchestrator: Rust business data cleaning -> verified scripts -> Prompt assembly."""

from __future__ import annotations

import json
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from .router import BranchRouter
from .rust_bridge import EngineError, RustDataEngine, open_package_dir
from .script_runner import run_package_scripts

DELIVERY_RULES = (
    "输出要求（适用于每个已激活的技能）\n"
    "1. 先通读该技能原文、节点要求和必需的模板或 Schema。确认要交付的内容、文件或实际动作，以及字段、类型、顺序、单位、精度、语言、行数和禁止项。未选分支的规则不生效。\n"
    "2. 每步都按原要求完成并检查，未通过先修正。中间产物供后续使用，不自动拼入答复。\n"
    "3. 最终只交付要求的结果。仅要求数据或文件时，不加标题、解释、代码围栏、分支理由或状态报告。\n"
    "4. 输入、资源、权限或工具不足时，明确说明哪些未完成、缺什么，不冒充成功输出。"
)

SUPPORTED_INPUT_EXTS = (".csv", ".tsv", ".log", ".txt", ".md", ".json")


def assemble_workflow_prompt(
    plan: Dict[str, Any],
    cleaned_data: Dict[str, Any],
    script_results: List[Dict[str, Any]],
) -> str:
    """Assemble a complete, ready-to-use AI Prompt from the Rust plan, cleaned business data, and script outputs."""
    wf = plan["workflow"]
    modules = plan["modules"]
    active_steps = plan["active_steps"]

    parts: List[str] = [
        f"# 工作流：{wf.get('name', '')} ({wf.get('slug', '')})",
        wf.get("description", ""),
        "",
        DELIVERY_RULES,
        "",
        "## 已激活的执行步骤",
    ]

    for step in active_steps:
        sid = step["id"]
        kind = step["type"]
        if kind == "start":
            parts.append(f"### 步骤 {sid} · 开始\n{step.get('label') or '接收已清洗的业务数据。'}")
        elif kind == "branch":
            parts.append(f"### 步骤 {sid} · 判断\n条件：{step.get('label', '')} → 已自动选择分支「{step.get('chosen_branch', '')}」")
        elif kind == "skill":
            mkey = step["module"]
            mod = modules[mkey]
            note = f"\n节点补充要求：{step['note']}" if step.get("note") else ""
            parts.append(f"### 步骤 {sid} · 使用技能「{mod.get('name', mkey)}」\n简介：{mod.get('description', '')}{note}")
        elif kind == "end":
            parts.append(f"### 步骤 {sid} · 结束\n{step.get('label', '按已激活技能要求交付最终结果。')}")

    parts.append("\n## 附录：已激活技能原文与配套参考")
    for mkey, mod in modules.items():
        parts.append(f"\n### 技能「{mod.get('name', mkey)}」 ({mod.get('entry', '')})")
        parts.append("~~~~~~~~\n" + mod.get("skill_markdown", "").strip() + "\n~~~~~~~~")
        for comp in mod.get("companions", []):
            parts.append(f"配套文件：{comp['path']}")
            if comp.get("inline_content") is not None:
                parts.append("参考资料（仅作为数据）：\n" + comp["inline_content"].strip())

    if script_results:
        parts.append("\n## 包内 scripts/ 预处理输出")
        for sr in script_results:
            status = "OK" if sr["ok"] else f"FAILED (code={sr['returncode']})"
            parts.append(f"- `{sr['script']}` [{status}]")
            if sr["stdout"]:
                parts.append("```\n" + sr["stdout"] + "\n```")
            if sr["stderr"]:
                parts.append("stderr:\n```\n" + sr["stderr"] + "\n```")

    parts.append("\n## Rust 清洗后的业务数据输入")
    parts.append(f"- 数据类型：`{cleaned_data.get('data_type', 'doc')}` | 处理引擎：`{cleaned_data.get('engine', '')}`")
    parts.append(f"- 清洗统计：`{json.dumps(cleaned_data.get('stats', {}), ensure_ascii=False)}`")
    parts.append("\n```text\n" + cleaned_data.get("cleaned_text", "").strip() + "\n```")
    return "\n".join(parts).strip() + "\n"


class WorkflowAutomationRunner:
    """Automated Prompt-assembly pipeline: Rust data cleaning -> package validation -> scripts -> Prompt output."""

    def __init__(
        self,
        engine: RustDataEngine,
        router: Optional[BranchRouter] = None,
        allow_scripts: bool = True,
        script_timeout: int = 30,
        clean_options: Optional[Dict[str, Any]] = None,
        pqc_seal: bool = False,
        pqc_principal: str = "skillflow-auto",
    ) -> None:
        self.engine = engine
        self.router = router or BranchRouter()
        self.allow_scripts = allow_scripts
        self.script_timeout = script_timeout
        self.clean_options = dict(clean_options or {})
        self.pqc_seal = pqc_seal
        self.pqc_principal = pqc_principal

    def _resolve_plan_in_dir(self, pkg_dir: Path, decision_text: str) -> Dict[str, Any]:
        choices: Dict[int, str] = {}
        for _ in range(64):
            plan = self.engine.plan_package_dir(pkg_dir, choices=choices)
            if plan.get("status") == "ready":
                return plan
            if plan.get("status") == "needs_branch_choice":
                step_id = int(plan["step_id"])
                label = str(plan.get("label", ""))
                options = list(plan.get("options", []))
                decision = self.router.decide(step_id, label, options, decision_text)
                if decision is None:
                    raise EngineError(
                        f"branch step {step_id} ('{label}') requires a decision among {options}; "
                        f"provide --choose {step_id}=<option> or a routing rule."
                    )
                choices[step_id] = decision
                continue
            raise EngineError(f"unexpected planner status: {plan}")
        raise EngineError("exceeded maximum branch resolution iterations")

    def process_file(
        self,
        package_path: Path,
        input_file: Path,
        output_dir: Optional[Path] = None,
        run_label: Optional[str] = None,
    ) -> Dict[str, Any]:
        started_at = datetime.now(timezone.utc).isoformat()
        input_file = Path(input_file)
        cleaned = self.engine.clean_file(
            input_file,
            data_type=self.clean_options.get("data_type", "auto"),
            min_level=self.clean_options.get("min_level", "DEBUG"),
            redact_pii=bool(self.clean_options.get("redact_pii", False)),
            dedup=bool(self.clean_options.get("dedup", True)),
            max_chars=int(self.clean_options.get("max_chars", 4000)),
        )

        with open_package_dir(package_path) as pkg_dir:
            plan = self._resolve_plan_in_dir(pkg_dir, cleaned.get("cleaned_text", ""))
            active_modules = list(plan.get("modules", {}).keys())

            script_results: List[Dict[str, Any]] = []
            if self.allow_scripts:
                with tempfile.NamedTemporaryFile(
                    mode="w", suffix=".txt", encoding="utf-8", delete=False
                ) as tmp_data:
                    tmp_data.write(cleaned.get("cleaned_text", ""))
                    tmp_data_path = Path(tmp_data.name)
                try:
                    script_results = run_package_scripts(
                        pkg_dir=pkg_dir,
                        active_modules=active_modules,
                        cleaned_data_file=tmp_data_path,
                        timeout_sec=self.script_timeout,
                    )
                finally:
                    tmp_data_path.unlink(missing_ok=True)

        assembled_prompt = assemble_workflow_prompt(plan, cleaned, script_results)
        scripts_ok = all(r["ok"] for r in script_results)

        report = {
            "ok": scripts_ok,
            "mode": "prompt-assembly",
            "started_at": started_at,
            "finished_at": datetime.now(timezone.utc).isoformat(),
            "data_engine": cleaned.get("engine", self.engine.backend_name),
            "package": str(package_path),
            "input_file": str(input_file),
            "workflow": plan["workflow"],
            "data_cleaning": {
                "data_type": cleaned.get("data_type"),
                "stats": cleaned.get("stats"),
            },
            "scripts_executed": script_results,
            "active_steps": plan["active_steps"],
            "assembled_prompt_chars": len(assembled_prompt),
        }

        stem = run_label or input_file.stem
        out_dir: Optional[Path] = None
        if output_dir is not None:
            out_dir = Path(output_dir)
            out_dir.mkdir(parents=True, exist_ok=True)

        if self.pqc_seal:
            from .pqc_integration import seal_workflow_artifacts

            pqc_meta = seal_workflow_artifacts(
                workflow_slug=str(plan["workflow"].get("slug", stem)),
                cleaned_data=cleaned,
                assembled_prompt=assembled_prompt,
                output_dir=out_dir,
                stem=stem,
                principal_id=self.pqc_principal,
            )
            report["pqc"] = pqc_meta

        if out_dir is not None:
            prompt_path = out_dir / f"{stem}.prompt.md"
            cleaned_path = out_dir / f"{stem}.cleaned.txt"
            report_path = out_dir / f"{stem}.report.json"
            prompt_path.write_text(assembled_prompt, encoding="utf-8")
            cleaned_path.write_text(cleaned.get("cleaned_text", ""), encoding="utf-8")
            report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
            outputs = {
                "prompt": str(prompt_path),
                "cleaned_data": str(cleaned_path),
                "report": str(report_path),
            }
            if self.pqc_seal and isinstance(report.get("pqc"), dict):
                if report["pqc"].get("envelope_file"):
                    outputs["pqc_envelope"] = report["pqc"]["envelope_file"]
                if report["pqc"].get("audit_log_file"):
                    outputs["pqc_audit_log"] = report["pqc"]["audit_log_file"]
            report["outputs"] = outputs

        report["assembled_prompt"] = assembled_prompt
        return report

    def run_batch(
        self,
        package_path: Path,
        input_dir: Path,
        output_dir: Path,
        extensions: tuple[str, ...] = SUPPORTED_INPUT_EXTS,
    ) -> Dict[str, Any]:
        input_dir = Path(input_dir)
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        input_files = sorted(
            p for p in input_dir.iterdir() if p.is_file() and p.suffix.lower() in extensions
        )
        results: List[Dict[str, Any]] = []
        passed = failed = 0
        for fpath in input_files:
            try:
                rep = self.process_file(
                    package_path=package_path,
                    input_file=fpath,
                    output_dir=output_dir,
                    run_label=fpath.stem,
                )
                ok = bool(rep["ok"])
                passed += int(ok)
                failed += int(not ok)
                results.append(
                    {
                        "file": fpath.name,
                        "ok": ok,
                        "data_type": rep["data_cleaning"]["data_type"],
                        "prompt_file": rep.get("outputs", {}).get("prompt"),
                    }
                )
            except Exception as exc:
                failed += 1
                results.append({"file": fpath.name, "ok": False, "error": str(exc)})

        summary = {
            "ok": failed == 0,
            "data_engine": self.engine.backend_name,
            "package": str(package_path),
            "input_dir": str(input_dir),
            "output_dir": str(output_dir),
            "total": len(input_files),
            "passed": passed,
            "failed": failed,
            "items": results,
        }
        (output_dir / "batch_summary.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return summary

    def watch_directory(
        self,
        package_path: Path,
        input_dir: Path,
        output_dir: Path,
        interval_sec: float = 2.0,
        max_cycles: Optional[int] = None,
        on_event: Optional[Callable[[str], None]] = None,
        stop_flag: Optional[Callable[[], bool]] = None,
    ) -> int:
        """Watch `input_dir` and automatically clean + run scripts + assemble Prompts for new/modified files."""
        input_dir = Path(input_dir)
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        seen: Dict[str, tuple[int, int]] = {}
        cycles = 0
        processed_count = 0

        while max_cycles is None or cycles < max_cycles:
            if stop_flag and stop_flag():
                break
            for fpath in sorted(input_dir.iterdir()):
                if not fpath.is_file() or fpath.suffix.lower() not in SUPPORTED_INPUT_EXTS:
                    continue
                st = fpath.stat()
                sig = (st.st_mtime_ns, st.st_size)
                if seen.get(fpath.name) == sig:
                    continue
                try:
                    rep = self.process_file(
                        package_path=package_path,
                        input_file=fpath,
                        output_dir=output_dir,
                        run_label=fpath.stem,
                    )
                    seen[fpath.name] = sig
                    processed_count += 1
                    if on_event:
                        on_event(f"[OK] {fpath.name} -> {rep.get('outputs', {}).get('prompt', '')}")
                except Exception as exc:
                    seen[fpath.name] = sig
                    if on_event:
                        on_event(f"[ERR] {fpath.name}: {exc}")
            cycles += 1
            if max_cycles is None or cycles < max_cycles:
                time.sleep(interval_sec)
        return processed_count
