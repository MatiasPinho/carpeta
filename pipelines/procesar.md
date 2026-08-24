# Pipeline: procesar

**Mode:** `INGEST`

## READ
Load only these shared rules before semantic work:
- `rules/academic/source-truth.md`
- `rules/academic/uncertainty.md`
- `rules/academic/assessments.md`
- `rules/ingestion/material-processing.md`
- `rules/ingestion/transcripts.md`
- `rules/ingestion/concept-graph.md`
- `rules/ingestion/topics.md`
- `rules/ingestion/figures.md`
- `rules/evaluation/academic-fidelity.md`


## RUN
1. Resolve the course deterministically (`study.py course list` only if needed).
2. If Study MCP is connected, call `study_material_changes(course)` and `study_get_course_context(course)` once; otherwise use `python scripts/venv_exec.py study.py materials scan <course> --json` and the canonical files. Work only on new/changed sources plus the minimum existing context needed for integration.
3. Run `python scripts/venv_exec.py study.py figures preflight <course> --json`. If it reports `READY` and changed sources include PDFs, run `python scripts/venv_exec.py study.py figures scan <course> --write --json`. If it reports `DISABLED`, continue textual ingestion without attempting the scanner again.
4. Run `python scripts/venv_exec.py scripts/claim_candidates.py scan --course <course> --write`. This deterministically registers high-signal transcript/PDF evidence under `academico/academic.json -> claim_candidates` with exact page/timestamp references. `semantic_ready` means only that a candidate has a parseable shape; it does **not** mean the claim is true.
5. Interpret the changed sources and review pending claim candidates from those sources. Mark each reviewed candidate `accepted` or `rejected` with a short `review_notes`. For an accepted candidate, create/update the corresponding structured entry in `academico/academic.json -> claims`, using the candidate `evidence_ref` as provenance and correcting its hints/source type when context requires it. Never promote `teacher_transcript` to `teacher_explicit` merely because the wording sounds certain, and never create `supersedes` from a raw transcript change cue.
6. Update course-wide `academico/academic.json`/`contexto.md`. Unit knowledge is different: **never write `concepts.json` or `topics.json` directly and never use an ad-hoc Python script to mutate them.** For every changed unit, produce one run-local proposal JSON containing:
   - `version: 1`;
   - the stable `unit_id`;
   - the complete integrated `concepts` object for that unit, with source provenance;
   - `topics` in the proposal shape accepted by the existing topic reconciler (`topics` + `unassigned_concept_ids`).
7. Apply each unit proposal only through:
   `python scripts/venv_exec.py scripts/procesar_guard.py apply-unit --course <course> --unit <unit-id> --input <proposal.json>`
   The guard owns canonical concept/topic writes, normalizes mechanical unit ownership, rejects name-only or source-less concepts, and internally delegates the topic write to the same `topics reconcile` implementation used by `study.py topics reconcile`. It validates the resulting catalog and rolls both registries back on failure. A PDF/slide heading is evidence, never an automatic topic boundary. Do not bypass a guard failure by editing canonical JSON.
8. Keep figure-registry writes on the deterministic figure commands from step 3; do not hand-write `figures.json` as a shortcut. If a figure needs semantic metadata not supported by the current figure interface, stop/report the missing operation instead of patching the registry with a scratch script.
9. Run `python scripts/venv_exec.py study.py topics validate <course> --unit <unit-id>` for every changed unit as the external postcondition. Unknown concept references, duplicate primary assignments and implicit/unrecorded unassigned concepts block ingestion.
10. If claims changed, run `python scripts/venv_exec.py scripts/semantic_claims.py course --course materias/<resolved-course-slug> --write`. Preserve `split-view` and `unresolved` results; do not silently reconcile them. Unresolved contradictions that affect generated artifacts must remain visible to the academic review gate.
11. Sync concepts to progress.
12. Run academic/structural audit and `python scripts/venv_exec.py study.py validate <course>`.
13. Use `study_list_artifacts(course)` when MCP is connected, otherwise `python scripts/venv_exec.py study.py artifacts <course>`, so stale derived files are visible.
14. Commit source hashes only after successful ingestion.

## Environment contract
Dependency-bearing commands must run through `scripts/venv_exec.py`, which re-executes them with this repository's `.venv`. If `.venv` is missing, stop and require the setup flow instead of falling back to global Python.

## Operational boundary
The model owns semantic extraction, integration, relationships, examples, traps and topic proposals. Deterministic code owns canonical paths, unit ownership, stable write boundaries, topic reconciliation, validation, rollback and hashes. Reading engine code to invent a private mutation path is not a valid recovery strategy.

**Forbidden:** generating/regenerating summary, guide, rapid review, question bank or mock exam; direct writes to unit `concepts.json`, `topics.json` or `figures.json`; ad-hoc scripts that mutate canonical unit knowledge.
