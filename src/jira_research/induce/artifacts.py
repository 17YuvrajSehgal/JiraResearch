from __future__ import annotations

from collections import Counter

from ..schema import (
    AlignmentLabel,
    DiagnosticArtifact,
    InferenceResult,
    IssueFamily,
    RuntimeEvidenceWindow,
    TicketRecord,
)
from ..utils import term_counts, top_terms


def induce_artifacts(
    families: list[IssueFamily],
    tickets: list[TicketRecord],
    alignments: dict[str, list],
    windows: list[RuntimeEvidenceWindow],
    top_term_limit: int = 5,
) -> list[DiagnosticArtifact]:
    window_lookup = {window.window_id: window for window in windows}
    artifacts: list[DiagnosticArtifact] = []
    for family in families:
        evidence_terms: Counter[str] = Counter()
        services: Counter[str] = Counter()
        for ticket_id in family.member_ticket_ids:
            for candidate in alignments.get(ticket_id, [])[:1]:
                window = window_lookup.get(candidate.window_id)
                if not window:
                    continue
                services.update([window.service])
                for event in window.log_events:
                    evidence_terms.update(term_counts(str(event.get("message", ""))))
        top_evidence = top_terms(evidence_terms, limit=top_term_limit)
        dominant_services = [service for service, _ in services.most_common(2)]
        rule = DiagnosticArtifact(
            artifact_id=f"{family.family_id}-rule",
            artifact_type="rule",
            issue_family_id=family.family_id,
            conditions={
                "components": family.components,
                "services": dominant_services,
                "ticket_terms": family.representative_terms,
            },
            evidence_patterns=top_evidence,
            recommended_checks=[
                f"Search {service} logs for {', '.join(top_evidence[:3]) or 'family-specific evidence'}"
                for service in dominant_services[:1]
            ]
            or ["Review the highest-ranked runtime window and compare against prior tickets."],
            output_schema={
                "issue_family_guess": "string",
                "ranked_evidence": ["window_id"],
                "confidence": "float",
            },
        )
        skill = DiagnosticArtifact(
            artifact_id=f"{family.family_id}-skill",
            artifact_type="skill",
            issue_family_id=family.family_id,
            conditions=rule.conditions,
            evidence_patterns=top_evidence,
            recommended_checks=[
                "Inspect the top-ranked runtime window for repeated evidence patterns.",
                "Compare symptoms against historical tickets in the same issue family.",
                "Suggest the next evidence source if confidence remains low.",
            ],
            output_schema={
                "ranked_issue_families": ["family_id"],
                "suggested_next_checks": ["string"],
                "confidence": "float",
            },
        )
        artifacts.extend([rule, skill])
    return artifacts


def induce_ticket_only_artifacts(
    families: list[IssueFamily],
    tickets: list[TicketRecord],
    top_term_limit: int = 5,
) -> list[DiagnosticArtifact]:
    ticket_lookup = {ticket.ticket_id: ticket for ticket in tickets}
    artifacts: list[DiagnosticArtifact] = []
    for family in families:
        family_tickets = [
            ticket_lookup[ticket_id]
            for ticket_id in family.member_ticket_ids
            if ticket_id in ticket_lookup
        ]
        resolution_terms: Counter[str] = Counter()
        for ticket in family_tickets:
            resolution_terms.update(
                term_counts(ticket.resolution_notes, ticket.description, *ticket.comments[:2])
            )
        seed_terms = top_terms(resolution_terms, limit=top_term_limit)
        artifacts.append(
            DiagnosticArtifact(
                artifact_id=f"{family.family_id}-ticket-skill",
                artifact_type="skill",
                issue_family_id=family.family_id,
                conditions={
                    "components": family.components,
                    "ticket_terms": family.representative_terms,
                },
                evidence_patterns=seed_terms,
                recommended_checks=[
                    "Retrieve the most similar historical tickets in this family.",
                    "Review resolution notes and early comments for recurring remediation hints.",
                    "Use the dominant components as the initial triage scope.",
                ],
                output_schema={
                    "ranked_issue_families": ["family_id"],
                    "candidate_components": ["string"],
                    "resolution_hints": ["string"],
                },
            )
        )
    return artifacts


def infer_from_window(
    window: RuntimeEvidenceWindow,
    families: list[IssueFamily],
    artifacts: list[DiagnosticArtifact],
) -> InferenceResult:
    window_terms = term_counts(*(str(event.get("message", "")) for event in window.log_events))
    family_scores: list[dict[str, object]] = []
    component_scores: Counter[str] = Counter()
    family_artifacts = {
        artifact.issue_family_id: artifact for artifact in artifacts if artifact.artifact_type == "rule"
    }
    for family in families:
        artifact = family_artifacts.get(family.family_id)
        if not artifact:
            continue
        overlap = set(artifact.evidence_patterns) & set(window_terms.keys())
        score = len(overlap) / max(len(artifact.evidence_patterns), 1)
        if window.service and window.service in artifact.conditions.get("services", []):
            score += 0.25
        family_scores.append(
            {
                "family_id": family.family_id,
                "label": family.label,
                "score": round(min(score, 1.0), 4),
            }
        )
        for component in artifact.conditions.get("components", []):
            component_scores[component] += score
    family_scores.sort(key=lambda item: (-float(item["score"]), str(item["family_id"])))
    ranked_components = [
        {"component": component, "score": round(score, 4)}
        for component, score in component_scores.most_common(3)
    ]
    top_family = family_scores[0]["score"] if family_scores else 0.0
    return InferenceResult(
        incident_id=window.window_id,
        ranked_issue_families=family_scores[:3],
        ranked_components=ranked_components,
        supporting_evidence=[
            {"window_id": window.window_id, "service": window.service, "source_type": window.source_type}
        ],
        recommended_next_steps=[
            "Inspect repeated log terms in the top family artifact.",
            "Compare the matched service with the candidate component ranking.",
        ],
        confidence=float(top_family),
    )


def evaluate_downstream(
    labels: list[AlignmentLabel],
    ticket_family_assignments: dict[str, str],
    windows: list[RuntimeEvidenceWindow],
    families: list[IssueFamily],
    artifacts: list[DiagnosticArtifact],
) -> dict[str, float]:
    window_lookup = {window.window_id: window for window in windows}
    family_hits = 0
    component_hits = 0
    total = 0
    for label in labels:
        if not label.correct_window_ids:
            continue
        window = window_lookup.get(label.correct_window_ids[0])
        if not window:
            continue
        prediction = infer_from_window(window, families, artifacts)
        expected_family = ticket_family_assignments.get(label.ticket_id, "")
        predicted_family = (
            str(prediction.ranked_issue_families[0]["family_id"])
            if prediction.ranked_issue_families
            else ""
        )
        predicted_component = (
            str(prediction.ranked_components[0]["component"])
            if prediction.ranked_components
            else ""
        )
        family_hits += 1 if expected_family and expected_family == predicted_family else 0
        component_hits += (
            1
            if label.correct_component and predicted_component == label.correct_component.lower()
            else 0
        )
        total += 1
    return {
        "family_top1_accuracy": family_hits / total if total else 0.0,
        "component_top1_accuracy": component_hits / total if total else 0.0,
        "evaluated_incidents": float(total),
    }
