from __future__ import annotations

import base64
import os
import subprocess
from collections import defaultdict
from pathlib import Path
from typing import Iterable

from ..config import TAWOSSettings
from ..schema import (
    ChangeLogRecord,
    CommentRecord,
    ComponentRecord,
    IssueLinkRecord,
    IssueRecord,
    ProjectRecord,
    RepositoryRecord,
    SprintRecord,
    StructuredTicketCorpus,
    TicketRecord,
    UserRecord,
    VersionRecord,
)
from ..utils import parse_datetime, write_json

FIELD_SEPARATOR = "\t"
NULL_SENTINEL = r"\N"
NULL_TEXT_VALUES = {NULL_SENTINEL, "NULL", "(null)", "(NULL)"}


def _escape_sql_string(value: str) -> str:
    return value.replace("\\", "\\\\").replace("'", "\\'")


def _clean_scalar(value: str | None) -> str:
    if value is None:
        return ""
    stripped = value.strip()
    return "" if stripped in NULL_TEXT_VALUES else stripped


def _decode_mysql_batch_value(value: str) -> str:
    if value in NULL_TEXT_VALUES:
        return ""
    decoded = value.replace(r"\t", "\t").replace(r"\n", "\n").replace(r"\r", "\r")
    return decoded.replace(r"\\", "\\")


def _decode_base64_value(value: str) -> str:
    normalized = _clean_scalar(value)
    if not normalized:
        return ""
    return base64.b64decode(normalized).decode("utf-8", errors="replace")


def _decode_encoded_fields(row: dict[str, str]) -> dict[str, str]:
    decoded: dict[str, str] = {}
    for key, value in row.items():
        if key.endswith("_b64"):
            decoded[key[:-4]] = _decode_base64_value(value)
        else:
            decoded[key] = value
    return decoded


def _to_bool(value: str | None) -> bool | None:
    normalized = _clean_scalar(value).lower()
    if normalized == "":
        return None
    if normalized in {"1", "true", "t", "yes"}:
        return True
    if normalized in {"0", "false", "f", "no"}:
        return False
    return None


def _to_float(value: str | None) -> float | None:
    normalized = _clean_scalar(value)
    return float(normalized) if normalized else None


def _csv_ints(values: Iterable[str]) -> str:
    cleaned = [value for value in values if value]
    return ", ".join(cleaned) if cleaned else "NULL"


def _run_mysql_query(settings: TAWOSSettings, query: str) -> list[dict[str, str]]:
    if not settings.mysql_client:
        raise ValueError("TAWOS mysql_client is not configured.")
    command = [
        str(settings.mysql_client),
        "--batch",
        "--default-character-set=utf8mb4",
    ]
    if settings.defaults_file:
        command.append(f"--defaults-extra-file={settings.defaults_file}")
    else:
        command.extend(
            [
                "--protocol=TCP",
                "-h",
                settings.host,
                "-P",
                str(settings.port),
                "-u",
                settings.user,
            ]
        )
    command.extend([settings.database, "-e", query])
    env = os.environ.copy()
    if settings.password_env:
        password = env.get(settings.password_env)
        if password:
            env["MYSQL_PWD"] = password
    completed = subprocess.run(
        command,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )
    rows: list[dict[str, str]] = []
    lines = [line for line in completed.stdout.splitlines() if line.strip()]
    if not lines:
        return rows
    headers = lines[0].split(FIELD_SEPARATOR)
    for line in lines[1:]:
        parts = line.split(FIELD_SEPARATOR)
        row = {}
        for index, header in enumerate(headers):
            value = parts[index] if index < len(parts) else ""
            row[header] = _clean_scalar(_decode_mysql_batch_value(value))
        rows.append(_decode_encoded_fields(row))
    return rows


def _build_issue_where_clause(settings: TAWOSSettings) -> str:
    clauses: list[str] = []
    if settings.project_keys:
        keys = ", ".join(f"'{_escape_sql_string(key)}'" for key in settings.project_keys)
        clauses.append(f"p.Project_Key IN ({keys})")
    if settings.issue_types:
        issue_types = ", ".join(f"'{_escape_sql_string(issue_type)}'" for issue_type in settings.issue_types)
        clauses.append(f"i.Type IN ({issue_types})")
    if settings.only_resolved:
        clauses.append("i.Resolution IS NOT NULL")
    return "WHERE " + " AND ".join(clauses) if clauses else ""


