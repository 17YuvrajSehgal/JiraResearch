from __future__ import annotations

import unittest
from pathlib import Path

from jira_research.config import load_config
from jira_research.pipeline import run_pipeline


class PipelineTests(unittest.TestCase):
    def test_pipeline_writes_artifacts_and_generates_families(self) -> None:
        config = load_config(Path("configs/default.toml"))
        config.paths.artifacts_dir = Path("artifacts/test_pipeline_run").resolve()
        payload = run_pipeline(config)
        self.assertTrue((config.paths.artifacts_dir / "alignment_metrics.json").exists())
        self.assertTrue((config.paths.artifacts_dir / "diagnostic_artifacts.json").exists())
        self.assertGreaterEqual(len(payload["issue_families"]), 1)
        self.assertGreaterEqual(len(payload["artifacts"]), 2)

    def test_ticket_only_pipeline_skips_alignment_and_still_generates_families(self) -> None:
        config = load_config(Path("configs/ticket_only.toml"))
        config.paths.artifacts_dir = Path("artifacts/test_ticket_only_run").resolve()
        payload = run_pipeline(config)
        self.assertEqual(payload["mode"], "ticket_only")
        self.assertEqual(payload["alignment_metrics"]["status"], "skipped")
        self.assertGreaterEqual(len(payload["issue_families"]), 1)
        self.assertGreaterEqual(len(payload["artifacts"]), 1)
        self.assertIsNone(payload["structured_source"])


if __name__ == "__main__":
    unittest.main()
