from __future__ import annotations

import unittest
from pathlib import Path

from jira_research.config import load_config
from jira_research.ingest import load_ticket_records
from jira_research.normalize import normalize_tickets


class NormalizeTests(unittest.TestCase):
    def test_ticket_normalization_removes_boilerplate_and_applies_aliases(self) -> None:
        config = load_config(Path("configs/default.toml"))
        tickets = load_ticket_records(config.paths.tickets)
        normalized = normalize_tickets(
            tickets,
            boilerplate_markers=config.boilerplate_markers,
            component_aliases=config.component_aliases,
        )
        repeated_auth_ticket = next(ticket for ticket in normalized if ticket.ticket_id == "JR-3")
        self.assertIn("authservice", repeated_auth_ticket.components)
        self.assertNotIn("Actual result", repeated_auth_ticket.description)
        self.assertIn("1.2.3", next(ticket for ticket in normalized if ticket.ticket_id == "JR-1").versions)


if __name__ == "__main__":
    unittest.main()
