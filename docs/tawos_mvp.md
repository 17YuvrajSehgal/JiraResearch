# TAWOS MVP

TAWOS is now the recommended starting point when partner runtime data is unavailable.

## What TAWOS can support today

- Real Jira-like issue text, comments, components, versions, links, timestamps, and derived effort fields.
- Clean structured exports for later ML, knowledge-graph, and agent workflows.
- Ticket normalization and corpus profiling.
- Issue-family discovery from real open-source issue histories.
- Ticket-only seed skills and reusable family summaries.

## What TAWOS cannot support alone

- True ticket-to-runtime alignment.
- Evidence-grounded diagnostic rules tied to logs or traces.
- Full `RQ1` and the strongest form of `RQ3`.

Use TAWOS now for the ticket side of the MVP, then plug partner runtime evidence into the same canonical schema later.

## Database connection

The project reads TAWOS through the MySQL CLI instead of a Python driver.

Recommended setup:

```powershell
$env:TAWOS_DB_PASSWORD = "your-password"
$env:PYTHONPATH = "src"
python -m jira_research.cli run --config configs/tawos.toml
```

If you prefer MySQL login defaults, set `tawos.defaults_file` in the config and omit the password env var.

## Query scope

The default config intentionally samples a subset:

- projects: `MESOS`, `SERVER`, `FAB`
- issue type: `Bug`
- resolved issues only
- limit: `500`

This keeps the first run small enough for iteration while still using real data.

## Canonical mapping

The TAWOS importer stores two layers:

- `structured_source/`: graph-friendly entity files preserving the relational structure from TAWOS.
- `ticket_records`: flattened issue views used by the current research pipeline.

### Structured entities captured

- `Repository`
- `Project`
- `User`
- `Sprint`
- `Version`
- `Component`
- `Issue`
- `Comment`
- `Change_Log`
- `Issue_Link`

### Flattened ticket mapping

- `Issue.Issue_Key` -> `ticket_id`
- `Project.Project_Key` -> `project`
- `Issue.Title` -> `title`
- `Issue.Description_Text` -> `description`
- `Comment.Comment_Text` -> `comments`
- `Component.Name` -> `components`
- `Fix_Version` and `Affected_Version` -> `versions`
- `Issue_Link` -> `links`

Important cleanup choice:

- TAWOS does not have a true free-form resolution note field, so the flattened `resolution_notes` field is left empty instead of injecting metadata into user text.
- TAWOS-specific fields such as status, priority, story points, effort proxies, sprint/user refs, and change-log ids are preserved in typed issue entities and in ticket `metadata`.

## Output layout

For a TAWOS run, `artifacts/<run>/structured_source/` contains:

- `summary.json`
- `repositories.json`
- `projects.json`
- `users.json`
- `sprints.json`
- `versions.json`
- `components.json`
- `issues.json`
- `comments.json`
- `change_logs.json`
- `issue_links.json`
- `ticket_records.json`
