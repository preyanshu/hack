from __future__ import annotations

import csv
import json
import subprocess
import tempfile
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class ConstraintTests(unittest.TestCase):
    def test_same_qm_flows_do_not_create_channels(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            output_dir = Path(tmp_dir) / "output"
            docs_dir = Path(tmp_dir) / "docs"
            subprocess.run(
                [
                    "python3",
                    "-m",
                    "src.mq_optimizer.cli",
                    "--input",
                    str(ROOT / "sample_inputs" / "sample_mq_inventory.csv"),
                    "--output-dir",
                    str(output_dir),
                    "--docs-dir",
                    str(docs_dir),
                ],
                cwd=ROOT,
                check=True,
            )

            with (output_dir / "target_topology.csv").open("r", encoding="utf-8", newline="") as handle:
                rows = list(csv.DictReader(handle))
            payment_rows = [row for row in rows if row["queue_name"] == "PAYMENT.REQUEST"]
            self.assertEqual(len(payment_rows), 1)
            self.assertEqual(payment_rows[0]["channel_sender"], "")
            self.assertEqual(payment_rows[0]["xmit_q_name"], "")

    def test_policy_violation_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            output_dir = Path(tmp_dir) / "output"
            docs_dir = Path(tmp_dir) / "docs"
            subprocess.run(
                [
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
                ],
                cwd=ROOT,
                check=True,
            )

            policy = json.loads((output_dir / "policy_violations.json").read_text(encoding="utf-8"))
            self.assertFalse(policy["safe_to_provision"])
            self.assertTrue(any(item["severity"] == "high" for item in policy["violations"]))


if __name__ == "__main__":
    unittest.main()
