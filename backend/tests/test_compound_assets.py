from __future__ import annotations

from pathlib import Path
import unittest

import yaml


BACKEND_ROOT = Path(__file__).resolve().parents[1]
PROMPTS_DIR = BACKEND_ROOT / "packages" / "harness" / "deerflow" / "compound" / "prompts"
PROMOTION_RULES = BACKEND_ROOT / "packages" / "harness" / "deerflow" / "compound" / "promotion_rules.yaml"


class CompoundAssetsTests(unittest.TestCase):
    def test_prompt_assets_exist_and_are_non_empty(self):
        expected = {
            "brainstorm.md",
            "plan.md",
            "work.md",
            "review.md",
            "compound.md",
        }
        existing = {path.name for path in PROMPTS_DIR.glob("*.md")}
        self.assertEqual(existing, expected)

        for name in expected:
            text = (PROMPTS_DIR / name).read_text(encoding="utf-8").strip()
            self.assertTrue(text)

    def test_promotion_rules_load(self):
        data = yaml.safe_load(PROMOTION_RULES.read_text(encoding="utf-8"))
        self.assertTrue(data["require_evidence"])
        self.assertEqual(data["minimum_confidence"], "high")
        self.assertIn("integration", data["promotable_kinds"])
