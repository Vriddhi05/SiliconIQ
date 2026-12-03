"""Dependency-free domain smoke tests for restricted/offline development hosts."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from siliconiq.domain import (analyze_degradation, make_fleet, score_health,
                              value_asset, estimate_rul, decide, sustainability)


class DomainSmokeTests(unittest.TestCase):
    def test_seeded_fleet_repeats_exactly(self):
        self.assertEqual(make_fleet(17, 3), make_fleet(17, 3))

    def test_incomplete_telemetry_cannot_be_high_confidence(self):
        result = score_health([{"temperature_c": 55}])
        self.assertEqual(result["grade"], "Insufficient evidence")
        self.assertNotEqual(result["confidence"], "high")

    def test_health_grade_boundaries(self):
        rows = [{"temperature_c":68+(100-s)/2.8,"ecc_uncorrectable":(100-s)/38,"performance_index":s,"power_w":280*(.72+(100-s)/48) if s<100 else 100} for s in [92,82,72,58,30]]
        self.assertEqual([score_health([r]*24)["grade"] for r in rows], ["A","B","C","D","F"])

    def test_degradation_and_rul_evaluation(self):
        history = [{"temperature_c":55,"performance_index":100,"ecc_correctable":0,"power_w":100} for _ in range(12)] + [{"temperature_c":75,"performance_index":100,"ecc_correctable":0,"power_w":100} for _ in range(12)]
        self.assertEqual(analyze_degradation(history)["status"], "deteriorating")
        self.assertEqual(estimate_rul(make_fleet(), 9), estimate_rul(make_fleet(), 9))

    def test_correctable_ecc_errors_affect_memory_health(self):
        clear = score_health([{"temperature_c":60,"ecc_uncorrectable":0,"ecc_correctable":0,"performance_index":100,"power_w":80}]*24)
        errors = score_health([{"temperature_c":60,"ecc_uncorrectable":0,"ecc_correctable":8,"performance_index":100,"power_w":80}]*24)
        self.assertLess(errors["score"], clear["score"])
        self.assertTrue(any("ECC" in rule for rule in errors["rules"]))

    def test_valuation_decision_and_sustainability(self):
        asset = make_fleet(42, 1)[0]
        value = value_asset(asset)
        self.assertLess(value["scenarios"]["low"], value["scenarios"]["high"])
        decision = decide(asset, value)
        self.assertEqual(decision["recommended_action"], decision["ranking"][0]["action"])
        self.assertEqual(len(decision["ranking"]), 5)
        self.assertIn("boundary", sustainability(asset)["methodology"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
