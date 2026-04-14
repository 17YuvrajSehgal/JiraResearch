# Jira-to-Runtime Diagnostic Research Prototype

## Summary
Build a **Python-first research prototype** whose first milestone is to prove that Jira history can improve diagnosis of future incidents by learning from historical tickets plus runtime evidence. Since partner data is expected soon, the plan should start with a thin public-data scaffold for ticket modeling, but prioritize an early **partner-data alignment benchmark** because alignment quality is the critical dependency for the rest of the project.

Success for the first serious milestone:
- Ingest Jira tickets and runtime logs into one normalized schema.
- Create a manually validated benchmark of ticket-to-runtime alignments on partner data.
- Beat at least one simple baseline on alignment and one downstream diagnosis task.
- Produce interpretable outputs: learned rules, diagnostic checklists, or agent skills tied to evidence.

## Key Changes
### 1. Initial system shape
Create a small research codebase with four modules:
- `ingest`: Jira export loaders, log loaders, schema validation, and de-identification hooks.
- `normalize`: ticket cleaning, entity extraction, component normalization, timestamp normalization, and log window construction.
- `align`: candidate retrieval, similarity scoring, confidence scoring, and evaluation.
- `induce`: issue-family discovery, rule extraction, skill generation, and downstream evaluation.

Add one orchestration layer that supports:
- Offline training/evaluation runs with time-based splits.
- Reproducible experiment configs.
- Artifact output for rules/skills, benchmark labels, metrics, and error analysis.

### 2. Public interfaces and core types
Define these core records early and keep them stable:
- `TicketRecord`: `ticket_id`, `project`, `title`, `description`, `comments`, `labels`, `components`, `created_at`, `updated_at`, `resolved_at`, `resolution_notes`, `links`, `versions`.
- `RuntimeEvidenceWindow`: `window_id`, `source_type`, `service`, `host_or_container`, `start_ts`, `end_ts`, `log_events`, `metrics_refs`, `trace_refs`, `deploy_refs`.
- `AlignmentCandidate`: `ticket_id`, `window_id`, `rank`, `score`, `matched_service`, `matched_terms`, `time_overlap`, `confidence`.
- `IssueFamily`: `family_id`, `label`, `member_ticket_ids`, `representative_terms`, `components`, `quality_score`.
- `DiagnosticArtifact`: `artifact_id`, `artifact_type` (`rule` or `skill`), `issue_family_id`, `conditions`, `evidence_patterns`, `recommended_checks`, `output_schema`.
- `InferenceResult`: `incident_id`, `ranked_issue_families`, `ranked_components`, `supporting_evidence`, `recommended_next_steps`, `confidence`.

Keep rule/skill outputs serializable as YAML or JSON so they can later be executed by an agent workflow without redesign.

### 3. Implementation sequence
1. **Week 1: foundation**
   - Set up repo structure, config system, experiment tracking, and a unified schema package.
   - Add loaders for The Public Jira Dataset and partner Jira/log exports.
   - Create a data inventory document mapping available fields to RQ1-RQ4.

2. **Week 2: normalization**
   - Build ticket cleaning for boilerplate removal, stack-trace normalization, component/version extraction, and timestamp handling.
   - Build runtime evidence windowing around incidents or ticket timestamps.
   - Add dataset profiling outputs so missing fields and ticket quality are visible early.

3. **Weeks 2-3: alignment benchmark**
   - Sample roughly 100-200 partner tickets spanning multiple components and issue types.
   - Manually label correct service/component and best log window, plus optional top-k acceptable windows.
   - Measure inter-annotator agreement if a second reviewer is available; otherwise label with a strict guideline document.

4. **Weeks 3-4: alignment baselines and first model**
   - Implement baselines: timestamp-only, component-name match, keyword overlap, embedding retrieval.
   - Implement a hybrid ranker combining temporal, lexical, component, and structural signals.
   - Evaluate with `Precision@k`, `Recall@k`, `MRR/Hit@k`, time-window overlap, and component accuracy.

5. **Weeks 4-5: issue families and artifact induction**
   - Discover issue families using ticket embeddings plus structured metadata.
   - Start with interpretable clusters and manually review cluster purity before using them downstream.
   - Induce two artifact forms only:
     - executable-ish evidence rules
     - procedural diagnostic skills/playbooks
   - Keep generation grounded in repeated aligned evidence, not single incidents.

6. **Weeks 5-6: downstream evaluation**
   - Use time-based train/test splits.
   - Compare against ticket-only retrieval, log-only diagnosis, simple keyword matching, and an LLM-only no-artifact baseline.
   - Evaluate on issue-family prediction, component ranking, evidence retrieval, and suggested next checks.

7. **Week 6+: generalization and failure analysis**
   - Run ablations on title/description/comments/labels/resolution notes and with/without explicit alignment.
   - Analyze failures by ticket quality, service drift, naming inconsistency, logging changes, and missing runtime context.

### 4. Research and product guardrails
Keep the contribution centered on the bridge:
- Do not stop at clustering tickets.
- Do not treat logs as the only real signal with Jira as metadata.
- Require every learned rule/skill to point back to aligned runtime evidence and repeated historical support.
- Prefer interpretable artifacts over opaque end-to-end prediction in the first milestone.

Design for enterprise use from the start:
- Support redaction/de-identification at ingestion.
- Separate tenant/project-specific vocabularies from generic logic.
- Store evidence references and confidence, not just a final prediction.

## Test Plan
- Schema tests: loaders correctly map Jira and runtime exports into canonical records.
- Normalization tests: stack traces, IDs, timestamps, and component aliases normalize deterministically.
- Alignment tests: benchmark labels can be loaded and scored reproducibly with no train/test leakage.
- Retrieval tests: temporal-only, keyword-only, and hybrid baselines all run on the same benchmark.
- Induction tests: every generated rule/skill references an issue family and supporting evidence windows.
- Evaluation tests: time-based split enforcement, metric computation, and ablation switches behave correctly.
- Acceptance scenarios:
  - A new incident retrieves relevant historical tickets and evidence windows.
  - The system outputs a ranked component or issue-family guess with supporting evidence.
  - At least one induced artifact helps outperform a simpler baseline on an unseen-incident task.

## Assumptions
- Primary objective is a **research prototype**, not a production app.
- Partner data will become available early enough to build the first gold alignment benchmark.
- Initial implementation is **Python pipeline first**; UI can wait until results justify it.
- Partner data can be exported in a sanitized form with enough fields to identify timestamps, components, and logs.
- First milestone will use **logs as the main runtime evidence**, with metrics/traces treated as optional extensions if available.
- If partner data slips, the fallback is: public Jira for issue-family discovery plus a small custom paired benchmark assembled from whatever internal sample becomes available first.
