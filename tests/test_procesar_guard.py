from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from scripts import course_layout, procesar_guard


class ProcesarGuardTests(unittest.TestCase):
    def _course(self, base: Path) -> Path:
        course = base / "materia"
        (course / "academico").mkdir(parents=True)
        (course / "academico" / "academic.json").write_text(
            json.dumps(
                {
                    "version": 1,
                    "units": [
                        {
                            "id": "unidad-1",
                            "unit_id": "unidad-1",
                            "name": "Unidad 1",
                            "topics": ["Tema oficial"],
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        course_layout.sync_units(course)
        return course

    def _proposal(self) -> dict:
        return {
            "version": 1,
            "unit_id": "unidad-1",
            "concepts": {
                "concepto-a": {
                    "id": "concepto-a",
                    "name": "Concepto A",
                    "summary": "Explicación suficiente del concepto A.",
                    "precise_definition": "",
                    "sources": [{"file": "unidades/unidad-1/fuentes/oficiales/a.pdf", "pages": "1"}],
                    "prerequisites": [],
                    "relations": [],
                    "examples": [],
                    "traps": [],
                    "recurring_errors": [],
                    "teaching_signals": [],
                },
                "concepto-b": {
                    "id": "concepto-b",
                    "name": "Concepto B",
                    "summary": "Explicación suficiente del concepto B.",
                    "precise_definition": "",
                    "sources": [{"file": "unidades/unidad-1/fuentes/oficiales/a.pdf", "pages": "2"}],
                    "prerequisites": ["concepto-a"],
                    "relations": [],
                    "examples": [],
                    "traps": [],
                    "recurring_errors": [],
                    "teaching_signals": [],
                },
            },
            "topics": {
                "topics": [
                    {
                        "id": "tema-observado",
                        "name": "Tema observado",
                        "aliases": [],
                        "concept_ids": ["concepto-a", "concepto-b"],
                        "declared_matches": ["Tema oficial"],
                        "evidence": [{"file": "a.pdf", "page": 1}],
                    }
                ],
                "unassigned_concept_ids": [],
            },
        }

    def test_normalizes_unit_ownership_instead_of_requiring_model_duplication(self):
        rows = procesar_guard._normalize_concepts(self._proposal()["concepts"], "unidad-1")
        self.assertEqual(rows["concepto-a"]["unit_id"], "unidad-1")
        self.assertEqual(rows["concepto-b"]["unit_id"], "unidad-1")

    def test_rejects_name_only_or_source_less_concept(self):
        proposal = self._proposal()
        proposal["concepts"]["concepto-a"]["summary"] = ""
        proposal["concepts"]["concepto-a"]["precise_definition"] = ""
        with self.assertRaises(procesar_guard.ProcesarGuardError):
            procesar_guard._normalize_concepts(proposal["concepts"], "unidad-1")

        proposal = self._proposal()
        proposal["concepts"]["concepto-a"]["sources"] = []
        with self.assertRaises(procesar_guard.ProcesarGuardError):
            procesar_guard._normalize_concepts(proposal["concepts"], "unidad-1")

    def test_apply_unit_writes_concepts_and_topics_through_existing_reconciler(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            course = self._course(base)
            proposal_path = base / "proposal.json"
            proposal_path.write_text(json.dumps(self._proposal()), encoding="utf-8")

            report = procesar_guard.apply_unit(course, "unidad-1", proposal_path)

            self.assertTrue(report["ok"])
            self.assertEqual(report["concept_count"], 2)
            concepts = course_layout.load_registry(course, "concepts", "unidad-1")
            topics = course_layout.load_registry(course, "topics", "unidad-1")
            self.assertEqual(set(concepts["concepts"]), {"concepto-a", "concepto-b"})
            self.assertEqual(topics["unit_id"], "unidad-1")
            self.assertEqual(topics["topics"]["tema-observado"]["unit_id"], "unidad-1")
            self.assertEqual(
                set(topics["topics"]["tema-observado"]["concept_ids"]),
                {"concepto-a", "concepto-b"},
            )

    def test_wrong_unit_is_rejected_before_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            course = self._course(base)
            proposal = self._proposal()
            proposal["unit_id"] = "unidad-2"
            with self.assertRaises(procesar_guard.ProcesarGuardError):
                procesar_guard.validate_proposal(course, "unidad-1", proposal)


if __name__ == "__main__":
    unittest.main()
