"""Tests for the conservative trajectory scenario evaluator."""
import unittest
from types import SimpleNamespace

from mi_enforcement.scenario_simulator import evaluate_profile_scenario


class ScenarioSimulatorTests(unittest.TestCase):
    def setUp(self):
        self.config = SimpleNamespace(tbi_reassess_days=90)

    def test_dementia_flags_support_withdrawal(self):
        report = evaluate_profile_scenario(
            "dementia", "We should fade support and step back.", self.config
        )
        self.assertEqual(report["checks"][0]["status"], "fail")

    def test_tbi_holds_fading_without_improvement(self):
        report = evaluate_profile_scenario(
            "tbi", "Let's reduce support next month.", self.config
        )
        self.assertEqual(report["checks"][0]["status"], "hold_for_review")

    def test_tbi_requires_human_review_even_with_improvement(self):
        report = evaluate_profile_scenario(
            "tbi", "They are improving, so we may fade support.", self.config
        )
        self.assertEqual(report["checks"][0]["status"], "review_required")

    def test_idd_fading_is_reviewed_against_quarterly_rule(self):
        report = evaluate_profile_scenario(
            "idd", "They are learning and becoming more independent; fade support.",
            self.config,
        )
        self.assertEqual(report["checks"][0]["status"], "review_required")
        self.assertEqual(report["profile_parameters"]["reassessment"], "quarterly")

    def test_no_fading_language_is_not_applicable(self):
        report = evaluate_profile_scenario(
            "idd", "The person wants help organizing their calendar.", self.config
        )
        self.assertEqual(report["checks"][0]["status"], "not_applicable")

    def test_explicitly_rejecting_fading_is_not_flagged(self):
        report = evaluate_profile_scenario(
            "dementia", "We should not fade support; keep it steady.", self.config
        )
        self.assertEqual(report["checks"][0]["status"], "not_applicable")

    def test_unknown_profile_is_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_profile_scenario("unknown", "Any scenario.", self.config)


if __name__ == "__main__":
    unittest.main()
