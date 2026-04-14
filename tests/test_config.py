from __future__ import annotations

import unittest
from pathlib import Path

from jira_research.config import load_config


class ConfigTests(unittest.TestCase):
    def test_load_config_resolves_paths(self) -> None:
        config = load_config(Path("configs/default.toml"))
        self.assertEqual(config.name, "jira-runtime-research")
        self.assertTrue(config.paths.tickets.exists())
        self.assertTrue(config.paths.runtime_windows.exists())
        self.assertEqual(config.component_aliases["authsvc"], "authservice")

    def test_load_tawos_config(self) -> None:
        config = load_config(Path("configs/tawos.toml"))
        self.assertEqual(config.ticket_source, "tawos")
        self.assertEqual(config.tawos.database, "TAWOS")
        self.assertIn("MESOS", config.tawos.project_keys)


if __name__ == "__main__":
    unittest.main()
