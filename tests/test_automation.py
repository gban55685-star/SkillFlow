"""Structured verification suite for SkillFlow-Auto v2.2.0 (data cleaning + scripts + batch/watch + adversarial)."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from skillflow_auto.cli import main as cli_main
from skillflow_auto.router import BranchRouter
from skillflow_auto.rust_bridge import EngineError, RustDataEngine
from skillflow_auto.script_runner import _python_cmd
from skillflow_auto.workflow_runner import WorkflowAutomationRunner

ROOT = Path(__file__).resolve().parent.parent
MEETING_ZIP = ROOT / "examples" / "meeting-actions.zip"
STRICT_JSON_ZIP = ROOT / "examples" / "strict-json.zip"


def _make_package_with_branch_and_script(root: Path) -> Path:
    """Create a valid skillflow/v2 package with a 2-way branch and a module script."""
    mod_a = root / "references" / "modules" / "m001"
    mod_a_scripts = mod_a / "scripts"
    mod_b = root / "references" / "modules" / "m002"
    mod_a_scripts.mkdir(parents=True)
    mod_b.mkdir(parents=True)

    (mod_a / "SKILL.md").write_text("# Incident Analyzer\n输出结构化故障分析。", encoding="utf-8")
    (mod_a_scripts / "count_lines.py").write_text(
        "import os, pathlib\n"
        "p = pathlib.Path(os.environ['SKILLFLOW_CLEANED_DATA_FILE'])\n"
        "lines = [x for x in p.read_text('utf-8').splitlines() if x.strip()]\n"
        "print(f'CLEANED_LINE_COUNT={len(lines)}')\n",
        encoding="utf-8",
    )
    (mod_b / "SKILL.md").write_text("# General Summary\n输出常规摘要。", encoding="utf-8")
    (root / "SKILL.md").write_text("# Ops Workflow\n", encoding="utf-8")
    (root / "PROMPT.txt").write_text("prompt\n", encoding="utf-8")

    wf = {
        "format": "skillflow/v2",
        "slug": "ops-triage",
        "name": "运维数据分流",
        "description": "清洗外部日志/CSV并组装 Prompt",
        "steps": [
            {"id": 1, "type": "start", "label": "", "note": "", "next": [{"to": 2, "label": ""}]},
            {
                "id": 2,
                "type": "branch",
                "label": "是否包含错误日志？",
                "note": "",
                "next": [{"to": 3, "label": "故障排查"}, {"to": 4, "label": "常规归档"}],
            },
            {"id": 3, "type": "skill", "label": "", "note": "", "module": "m001", "next": [{"to": 5, "label": ""}]},
            {"id": 4, "type": "skill", "label": "", "note": "", "module": "m002", "next": [{"to": 5, "label": ""}]},
            {"id": 5, "type": "end", "label": "输出 Prompt", "note": "", "next": []},
        ],
        "modules": [
            {"key": "m001", "name": "incident", "description": "故障分析", "entry": "references/modules/m001/SKILL.md"},
            {"key": "m002", "name": "summary", "description": "常规归档", "entry": "references/modules/m002/SKILL.md"},
        ],
    }
    (root / "workflow.json").write_text(json.dumps(wf, ensure_ascii=False, indent=2), encoding="utf-8")

    records = []
    for p in sorted(root.rglob("*")):
        if p.is_file():
            raw = p.read_bytes()
            records.append(
                {"path": p.relative_to(root).as_posix(), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
            )
    manifest = {"format": "skillflow-manifest/v1", "files": records}
    (root / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return root


class SkillFlowAutoV22Tests(unittest.TestCase):
    def setUp(self) -> None:
        require_rust = os.environ.get("SKILLFLOW_TEST_REQUIRE_RUST") == "1"
        self.engine = RustDataEngine(bridge="auto", require_rust=require_rust)

    def test_external_data_cleaning_csv_log_doc(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            csv_file = t / "orders.csv"
            csv_file.write_text(
                "user,email,phone\nAlice,alice@example.com,13800138000\nAlice,alice@example.com,13800138000\nbad_row\n",
                encoding="utf-8",
            )
            res_csv = self.engine.clean_file(csv_file, redact_pii=True)
            self.assertEqual(res_csv["data_type"], "csv")
            self.assertEqual(res_csv["stats"]["valid_rows"], 1)
            self.assertEqual(res_csv["stats"]["duplicates_removed"], 1)
            self.assertEqual(res_csv["stats"]["malformed_rows"], 1)
            self.assertIn("[REDACTED_EMAIL]", res_csv["cleaned_text"])
            self.assertIn("[REDACTED_NUMBER]", res_csv["cleaned_text"])

            log_file = t / "app.log"
            log_file.write_text(
                "\x1b[32mINFO boot ok\x1b[0m\nERROR db timeout\nERROR db timeout\nWARN slow query\n",
                encoding="utf-8",
            )
            res_log = self.engine.clean_file(log_file, min_level="WARN")
            self.assertEqual(res_log["data_type"], "log")
            self.assertEqual(res_log["stats"]["kept_lines"], 2)
            self.assertEqual(res_log["stats"]["collapsed_duplicates"], 1)
            self.assertIn("[x2]", res_log["cleaned_text"])

            doc_file = t / "notes.md"
            doc_file.write_text("<h1>周报</h1>\n\n重复段落\n\n重复段落\n", encoding="utf-8")
            res_doc = self.engine.clean_file(doc_file)
            self.assertEqual(res_doc["data_type"], "doc")
            self.assertEqual(res_doc["stats"]["duplicates_removed"], 1)
            self.assertNotIn("<h1>", res_doc["cleaned_text"])

    def test_official_zip_runs_bundled_scripts_and_assembles_prompt(self) -> None:
        runner = WorkflowAutomationRunner(engine=self.engine, allow_scripts=True)
        with tempfile.TemporaryDirectory() as tmp:
            in_file = Path(tmp) / "meeting.txt"
            out_dir = Path(tmp) / "out"
            in_file.write_text("周一例会：张三负责联调，周五上线。", encoding="utf-8")
            rep = runner.process_file(MEETING_ZIP, in_file, output_dir=out_dir)
            self.assertTrue(rep["ok"])
            self.assertEqual(rep["mode"], "prompt-assembly")
            self.assertTrue(any(s["script"] == "scripts/run.py --check" and s["ok"] for s in rep["scripts_executed"]))
            self.assertTrue((out_dir / "meeting.prompt.md").is_file())
            self.assertIn("Rust 清洗后的业务数据输入", rep["assembled_prompt"])

    def test_branch_routing_and_module_script_execution(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            pkg = _make_package_with_branch_and_script(t / "pkg")
            log_in = t / "prod.log"
            log_in.write_text("INFO ok\nERROR disk full\nERROR disk full\n", encoding="utf-8")
            router = BranchRouter(
                rules=[
                    {"step_id": 2, "match_keywords": ["ERROR"], "choose": "故障排查"},
                    {"step_id": 2, "default": True, "choose": "常规归档"},
                ]
            )
            runner = WorkflowAutomationRunner(
                engine=self.engine,
                router=router,
                allow_scripts=True,
                clean_options={"min_level": "WARN"},
            )
            rep = runner.process_file(pkg, log_in, output_dir=t / "out")
            self.assertTrue(rep["ok"])
            self.assertIn("CLEANED_LINE_COUNT=1", rep["assembled_prompt"])

    def test_single_file_build_runs_package_scripts_itself(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "probe.py"
            script.write_text("import sys\nprint('参数', sys.argv[1:])\nsys.exit(3)\n", encoding="utf-8")
            with mock.patch.object(sys, "frozen", True, create=True):
                cmd = _python_cmd(script, "a b")
            entry = "from skillflow_auto.script_runner import run_embedded_script; run_embedded_script()"
            proc = subprocess.run(
                [cmd[0], "-c", entry, *cmd[1:]], capture_output=True, encoding="utf-8", check=False
            )
            self.assertEqual(proc.returncode, 3, proc.stderr)
            self.assertEqual(proc.stdout.strip(), "参数 ['a b']")

    def test_batch_and_watch_mixed_business_files(self) -> None:
        runner = WorkflowAutomationRunner(engine=self.engine, allow_scripts=True, clean_options={"redact_pii": True})
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            in_dir = t / "inbox"
            out_dir = t / "outbox"
            in_dir.mkdir()
            (in_dir / "sales.csv").write_text("id,email\n1,a@b.com\n1,a@b.com\n", encoding="utf-8")
            (in_dir / "server.log").write_text("INFO hi\nERROR crash\n", encoding="utf-8")

            summary = runner.run_batch(STRICT_JSON_ZIP, in_dir, out_dir)
            self.assertTrue(summary["ok"])
            self.assertEqual(summary["total"], 2)
            self.assertTrue((out_dir / "sales.prompt.md").is_file())
            self.assertTrue((out_dir / "server.prompt.md").is_file())

            # Watch mode picks up newly dropped file
            watch_out = t / "watch_out"
            events = []
            count = runner.watch_directory(
                MEETING_ZIP, in_dir, watch_out, interval_sec=0.05, max_cycles=1, on_event=events.append
            )
            self.assertEqual(count, 2)
            self.assertEqual(len(events), 2)

    def test_adversarial_tampered_script_blocked_before_execution(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            pkg = _make_package_with_branch_and_script(t / "pkg")
            # Tamper with module script (same byte length to specifically exercise SHA-256)
            script = pkg / "references" / "modules" / "m001" / "scripts" / "count_lines.py"
            orig = script.read_bytes()
            script.write_bytes(b"#" + orig[1:])
            in_file = t / "err.log"
            in_file.write_text("ERROR boom\n", encoding="utf-8")
            runner = WorkflowAutomationRunner(engine=self.engine, allow_scripts=True)
            with self.assertRaises(EngineError) as ctx:
                runner.process_file(pkg, in_file)
            self.assertIn("sha256", str(ctx.exception).lower())

    def test_adversarial_zip_traversal_and_env_check_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            evil_zip = Path(tmp) / "evil.zip"
            with zipfile.ZipFile(evil_zip, "w") as zf:
                zf.writestr("../escape.txt", "boom")
            with self.assertRaises(EngineError):
                self.engine.validate_package(evil_zip)
        self.assertEqual(cli_main(["env-check"]), 0)


if __name__ == "__main__":
    unittest.main()
