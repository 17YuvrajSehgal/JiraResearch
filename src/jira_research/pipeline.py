from __future__ import annotations

from .align import evaluate_rankings, run_alignment_baselines
from .config import ExperimentConfig
from .induce import (
    assign_ticket_families,
    discover_issue_families,
    evaluate_downstream,
    induce_artifacts,
    induce_ticket_only_artifacts,
    split_tickets_by_time,
)
from .ingest import (
    build_data_inventory,
    load_tawos_structured_corpus,
    load_alignment_labels,
    load_public_jira_metadata,
    load_runtime_windows,
    load_ticket_records,
)
from .normalize import (
    normalize_runtime_windows,
    normalize_tickets,
    profile_runtime_windows,
    profile_ticket_corpus,
)
from .utils import ensure_directory, write_json


def _load_ticket_source(config: ExperimentConfig):
    if config.ticket_source == "tawos" or config.tawos.enabled:
        corpus = load_tawos_structured_corpus(config.tawos)
        return corpus.ticket_records, corpus
    if not config.paths.tickets:
        raise ValueError("No ticket source configured. Provide paths.tickets or enable TAWOS.")
    return load_ticket_records(config.paths.tickets), None


def run_pipeline(config: ExperimentConfig) -> dict[str, object]:
    output_dir = ensure_directory(config.paths.artifacts_dir)
    tickets, structured_corpus = _load_ticket_source(config)
    runtime_windows = (
        load_runtime_windows(config.paths.runtime_windows)
        if config.paths.runtime_windows and config.paths.runtime_windows.exists()
        else []
    )
    labels = (
        load_alignment_labels(config.paths.benchmark)
        if config.paths.benchmark and config.paths.benchmark.exists()
        else []
    )

    normalized_tickets = normalize_tickets(
        tickets,
        boilerplate_markers=config.boilerplate_markers,
        component_aliases=config.component_aliases,
    )
    normalized_windows = normalize_runtime_windows(runtime_windows)

    public_metadata = load_public_jira_metadata(
        config.paths.public_jira_sources,
        config.paths.public_jira_fields,
    )
    inventory = build_data_inventory(public_metadata, normalized_tickets)
    if structured_corpus:
        inventory["structured_source_summary"] = structured_corpus.summary
    ticket_profile = profile_ticket_corpus(normalized_tickets)
    runtime_profile = profile_runtime_windows(normalized_windows)

    train_tickets, test_tickets = split_tickets_by_time(normalized_tickets, config.train_before)
    families = discover_issue_families(
        train_tickets,
        min_family_size=config.min_family_size,
        representative_term_limit=config.top_terms,
    )
    assignments = assign_ticket_families(normalized_tickets, families)
    alignment_metrics: dict[str, object]
    downstream_metrics: dict[str, object]
    artifacts = []
    if normalized_windows and labels:
        alignment_runs = run_alignment_baselines(
            normalized_tickets,
            normalized_windows,
            hybrid_weights=config.alignment_weights,
            top_k=config.baseline_k,
        )
        alignment_metrics = {
            name: evaluate_rankings(rankings, labels, k=config.baseline_k)
            for name, rankings in alignment_runs.items()
        }
        artifacts = induce_artifacts(
            families,
            train_tickets,
            alignment_runs["hybrid"],
            normalized_windows,
            top_term_limit=config.top_terms,
        )
        downstream_metrics = evaluate_downstream(
            labels,
            assignments,
            normalized_windows,
            families,
            artifacts,
        )
        mode = "full"
    else:
        alignment_metrics = {
            "status": "skipped",
            "reason": "runtime_windows_or_benchmark_missing",
        }
        artifacts = induce_ticket_only_artifacts(
            families,
            train_tickets,
            top_term_limit=config.top_terms,
        )
        downstream_metrics = {
            "status": "skipped",
            "reason": "runtime_windows_or_benchmark_missing",
        }
        mode = "ticket_only"

    payload = {
        "config_name": config.name,
        "mode": mode,
        "inventory": inventory,
        "structured_source": structured_corpus.to_dict() if structured_corpus else None,
        "profiles": {
            "tickets": ticket_profile,
            "runtime": runtime_profile,
        },
        "splits": {
            "train_ticket_ids": [ticket.ticket_id for ticket in train_tickets],
            "test_ticket_ids": [ticket.ticket_id for ticket in test_tickets],
        },
        "alignment_metrics": alignment_metrics,
        "issue_families": [family.to_dict() for family in families],
        "artifacts": [artifact.to_dict() for artifact in artifacts],
        "downstream_metrics": downstream_metrics,
    }

    write_json(output_dir / "inventory.json", inventory)
    if structured_corpus:
        structured_dir = ensure_directory(output_dir / "structured_source")
        write_json(structured_dir / "summary.json", structured_corpus.summary)
        write_json(structured_dir / "repositories.json", [record.to_dict() for record in structured_corpus.repositories])
        write_json(structured_dir / "projects.json", [record.to_dict() for record in structured_corpus.projects])
        write_json(structured_dir / "users.json", [record.to_dict() for record in structured_corpus.users])
        write_json(structured_dir / "sprints.json", [record.to_dict() for record in structured_corpus.sprints])
        write_json(structured_dir / "versions.json", [record.to_dict() for record in structured_corpus.versions])
        write_json(structured_dir / "components.json", [record.to_dict() for record in structured_corpus.components])
        write_json(structured_dir / "issues.json", [record.to_dict() for record in structured_corpus.issues])
        write_json(structured_dir / "comments.json", [record.to_dict() for record in structured_corpus.comments])
        write_json(structured_dir / "change_logs.json", [record.to_dict() for record in structured_corpus.change_logs])
        write_json(structured_dir / "issue_links.json", [record.to_dict() for record in structured_corpus.issue_links])
        write_json(structured_dir / "ticket_records.json", [record.to_dict() for record in structured_corpus.ticket_records])
    write_json(output_dir / "profiles.json", payload["profiles"])
    write_json(output_dir / "alignment_metrics.json", alignment_metrics)
    write_json(output_dir / "issue_families.json", payload["issue_families"])
    write_json(output_dir / "diagnostic_artifacts.json", payload["artifacts"])
    write_json(output_dir / "downstream_metrics.json", downstream_metrics)
    return payload