def _build_issue_query(settings: TAWOSSettings) -> str:
    where_clause = _build_issue_where_clause(settings)
    limit_clause = f"\nLIMIT {settings.limit}" if settings.limit else ""
    return f"""
SELECT
  i.ID AS issue_id,
  i.Jira_ID AS jira_issue_id,
  i.Issue_Key AS ticket_id,
  i.URL AS issue_url,
  REPLACE(TO_BASE64(COALESCE(i.Title, '')), '\n', '') AS title_b64,
  REPLACE(TO_BASE64(COALESCE(i.Description, '')), '\n', '') AS description_raw_b64,
  REPLACE(TO_BASE64(COALESCE(i.Description_Text, '')), '\n', '') AS description_text_b64,
  REPLACE(TO_BASE64(COALESCE(i.Description_Code, '')), '\n', '') AS description_code_b64,
  i.Type AS issue_type,
  i.Priority AS priority,
  i.Status AS status,
  i.Resolution AS resolution,
  i.Creation_Date AS created_at,
  i.Estimation_Date AS estimation_at,
  i.Resolution_Date AS resolved_at,
  i.Last_Updated AS updated_at,
  i.Story_Point AS story_point,
  i.Timespent AS timespent,
  i.In_Progress_Minutes AS in_progress_minutes,
  i.Total_Effort_Minutes AS total_effort_minutes,
  i.Resolution_Time_Minutes AS resolution_time_minutes,
  i.Title_Changed_After_Estimation AS title_changed_after_estimation,
  i.Description_Changed_After_Estimation AS description_changed_after_estimation,
  i.Story_Point_Changed_After_Estimation AS story_point_changed_after_estimation,
  i.Pull_Request_URL AS pull_request_url,
  i.Creator_ID AS creator_id,
  i.Reporter_ID AS reporter_id,
  i.Assignee_ID AS assignee_id,
  i.Project_ID AS project_id,
  i.Sprint_ID AS sprint_id,
  p.Project_Key AS project_key,
  REPLACE(TO_BASE64(COALESCE(p.Name, '')), '\n', '') AS project_name_b64,
  p.URL AS project_url,
  REPLACE(TO_BASE64(COALESCE(p.Description, '')), '\n', '') AS project_description_b64,
  p.Start_Date AS project_start_date,
  p.Last_Update_Date AS project_last_update_date,
  p.Repository_ID AS repository_id,
  REPLACE(TO_BASE64(COALESCE(r.Name, '')), '\n', '') AS repository_name_b64,
  REPLACE(TO_BASE64(COALESCE(r.Description, '')), '\n', '') AS repository_description_b64,
  r.URL AS repository_url
FROM Issue i
JOIN Project p ON p.ID = i.Project_ID
LEFT JOIN Repository r ON r.ID = p.Repository_ID
{where_clause}
ORDER BY i.Creation_Date ASC{limit_clause};
""".strip()


