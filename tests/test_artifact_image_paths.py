from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from scripts import artifact_integrity


class ArtifactImagePathTests(unittest.TestCase):
    def test_run_candidate_resolves_unit_relative_asset_like_guard_render(self):
        with tempfile.TemporaryDirectory() as tmp:
            unit = Path(tmp) / "unidad-1"
            run = unit / ".study" / "runs" / "run-1"
            asset = unit / "assets" / "figures" / "diagram.svg"
            run.mkdir(parents=True)
            asset.parent.mkdir(parents=True)
            asset.write_text("<svg></svg>", encoding="utf-8")
            md = run / "06-final.md"
            text = "![Diagrama](assets/figures/diagram.svg)"
            md.write_text(text, encoding="utf-8")

            self.assertEqual(
                artifact_integrity.validate_markdown_images(md, text, unit_base=unit),
                [],
            )
            rows = artifact_integrity.markdown_images(md, text, unit_base=unit)
            self.assertEqual(rows[0][1], asset.resolve())

    def test_missing_asset_still_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            unit = Path(tmp) / "unidad-1"
            run = unit / ".study" / "runs" / "run-1"
            run.mkdir(parents=True)
            md = run / "06-final.md"
            text = "![Diagrama](assets/figures/missing.svg)"
            md.write_text(text, encoding="utf-8")
            self.assertEqual(
                artifact_integrity.validate_markdown_images(md, text, unit_base=unit),
                ["image-missing:assets/figures/missing.svg"],
            )


if __name__ == "__main__":
    unittest.main()
