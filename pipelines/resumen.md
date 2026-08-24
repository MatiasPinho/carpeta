# Pipeline: resumen

**Mode:** `SUMMARY`

## READ
Load, in order:
- `pipelines/_shared/semantic-document-lifecycle.md`
- `pipelines/_shared/summary-runtime-optimization.md`
- `rules/academic/source-truth.md`
- `rules/academic/uncertainty.md`
- `rules/pedagogy/learning-principles.md`
- `rules/pedagogy/concept-ordering.md`
- `rules/pedagogy/examples.md`
- `rules/writing/student-prose.md`
- `rules/visual/study-document.md`
- `rules/visual/figures.md`
- `rules/writing/summary.md`
- `rules/evaluation/academic-fidelity.md`
- `rules/evaluation/pedagogy-rubric.md`
- `rules/evaluation/visual-rubric.md`
- `rules/evaluation/quality-gates.md`
- `contracts/handoffs.md`
- `contracts/hybrid-visuals.md`

Execute the shared lifecycle exactly. This file only specializes it for summaries.

## ACTIVE VISUAL ARCHITECTURE
The active path is **Hybrid V1**:
- exact academic structure → `diagram` → schema-1 semantic sketch → deterministic notebook SVG;
- optional physical recognition → `illustration` → bounded Cloudflare Workers AI generation → deterministic crop/transparency → notebook overlay;
- source figures are provenance/evidence only, never final summary pixels;
- selected published visuals use `reinterpret` and are `origin: derived`;
- generated illustrations are always optional `visual_helpful`;
- schema-2/V2 free-composition remains compatibility/testing code, not this pipeline's critical path.

Implementation map:
- `scripts/resumen_visual_build.py` is the guarded materialization entrypoint and delegates the active hybrid plan semantics implemented by `scripts/visual_plan_hybrid.py`;
- `scripts/visual_plan.py` and `figures generate-sketch` remain schema-1 compatibility primitives, but are not the authoritative guarded entrypoint for this pipeline;
- `scripts/resumen_guard.py render` owns candidate rendering and internally reaches the shared `scripts/render_study.py` renderer;
- lifecycle order is **VISUAL BUILD** before **DRAFT**;
- deterministic diagrams must be produced from schema-1 specs; never create normal diagrams with an image-generation model;
- `physical_recognition_review` is completed in the same PLAN pass as visual selection;
- source/preserve visual treatments are invalid in `/resumen`; source figures are evidence/provenance only.

## AUTHORITATIVE RUNTIME GUARD
For `/resumen`, `scripts/resumen_guard.py` is authoritative for environment preflight, plan validation/lock, bounded provider fallback, candidate render and review binding. `scripts/summary_plan_prepare.py` owns cheap pre-lock mechanical normalization + depth validation, `scripts/sketch_geometry.py` owns deterministic V1 spacing/collision checks, `scripts/resumen_visual_build.py` is the unit-scoped visual materialization entrypoint, and `scripts/resumen_finalize.py` is authoritative for finish/status.

Correctness must not depend on agent obedience.

During an active run, never:
- edit engine files (`scripts/`, `pipelines/`, `rules/`, `contracts/`, `core/`, `design/`, `study_mcp/`, tests);
- hand-write or patch `02-visual-build.json`;
- create repo-root `assets/` copies or run-local symlinks to repair image paths;
- edit `manifest.json` to claim success;
- re-lock a plan;
- edit a locked plan/spec manually;
- call legacy `pipeline_run.py finish` as the authoritative Hybrid V1 finish.

A published candidate may exist while the run is failed. Only guarded `effective_status: finished` means success.

## DEPTH + RUNTIME
`resumen` is the single public long-form study-document action. Default depth is `standard`; explicit `detallado`, `profundo`, former “guía”, or equivalent wording selects `detailed`. Record `depth: "standard"|"detailed"` in `02-plan.json`. The published artifact remains the unit's canonical `resumen`; detailed mode changes depth, not the public artifact type.

Depth is planned, not inferred from word count. Each `concept_order` section declares `core_concepts` as a subset of its `concepts`; core concepts receive real teaching depth according to `rules/pedagogy/concept-ordering.md`, while supporting concepts remain understandable in context. Do not inflate prose to satisfy depth.