def _build_query(kind: str, ids: list[str]) -> str:
    id_csv = _csv_ints(ids)
    if kind == "comments":
        return f"""
SELECT
  c.ID AS comment_id,
  c.Issue_ID AS issue_id,
  c.Author_ID AS author_id,
  c.Creation_Date AS created_at,
  REPLACE(TO_BASE64(COALESCE(c.Comment, '')), '\n', '') AS body_raw_b64,
  REPLACE(TO_BASE64(COALESCE(c.Comment_Text, '')), '\n', '') AS body_text_b64,
  REPLACE(TO_BASE64(COALESCE(c.Comment_Code, '')), '\n', '') AS body_code_b64
FROM Comment c
WHERE c.Issue_ID IN ({id_csv})
ORDER BY c.Issue_ID ASC, c.Creation_Date ASC, c.ID ASC;
""".strip()
    if kind == "change_logs":
        return f"""
SELECT
  cl.ID AS change_id,
  cl.Issue_ID AS issue_id,
  cl.Author_ID AS author_id,
  cl.Field AS field_name,
  REPLACE(TO_BASE64(COALESCE(cl.From_Value, '')), '\n', '') AS from_value_b64,
  REPLACE(TO_BASE64(COALESCE(cl.To_Value, '')), '\n', '') AS to_value_b64,
  REPLACE(TO_BASE64(COALESCE(cl.From_String, '')), '\n', '') AS from_string_b64,
  REPLACE(TO_BASE64(COALESCE(cl.To_String, '')), '\n', '') AS to_string_b64,
  cl.Change_Type AS change_type,
  cl.Creation_Date AS created_at
FROM Change_Log cl
WHERE cl.Issue_ID IN ({id_csv})
ORDER BY cl.Issue_ID ASC, cl.Creation_Date ASC, cl.ID ASC;
""".strip()
    if kind == "issue_links":
        return f"""
SELECT
  l.ID AS link_id,
  l.Issue_ID AS issue_id,
  l.Target_Issue_ID AS target_issue_id,
  COALESCE(target.Issue_Key, '') AS target_issue_key,
  l.Name AS link_name,
  REPLACE(TO_BASE64(COALESCE(l.Description, '')), '\n', '') AS link_description_b64,
  l.Direction AS link_direction
FROM Issue_Link l
LEFT JOIN Issue target ON target.ID = l.Target_Issue_ID
WHERE l.Issue_ID IN ({id_csv})
ORDER BY l.Issue_ID ASC, l.ID ASC;
""".strip()
    if kind == "components":
        return f"""
SELECT
  ic.Issue_ID AS issue_id,
  comp.ID AS component_id,
  comp.Jira_ID AS jira_component_id,
  REPLACE(TO_BASE64(COALESCE(comp.Name, '')), '\n', '') AS component_name_b64,
  REPLACE(TO_BASE64(COALESCE(comp.Description, '')), '\n', '') AS component_description_b64,
  comp.Project_ID AS project_id
FROM Issue_Component ic
JOIN Component comp ON comp.ID = ic.Component_ID
WHERE ic.Issue_ID IN ({id_csv})
ORDER BY ic.Issue_ID ASC, comp.Name ASC;
""".strip()
    if kind == "fix_versions":
        return f"""
SELECT
  fv.Issue_ID AS issue_id,
  v.ID AS version_id,
  v.Jira_ID AS jira_version_id,
  REPLACE(TO_BASE64(COALESCE(v.Name, '')), '\n', '') AS version_name_b64,
  REPLACE(TO_BASE64(COALESCE(v.Description, '')), '\n', '') AS version_description_b64,
  v.Archived AS archived,
  v.Released AS released,
  v.Release_Date AS release_date,
  v.Project_ID AS project_id
FROM Fix_Version fv
JOIN Version v ON v.ID = fv.Fix_Version_ID
WHERE fv.Issue_ID IN ({id_csv})
ORDER BY fv.Issue_ID ASC, v.Name ASC;
""".strip()
    if kind == "affected_versions":
        return f"""
SELECT
  av.Issue_ID AS issue_id,
  v.ID AS version_id,
  v.Jira_ID AS jira_version_id,
  REPLACE(TO_BASE64(COALESCE(v.Name, '')), '\n', '') AS version_name_b64,
  REPLACE(TO_BASE64(COALESCE(v.Description, '')), '\n', '') AS version_description_b64,
  v.Archived AS archived,
  v.Released AS released,
  v.Release_Date AS release_date,
  v.Project_ID AS project_id
FROM Affected_Version av
JOIN Version v ON v.ID = av.Affected_Version_ID
WHERE av.Issue_ID IN ({id_csv})
ORDER BY av.Issue_ID ASC, v.Name ASC;
""".strip()
    if kind == "sprints":
        return f"""
SELECT
  s.ID AS sprint_id,
  s.JiraID AS jira_sprint_id,
  REPLACE(TO_BASE64(COALESCE(s.Name, '')), '\n', '') AS sprint_name_b64,
  s.State AS sprint_state,
  s.Start_Date AS start_date,
  s.End_Date AS end_date,
  s.Activated_Date AS activated_date,
  s.Complete_Date AS complete_date,
  s.Project_ID AS project_id
FROM Sprint s
WHERE s.ID IN ({id_csv})
ORDER BY s.ID ASC;
""".strip()
    if kind == "users":
        return f"""
SELECT
  u.ID AS user_id,
  u.Project_ID AS project_id
FROM User u
WHERE u.ID IN ({id_csv})
ORDER BY u.ID ASC;
""".strip()
    raise ValueError(f"Unsupported TAWOS query kind: {kind}")


