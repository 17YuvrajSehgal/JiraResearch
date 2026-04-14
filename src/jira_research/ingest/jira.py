from __future__ import annotations

from pathlib import Path
from typing import Any

from ..schema import TicketRecord
from ..utils import read_json, read_json_lines


def _load_records(path: Path) -> list[dict[str, Any]]:
    if path.suffix.lower() == ".jsonl":
        return read_json_lines(path)
    payload = read_json(path)
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        if "tickets" in payload and isinstance(payload["tickets"], list):
            return payload["tickets"]
        if "issues" in payload and isinstance(payload["issues"], list):
            return payload["issues"]
    raise ValueError(f"Unsupported ticket payload in {path}")


def load_ticket_records(path: str | Path) -> list[TicketRecord]:
    records = _load_records(Path(path))
    return [TicketRecord.from_dict(record) for record in records]


def load_public_jira_metadata(
    sources_path: str | Path | None,
    fields_path: str | Path | None = None,
) -> dict[str, Any]:
    metadata: dict[str, Any] = {}
    if sources_path and Path(sources_path).exists():
        metadata["sources"] = read_json(Path(sources_path))
    if fields_path and Path(fields_path).exists():
        metadata["field_information"] = read_json(Path(fields_path))
    return metadata


def build_data_inventory(
    public_metadata: dict[str, Any],
    ticket_records: list[TicketRecord],
) -> dict[str, Any]:
    source_count = len(public_metadata.get("sources", {}))
    field_repos = len(public_metadata.get("field_information", {}))
    project_counts: dict[str, int] = {}
    field_presence = {
        "description": 0,
        "comments": 0,
        "labels": 0,
        "components": 0,
        "resolution_notes": 0,
        "versions": 0,
    }
    for ticket in ticket_records:
        project_counts[ticket.project] = project_counts.get(ticket.project, 0) + 1
        if ticket.description:
            field_presence["description"] += 1
        if ticket.comments:
            field_presence["comments"] += 1
        if ticket.labels:
            field_presence["labels"] += 1
        if ticket.components:
            field_presence["components"] += 1
        if ticket.resolution_notes:
            field_presence["resolution_notes"] += 1
        if ticket.versions:
            field_presence["versions"] += 1
    return {
        "public_jira_repo_count": source_count,
        "public_jira_field_repo_count": field_repos,
        "ticket_count": len(ticket_records),
        "projects": project_counts,
        "ticket_field_presence": field_presence,
    }
