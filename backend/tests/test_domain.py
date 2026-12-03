from siliconiq.domain import (analyze_degradation, make_fleet, score_health,
                              value_asset, estimate_rul, decide, sustainability)


def test_seeded_fleet_is_reproducible_and_timestamped():
    left, right = make_fleet(17, 6), make_fleet(17, 6)
    assert left == right
    assert all(x["mode"] == "simulation" for x in left)
    assert all(x["history"][0]["timestamp"].endswith("+00:00") for x in left)


def test_missing_telemetry_reduces_confidence_and_grade():
    result = score_health([{"temperature_c": 60, "performance_index": 90}])
    assert result["confidence"] == "low"
    assert result["grade"] == "Insufficient evidence"
    assert result["completeness_pct"] < 100


def test_health_grade_boundaries_are_monotonic():
    rows = [{"temperature_c": 68 + (100-score)/2.8, "ecc_uncorrectable": (100-score)/38,
             "performance_index": score, "power_w": 280*(.72+(100-score)/48) if score < 100 else 100}
            for score in [92, 82, 72, 58, 30]]
    grades = [score_health([row] * 24)["grade"] for row in rows]
    assert grades == ["A", "B", "C", "D", "F"]


def test_degradation_detects_sustained_temperature_rise():
    samples = [{"temperature_c": 55, "performance_index": 100, "ecc_correctable": 0, "power_w": 100} for _ in range(12)]
    samples += [{"temperature_c": 75, "performance_index": 100, "ecc_correctable": 0, "power_w": 100} for _ in range(12)]
    assert analyze_degradation(samples)["status"] == "deteriorating"


def test_valuation_scenarios_are_ordered_and_assumption_driven():
    asset = make_fleet(3, 1)[0]
    result = value_asset(asset, {"annual_depreciation": .25})
    assert result["scenarios"]["low"] < result["scenarios"]["base"] < result["scenarios"]["high"]
    assert result["assumptions"]["annual_depreciation"] == .25


def test_prediction_is_reproducible_and_reports_limitations():
    fleet = make_fleet(42, 2)
    assert estimate_rul(fleet, 9) == estimate_rul(fleet, 9)
    assert "does not establish" in estimate_rul(fleet, 9)["limitation"]


def test_lifecycle_and_sustainability_return_assumptions():
    asset = make_fleet(42, 1)[0]
    value = value_asset(asset)
    decision = decide(asset, value)
    carbon = sustainability(asset, 18)
    assert len(decision["ranking"]) == 5
    assert decision["recommended_action"] == decision["ranking"][0]["action"]
    assert carbon["life_extension_months"] == 18
    assert "boundary" in carbon["methodology"]
