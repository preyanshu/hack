from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class CliSmokeTest(unittest.TestCase):
    def test_cli_generates_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            output_dir = Path(tmp_dir) / "output"
            docs_dir = Path(tmp_dir) / "docs"
            cmd = [
                "python3",
                "-m",
                "src.mq_optimizer.cli",
                "--input",
                str(ROOT / "sample_inputs" / "sample_mq_inventory.csv"),
                "--output-dir",
                str(output_dir),
                "--docs-dir",
                str(docs_dir),
                "--with-mock-llm",
                "--routing-mode",
                "backbone",
            ]
            subprocess.run(cmd, cwd=ROOT, check=True)

            complexity = json.loads((output_dir / "complexity_report.json").read_text(encoding="utf-8"))
            self.assertIn("as_is", complexity)
            self.assertIn("target", complexity)
            explanations = json.loads((output_dir / "explanations.json").read_text(encoding="utf-8"))
            quality = json.loads((output_dir / "data_quality_report.json").read_text(encoding="utf-8"))
            policy = json.loads((output_dir / "policy_violations.json").read_text(encoding="utf-8"))
            self.assertTrue((output_dir / "target_topology.csv").exists())
            self.assertTrue((output_dir / "explanations.json").exists())
            self.assertTrue((output_dir / "llm_enrichment.json").exists())
            self.assertTrue((output_dir / "decision_trace.json").exists())
            self.assertTrue((docs_dir / "topology_summary.md").exists())
            self.assertTrue((docs_dir / "llm_prompt_library.json").exists())
            self.assertTrue((docs_dir / "judge_notes.md").exists())
            self.assertIn("score_breakdown", explanations["assignments"][0])
            self.assertIn("input_quality_score", quality)
            self.assertIn("safe_to_provision", policy)


if __name__ == "__main__":
    unittest.main()
