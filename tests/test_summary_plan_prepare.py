from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from scripts import summary_plan_prepare


class SummaryPlanPrepareTests(unittest.TestCase):
    def test_unions_child_provenance_without_inventing_references(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            run = base / "run"
            sketches = run / "02-sketches"
            sketches.mkdir(parents=True)
            concepts = base / "concepts.json"
            topics = base / "topics.json"
            concepts.write_text(
                json.dumps({"concepts": {"a": {}, "b": {}, "c": {}, "d": {}}}),
                encoding="utf-8",
            )
            topics.write_text(json.dumps({"topics": {"t1": {}}}), encoding="utf-8")
            (run / "01-input.json").write_text(
                json.dumps({"concepts_file": str(concepts), "topics_file": str(topics)}),
                encoding="utf-8",
            )
            spec = {
                "schema_version": 1,
                "id": "diagram",
                "based_on": ["concept:a"],
                "nodes": [
                    {"id": "a", "based_on": ["concept:a"]},
                    {"id": "b", "based_on": ["concept:b"]},
                ],
                "edges": [{"from": "a", "to": "b", "based_on": ["concept:c"]}],
            }
            (sketches / "diagram.json").write_text(json.dumps(spec), encoding="utf-8")
            plan = {
                "concept_order": [
                    {"concepts": ["a", "b", "c", "d"], "core_concepts": ["a"]}
                ],
                "topic_coverage": {"t1": ["a", "b", "c", "d"]},
                "visuals": [
                    {
                        "need": "visual_required",
                        "visual_medium": "diagram",
                        "sketch_spec": "02-sketches/diagram.json",
                        "based_on": ["concept:a"],
                    }
                ],
            }
            (run / "02-plan.json").write_text(json.dumps(plan), encoding="utf-8")

            report = summary_plan_prepare.prepare(run)

            self.assertTrue(report["ok"], report)
            self.assertEqual(report["changed_sketch_specs"], ["02-sketches/diagram.json"])
            updated_spec = json.loads((sketches / "diagram.json").read_text(encoding="utf-8"))
            updated_plan = json.loads((run / "02-plan.json").read_text(encoding="utf-8"))
            expected = ["concept:a", "concept:b", "concept:c"]
            self.assertEqual(updated_spec["based_on"], expected)
            self.assertEqual(updated_plan["visuals"][0]["based_on"], expected)


if __name__ == "__main__":
    unittest.main()
