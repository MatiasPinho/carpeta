#!/usr/bin/env python3
"""Prepare run-local summary plan mechanics before strict lock validation.

This command does not invent semantic evidence. It only removes redundant
copy-work from the model by unioning already-declared child sketch provenance
into the sketch/visual top-level `based_on`, then runs the deterministic summary
depth contract. Strict sketch/hybrid validators still run afterwards.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

from scripts import summary_depth_guard

ROOT = Path(__file__).resolve().parents[1]


class PlanPrepareError(RuntimeError):
    pass


def _load(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise PlanPrepareError(f"cannot read JSON {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise PlanPrepareError(f"expected JSON object: {path}")
    return value


def _save(path: Path, value: dict[str, Any]) -> None:
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _refs(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item).strip() for item in value if isinstance(item, str) and str(item).strip()]


def _union_provenance(spec: dict[str, Any]) -> list[str]:
    result: list[str] = []

    def add(values: Any) -> None:
        for ref in _refs(values):
            if ref not in result:
                result.append(ref)

    add(spec.get("based_on"))
    for field in ("nodes", "edges", "groups"):
        rows = spec.get(field, [])
        if not isinstance(rows, list):
            continue
        for row in rows:
            if isinstance(row, dict):
                add(row.get("based_on"))
    return result


def prepare(run: Path) -> dict[str, Any]:
    run = run.resolve()
    plan_path = run / "02-plan.json"
    plan = _load(plan_path)
    visuals = plan.get("visuals", [])
    if isinstance(visuals, dict):
        visual_rows = [row for row in visuals.values() if isinstance(row, dict)]
    elif isinstance(visuals, list):
        visual_rows = [row for row in visuals if isinstance(row, dict)]
    else:
        raise PlanPrepareError("02-plan.json visuals must be an array or object")

    changed_specs: list[str] = []
    plan_changed = False
    sketches_root = (run / "02-sketches").resolve()
    for row in visual_rows:
        if str(row.get("need") or "").strip() not in {"visual_required", "visual_helpful"}:
            continue
        if str(row.get("visual_medium") or "diagram").strip() != "diagram":
            continue
        rel = str(row.get("sketch_spec") or "").strip()
        if not rel:
            continue
        spec_path = (run / rel).resolve()
        if not spec_path.is_relative_to(sketches_root) or not spec_path.is_file():
            raise PlanPrepareError(f"invalid or missing sketch spec: {rel}")
        spec = _load(spec_path)
        union = _union_provenance(spec)
        if not union:
            continue
        if _refs(spec.get("based_on")) != union:
            spec["based_on"] = union
            _save(spec_path, spec)
            changed_specs.append(rel)
        if _refs(row.get("based_on")) != union:
            row["based_on"] = union
            plan_changed = True

    if plan_changed:
        _save(plan_path, plan)

    depth = summary_depth_guard.validate(run)
    depth_path = run / "02-depth-contract.json"
    _save(depth_path, depth)
    return {
        "version": 1,
        "ok": depth.get("ok") is True,
        "changed_sketch_specs": changed_specs,
        "plan_provenance_normalized": plan_changed,
        "depth_contract": depth,
        "issues": depth.get("issues", []),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Prepare mechanical summary-plan fields before lock")
    ap.add_argument("--run", required=True)
    ap.add_argument("--write")
    args = ap.parse_args()
    try:
        report = prepare(Path(args.run))
    except (PlanPrepareError, summary_depth_guard.DepthContractError) as exc:
        report = {"version": 1, "ok": False, "issues": [f"plan-prepare-error:{exc}"]}
    if args.write:
        out = Path(args.write)
        if not out.is_absolute():
            out = (ROOT / out).resolve()
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
