from __future__ import annotations

from pathlib import Path
from typing import Any

from ..schema import AlignmentLabel, RuntimeEvidenceWindow
from ..utils import read_json, read_json_lines


def _load_records(path: Path) -> list[dict[str, Any]]:
    if path.suffix.lower() == ".jsonl":
        return read_json_lines(path)
    payload = read_json(path)
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        if "runtime_windows" in payload and isinstance(payload["runtime_windows"], list):
            return payload["runtime_windows"]
        if "windows" in payload and isinstance(payload["windows"], list):
            return payload["windows"]
        if "benchmark" in payload and isinstance(payload["benchmark"], list):
            return payload["benchmark"]
    raise ValueError(f"Unsupported runtime payload in {path}")


def load_runtime_windows(path: str | Path) -> list[RuntimeEvidenceWindow]:
    records = _load_records(Path(path))
    return [RuntimeEvidenceWindow.from_dict(record) for record in records]


def load_alignment_labels(path: str | Path) -> list[AlignmentLabel]:
    records = _load_records(Path(path))
    return [AlignmentLabel.from_dict(record) for record in records]
