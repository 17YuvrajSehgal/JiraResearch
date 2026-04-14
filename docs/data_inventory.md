# Data Inventory

This document maps the currently available local datasets to the research questions in `PLAN.md`.

## Available now

### The Public Jira Dataset

- Local path: `datasets/2025-06-23 ThePublicJiraDataset/ThePublicJiraDataset`
- Strengths:
  - Large-scale public Jira metadata across many repositories.
  - Repository metadata, field definitions, issue-link semantics, and issue-type context.
  - Strong starting point for ticket normalization, issue-family discovery, and schema design.
- Gaps:
  - The local copy includes metadata and a Mongo dump archive, but not a ready-made ticket-to-runtime alignment benchmark.
  - Runtime evidence is not bundled with issue records.
- Supports:
  - `RQ1`: weakly, mostly for schema and alignment feature design.
  - `RQ2`: strongly for ticket-side family discovery and text patterns.
  - `RQ3`: indirectly, once paired with partner or custom runtime data.
  - `RQ4`: moderately for ticket-quality and project drift analysis.

### TAWOS

- Local path: `datasets/21308124/TAWOS.sql/TAWOS.sql`
- Strengths:
  - Structured issue dataset with many raw and derived fields.
  - Useful for exploratory structured ticket analysis and feature engineering.
- Gaps:
  - No paired runtime evidence in the local asset.
  - SQL import required before broader use.
- Supports:
  - `RQ1`: weakly.
  - `RQ2`: moderately for structured issue-family experiments.
  - `RQ3`: indirectly.
  - `RQ4`: moderately for variation across issue metadata quality.

### Synthetic partner-style fixtures

- Local path: `examples/synthetic_partner/`
- Strengths:
  - Gives the codebase a runnable end-to-end flow immediately.
  - Mirrors the partner JSON format expected by the loaders and benchmark evaluator.
- Gaps:
  - Not suitable for claims or research conclusions.
- Supports:
  - Developer testing and pipeline validation only.

## Expected partner data

The prototype assumes a sanitized partner export with:

- Jira tickets or incident records with timestamps, components, text, labels, comments, and optional resolution notes.
- Runtime windows or raw logs that can be grouped into windows around incidents.
- A manually curated benchmark file linking a subset of tickets to one or more correct runtime windows.

This partner benchmark is the key dataset for `RQ1` and the gating dependency for meaningful `RQ3`.