A standard run should normally take about 10–20 minutes; 30 minutes is a warning and 60+ minutes is a product/runtime failure. Never weaken pedagogy to save runtime.

## PIPELINE

### 1. SCOPE + PREREQUISITE + PREFLIGHT
Summary scope is unit-only: resolve exactly one stable `unit_id`. Stop with **NEEDS_INGESTION** if canonical concepts are missing. Canonical concepts plus observed topics are the coverage boundary.

Run before starting:

`python scripts/venv_exec.py scripts/resumen_guard.py preflight --course <course>`

Missing Cloudflare credentials are a visible, non-blocking warning: text and deterministic diagrams remain available. Do not discover missing credentials deep into visual build.

### 2. START

`python scripts/venv_exec.py scripts/pipeline_run.py start --course <course> --pipeline resumen --scope "<scope>"`

The run fingerprints canonical inputs (`source_sha256`/canonical hashes) and the engine. Publication later records `published_sha256` so source and published identities remain auditable.

### 3. PLAN + PREPARE + GEOMETRY VALIDATE + LOCK
Write `<run-dir>/02-plan.json` once.

Requirements:
- assign **every canonical concept** in `concept_order`;
- each `concept_order` section declares `core_concepts`, always a subset of that section's `concepts`;
- choose core concepts by learning importance, canonical teaching/assessment signals and traps, not by an arbitrary word budget;
- include **every observed topic** in `topic_coverage`;
- `unassigned_concepts` must be empty;
- decide `visual_required`, `visual_helpful` or `visual_not_needed` for major concepts;
- record treatment, medium, reason and provenance for selected visuals;
- source figures may appear only as `figure:<id>` provenance;
- diagrams use schema-1 specs under `<run-dir>/02-sketches/`;
- physical-recognition candidates are recorded in one compact `physical_recognition_review` during this PLAN pass.

Before locking, run one cheap deterministic plan-preparation gate:

`python scripts/venv_exec.py scripts/summary_plan_prepare.py --run <run-dir> --write <run-dir>/02-plan-prepare.json`

It performs no LLM, provider or vision call. It only unions child sketch `based_on` references into the sketch/visual top-level provenance (removing redundant copy-work from the model) and runs the depth contract, writing `<run-dir>/02-depth-contract.json`. It rejects breadth-only plans, requires high-signal canonical concepts to be core and requires enough deep anchors for the unit. Fix only the run-local plan/spec and rerun until `ok: true`.

Then run the deterministic geometry gate:

`python scripts/venv_exec.py scripts/sketch_geometry.py validate-plan --run <run-dir>`

It applies renderer-owned minimum `node_gap`/`rank_gap`, places labeled edges into deterministic safe lanes, checks label-vs-label and label-vs-node clearance, rejects over-wide labels and rejects any diagram for which no collision-free placement exists. Fix only the run-local plan/spec and rerun this geometry check until it passes; no SVG has been registered yet.

Then lock exactly once:

`python scripts/venv_exec.py scripts/resumen_guard.py validate-plan --run <run-dir>`

This validates canonical coverage + hybrid schemas and writes `02-plan-lock.json`. After lock, arbitrary plan/spec edits are rejected. The guarded visual build rechecks the depth contract mechanically before materialization so skipping the pre-lock preparation cannot silently publish a breadth-only plan.

### 4. FIDELITY LEDGER

`python scripts/venv_exec.py scripts/fidelity_constraints.py --course <course> --scope "<scope>" --write <run-dir>/02-fidelity-constraints.json`

### 5. GUARDED VISUAL BUILD

`python scripts/venv_exec.py scripts/resumen_visual_build.py --run <run-dir>`

This entrypoint scopes registration to the active unit only, preserves figure-registry root metadata, re-applies the exact deterministic geometry constraints used by preflight, rechecks the depth contract, and allows only planned derived additions. It must not rewrite figure registries belonging to other units.

If and only if the build reports an unavailable optional illustration, the sole allowed post-lock mutation is:

`python scripts/venv_exec.py scripts/resumen_guard.py fallback --run <run-dir> --concept <concept-id>`

Then rerun the unit-scoped guarded build once. The fallback command itself edits the narrow allowed fields and updates the lock. Do not edit the plan manually. Stop on deterministic diagram, geometry, registry, collision or engine failure.

