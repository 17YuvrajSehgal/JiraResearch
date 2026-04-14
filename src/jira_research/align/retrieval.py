from __future__ import annotations

from collections import Counter

from ..schema import AlignmentCandidate, RuntimeEvidenceWindow, TicketRecord
from ..utils import cosine_similarity, jaccard_similarity, term_counts, tokenize


def _ticket_text(ticket: TicketRecord) -> str:
    return " ".join([ticket.title, ticket.description, *ticket.comments, ticket.resolution_notes]).strip()


def _window_text(window: RuntimeEvidenceWindow) -> str:
    messages = [str(event.get("message", "")) for event in window.log_events]
    return " ".join(messages).strip()


def _temporal_score(ticket: TicketRecord, window: RuntimeEvidenceWindow) -> float:
    anchors = [value for value in (ticket.created_at, ticket.updated_at, ticket.resolved_at) if value]
    if not anchors or not window.start_ts or not window.end_ts:
        return 0.0
    midpoint = window.start_ts + (window.end_ts - window.start_ts) / 2
    best_delta = min(abs((midpoint - anchor).total_seconds()) for anchor in anchors)
    day_seconds = 60 * 60 * 24
    return max(0.0, 1.0 - min(best_delta / (day_seconds * 7), 1.0))


def _service_score(ticket: TicketRecord, window: RuntimeEvidenceWindow) -> tuple[float, str]:
    service = window.service.lower()
    components = {component.lower() for component in ticket.components}
    if service and service in components:
        return 1.0, service
    service_tokens = set(tokenize(service))
    overlap = service_tokens & components
    if overlap:
        matched = sorted(overlap)[0]
        return 0.75, matched
    return 0.0, ""


def _lexical_terms(ticket: TicketRecord, window: RuntimeEvidenceWindow) -> tuple[float, list[str]]:
    ticket_tokens = tokenize(_ticket_text(ticket))
    window_tokens = tokenize(_window_text(window), window.service, window.host_or_container)
    overlap = sorted(set(ticket_tokens) & set(window_tokens))
    return jaccard_similarity(ticket_tokens, window_tokens), overlap[:5]


def _structural_score(ticket: TicketRecord, window: RuntimeEvidenceWindow) -> float:
    score = 0.0
    window_text = _window_text(window).lower()
    if window.host_or_container and window.host_or_container in _ticket_text(ticket).lower():
        score += 0.5
    if any(version.lower() in window_text for version in ticket.versions):
        score += 0.5
    return min(score, 1.0)


def _embedding_score(ticket: TicketRecord, window: RuntimeEvidenceWindow) -> float:
    left: Counter[str] = term_counts(_ticket_text(ticket))
    right: Counter[str] = term_counts(_window_text(window), window.service, window.host_or_container)
    return cosine_similarity(left, right)


def _score_candidate(
    ticket: TicketRecord,
    window: RuntimeEvidenceWindow,
    weights: dict[str, float],
) -> AlignmentCandidate:
    temporal = _temporal_score(ticket, window)
    service_score, matched_service = _service_score(ticket, window)
    lexical, matched_terms = _lexical_terms(ticket, window)
    structural = _structural_score(ticket, window)
    embedding = _embedding_score(ticket, window)
    breakdown = {
        "temporal": temporal,
        "service": service_score,
        "lexical": lexical,
        "structural": structural,
        "embedding": embedding,
    }
    score = sum(breakdown[name] * weights.get(name, 0.0) for name in breakdown)
    confidence = min(1.0, max(0.0, score))
    return AlignmentCandidate(
        ticket_id=ticket.ticket_id,
        window_id=window.window_id,
        rank=0,
        score=score,
        matched_service=matched_service,
        matched_terms=matched_terms,
        time_overlap=temporal,
        confidence=confidence,
        score_breakdown=breakdown,
    )


def rank_candidates_for_ticket(
    ticket: TicketRecord,
    windows: list[RuntimeEvidenceWindow],
    weights: dict[str, float],
    top_k: int = 3,
) -> list[AlignmentCandidate]:
    ranked = [_score_candidate(ticket, window, weights) for window in windows]
    ranked.sort(
        key=lambda candidate: (
            -candidate.score,
            -candidate.score_breakdown.get("service", 0.0),
            -candidate.score_breakdown.get("lexical", 0.0),
            candidate.window_id,
        )
    )
    for index, candidate in enumerate(ranked[:top_k], start=1):
        candidate.rank = index
    return ranked[:top_k]


def _single_factor_weights(factor: str) -> dict[str, float]:
    return {
        "temporal": 1.0 if factor == "temporal" else 0.0,
        "service": 1.0 if factor == "service" else 0.0,
        "lexical": 1.0 if factor == "keyword" else 0.0,
        "structural": 1.0 if factor == "structural" else 0.0,
        "embedding": 1.0 if factor == "embedding" else 0.0,
    }


def run_alignment_baselines(
    tickets: list[TicketRecord],
    windows: list[RuntimeEvidenceWindow],
    hybrid_weights: dict[str, float],
    top_k: int = 3,
) -> dict[str, dict[str, list[AlignmentCandidate]]]:
    baselines: dict[str, dict[str, list[AlignmentCandidate]]] = {}
    for name, weights in {
        "timestamp_only": _single_factor_weights("temporal"),
        "component_name": _single_factor_weights("service"),
        "keyword_overlap": _single_factor_weights("keyword"),
        "embedding_retrieval": _single_factor_weights("embedding"),
        "hybrid": hybrid_weights,
    }.items():
        baselines[name] = {
            ticket.ticket_id: rank_candidates_for_ticket(ticket, windows, weights, top_k=top_k)
            for ticket in tickets
        }
    return baselines
