import json
import unittest
from pathlib import Path

from app.grading_engine import ChecklistItemResult, evaluate_vehicle_audit

FIXTURES = Path(__file__).resolve().parent.parent / "shared" / "grading_fixtures.json"


def load_cases() -> list[dict]:
    return json.loads(FIXTURES.read_text(encoding="utf-8"))["cases"]


class GradingFixtureTests(unittest.TestCase):
    def test_fixtures(self) -> None:
        for case in load_cases():
            with self.subTest(case=case["id"]):
                data = case["input"]
                items = [ChecklistItemResult(**item) for item in data["items"]]
                report = evaluate_vehicle_audit(
                    items=items,
                    asking_price_ngn=data["asking_price_ngn"],
                    market_median_ngn=data["market_median_ngn"],
                    ai_audio_penalty=data["ai_audio_penalty"],
                    ai_dashboard_penalty=data["ai_dashboard_penalty"],
                    ai_critical_fault=data["ai_critical_fault"],
                    skip_price=data.get("skip_price", False),
                    unverified_dealbreakers=data.get("unverified_dealbreakers", False),
                )
                expected = case["expected"]
                self.assertEqual(report.grade, expected["grade"])
                self.assertEqual(report.headline, expected["headline"])
                self.assertEqual(report.composite_score, expected["composite_score"])
                self.assertEqual(report.mechanical_score, expected["mechanical_score"])
                self.assertEqual(report.price_modifier, expected["price_modifier"])
                self.assertEqual(report.total_repair_cost_ngn, expected["total_repair_cost_ngn"])
                self.assertEqual(report.fair_offer_price_ngn, expected["fair_offer_price_ngn"])
                self.assertEqual(report.price_variance_pct, expected["price_variance_pct"])
                self.assertEqual(report.dealbreakers_triggered, expected["dealbreakers_triggered"])


if __name__ == "__main__":
    unittest.main()
