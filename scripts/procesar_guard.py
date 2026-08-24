#!/usr/bin/env python3
"""Guarded writer for semantic `/procesar` unit knowledge.

The model authors a proposal; this module owns canonical concepts/topics writes,
normalizes mechanical unit ownership, reuses the existing topic reconciler and
rolls both registries back if the transaction does not validate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from study import resolve_course  # noqa: E402
from scripts import topic_catalog  # noqa: E402
from scripts.course_layout import LayoutError, canonical_unit_id, registry_path, save_registry  # noqa: E402


class ProcesarGuardError(RuntimeError):
    pass


def _load(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ProcesarGuardError(f"cannot read proposal {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise ProcesarGuardError("proposal must be a JSON object")
    return value


def _sha(path: Path) -> str | None:
    if not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _restore(path: Path, before: bytes | None) -> None:
    if before is None:
        try:
            path.unlink()
        except FileNotFoundError:
            pass
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.rollback")
    tmp.write_bytes(before)
    os.replace(tmp, path)


def _list_field(item: dict[str, Any], field: str, *, concept_id: str) -> list[Any]:
    value = item.get(field, [])
    if not isinstance(value, list):
        raise ProcesarGuardError(f"concept '{concept_id}' field '{field}' must be an array")
    return value


def _normalize_concepts(raw: Any, unit_id: str) -> dict[str, dict[str, Any]]:
    if not isinstance(raw, dict) or not raw:
        raise ProcesarGuardError("proposal.concepts must be a non-empty object")
    result: dict[str, dict[str, Any]] = {}
    stable_ids: set[str] = set()
    for key, value in raw.items():
        if not isinstance(value, dict):
            raise ProcesarGuardError(f"concept '{key}' must be an object")
        row = dict(value)
        concept_id = str(row.get("id") or key).strip()
        name = str(row.get("name") or "").strip()
        if not concept_id:
            raise ProcesarGuardError(f"concept '{key}' requires a stable id")
        if concept_id in stable_ids:
            raise ProcesarGuardError(f"duplicate concept id in proposal: {concept_id}")
        if not name:
            raise ProcesarGuardError(f"concept '{concept_id}' requires name")
        owner = str(row.get("unit_id") or "").strip()
        if owner and owner != unit_id:
            raise ProcesarGuardError(f"concept '{concept_id}' belongs to {owner}, expected {unit_id}")
        row["id"] = concept_id
        row["unit_id"] = unit_id
        for field in (
            "prerequisites",
            "relations",
            "sources",
            "examples",
            "traps",
            "recurring_errors",
            "teaching_signals",
        ):
            _list_field(row, field, concept_id=concept_id)
        if not str(row.get("summary") or "").strip() and not str(row.get("precise_definition") or "").strip():
            raise ProcesarGuardError(
                f"concept '{concept_id}' requires summary or precise_definition; a name-only concept is not canonical knowledge"
            )
        if not row.get("sources"):
            raise ProcesarGuardError(f"concept '{concept_id}' requires at least one source reference")
        stable_ids.add(concept_id)
        result[str(key)] = row
    return result


def _normalize_topics(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ProcesarGuardError("proposal.topics must be an object accepted by topics reconcile")
    topics = raw.get("topics", [])
    if not isinstance(topics, (list, dict)):
        raise ProcesarGuardError("proposal.topics.topics must be an array or object")
    unassigned = raw.get("unassigned_concept_ids", [])
    if not isinstance(unassigned, list):
        raise ProcesarGuardError("proposal.topics.unassigned_concept_ids must be an array")
    return {"topics": topics, "unassigned_concept_ids": unassigned}


def validate_proposal(course: Path, unit: str, proposal: dict[str, Any]) -> dict[str, Any]:
    unit_id = canonical_unit_id(course, unit)
    declared_unit = str(proposal.get("unit_id") or unit_id).strip()
    if declared_unit != unit_id:
        raise ProcesarGuardError(f"proposal unit_id {declared_unit!r} does not match {unit_id!r}")
    concepts = _normalize_concepts(proposal.get("concepts"), unit_id)
    topics = _normalize_topics(proposal.get("topics"))
    return {
        "version": 1,
        "unit_id": unit_id,
        "concepts": concepts,
        "topics": topics,
    }


def apply_unit(course: Path, unit: str, proposal_path: Path) -> dict[str, Any]:
    normalized = validate_proposal(course, unit, _load(proposal_path))
    unit_id = normalized["unit_id"]
    concepts_path = registry_path(course, "concepts", unit_id, for_write=True)
    topics_path = registry_path(course, "topics", unit_id, for_write=True)
    concepts_before = concepts_path.read_bytes() if concepts_path.is_file() else None
    topics_before = topics_path.read_bytes() if topics_path.is_file() else None

    try:
        save_registry(
            course,
            "concepts",
            {"version": 2, "concepts": normalized["concepts"]},
            unit_id,
        )
        reconcile = topic_catalog.reconcile_topics(
            course,
            unit_id,
            proposal=normalized["topics"],
            write=True,
        )
        validation = topic_catalog.validate_catalog(course, unit_id)
        if validation.get("ok") is not True:
            codes = [str(row.get("code", "topic-invalid")) for row in validation.get("issues", []) if isinstance(row, dict)]
            raise ProcesarGuardError("topic validation failed after apply: " + ", ".join(codes))
    except Exception:
        _restore(concepts_path, concepts_before)
        _restore(topics_path, topics_before)
        raise

    receipt = {
        "version": 1,
        "ok": True,
        "unit_id": unit_id,
        "concept_count": len(normalized["concepts"]),
        "topic_count": int(validation.get("topic_count", 0)),
        "unassigned_concept_ids": validation.get("unassigned_concept_ids", []),
        "concepts_sha256": _sha(concepts_path),
        "topics_sha256": _sha(topics_path),
        "proposal_sha256": _sha(proposal_path),
        "applied_at": datetime.now(timezone.utc).isoformat(),
        "topic_reconcile": {
            key: reconcile.get(key)
            for key in ("created", "reused", "removed_missing", "unassigned_concept_ids")
            if isinstance(reconcile, dict) and key in reconcile
        },
    }
    receipt_path = concepts_path.parents[1] / ".study" / "last-procesar-apply.json"
    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    receipt_path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    try:
        receipt["receipt"] = receipt_path.relative_to(ROOT).as_posix()
    except ValueError:
        receipt["receipt"] = str(receipt_path)
    return receipt


def main() -> int:
    ap = argparse.ArgumentParser(description="Guard canonical concept/topic writes during /procesar")
    sub = ap.add_subparsers(dest="command", required=True)

    validate = sub.add_parser("validate-unit")
    validate.add_argument("--course", required=True)
    validate.add_argument("--unit", required=True)
    validate.add_argument("--input", required=True)

    apply = sub.add_parser("apply-unit")
    apply.add_argument("--course", required=True)
    apply.add_argument("--unit", required=True)
    apply.add_argument("--input", required=True)

    args = ap.parse_args()
    try:
        course = resolve_course(args.course)
        proposal_path = Path(args.input)
        if not proposal_path.is_absolute():
            proposal_path = (ROOT / proposal_path).resolve()
        if args.command == "validate-unit":
            normalized = validate_proposal(course, args.unit, _load(proposal_path))
            report = {
                "version": 1,
                "ok": True,
                "unit_id": normalized["unit_id"],
                "concept_count": len(normalized["concepts"]),
            }
        else:
            report = apply_unit(course, args.unit, proposal_path)
    except (ProcesarGuardError, topic_catalog.TopicCatalogError, LayoutError, OSError, ValueError) as exc:
        report = {"version": 1, "ok": False, "error": str(exc)}

    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
