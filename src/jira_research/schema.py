from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any

from .utils import isoformat_or_none, parse_datetime


def _serialize(value: Any) -> Any:
    if isinstance(value, datetime):
        return isoformat_or_none(value)
    if isinstance(value, list):
        return [_serialize(item) for item in value]
    if isinstance(value, dict):
        return {key: _serialize(item) for key, item in value.items()}
    return value


@dataclass(slots=True)
class TicketRecord:
    ticket_id: str
    project: str
    title: str
    description: str = ""
    comments: list[str] = field(default_factory=list)
    labels: list[str] = field(default_factory=list)
    components: list[str] = field(default_factory=list)
    created_at: datetime | None = None
    updated_at: datetime | None = None
    resolved_at: datetime | None = None
    resolution_notes: str = ""
    links: list[str] = field(default_factory=list)
    versions: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "TicketRecord":
        comments = payload.get("comments", [])
        if isinstance(comments, str):
            comments = [comments]
        normalized_comments = [
            item.get("body", "") if isinstance(item, dict) else str(item) for item in comments
        ]
        components = payload.get("components") or payload.get("component_names") or []
        labels = payload.get("labels") or []
        versions = payload.get("versions") or payload.get("fix_versions") or []
        links = payload.get("links") or payload.get("issue_links") or []
        metadata = payload.get("metadata", {})
        if not isinstance(metadata, dict):
            metadata = {"raw_metadata": metadata}
        return cls(
            ticket_id=str(payload.get("ticket_id") or payload.get("key") or payload.get("id")),
            project=str(payload.get("project") or payload.get("project_key") or "unknown"),
            title=str(payload.get("title") or payload.get("summary") or ""),
            description=str(payload.get("description") or ""),
            comments=normalized_comments,
            labels=[str(item) for item in labels],
            components=[str(item) for item in components],
            created_at=parse_datetime(payload.get("created_at") or payload.get("created")),
            updated_at=parse_datetime(payload.get("updated_at") or payload.get("updated")),
            resolved_at=parse_datetime(payload.get("resolved_at") or payload.get("resolution_date")),
            resolution_notes=str(
                payload.get("resolution_notes") or payload.get("resolution") or ""
            ),
            links=[str(item) for item in links],
            versions=[str(item) for item in versions],
            metadata=metadata,
        )

    def to_dict(self) -> dict[str, Any]:
        return _serialize(asdict(self))


@dataclass(slots=True)
class RepositoryRecord:
    repository_id: str
    name: str = ""
    description: str = ""
    url: str = ""

    def to_dict(self) -> dict[str, Any]:
        return _serialize(asdict(self))


@dataclass(slots=True)
class ProjectRecord:
    project_id: str
    project_key: str
    name: str = ""
    url: str = ""
    description: str = ""
    start_date: datetime | None = None
    last_update_date: datetime | None = None
    repository_id: str = ""

    def to_dict(self) -> dict[str, Any]:
        return _serialize(asdict(self))


@dataclass(slots=True)
class UserRecord:
    user_id: str
    project_id: str = ""

    def to_dict(self) -> dict[str, Any]:
        return _serialize(asdict(self))


@dataclass(slots=True)
class SprintRecord:
    sprint_id: str
    jira_id: str = ""
    name: str = ""
    state: str = ""
    start_date: datetime | None = None
    end_date: datetime | None = None
    activated_date: datetime | None = None
    complete_date: datetime | None = None
    project_id: str = ""

    def to_dict(self) -> dict[str, Any]:
        return _serialize(asdict(self))


@dataclass(slots=True)
class VersionRecord:
    version_id: str
    jira_id: str = ""
    name: str = ""
    description: str = ""
    archived: bool | None = None
    released: bool | None = None
    release_date: datetime | None = None
    project_id: str = ""

    def to_dict(self) -> dict[str, Any]:
        return _serialize(asdict(self))


@dataclass(slots=True)
class ComponentRecord:
    component_id: str
    jira_id: str = ""
    name: str = ""
    description: str = ""
    project_id: str = ""

    def to_dict(self) -> dict[str, Any]:
        return _serialize(asdict(self))


@dataclass(slots=True)
class CommentRecord:
    comment_id: str
    issue_id: str
    author_id: str = ""
    created_at: datetime | None = None
    body_raw: str = ""
    body_text: str = ""
    body_code: str = ""

    def to_dict(self) -> dict[str, Any]:
        return _serialize(asdict(self))


@dataclass(slots=True)
class ChangeLogRecord:
    change_id: str
    issue_id: str
    author_id: str = ""
    field: str = ""
    from_value: str = ""
    to_value: str = ""
    from_string: str = ""
    to_string: str = ""
    change_type: str = ""
    created_at: datetime | None = None

    def to_dict(self) -> dict[str, Any]:
        return _serialize(asdict(self))


@dataclass(slots=True)
class IssueLinkRecord:
    link_id: str
    issue_id: str
    target_issue_id: str = ""
    target_issue_key: str = ""
    name: str = ""
    description: str = ""
    direction: str = ""

    def to_dict(self) -> dict[str, Any]:
        return _serialize(asdict(self))