def _group_values(rows: list[dict[str, str]], issue_key: str, value_key: str) -> dict[str, list[str]]:
    grouped: dict[str, list[str]] = defaultdict(list)
    for row in rows:
        issue_id = row.get(issue_key, "")
        value = row.get(value_key, "")
        if issue_id and value:
            grouped[issue_id].append(value)
    return grouped


def _group_issue_lists(rows: list[dict[str, str]], id_key: str) -> dict[str, list[str]]:
    grouped: dict[str, list[str]] = defaultdict(list)
    for row in rows:
        issue_id = row.get("issue_id", "")
        value = row.get(id_key, "")
        if issue_id and value:
            grouped[issue_id].append(value)
    return grouped


def _dedupe_records(records: list, key_attr: str) -> list:
    seen: dict[str, object] = {}
    for record in records:
        key = getattr(record, key_attr)
        if key and key not in seen:
            seen[key] = record
    return list(seen.values())


def _map_issue_rows_to_projects(issue_rows: list[dict[str, str]]) -> list[ProjectRecord]:
    projects: list[ProjectRecord] = []
    for row in issue_rows:
        projects.append(
            ProjectRecord(
                project_id=row.get("project_id", ""),
                project_key=row.get("project_key", ""),
                name=row.get("project_name", ""),
                url=row.get("project_url", ""),
                description=row.get("project_description", ""),
                start_date=parse_datetime(row.get("project_start_date")),
                last_update_date=parse_datetime(row.get("project_last_update_date")),
                repository_id=row.get("repository_id", ""),
            )
        )
    return _dedupe_records(projects, "project_id")


def _map_issue_rows_to_repositories(issue_rows: list[dict[str, str]]) -> list[RepositoryRecord]:
    repositories: list[RepositoryRecord] = []
    for row in issue_rows:
        repository_id = row.get("repository_id", "")
        if not repository_id:
            continue
        repositories.append(
            RepositoryRecord(
                repository_id=repository_id,
                name=row.get("repository_name", ""),
                description=row.get("repository_description", ""),
                url=row.get("repository_url", ""),
            )
        )
    return _dedupe_records(repositories, "repository_id")


def _map_comments(rows: list[dict[str, str]]) -> list[CommentRecord]:
    return [
        CommentRecord(
            comment_id=row.get("comment_id", ""),
            issue_id=row.get("issue_id", ""),
            author_id=row.get("author_id", ""),
            created_at=parse_datetime(row.get("created_at")),
            body_raw=row.get("body_raw", ""),
            body_text=row.get("body_text", ""),
            body_code=row.get("body_code", ""),
        )
        for row in rows
        if row.get("comment_id")
    ]


def _map_change_logs(rows: list[dict[str, str]]) -> list[ChangeLogRecord]:
    return [
        ChangeLogRecord(
            change_id=row.get("change_id", ""),
            issue_id=row.get("issue_id", ""),
            author_id=row.get("author_id", ""),
            field=row.get("field_name", ""),
            from_value=row.get("from_value", ""),
            to_value=row.get("to_value", ""),
            from_string=row.get("from_string", ""),
            to_string=row.get("to_string", ""),
            change_type=row.get("change_type", ""),
            created_at=parse_datetime(row.get("created_at")),
        )
        for row in rows
        if row.get("change_id")
    ]


def _map_links(rows: list[dict[str, str]]) -> list[IssueLinkRecord]:
    return [
        IssueLinkRecord(
            link_id=row.get("link_id", ""),
            issue_id=row.get("issue_id", ""),
            target_issue_id=row.get("target_issue_id", ""),
            target_issue_key=row.get("target_issue_key", ""),
            name=row.get("link_name", ""),
            description=row.get("link_description", ""),
            direction=row.get("link_direction", ""),
        )
        for row in rows
        if row.get("link_id")
    ]


def _map_components(rows: list[dict[str, str]]) -> list[ComponentRecord]:
    return _dedupe_records(
        [
            ComponentRecord(
                component_id=row.get("component_id", ""),
                jira_id=row.get("jira_component_id", ""),
                name=row.get("component_name", ""),
                description=row.get("component_description", ""),
                project_id=row.get("project_id", ""),
            )
            for row in rows
            if row.get("component_id")
        ],
        "component_id",
    )


