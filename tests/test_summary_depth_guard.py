from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from scripts import summary_depth_guard


class SummaryDepthGuardTests(unittest.TestCase):
    def _run(self, plan: dict, concepts: dict, topics: dict) -> dict:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            run = base / "run"
            run.mkdir()
            concepts_path = base / "concepts.json"
            topics_path = base / "topics.json"
            concepts_path.write_text(json.dumps({"version": 2, "concepts": concepts}), encoding="utf-8")
            topics_path.write_text(json.dumps({"version": 1, "topics": topics}), encoding="utf-8")
            (run / "01-input.json").write_text(
                json.dumps({"concepts_file": str(concepts_path), "topics_file": str(topics_path)}),
                encoding="utf-8",
            )
            (run / "02-plan.json").write_text(json.dumps(plan), encoding="utf-8")
            return summary_depth_guard.validate(run)

    def test_rejects_breadth_only_plan(self):
        report = self._run(
            {
                "concept_order": [{"concepts": ["a", "b", "c", "d"], "core_concepts": []}],
                "topic_coverage": {"t1": ["a", "b", "c", "d"]},
            },
            {"a": {}, "b": {}, "c": {}, "d": {}},
            {"t1": {}},
        )
        self.assertFalse(report["ok"])
        self.assertIn("depth-section-without-core:0", report["issues"])
        self.assertIn("depth-core-count-too-low:0<1", report["issues"])

    def test_requires_high_signal_concept_to_be_core(self):
        report = self._run(
            {
                "concept_order": [
                    {"concepts": ["a", "b", "c", "d"], "core_concepts": ["a"]},
                ],
                "topic_coverage": {"t1": ["a", "b", "c", "d"]},
            },
            {"a": {}, "b": {"traps": ["confusion"]}, "c": {}, "d": {}},
            {"t1": {}},
        )
        self.assertFalse(report["ok"])
        self.assertIn("depth-high-signal-not-core:b", report["issues"])

    def test_accepts_selective_core_plan(self):
        report = self._run(
            {
                "concept_order": [
                    {"concepts": ["a", "b", "c"], "core_concepts": ["a", "b"]},
                    {"concepts": ["d", "e"], "core_concepts": ["d"]},
                ],
                "topic_coverage": {
                    "t1": ["a", "b", "c"],
                    "t2": ["d", "e"],
                },
            },
            {
                "a": {},
                "b": {"teaching_signals": [{"type": "emphasis"}]},
                "c": {},
                "d": {},
                "e": {},
            },
            {"t1": {}, "t2": {}},
        )
        self.assertTrue(report["ok"], report["issues"])
        self.assertEqual(report["minimum_core_count"], 2)
        self.assertEqual(report["core_count"], 3)

    def test_core_must_belong_to_its_section(self):
        report = self._run(
            {
                "concept_order": [
                    {"concepts": ["a", "b", "c"], "core_concepts": ["a", "d"]},
                    {"concepts": ["d"], "core_concepts": ["d"]},
                ],
                "topic_coverage": {"t1": ["a", "b", "c", "d"]},
            },
            {"a": {}, "b": {}, "c": {}, "d": {}},
            {"t1": {}},
        )
        self.assertFalse(report["ok"])
        self.assertIn("depth-core-outside-section:d", report["issues"])


if __name__ == "__main__":
    unittest.main()
