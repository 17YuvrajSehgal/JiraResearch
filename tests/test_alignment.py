from __future__ import annotations

import unittest
from pathlib import Path

from jira_research.align import evaluate_rankings, run_alignment_baselines
from jira_research.config import load_config
from jira_research.ingest import load_alignment_labels, load_runtime_windows, load_ticket_records
from jira_research.normalize import normalize_runtime_windows, normalize_tickets


class AlignmentTests(unittest.TestCase):
    def test_hybrid_alignment_finds_expected_window(self) -> None:
        config = load_config(Path("configs/default.toml"))
        tickets = normalize_tickets(
            load_ticket_records(config.paths.tickets),
            boilerplate_markers=config.boilerplate_markers,
            component_aliases=config.component_aliases,
        )
        windows = normalize_runtime_windows(load_runtime_windows(config.paths.runtime_windows))
        labels = load_alignment_labels(config.paths.benchmark)
        runs = run_alignment_baselines(
            tickets,
            windows,
            hybrid_weights=config.alignment_weights,
            top_k=config.baseline_k,
        )
        hybrid_top = runs["hybrid"]["JR-1"][0]
        self.assertEqual(hybrid_top.window_id, "win-auth-1")
        self.assertGreaterEqual(
            evaluate_rankings(runs["hybrid"], labels, k=3)["hit@3"],
            evaluate_rankings(runs["timestamp_only"], labels, k=3)["hit@3"],
        )


if __name__ == "__main__":
    unittest.main()