def _map_versions(rows: list[dict[str, str]]) -> list[VersionRecord]:
    return _dedupe_records(
        [
            VersionRecord(
                version_id=row.get("version_id", ""),
                jira_id=row.get("jira_version_id", ""),
                name=row.get("version_name", ""),
                description=row.get("version_description", ""),
                archived=_to_bool(row.get("archived")),
                released=_to_bool(row.get("released")),
                release_date=parse_datetime(row.get("release_date")),
                project_id=row.get("project_id", ""),
            )
            for row in rows
            if row.get("version_id")
        ],
        "version_id",
    )


def _map_sprints(rows: list[dict[str, str]]) -> list[SprintRecord]:
    return [
        SprintRecord(
            sprint_id=row.get("sprint_id", ""),
            jira_id=row.get("jira_sprint_id", ""),
            name=row.get("sprint_name", ""),
            state=row.get("sprint_state", ""),
            start_date=parse_datetime(row.get("start_date")),
            end_date=parse_datetime(row.get("end_date")),
            activated_date=parse_datetime(row.get("activated_date")),
            complete_date=parse_datetime(row.get("complete_date")),
            project_id=row.get("project_id", ""),
        )
        for row in rows
        if row.get("sprint_id")
    ]


def _map_users(rows: list[dict[str, str]]) -> list[UserRecord]:
    return [
        UserRecord(
            user_id=row.get("user_id", ""),
            project_id=row.get("project_id", ""),
        )
        for row in rows
        if row.get("user_id")
    ]


def _map_issue_rows_to_issues(
    issue_rows: list[dict[str, str]],
    comments: list[CommentRecord],
    change_logs: list[ChangeLogRecord],
    links: list[IssueLinkRecord],
    component_edges: dict[str, list[str]],
    affected_version_edges: dict[str, list[str]],
    fix_version_edges: dict[str, list[str]],
) -> list[IssueRecord]:
    comment_ids = _group_issue_lists([comment.to_dict() for comment in comments], "comment_id")
    change_log_ids = _group_issue_lists([change.to_dict() for change in change_logs], "change_id")
    link_ids = _group_issue_lists([link.to_dict() for link in links], "link_id")
    issues: list[IssueRecord] = []
    for row in issue_rows:
        issue_id = row.get("issue_id", "")
        issues.append(
            IssueRecord(
                issue_id=issue_id,
                jira_id=row.get("jira_issue_id", ""),
                ticket_id=row.get("ticket_id", ""),
                url=row.get("issue_url", ""),
                title=row.get("title", ""),
                description_raw=row.get("description_raw", ""),
                description_text=row.get("description_text", ""),
                description_code=row.get("description_code", ""),
                issue_type=row.get("issue_type", ""),
                priority=row.get("priority", ""),
                status=row.get("status", ""),
                resolution=row.get("resolution", ""),
                created_at=parse_datetime(row.get("created_at")),
                estimation_at=parse_datetime(row.get("estimation_at")),
                resolved_at=parse_datetime(row.get("resolved_at")),
                updated_at=parse_datetime(row.get("updated_at")),
                story_point=_to_float(row.get("story_point")),
                timespent=_to_float(row.get("timespent")),
                in_progress_minutes=_to_float(row.get("in_progress_minutes")),
                total_effort_minutes=_to_float(row.get("total_effort_minutes")),
                resolution_time_minutes=_to_float(row.get("resolution_time_minutes")),
                title_changed_after_estimation=_to_bool(row.get("title_changed_after_estimation")),
                description_changed_after_estimation=_to_bool(
                    row.get("description_changed_after_estimation")
                ),
                story_point_changed_after_estimation=_to_bool(
                    row.get("story_point_changed_after_estimation")
                ),
                pull_request_url=row.get("pull_request_url", ""),
                creator_id=row.get("creator_id", ""),
                reporter_id=row.get("reporter_id", ""),
                assignee_id=row.get("assignee_id", ""),
                project_id=row.get("project_id", ""),
                sprint_id=row.get("sprint_id", ""),
                component_ids=sorted(component_edges.get(issue_id, [])),
                affected_version_ids=sorted(affected_version_edges.get(issue_id, [])),
                fix_version_ids=sorted(fix_version_edges.get(issue_id, [])),
                comment_ids=comment_ids.get(issue_id, []),
                change_log_ids=change_log_ids.get(issue_id, []),
                link_ids=link_ids.get(issue_id, []),
            )
        )
    return issues


