from __future__ import annotations

from statistics import mean

from ..schema import AlignmentCandidate, AlignmentLabel


def evaluate_rankings(
    rankings: dict[str, list[AlignmentCandidate]],
    labels: list[AlignmentLabel],
    k: int = 3,
) -> dict[str, float]:
    precisions: list[float] = []
    recalls: list[float] = []
    reciprocal_ranks: list[float] = []
    hits: list[float] = []
    component_hits: list[float] = []
    overlaps: list[float] = []
    for label in labels:
        candidates = rankings.get(label.ticket_id, [])[:k]
        accepted = set(label.correct_window_ids) | set(label.acceptable_window_ids)
        relevant = set(label.correct_window_ids)
        if not accepted:
            continue
        accepted_positions = [
            index
            for index, candidate in enumerate(candidates, start=1)
            if candidate.window_id in accepted
        ]
        relevant_hits = sum(1 for candidate in candidates if candidate.window_id in relevant)
        hit_count = len(accepted_positions)
        precisions.append(hit_count / max(len(candidates), 1))
        recalls.append(relevant_hits / max(len(relevant), 1))
        hits.append(1.0 if accepted_positions else 0.0)
        reciprocal_ranks.append(1.0 / accepted_positions[0] if accepted_positions else 0.0)
        if candidates:
            top_candidate = candidates[0]
            component_hits.append(
                1.0
                if label.correct_component
                and top_candidate.matched_service == label.correct_component.lower()
                else 0.0
            )
            overlaps.append(top_candidate.time_overlap)
        else:
            component_hits.append(0.0)
            overlaps.append(0.0)
    return {
        f"precision@{k}": mean(precisions) if precisions else 0.0,
        f"recall@{k}": mean(recalls) if recalls else 0.0,
        "mrr": mean(reciprocal_ranks) if reciprocal_ranks else 0.0,
        f"hit@{k}": mean(hits) if hits else 0.0,
        "component_accuracy": mean(component_hits) if component_hits else 0.0,
        "avg_time_overlap": mean(overlaps) if overlaps else 0.0,
    }