### 6. DRAFT
Write `03-draft.md` only after `02-visual-build.json -> ok: true`. Use canonical knowledge, fidelity constraints and the exact derived assets returned by the build. Teach planned core concepts with the depth declared by the pedagogy rules; do not treat complete concept coverage as sufficient depth. Generated illustrations are recognition support, never exact evidence.

### 7. HUMANIZE + FIDELITY GUARD
Humanize to `04-humanized.md`, then run:

`python scripts/venv_exec.py scripts/fidelity_guard.py --markdown <run-dir>/04-humanized.md --constraints <run-dir>/02-fidelity-constraints.json --write <run-dir>/04-fidelity-guard.json`

`ok: false` is a hard pre-review failure.

### 8. BOUND REVIEW
Prepare slot 1:

`python scripts/venv_exec.py scripts/resumen_guard.py prepare-review --run <run-dir> --slot 1`

Prefer a genuinely isolated reviewer/context. If unavailable, use transparent `portable-handoff` mode and **do not claim independence**.

`05-review.json` must include the reported `handoff_sha256` plus:

```json
"reviewer": {
  "mode": "isolated",
  "independent": true
}
```

or, when isolation is unavailable:

```json
"reviewer": {
  "mode": "portable-handoff",
  "independent": false
}
```

The existing review also applies the planned core-concept depth rubric; this is not an additional review pass.

Validate:

`python scripts/venv_exec.py scripts/resumen_guard.py validate-review --run <run-dir> --slot 1`

If the first review rejects the candidate, write `06-repair.md`, fidelity-check the repair, prepare slot 2, write `07-review.json`, and validate slot 2:

`python scripts/venv_exec.py scripts/resumen_guard.py prepare-review --run <run-dir> --slot 2`

`python scripts/venv_exec.py scripts/resumen_guard.py validate-review --run <run-dir> --slot 2`

The failed first review remains legitimate history; a passing, bound second review may accept the repair.

### 9. FINAL + GUARDED RENDER
Use `06-final.md` after an accepted first review or `08-final.md` after repair.

Render through the guard:

`python scripts/venv_exec.py scripts/resumen_guard.py render --run <run-dir> --markdown <accepted-md> --html <run-dir>/09-rendered-base.html --kind summary --course-title "<course-display-name>" --scope-title "<scope>"`

The guard resolves unit-relative images. No symlinks/copies.

Then:

`python scripts/venv_exec.py scripts/code_highlight_v2.py <run-dir>/09-rendered-base.html <run-dir>/09-rendered.html --report <run-dir>/09-code-highlight.json`

Do not run `scene_responsive.py` on Hybrid V1.

### 10. INTEGRITY

`python scripts/venv_exec.py scripts/artifact_integrity.py --course <course> --markdown <accepted-md> --html <run-dir>/09-rendered.html --scope "<scope>" --type summary --plan <run-dir>/02-plan.json --write <run-dir>/10-integrity.json`

Require `ok: true` and `visual_plan_checked: true`.

### 11. BROWSER VISUAL GATE

`python scripts/venv_exec.py scripts/visual_audit.py <run-dir>/09-rendered.html --out <run-dir>/visual-audit`

Require `audit.json -> ok: true`.

### 12. ATOMIC PUBLISH
Only now run `scripts/publish_artifact.py` and write `<run-dir>/11-publication.json`.

### 13. RUNTIME REPORT

`python scripts/venv_exec.py scripts/run_timing.py --run <run-dir> --write <run-dir>/12-runtime.json`

### 14. MARK
If Study MCP is connected and `study_mark_artifact` succeeds, do not run a speculative CLI fallback afterward. If no supported mark operation exists, report that limitation; never invent `study.py artifacts mark`.

### 15. AUTHORITATIVE FINISH + STATUS

`python scripts/venv_exec.py scripts/resumen_finalize.py finish --run <run-dir>`

This revalidates the locked plan, selected Hybrid V1 figure set, canonical drift, publication, review handoffs and repaired-review lifecycle before writing `13-finish.json`.

Then:

`python scripts/venv_exec.py scripts/resumen_finalize.py status --run <run-dir>`

Only `effective_status: finished` is success. Manually setting `manifest.json` to `finished` without a matching valid attestation does not create a successful run.