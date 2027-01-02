"""Unified integration tests verifying SkillFlow 2.2.0 + SkillFlow-PQC v3.2.0 working together."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "python_automation"))

from skillflow_auto.cli import main as cli_main
from skillflow_auto.pqc_integration import audit_envelope_dir, lookup_policy_code, pqc_status
from skillflow_auto.rust_bridge import RustDataEngine
from skillflow_auto.workflow_runner import WorkflowAutomationRunner

MEETING_ZIP = ROOT / "examples" / "meeting-actions.zip"


class TestSkillFlowUnifiedPqcIntegration(unittest.TestCase):
    def test_pqc_status_and_policy_lookup(self) -> None:
        st = pqc_status()
        self.assertTrue(st["pqc_ready"], f"Expected PQC kernel ready, got: {st}")
        self.assertIsNotNone(st["policy_catalog"])

        pol = lookup_policy_code("SF-POL-001")
        self.assertTrue(pol["ok"])
        self.assertEqual(pol["policy"]["code"], "SF-POL-001")

    def test_workflow_runner_with_pqc_seal_and_cbom_audit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            notes = tmp_path / "meeting.md"
            notes.write_text("# 周会纪要\n- 张三负责在周五前完成 PQC 网关压测\n- 李四整理发布清单\n", encoding="utf-8")
            out_dir = tmp_path / "out"

            engine = RustDataEngine(bridge="auto", require_rust=False)
            runner = WorkflowAutomationRunner(engine=engine, pqc_seal=True)
            rep = runner.process_file(MEETING_ZIP, notes, output_dir=out_dir)

            self.assertTrue(rep["ok"])
            self.assertIn("pqc", rep)
            self.assertTrue(rep["pqc"]["parent_chain_verified"])
            self.assertEqual(len(rep["pqc"]["audit_indices"]), 2)
            self.assertTrue(Path(rep["outputs"]["prompt"]).exists())
            self.assertTrue(Path(rep["outputs"]["pqc_envelope"]).exists())
            self.assertTrue(Path(rep["outputs"]["pqc_audit_log"]).exists())

            cbom = audit_envelope_dir(out_dir)
            self.assertEqual(cbom["total_artifacts"], 2)
            self.assertEqual(cbom["pqc_coverage_percent"], 100.0)

    def test_cli_pqc_commands(self) -> None:
        self.assertEqual(cli_main(["pqc-check"]), 0)
        self.assertEqual(cli_main(["pqc-policy", "SF-POL-006"]), 0)
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            notes = tmp_path / "notes.md"
            notes.write_text("会议记录：确认发布时间。\n", encoding="utf-8")
            out_dir = tmp_path / "cli_out"
            rc = cli_main([
                "run",
                str(MEETING_ZIP),
                "--input-file",
                str(notes),
                "--output-dir",
                str(out_dir),
                "--pqc-seal",
            ])
            self.assertEqual(rc, 0)
            self.assertEqual(cli_main(["pqc-audit", str(out_dir)]), 0)
            env_json = json.loads((out_dir / "notes.pqc_envelope.json").read_text(encoding="utf-8"))
            self.assertEqual(env_json["format"], "skillflow-pqc-bundle/v3.2")


if __name__ == "__main__":
    unittest.main()
