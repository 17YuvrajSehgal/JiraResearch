from __future__ import annotations

import unittest

from jira_research.schema import CommentRecord, IssueLinkRecord, ProjectRecord, RepositoryRecord, VersionRecord
from jira_research.ingest.tawos import (
    _build_issue_query,
    _decode_mysql_batch_value,
    _map_issue_rows_to_issues,
    _map_issues_to_ticket_records,
)
from jira_research.config import TAWOSSettings


class TAWOSTests(unittest.TestCase):
    def test_issue_query_respects_scope(self) -> None:
        settings = TAWOSSettings(
            enabled=True,
            host="127.0.0.1",
            port=3306,
            user="root",
            database="TAWOS",
            project_keys=["MESOS", "SERVER"],
            issue_types=["Bug"],
            only_resolved=True,
            limit=100,
        )
        query = _build_issue_query(settings)
        self.assertIn("p.Project_Key IN ('MESOS', 'SERVER')", query)
        self.assertIn("i.Type IN ('Bug')", query)
        self.assertIn("i.Resolution IS NOT NULL", query)
        self.assertIn("LIMIT 100", query)

    def test_maps_tawos_rows_to_structured_issue_and_ticket_records(self) -> None:
        issue_rows = [
            {
                "issue_id": "1",
                "jira_issue_id": "10001",
                "ticket_id": "MESOS-1",
                "issue_url": "https://example.invalid/browse/MESOS-1",
                "title": "Scheduler bug in Mesos",
                "description_text": "Agent fails to recover after restart.",
                "description_raw": "",
                "description_code": "",
                "issue_type": "Bug",
                "priority": "Major",
                "status": "Resolved",
                "resolution": "Fixed",
                "created_at": "2020-01-01T00:00:00Z",
                "estimation_at": "2020-01-01T01:00:00Z",
                "updated_at": "2020-01-02T00:00:00Z",
                "resolved_at": "2020-01-03T00:00:00Z",
                "pull_request_url": "https://example.invalid/pr/1",
                "story_point": "5",
                "timespent": "60",
                "resolution_time_minutes": "120",
                "in_progress_minutes": "90",
                "total_effort_minutes": "140",
                "title_changed_after_estimation": "0",
                "description_changed_after_estimation": "1",
                "story_point_changed_after_estimation": "0",
                "creator_id": "10",
                "reporter_id": "11",
                "assignee_id": "12",
                "project_id": "20",
                "sprint_id": "30",
            }
        ]
        comments = [
            CommentRecord(
                comment_id="501",
                issue_id="1",
                author_id="12",
                body_text="We reproduced the scheduler failure.",
            )
        ]
        links = [
            IssueLinkRecord(
                link_id="900",
                issue_id="1",
                target_issue_id="2",
                target_issue_key="MESOS-2",
                name="Duplicate",
                direction="OUTBOUND",
            )
        ]
        issues = _map_issue_rows_to_issues(
            issue_rows,
            comments=comments,
            change_logs=[],
            links=links,
            component_edges={"1": ["300"]},
            affected_version_edges={"1": ["401"]},
            fix_version_edges={"1": ["400"]},
        )
        tickets = _map_issues_to_ticket_records(
            issues,
            comments=comments,
            components=[],
            versions=[
                VersionRecord(version_id="400", name="1.2.0"),
                VersionRecord(version_id="401", name="1.1.0"),
            ],
            projects=[ProjectRecord(project_id="20", project_key="MESOS", name="Mesos", repository_id="7")],
            repositories=[RepositoryRecord(repository_id="7", name="Apache")],
            links=links,
        )
        self.assertEqual(len(issues), 1)
        issue = issues[0]
        self.assertEqual(issue.issue_id, "1")
        self.assertEqual(issue.component_ids, ["300"])
        self.assertEqual(issue.fix_version_ids, ["400"])
        self.assertEqual(len(tickets), 1)
        ticket = tickets[0]
        self.assertEqual(ticket.ticket_id, "MESOS-1")
        self.assertEqual(ticket.project, "MESOS")
        self.assertEqual(ticket.components, [])
        self.assertIn("1.2.0", ticket.versions)
        self.assertIn("Bug", ticket.labels)
        self.assertEqual(ticket.metadata["source"], "tawos_mysql")
        self.assertEqual(ticket.metadata["repository_name"], "Apache")
        self.assertEqual(ticket.resolution_notes, "")

    def test_decode_mysql_batch_value_restores_escaped_whitespace(self) -> None:
        self.assertEqual(
            _decode_mysql_batch_value(r"first line\nsecond line\tvalue"),
            "first line\nsecond line\tvalue",
        )


if __name__ == "__main__":
    unittest.main()
