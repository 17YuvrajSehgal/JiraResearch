from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from .utils import parse_datetime


@dataclass(slots=True)
class PathSettings:
    artifacts_dir: Path
    tickets: Path | None = None
    runtime_windows: Path | None = None
    benchmark: Path | None = None
    public_jira_sources: Path | None = None
    public_jira_fields: Path | None = None
    tawos_sql: Path | None = None


@dataclass(slots=True)
class TAWOSSettings:
    enabled: bool = False
    mysql_client: Path | None = None
    defaults_file: Path | None = None
    host: str = "127.0.0.1"
    port: int = 3306
    user: str = "root"
    password_env: str | None = None
    database: str = "TAWOS"
    project_keys: list[str] = field(default_factory=list)
    issue_types: list[str] = field(default_factory=list)
    only_resolved: bool = False
    limit: int | None = None
    export_cache: Path | None = None


@dataclass(slots=True)
class ExperimentConfig:
    name: str
    root_dir: Path
    paths: PathSettings
    ticket_source: str = "json"
    window_minutes: int = 30
    boilerplate_markers: list[str] = field(default_factory=list)
    component_aliases: dict[str, str] = field(default_factory=dict)
    baseline_k: int = 3
    alignment_weights: dict[str, float] = field(default_factory=dict)
    train_before: datetime | None = None
    min_family_size: int = 1
    top_terms: int = 5
    tawos: TAWOSSettings = field(default_factory=TAWOSSettings)


def _resolve_path(root_dir: Path, value: str | None) -> Path | None:
    if not value:
        return None
    candidate = Path(value)
    return candidate if candidate.is_absolute() else (root_dir / candidate).resolve()


def load_config(path: str | Path) -> ExperimentConfig:
    config_path = Path(path).resolve()
    raw = tomllib.loads(config_path.read_text(encoding="utf-8"))
    root_dir = config_path.parent.parent.resolve()
    paths = raw.get("paths", {})
    normalization = raw.get("normalization", {})
    alignment = raw.get("alignment", {})
    induction = raw.get("induction", {})
    split = raw.get("split", {})
    tawos = raw.get("tawos", {})
    return ExperimentConfig(
        name=str(raw.get("project", {}).get("name") or "jira-runtime-research"),
        root_dir=root_dir,
        paths=PathSettings(
            tickets=_resolve_path(root_dir, paths.get("tickets")),
            runtime_windows=_resolve_path(root_dir, paths.get("runtime_windows")),
            benchmark=_resolve_path(root_dir, paths.get("benchmark")),
            artifacts_dir=_resolve_path(root_dir, paths["artifacts_dir"]),
            public_jira_sources=_resolve_path(root_dir, paths.get("public_jira_sources")),
            public_jira_fields=_resolve_path(root_dir, paths.get("public_jira_fields")),
            tawos_sql=_resolve_path(root_dir, paths.get("tawos_sql")),
        ),
        ticket_source=str(raw.get("project", {}).get("ticket_source") or "json").lower(),
        window_minutes=int(normalization.get("window_minutes", 30)),
        boilerplate_markers=[str(item) for item in normalization.get("boilerplate_markers", [])],
        component_aliases={
            str(key).lower(): str(value).lower()
            for key, value in normalization.get("component_aliases", {}).items()
        },
        baseline_k=int(alignment.get("baseline_k", 3)),
        alignment_weights={
            key: float(value) for key, value in alignment.get("weights", {}).items()
        },
        train_before=parse_datetime(split.get("train_before")),
        min_family_size=int(induction.get("min_family_size", 1)),
        top_terms=int(induction.get("top_terms", 5)),
        tawos=TAWOSSettings(
            enabled=bool(tawos),
            mysql_client=_resolve_path(root_dir, tawos.get("mysql_client")),
            defaults_file=_resolve_path(root_dir, tawos.get("defaults_file")),
            host=str(tawos.get("host", "127.0.0.1")),
            port=int(tawos.get("port", 3306)),
            user=str(tawos.get("user", "root")),
            password_env=str(tawos["password_env"]) if tawos.get("password_env") else None,
            database=str(tawos.get("database", "TAWOS")),
            project_keys=[str(item) for item in tawos.get("project_keys", [])],
            issue_types=[str(item) for item in tawos.get("issue_types", [])],
            only_resolved=bool(tawos.get("only_resolved", False)),
            limit=int(tawos["limit"]) if tawos.get("limit") is not None else None,
            export_cache=_resolve_path(root_dir, tawos.get("export_cache")),
        ),
    )
