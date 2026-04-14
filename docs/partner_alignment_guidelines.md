# Partner Alignment Benchmark Guidelines

Use this document when building the first manual gold benchmark for ticket-to-runtime alignment.

## Goal

For each sampled Jira ticket, identify the runtime evidence window that best represents the incident described by the ticket.

## Label fields

Each benchmark entry should include:

- `ticket_id`
- `correct_window_ids`: one or more acceptable runtime window ids
- `correct_component`: canonical service or component name
- `notes`: brief labeling rationale

Optional fields:

- `acceptable_window_ids`: near-miss windows that still contain useful evidence
- `issue_family`: analyst-assigned family label if known
- `source_type`: `logs`, `logs+metrics`, or `logs+traces`

## Labeling rules

1. Prefer the window that contains the clearest causal evidence, not just the nearest timestamp.
2. Use the canonical service/component vocabulary agreed by the project.
3. If multiple windows are equally valid, record all of them in `correct_window_ids`.
4. If the ticket is too vague to align confidently, exclude it from the benchmark rather than forcing a guess.
5. Keep short rationale notes for future error analysis.

## Sampling guidance

- Cover multiple components and issue families.
- Include both easy and ambiguous cases.
- Use time-based sampling so the benchmark reflects future diagnosis, not random memorization.
- Aim for 100-200 tickets for the first serious benchmark if partner access allows.

## Review guidance

- If possible, have a second reviewer independently label 15-20% of the sample.
- Resolve disagreements by writing one canonical decision note and updating the benchmark guidelines if needed.
