# Jira Research Prototype

This repository contains a Python-first research scaffold for turning historical Jira tickets and runtime evidence into reusable diagnostic artifacts.

## What is implemented

- Stable schema types for tickets, runtime windows, alignments, issue families, artifacts, and inference results.
- Ingestion for partner-style Jira/log exports and public Jira dataset metadata.
- Ingestion for TAWOS directly from a live MySQL database via the MySQL CLI.
- Structured corpus exports for repositories, projects, users, sprints, versions, components, issues, comments, change logs, and links.
- Normalization for ticket text, runtime evidence, timestamp handling, and dataset profiling.
- Alignment baselines plus a hybrid ranker.
- Issue-family discovery, artifact induction, and a downstream inference pass.
- A CLI orchestration flow that writes reproducible JSON artifacts.
- Sample partner-style data, benchmark guidelines, and automated tests.

## Quick start

```powershell
$env:PYTHONPATH="src"
python -m jira_research.cli run --config configs/default.toml
python -m jira_research.cli run --config configs/ticket_only.toml
python -m unittest discover -s tests -v
```

Pipeline outputs are written to `artifacts/` by default.
When the source is TAWOS, the pipeline also writes a graph-friendly `structured_source/` directory under the run artifact folder.

## Repository layout

- `src/jira_research/`: package code.
- `configs/`: reproducible experiment configurations.
- `docs/`: data inventory and benchmark guidance.
- `examples/synthetic_partner/`: sample partner-style tickets, runtime windows, and labels.
- `tests/`: unit and integration tests.

## Current data posture

- Public Jira metadata is already available locally and is referenced in the docs and example config.
- Partner data is expected later, so the code supports JSON and JSONL partner exports plus a strict benchmark label format.
- TAWOS can now be used as the real ticket source for the MVP; see [docs/tawos_mvp.md](C:/workplace/JiraResearch/docs/tawos_mvp.md:1).
- Logs are treated as the primary runtime evidence today, with metrics and traces modeled as optional references on the canonical schema.