def _map_issues_to_ticket_records(
    issues: list[IssueRecord],
    comments: list[CommentRecord],
    components: list[ComponentRecord],
    versions: list[VersionRecord],
    projects: list[ProjectRecord],
    repositories: list[RepositoryRecord],
    links: list[IssueLinkRecord],
) -> list[TicketRecord]:
    comments_by_issue: dict[str, list[CommentRecord]] = defaultdict(list)
    for comment in comments:
        comments_by_issue[comment.issue_id].append(comment)
    components_by_id = {component.component_id: component for component in components}
    versions_by_id = {version.version_id: version for version in versions}
    projects_by_id = {project.project_id: project for project in projects}
    repositories_by_id = {repo.repository_id: repo for repo in repositories}
    links_by_issue: dict[str, list[str]] = defaultdict(list)
    for link in links:
        label = " ".join(
            part for part in (link.direction, link.name, link.target_issue_key) if part
        )
        if label:
            links_by_issue[link.issue_id].append(label)

    tickets: list[TicketRecord] = []
    for issue in issues:
        project = projects_by_id.get(issue.project_id)
        repository = repositories_by_id.get(project.repository_id, RepositoryRecord(repository_id="")) if project else RepositoryRecord(repository_id="")
        issue_components = [
            components_by_id[component_id].name
            for component_id in issue.component_ids
            if component_id in components_by_id
        ]
        issue_versions = [
            versions_by_id[version_id].name
            for version_id in (*issue.fix_version_ids, *issue.affected_version_ids)
            if version_id in versions_by_id
        ]
        labels = [
            value
            for value in (issue.issue_type, issue.priority)
            if value
        ]
        tickets.append(
            TicketRecord.from_dict(
                {
                    "ticket_id": issue.ticket_id,
                    "project": project.project_key if project else issue.project_id or "unknown",
                    "title": issue.title,
                    "description": issue.description_text or issue.description_raw,
                    "comments": [comment.body_text or comment.body_raw for comment in comments_by_issue.get(issue.issue_id, [])],
                    "labels": labels,
                    "components": issue_components,
                    "created_at": issue.created_at,
                    "updated_at": issue.updated_at,
                    "resolved_at": issue.resolved_at,
                    "resolution_notes": "",
                    "links": links_by_issue.get(issue.issue_id, []),
                    "versions": sorted(set(issue_versions)),
                    "metadata": {
                        "source": "tawos_mysql",
                        "issue_id": issue.issue_id,
                        "jira_issue_id": issue.jira_id,
                        "issue_url": issue.url,
                        "project_id": issue.project_id,
                        "project_name": project.name if project else "",
                        "repository_id": project.repository_id if project else "",
                        "repository_name": repository.name,
                        "issue_type": issue.issue_type,
                        "priority": issue.priority,
                        "status": issue.status,
                        "resolution": issue.resolution,
                        "story_point": issue.story_point,
                        "timespent": issue.timespent,
                        "in_progress_minutes": issue.in_progress_minutes,
                        "total_effort_minutes": issue.total_effort_minutes,
                        "resolution_time_minutes": issue.resolution_time_minutes,
                        "pull_request_url": issue.pull_request_url,
                        "creator_id": issue.creator_id,
                        "reporter_id": issue.reporter_id,
                        "assignee_id": issue.assignee_id,
                        "sprint_id": issue.sprint_id,
                        "component_ids": issue.component_ids,
                        "affected_version_ids": issue.affected_version_ids,
                        "fix_version_ids": issue.fix_version_ids,
                        "comment_ids": issue.comment_ids,
                        "change_log_ids": issue.change_log_ids,
                        "link_ids": issue.link_ids,
                    },
                }
            )
        )
    return tickets


