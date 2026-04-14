from __future__ import annotations

from collections import Counter
from datetime import datetime

from ..schema import IssueFamily, TicketRecord
from ..utils import cosine_similarity, term_counts, top_terms


def _ticket_vector(ticket: TicketRecord) -> Counter[str]:
    return term_counts(ticket.title, ticket.description, *ticket.comments, ticket.resolution_notes)


def _ticket_similarity(left: TicketRecord, right: TicketRecord) -> float:
    component_bonus = 0.25 if set(left.components) & set(right.components) else 0.0
    return min(1.0, cosine_similarity(_ticket_vector(left), _ticket_vector(right)) + component_bonus)


def split_tickets_by_time(
    tickets: list[TicketRecord],
    train_before: datetime | None,
) -> tuple[list[TicketRecord], list[TicketRecord]]:
    if train_before is None:
        ordered = sorted(
            tickets,
            key=lambda ticket: ticket.created_at.timestamp() if ticket.created_at else float("-inf"),
        )
        split_index = max(1, int(len(ordered) * 0.7))
        return ordered[:split_index], ordered[split_index:]
    train = [ticket for ticket in tickets if ticket.created_at and ticket.created_at < train_before]
    test = [ticket for ticket in tickets if ticket not in train]
    if not train and tickets:
        return tickets[:-1], tickets[-1:]
    return train, test


def discover_issue_families(
    tickets: list[TicketRecord],
    min_family_size: int = 1,
    representative_term_limit: int = 5,
) -> list[IssueFamily]:
    families: list[list[TicketRecord]] = []
    for ticket in tickets:
        best_index = -1
        best_score = 0.0
        for index, family in enumerate(families):
            scores = [_ticket_similarity(ticket, member) for member in family]
            candidate_score = sum(scores) / len(scores)
            if candidate_score > best_score:
                best_score = candidate_score
                best_index = index
        if best_index >= 0 and best_score >= 0.32:
            families[best_index].append(ticket)
        else:
            families.append([ticket])

    results: list[IssueFamily] = []
    family_number = 1
    for family_tickets in families:
        if len(family_tickets) < min_family_size:
            continue
        vectors = Counter()
        components: Counter[str] = Counter()
        pair_scores: list[float] = []
        for member in family_tickets:
            vectors.update(_ticket_vector(member))
            components.update(member.components)
        for index, left in enumerate(family_tickets):
            for right in family_tickets[index + 1 :]:
                pair_scores.append(_ticket_similarity(left, right))
        common_components = [component for component, _ in components.most_common(2)]
        label_terms = top_terms(vectors, representative_term_limit)
        label = "-".join((common_components or ["general"])[:1] + label_terms[:2])
        quality = sum(pair_scores) / len(pair_scores) if pair_scores else 0.5
        results.append(
            IssueFamily(
                family_id=f"family-{family_number:03d}",
                label=label,
                member_ticket_ids=[ticket.ticket_id for ticket in family_tickets],
                representative_terms=label_terms,
                components=common_components,
                quality_score=round(quality, 4),
            )
        )
        family_number += 1
    return results


def assign_ticket_families(
    tickets: list[TicketRecord],
    families: list[IssueFamily],
) -> dict[str, str]:
    assignments: dict[str, str] = {}
    family_lookup = {
        member_ticket_id: family.family_id
        for family in families
        for member_ticket_id in family.member_ticket_ids
    }
    for ticket in tickets:
        assignments[ticket.ticket_id] = family_lookup.get(ticket.ticket_id, "")
    return assignments