@dataclass(slots=True)
class IssueRecord:
    issue_id: str
    jira_id: str = ""
    ticket_id: str = ""
    url: str = ""
    title: str = ""
    description_raw: str = ""
    description_text: str = ""
    description_code: str = ""
    issue_type: str = ""
    priority: str = ""
    status: str = ""
    resolution: str = ""
    created_at: datetime | None = None
    estimation_at: datetime | None = None
    resolved_at: datetime | None = None
    updated_at: datetime | None = None
    story_point: float | None = None
    timespent: float | None = None
    in_progress_minutes: float | None = None
    total_effort_minutes: float | None = None
    resolution_time_minutes: float | None = None
    title_changed_after_estimation: bool | None = None
    description_changed_after_estimation: bool | None = None
    story_point_changed_after_estimation: bool | None = None
    pull_request_url: str = ""
    creator_id: str = ""
    reporter_id: str = ""
    assignee_id: str = ""
    project_id: str = ""
    sprint_id: str = ""
    component_ids: list[str] = field(default_factory=list)
    affected_version_ids: list[str] = field(default_factory=list)
    fix_version_ids: list[str] = field(default_factory=list)
    comment_ids: list[str] = field(default_factory=list)
    change_log_ids: list[str] = field(default_factory=list)
    link_ids: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return _serialize(asdict(self))


@dataclass(slots=True)
class StructuredTicketCorpus:
    source: str
    repositories: list[RepositoryRecord] = field(default_factory=list)
    projects: list[ProjectRecord] = field(default_factory=list)
    users: list[UserRecord] = field(default_factory=list)
    sprints: list[SprintRecord] = field(default_factory=list)
    versions: list[VersionRecord] = field(default_factory=list)
    components: list[ComponentRecord] = field(default_factory=list)
    issues: list[IssueRecord] = field(default_factory=list)
    comments: list[CommentRecord] = field(default_factory=list)
    change_logs: list[ChangeLogRecord] = field(default_factory=list)
    issue_links: list[IssueLinkRecord] = field(default_factory=list)
    ticket_records: list[TicketRecord] = field(default_factory=list)
    summary: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return _serialize(asdict(self))


@dataclass(slots=True)
class RuntimeEvidenceWindow:
    window_id: str
    source_type: str
    service: str
    host_or_container: str = ""
    start_ts: datetime | None = None
    end_ts: datetime | None = None
    log_events: list[dict[str, Any]] = field(default_factory=list)
    metrics_refs: list[str] = field(default_factory=list)
    trace_refs: list[str] = field(default_factory=list)
    deploy_refs: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "RuntimeEvidenceWindow":
        return cls(
            window_id=str(payload.get("window_id") or payload.get("id")),
            source_type=str(payload.get("source_type") or "logs"),
            service=str(payload.get("service") or payload.get("component") or ""),
            host_or_container=str(payload.get("host_or_container") or payload.get("host") or ""),
            start_ts=parse_datetime(payload.get("start_ts") or payload.get("start")),
            end_ts=parse_datetime(payload.get("end_ts") or payload.get("end")),
            log_events=list(payload.get("log_events") or []),
            metrics_refs=[str(item) for item in payload.get("metrics_refs") or []],
            trace_refs=[str(item) for item in payload.get("trace_refs") or []],
            deploy_refs=[str(item) for item in payload.get("deploy_refs") or []],
            metadata=dict(payload.get("metadata") or {}),
        )

    def to_dict(self) -> dict[str, Any]:
        return _serialize(asdict(self))


@dataclass(slots=True)
class AlignmentCandidate:
    ticket_id: str
    window_id: str
    rank: int
    score: float
    matched_service: str
    matched_terms: list[str] = field(default_factory=list)
    time_overlap: float = 0.0
    confidence: float = 0.0
    score_breakdown: dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return _serialize(asdict(self))


@dataclass(slots=True)
class AlignmentLabel:
    ticket_id: str
    correct_window_ids: list[str]
    correct_component: str = ""
    notes: str = ""
    acceptable_window_ids: list[str] = field(default_factory=list)
    issue_family: str = ""
    source_type: str = "logs"

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "AlignmentLabel":
        return cls(
            ticket_id=str(payload["ticket_id"]),
            correct_window_ids=[str(item) for item in payload.get("correct_window_ids", [])],
            correct_component=str(payload.get("correct_component") or ""),
            notes=str(payload.get("notes") or ""),
            acceptable_window_ids=[
                str(item) for item in payload.get("acceptable_window_ids", [])
            ],
            issue_family=str(payload.get("issue_family") or ""),
            source_type=str(payload.get("source_type") or "logs"),
        )

    def to_dict(self) -> dict[str, Any]:
        return _serialize(asdict(self))


@dataclass(slots=True)
class IssueFamily:
    family_id: str
    label: str
    member_ticket_ids: list[str]
    representative_terms: list[str] = field(default_factory=list)
    components: list[str] = field(default_factory=list)
    quality_score: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return _serialize(asdict(self))


@dataclass(slots=True)
class DiagnosticArtifact:
    artifact_id: str
    artifact_type: str
    issue_family_id: str
    conditions: dict[str, Any] = field(default_factory=dict)
    evidence_patterns: list[str] = field(default_factory=list)
    recommended_checks: list[str] = field(default_factory=list)
    output_schema: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return _serialize(asdict(self))


@dataclass(slots=True)
class InferenceResult:
    incident_id: str
    ranked_issue_families: list[dict[str, Any]] = field(default_factory=list)
    ranked_components: list[dict[str, Any]] = field(default_factory=list)
    supporting_evidence: list[dict[str, Any]] = field(default_factory=list)
    recommended_next_steps: list[str] = field(default_factory=list)
    confidence: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return _serialize(asdict(self))
