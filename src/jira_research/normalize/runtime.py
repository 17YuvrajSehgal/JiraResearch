from __future__ import annotations

import re
from collections import Counter

from ..schema import RuntimeEvidenceWindow
from ..utils import term_counts, top_terms


def _clean_message(message: str) -> str:
    cleaned = re.sub(r"\b[0-9a-f]{8,}\b", " HEX_ID ", message or "", flags=re.IGNORECASE)
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned.strip()


def normalize_runtime_window(window: RuntimeEvidenceWindow) -> RuntimeEvidenceWindow:
    log_events = []
    for event in window.log_events:
        log_events.append(
            {
                **event,
                "message": _clean_message(str(event.get("message", ""))),
                "level": str(event.get("level", "")).lower(),
            }
        )
    return RuntimeEvidenceWindow(
        window_id=window.window_id,
        source_type=window.source_type.lower(),
        service=window.service.lower(),
        host_or_container=window.host_or_container.lower(),
        start_ts=window.start_ts,
        end_ts=window.end_ts,
        log_events=log_events,
        metrics_refs=window.metrics_refs,
        trace_refs=window.trace_refs,
        deploy_refs=window.deploy_refs,
        metadata=dict(window.metadata),
    )


def normalize_runtime_windows(windows: list[RuntimeEvidenceWindow]) -> list[RuntimeEvidenceWindow]:
    return [normalize_runtime_window(window) for window in windows]


def profile_runtime_windows(windows: list[RuntimeEvidenceWindow], top_n: int = 10) -> dict[str, object]:
    service_counter: Counter[str] = Counter()
    token_counter: Counter[str] = Counter()
    for window in windows:
        service_counter.update([window.service])
        for event in window.log_events:
            token_counter.update(term_counts(str(event.get("message", ""))))
    return {
        "window_count": len(windows),
        "services": [service for service, _ in service_counter.most_common(top_n)],
        "top_log_terms": top_terms(token_counter, limit=top_n),
    }
