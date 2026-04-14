from __future__ import annotations

import re
from collections import Counter

from ..schema import TicketRecord
from ..utils import term_counts, tokenize, top_terms

STACK_TRACE_RE = re.compile(r"\bat\s+[\w.$]+\(.*?\)")
HEX_ID_RE = re.compile(r"\b[0-9a-f]{8,}\b", re.IGNORECASE)
NUMERIC_ID_RE = re.compile(r"\b\d{5,}\b")
VERSION_RE = re.compile(r"\b\d+\.\d+(?:\.\d+){0,2}\b")


def _clean_text(text: str, boilerplate_markers: list[str]) -> str:
    cleaned = text or ""
    cleaned = STACK_TRACE_RE.sub(" STACK_FRAME ", cleaned)
    cleaned = HEX_ID_RE.sub(" HEX_ID ", cleaned)
    cleaned = NUMERIC_ID_RE.sub(" LONG_ID ", cleaned)
    for marker in boilerplate_markers:
        cleaned = re.sub(re.escape(marker), " ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned.strip()


def _extract_versions(*texts: str) -> list[str]:
    versions = {match.group(0) for text in texts for match in VERSION_RE.finditer(text or "")}
    return sorted(versions)


def _extract_components(ticket: TicketRecord, aliases: dict[str, str]) -> list[str]:
    candidates = {component.strip().lower() for component in ticket.components if component.strip()}
    for token in tokenize(ticket.title, ticket.description, *ticket.comments):
        if token.endswith("service") or token.endswith("api") or token.endswith("worker"):
            candidates.add(token)
    normalized = {aliases.get(component, component) for component in candidates}
    return sorted(normalized)


def normalize_ticket(
    ticket: TicketRecord,
    boilerplate_markers: list[str],
    component_aliases: dict[str, str],
) -> TicketRecord:
    title = _clean_text(ticket.title, boilerplate_markers)
    description = _clean_text(ticket.description, boilerplate_markers)
    comments = [_clean_text(comment, boilerplate_markers) for comment in ticket.comments]
    resolution_notes = _clean_text(ticket.resolution_notes, boilerplate_markers)
    components = _extract_components(ticket, component_aliases)
    versions = sorted(set(ticket.versions) | set(_extract_versions(title, description, resolution_notes)))
    return TicketRecord(
        ticket_id=ticket.ticket_id,
        project=ticket.project,
        title=title,
        description=description,
        comments=comments,
        labels=sorted({label.lower() for label in ticket.labels}),
        components=components,
        created_at=ticket.created_at,
        updated_at=ticket.updated_at,
        resolved_at=ticket.resolved_at,
        resolution_notes=resolution_notes,
        links=ticket.links,
        versions=versions,
        metadata=dict(ticket.metadata),
    )


def normalize_tickets(
    tickets: list[TicketRecord],
    boilerplate_markers: list[str],
    component_aliases: dict[str, str],
) -> list[TicketRecord]:
    return [
        normalize_ticket(
            ticket,
            boilerplate_markers=boilerplate_markers,
            component_aliases=component_aliases,
        )
        for ticket in tickets
    ]


def profile_ticket_corpus(tickets: list[TicketRecord], top_n: int = 10) -> dict[str, object]:
    token_counter: Counter[str] = Counter()
    component_counter: Counter[str] = Counter()
    for ticket in tickets:
        token_counter.update(term_counts(ticket.title, ticket.description, *ticket.comments))
        component_counter.update(ticket.components)
    return {
        "ticket_count": len(tickets),
        "tickets_with_components": sum(1 for ticket in tickets if ticket.components),
        "tickets_with_resolution_notes": sum(1 for ticket in tickets if ticket.resolution_notes),
        "top_tokens": top_terms(token_counter, limit=top_n),
        "top_components": [component for component, _ in component_counter.most_common(top_n)],
    }