def _build_corpus_summary(corpus: StructuredTicketCorpus) -> dict[str, int]:
    return {
        "repository_count": len(corpus.repositories),
        "project_count": len(corpus.projects),
        "user_count": len(corpus.users),
        "sprint_count": len(corpus.sprints),
        "version_count": len(corpus.versions),
        "component_count": len(corpus.components),
        "issue_count": len(corpus.issues),
        "comment_count": len(corpus.comments),
        "change_log_count": len(corpus.change_logs),
        "issue_link_count": len(corpus.issue_links),
        "ticket_record_count": len(corpus.ticket_records),
    }


def load_tawos_structured_corpus(settings: TAWOSSettings) -> StructuredTicketCorpus:
    issue_rows = _run_mysql_query(settings, _build_issue_query(settings))
    if not issue_rows:
        return StructuredTicketCorpus(source="tawos_mysql", summary={})

    issue_ids = [row["issue_id"] for row in issue_rows if row.get("issue_id")]
    sprint_ids = sorted({row["sprint_id"] for row in issue_rows if row.get("sprint_id")})
    user_ids = sorted(
        {
            user_id
            for row in issue_rows
            for user_id in (row.get("creator_id", ""), row.get("reporter_id", ""), row.get("assignee_id", ""))
            if user_id
        }
    )

    comment_rows = _run_mysql_query(settings, _build_query("comments", issue_ids))
    change_log_rows = _run_mysql_query(settings, _build_query("change_logs", issue_ids))
    issue_link_rows = _run_mysql_query(settings, _build_query("issue_links", issue_ids))
    component_rows = _run_mysql_query(settings, _build_query("components", issue_ids))
    fix_version_rows = _run_mysql_query(settings, _build_query("fix_versions", issue_ids))
    affected_version_rows = _run_mysql_query(settings, _build_query("affected_versions", issue_ids))
    sprint_rows = _run_mysql_query(settings, _build_query("sprints", sprint_ids)) if sprint_ids else []

    user_ids_from_activity = {
        row.get("author_id", "")
        for row in (*comment_rows, *change_log_rows)
        if row.get("author_id")
    }
    user_ids = sorted(set(user_ids) | user_ids_from_activity)
    user_rows = _run_mysql_query(settings, _build_query("users", user_ids)) if user_ids else []

    comments = _map_comments(comment_rows)
    change_logs = _map_change_logs(change_log_rows)
    links = _map_links(issue_link_rows)
    components = _map_components(component_rows)
    versions = _map_versions(fix_version_rows + affected_version_rows)
    sprints = _map_sprints(sprint_rows)
    users = _map_users(user_rows)
    projects = _map_issue_rows_to_projects(issue_rows)
    repositories = _map_issue_rows_to_repositories(issue_rows)

    component_edges = _group_issue_lists(component_rows, "component_id")
    fix_version_edges = _group_issue_lists(fix_version_rows, "version_id")
    affected_version_edges = _group_issue_lists(affected_version_rows, "version_id")
    issues = _map_issue_rows_to_issues(
        issue_rows,
        comments=comments,
        change_logs=change_logs,
        links=links,
        component_edges=component_edges,
        affected_version_edges=affected_version_edges,
        fix_version_edges=fix_version_edges,
    )
    tickets = _map_issues_to_ticket_records(
        issues,
        comments=comments,
        components=components,
        versions=versions,
        projects=projects,
        repositories=repositories,
        links=links,
    )

    corpus = StructuredTicketCorpus(
        source="tawos_mysql",
        repositories=repositories,
        projects=projects,
        users=users,
        sprints=sprints,
        versions=versions,
        components=components,
        issues=issues,
        comments=comments,
        change_logs=change_logs,
        issue_links=links,
        ticket_records=tickets,
    )
    corpus.summary = _build_corpus_summary(corpus)
    return corpus


def load_tawos_ticket_records(settings: TAWOSSettings) -> list[TicketRecord]:
    corpus = load_tawos_structured_corpus(settings)
    if settings.export_cache:
        write_json(settings.export_cache, [ticket.to_dict() for ticket in corpus.ticket_records])
    return corpus.ticket_records


def export_tawos_tickets(settings: TAWOSSettings, output_path: str | Path) -> Path:
    output = Path(output_path)
    tickets = load_tawos_ticket_records(settings)
    write_json(output, [ticket.to_dict() for ticket in tickets])
    return output
