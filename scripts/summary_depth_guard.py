#!/usr/bin/env python3
"""Cheap deterministic depth contract for summary plans.

The model still owns pedagogy and prose. This guard only makes the planner state
which concepts deserve deep treatment so "covered" cannot silently mean
"mentioned". It performs no model/provider/vision calls.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]


class DepthContractError(RuntimeError):
    pass


def _load(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise DepthContractError(f"cannot read JSON: {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise DepthContractError(f"expected JSON object: {path}")
    return value


def _repo_path(value: Any) -> Path:
    path = Path(str(value))
    return path.resolve() if path.is_absolute() else (ROOT / path).resolve()


def _rows(path: Path, key: str) -> dict[str, Any]:
    data = _load(path)
    rows = data.get(key, {})
    if not isinstance(rows, dict):
        raise DepthContractError(f"{path} must contain object '{key}'")
    return rows


def _high_signal(item: Any) -> bool:
    if not isinstance(item, dict):
        return False
    for field in ("traps", "recurring_errors", "teaching_signals"):
        value = item.get(field)
        if isinstance(value, list) and value:
            return True
    relevance = item.get("assessment_relevance", {})
    if not isinstance(relevance, dict):
        return False
    mapping = relevance.get("by_assessment", relevance)
    if not isinstance(mapping, dict):
        return False
    for row in mapping.values():
        if isinstance(row, dict) and str(row.get("status", "")).strip() in {"confirmed", "likely"}:
            return True
    return False


def _coverage_concepts(value: Any) -> set[str]:
    if isinstance(value, list):
        return {str(item).strip() for item in value if str(item).strip()}
    if isinstance(value, dict):
        for key in ("concepts", "concept_ids"):
            rows = value.get(key)
            if isinstance(rows, list):
                return {str(item).strip() for item in rows if str(item).strip()}
    return set()


def validate(run: Path) -> dict[str, Any]:
    run = run.resolve()
    inp = _load(run / "01-input.json")
    plan = _load(run / "02-plan.json")
    concepts_path = _repo_path(inp.get("concepts_file", ""))
    topics_path = _repo_path(inp.get("topics_file", ""))
    concepts = _rows(concepts_path, "concepts")
    topics = _rows(topics_path, "topics")
    canonical = {str(key).strip() for key in concepts if str(key).strip()}

    issues: list[str] = []
    core: set[str] = set()
    assigned: set[str] = set()
    order = plan.get("concept_order", [])
    if not isinstance(order, list):
        issues.append("depth-concept-order-invalid")
        order = []

    for index, section in enumerate(order):
        if not isinstance(section, dict):
            issues.append(f"depth-section-invalid:{index}")
            continue
        section_concepts_raw = section.get("concepts", [])
        section_core_raw = section.get("core_concepts", [])
        if not isinstance(section_concepts_raw, list):
            issues.append(f"depth-section-concepts-invalid:{index}")
            continue
        if not isinstance(section_core_raw, list):
            issues.append(f"depth-section-core-invalid:{index}")
            continue
        section_concepts = {str(value).strip() for value in section_concepts_raw if str(value).strip()}
        section_core = {str(value).strip() for value in section_core_raw if str(value).strip()}
        assigned.update(section_concepts)
        core.update(section_core)
        for concept_id in sorted(section_core - section_concepts):
            issues.append(f"depth-core-outside-section:{concept_id}")
        if len(section_concepts) >= 3 and not section_core:
            issues.append(f"depth-section-without-core:{index}")

    for concept_id in sorted(core - canonical):
        issues.append(f"depth-unknown-core:{concept_id}")

    required_core = {
        concept_id for concept_id, item in concepts.items()
        if str(concept_id).strip() and _high_signal(item)
    }
    for concept_id in sorted(required_core - core):
        issues.append(f"depth-high-signal-not-core:{concept_id}")

    # Avoid a breadth-only plan without dictating exact prose length. At least
    # one deep anchor per observed topic, and roughly one quarter of a dense unit,
    # must be declared core. Strong plans normally exceed this already.
    minimum_core = 0
    if canonical:
        minimum_core = min(len(canonical), max(1, len(topics), math.ceil(len(canonical) * 0.25)))
    if len(core) < minimum_core:
        issues.append(f"depth-core-count-too-low:{len(core)}<{minimum_core}")

    coverage = plan.get("topic_coverage", {})
    if isinstance(coverage, dict):
        for topic_id, value in coverage.items():
            members = _coverage_concepts(value)
            if members and not (members & core):
                issues.append(f"depth-topic-without-core:{str(topic_id).strip()}")

    # This guard complements, rather than replaces, resumen_guard coverage.
    # Still flag impossible depth declarations early when called independently.
    for concept_id in sorted(core - assigned):
        issues.append(f"depth-core-not-assigned:{concept_id}")

    return {
        "version": 1,
        "ok": not issues,
        "canonical_concepts": len(canonical),
        "observed_topics": len(topics),
        "core_concepts": sorted(core),
        "core_count": len(core),
        "minimum_core_count": minimum_core,
        "high_signal_core_required": sorted(required_core),
        "issues": issues,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Validate summary plan depth without model calls")
    ap.add_argument("--run", required=True)
    ap.add_argument("--write")
    args = ap.parse_args()
    try:
        report = validate(Path(args.run))
    except DepthContractError as exc:
        report = {"version": 1, "ok": False, "issues": [f"depth-contract-error:{exc}"]}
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
