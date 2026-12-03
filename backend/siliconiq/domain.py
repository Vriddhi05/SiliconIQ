from __future__ import annotations

import hashlib
import json
import math
import random
from datetime import datetime, timedelta, timezone
from typing import Any

MODELS = [
    ("A100 80GB", 80, 400, 15000, "compute"),
    ("A10 24GB", 24, 150, 1500, "inference"),
    ("RTX 6000 Ada", 48, 300, 6800, "graphics"),
    ("L40S 48GB", 48, 350, 8500, "inference"),
]
SCENARIOS = ("stable", "thermal_degradation", "memory_errors", "power_inefficiency", "intermittent_failure", "high_utilization", "performance_deterioration")


def make_fleet(seed: int = 42, count: int = 18) -> list[dict[str, Any]]:
    """Create deterministic synthetic assets and one month of hourly evidence."""
    rng = random.Random(seed)
    fleet = []
    # Fixed UTC anchor makes seeded fixtures byte-for-byte reproducible.
    now = datetime(2026, 12, 3, tzinfo=timezone.utc)
    for i in range(count):
        model, vram, watts, price, workload = MODELS[i % len(MODELS)]
        scenario = SCENARIOS[(i // 2) % len(SCENARIOS)]
        age = rng.randint(6, 48)
        asset_id = f"GPU-{i + 1:04d}"
        samples = []
        failure_observed = False
        for h in range(24 * 30):
            stress = h / (24 * 30)
            util = min(99, max(5, rng.gauss(68 if workload == "compute" else 54, 12)))
            temp = rng.gauss(61, 4) + (stress * 17 if scenario == "thermal_degradation" else 0)
            ecc = 0
            perf = 100 - stress * (19 if scenario == "performance_deterioration" else 0)
            power_factor = 1.0
            failed = scenario == "intermittent_failure" and stress > 0.72 and rng.random() < 0.02
            failure_observed = failure_observed or failed
            if scenario == "high_utilization":
                util = min(99, util + 22)
            if scenario == "memory_errors" and rng.random() < 0.08:
                ecc = rng.randint(1, 4)
            if scenario == "power_inefficiency":
                power_factor = 1.23
            samples.append({
                "timestamp": (now - timedelta(hours=24 * 30 - h)).isoformat(),
                "temperature_c": round(temp, 1), "utilization_pct": round(util, 1),
                "vram_used_gb": round(vram * util / 100 * rng.uniform(.72, .98), 2),
                "power_w": round(watts * util / 100 * power_factor * rng.uniform(.88, 1.04), 1),
                "clock_mhz": round(rng.uniform(1150, 1650)), "ecc_correctable": ecc,
                "ecc_uncorrectable": 0, "performance_index": round(perf + rng.gauss(0, 2), 1),
                "throttled": temp >= 82, "available": {"ecc": True, "temperature": True},
            })
        latest = samples[-1]
        health = score_health(samples)
        fleet.append({
            "asset_id": asset_id, "model": model, "vram_gb": vram, "max_power_w": watts,
            "workload_class": workload, "age_months": age, "site": ["Ashburn", "Frankfurt", "Singapore"][i % 3],
            "mode": "simulation", "scenario": scenario, "health": health, "telemetry": latest,
            "history": samples, "known_synthetic_failure": failure_observed,
            "acquired_price_usd": price * rng.uniform(.86, 1.08),
        })
    return fleet


def score_health(samples: list[dict[str, Any]]) -> dict[str, Any]:
    if not samples:
        return {"score": None, "grade": "Insufficient evidence", "confidence": "low", "completeness_pct": 0, "contributions": [], "rules": ["No telemetry available"], "actions": ["Collect diagnostic telemetry"]}
    recent = samples[-min(len(samples), 24):]
    def avg(key: str) -> float | None:
        vals = [float(s[key]) for s in recent if s.get(key) is not None]
        return sum(vals) / len(vals) if vals else None
    temp, ecc, ecc_correctable, perf, power = avg("temperature_c"), avg("ecc_uncorrectable"), avg("ecc_correctable"), avg("performance_index"), avg("power_w")
    metrics = [
        ("Thermal stability", None if temp is None else max(0, 100 - max(0, temp - 68) * 2.8), "temperature_c"),
        ("Memory integrity", None if ecc is None and ecc_correctable is None else max(0, 100 - (ecc or 0) * 38 - (ecc_correctable or 0) * .9), "ecc_errors"),
        ("Compute performance", None if perf is None else min(100, max(0, perf)), "performance_index"),
        ("Power efficiency", None if power is None else max(0, 100 - max(0, power / 280 - .72) * 48), "power_w"),
    ]
    available = [(name, score, key) for name, score, key in metrics if score is not None]
    completeness = round(len(available) / len(metrics) * 100)
    rules = []
    if temp is not None and temp >= 80: rules.append("Sustained thermal exposure above 80 °C")
    if (ecc is not None and ecc > 0) or (ecc_correctable is not None and ecc_correctable > 0): rules.append("ECC memory errors observed; inspect correctable and uncorrectable counts")
    if perf is not None and perf < 85: rules.append("Performance index below 85")
    if not rules: rules.append("No critical threshold crossed in recent sample")
    score = round(sum(x[1] for x in available) / len(available)) if available else None
    grade = "Insufficient evidence" if completeness < 75 or score is None else "A" if score >= 90 else "B" if score >= 80 else "C" if score >= 70 else "D" if score >= 55 else "F"
    conf = "high" if completeness >= 100 and len(samples) >= 24 else "moderate" if completeness >= 75 else "low"
    actions = ["Review recent telemetry and confirm sensor coverage"]
    if temp is not None and temp >= 78: actions.append("Inspect airflow, heatsink contact, and thermal interface")
    if ((ecc is not None and ecc > 0) or (ecc_correctable is not None and ecc_correctable > 0)): actions.append("Run an extended memory diagnostic and review ECC logs")
    if perf is not None and perf < 85: actions.append("Compare workload-normalized performance against baseline")
    return {"score": score, "grade": grade, "confidence": conf, "completeness_pct": completeness,
            "contributions": [{"name": n, "score": round(s), "evidence": k} for n, s, k in available], "rules": rules, "actions": actions}


def analyze_degradation(samples: list[dict[str, Any]]) -> dict[str, Any]:
    if len(samples) < 8: return {"status": "insufficient_history", "signals": [], "explanation": "At least eight observations are required."}
    fields = ("temperature_c", "performance_index", "ecc_correctable", "power_w")
    signals = []
    for field in fields:
        vals = [float(s[field]) for s in samples if s.get(field) is not None]
        split = max(1, len(vals) // 2)
        first, second = sum(vals[:split]) / split, sum(vals[split:]) / max(1, len(vals[split:]))
        delta = second - first
        scale = max(abs(first), 1)
        signals.append({"metric": field, "baseline": round(first, 2), "recent": round(second, 2), "delta": round(delta, 2), "delta_pct": round(delta / scale * 100, 1), "direction": "up" if delta > scale * .04 else "down" if delta < -scale * .04 else "stable"})
    severe = any((x["metric"] == "temperature_c" and x["delta"] > 6) or (x["metric"] == "performance_index" and x["delta"] < -6) or (x["metric"] == "ecc_correctable" and x["recent"] > x["baseline"] + 1) for x in signals)
    return {"status": "deteriorating" if severe else "stable", "signals": signals, "explanation": "Sustained baseline-to-recent change detected." if severe else "No sustained threshold-crossing trend detected; short-lived spikes may still occur."}


def estimate_rul(fleet: list[dict[str, Any]], seed: int = 42) -> dict[str, Any]:
    """Synthetic run-to-failure experiment; holdout split by asset identity."""
    rng = random.Random(seed)
    observations = []
    for i in range(120):
        age, temp, ecc, util = rng.uniform(2, 60), rng.uniform(48, 90), rng.randint(0, 12), rng.uniform(10, 99)
        remaining = max(1, 72 - age * .42 - max(0, temp - 65) * .55 - ecc * 2.4 - max(0, util - 70) * .08 + rng.gauss(0, 5))
        observations.append((i, [age, temp, ecc, util], remaining))
    train = [o for o in observations if o[0] % 5 != 0]
    test = [o for o in observations if o[0] % 5 == 0]
    rows = [{"asset": f"SYN-{i:04d}", "age": x[0], "temperature": x[1], "ecc_errors": x[2], "utilization": x[3], "remaining": y} for i, x, y in observations]
    try:
        import pandas as pd
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import StandardScaler
        from sklearn.linear_model import Ridge
        from sklearn.metrics import mean_absolute_error
        frame = pd.DataFrame(rows).set_index("asset")
        train_ids = [f"SYN-{i:04d}" for i,_,_ in train]
        test_ids = [f"SYN-{i:04d}" for i,_,_ in test]
        features = ["age", "temperature", "ecc_errors", "utilization"]
        pipeline = make_pipeline(StandardScaler(), Ridge(alpha=1.0))
        pipeline.fit(frame.loc[train_ids, features], frame.loc[train_ids, "remaining"])
        predicted = pipeline.predict(frame.loc[test_ids, features])
        baseline = mean_absolute_error(frame.loc[test_ids, "remaining"], [max(1, 72-frame.loc[x,"age"]*.42) for x in test_ids])
        model = mean_absolute_error(frame.loc[test_ids, "remaining"], predicted)
        residual_sd = math.sqrt(sum((actual-pred)**2 for actual,pred in zip(frame.loc[test_ids,"remaining"],predicted))/len(test_ids))
        def predict(values):
            return float(pipeline.predict(pd.DataFrame([dict(zip(features, values))]))[0])
        model_name = "pandas feature frame + scikit-learn StandardScaler/Ridge"
    except ImportError:
        # Keep domain logic testable on restricted hosts without ML packages.
        means = [sum(o[1][j] for o in train) / len(train) for j in range(4)]
        scales = [math.sqrt(sum((o[1][j]-means[j])**2 for o in train)/len(train)) or 1 for j in range(4)]
        X = [[(o[1][j]-means[j])/scales[j] for j in range(4)] for o in train]
        ymean = sum(o[2] for o in train)/len(train); weights = [0.0] * 4
        for _ in range(500):
            for j in range(4):
                grad = sum(x[j] * (ymean + sum(w*z for w,z in zip(weights,x)) - yy) for x,(_,_,yy) in zip(X,train)) / len(train) + .1*weights[j]
                weights[j] -= .015*grad
        def predict(values): return ymean + sum(w*((values[j]-means[j])/scales[j]) for j,w in enumerate(weights))
        baseline = sum(abs(o[2] - max(1, 72-o[1][0]*.42)) for o in test)/len(test)
        model = sum(abs(o[2] - predict(o[1])) for o in test)/len(test)
        residual_sd = math.sqrt(sum((o[2]-predict(o[1]))**2 for o in test)/len(test))
        model_name = "standardized ridge regression (dependency-free fallback)"
    predictions = []
    for asset in fleet[:10]:
        values = [asset["age_months"], asset["telemetry"]["temperature_c"], asset["telemetry"]["ecc_correctable"], asset["telemetry"]["utilization_pct"]]
        estimate = max(1, predict(values)); half = max(1, 1.96*residual_sd)
        predictions.append({"asset_id":asset["asset_id"],"estimate_months":round(estimate,1),"interval_months":[round(max(0,estimate-half),1),round(estimate+half,1)],"note":"Approximate 95% residual interval from the synthetic held-out cohort; not calibrated for real assets."})
    return {"seed": seed, "synthetic_assets": len(observations), "split": "asset-id holdout; 96 train / 24 test", "metrics": {"baseline_mae_months": round(float(baseline),2), "ridge_mae_months": round(float(model),2)}, "model": model_name, "uncertainty_method":"1.96 × held-out residual standard deviation", "limitation": "Synthetic run-to-failure data validates code paths only. It does not establish real GPU failure prediction accuracy.", "predictions": predictions}


def value_asset(asset: dict[str, Any], assumptions: dict[str, float] | None = None) -> dict[str, Any]:
    a = {"reference_price_usd": float(asset["acquired_price_usd"]), "annual_depreciation": .18, "repair_cost_usd": 180, "resale_expense_pct": .08, "market_uncertainty_pct": .15}
    a.update(assumptions or {})
    if not 0 <= a["annual_depreciation"] <= .8 or not 0 <= a["resale_expense_pct"] <= .5: raise ValueError("Assumptions outside accepted range")
    health_factor = max(.2, (asset["health"]["score"] or 50) / 100)
    perf = max(.3, asset["telemetry"]["performance_index"] / 100)
    depreciation = (1 - a["annual_depreciation"]) ** (asset["age_months"] / 12)
    base = max(0, a["reference_price_usd"] * depreciation * (.65 + .35*health_factor) * perf - a["repair_cost_usd"]) * (1-a["resale_expense_pct"])
    u = min(.6, max(0, a["market_uncertainty_pct"]))
    return {"asset_id": asset["asset_id"], "currency": "USD", "market_data": "Illustrative sample assumptions; not live quotes or transaction data.", "assumptions": a, "scenarios": {"low": round(base*(1-u),2), "base": round(base,2), "high": round(base*(1+u),2)}}


def decide(asset: dict[str, Any], valuation: dict[str, Any], energy_price: float = .12, hours_per_day: float = 12) -> dict[str, Any]:
    h, age = asset["health"]["score"] or 50, asset["age_months"]
    watts, p = asset["max_power_w"], asset["telemetry"]["performance_index"] / 100
    annual_energy = watts/1000 * hours_per_day * 365 * energy_price
    risk = min(.95, max(.03, (100-h)*.006 + max(0, age-36)*.004))
    residual = valuation["scenarios"]["base"]
    actions = [
      ("retain", annual_energy*p*(1-risk)-annual_energy*.15, "Preserves compute capacity; retains operational and failure exposure."),
      ("service", annual_energy*max(.4,p)*(1-risk*.45)-350, "Repair allowance of $350; lower risk assumption, outcome is uncertain."),
      ("redeploy", annual_energy*max(.5,p*.82)*(1-risk*.75)-annual_energy*.1, "Assumes compatible lower-intensity workload and reduced utilization."),
      ("resell", residual-120, "Uses base sample residual value less $120 disposition cost."),
      ("retire_recycle", -80, "Assumes $80 handling cost; no certified recycling credit included."),
    ]
    ranking = sorted([{"action": n, "score_usd_equivalent": round(s,2), "tradeoff": t} for n,s,t in actions], key=lambda x:x["score_usd_equivalent"], reverse=True)
    return {"ranking": ranking, "recommended_action": ranking[0]["action"], "human_review_required": risk >= .35 or h < 60, "risk_estimate": round(risk,3), "assumptions": {"energy_price_usd_per_kwh": energy_price, "hours_per_day": hours_per_day, "annual_energy_cost_usd": round(annual_energy,2), "service_allowance_usd": 350, "resale_disposition_usd":120}, "sensitivity": {"energy_price_low": decide_score_retain(watts, hours_per_day, .08, p, risk), "energy_price_high": decide_score_retain(watts, hours_per_day, .2, p, risk)}}


def decide_score_retain(watts, hours, price, perf, risk): return round(watts/1000*hours*365*price*(perf*(1-risk)-.15),2)


def sustainability(asset: dict[str, Any], extension_months: int = 12, grid_kg_per_kwh: float = .45, embodied_kg: float = 300) -> dict[str, Any]:
    if not 1 <= extension_months <= 60: raise ValueError("Extension must be between 1 and 60 months")
    annual_kwh = asset["max_power_w"]/1000 * 12 * 365 * .55
    extended_kwh = annual_kwh*extension_months/12
    replacement_embodied_avoided = embodied_kg
    operating_emissions = extended_kwh*grid_kg_per_kwh
    return {"asset_id": asset["asset_id"], "life_extension_months": extension_months, "estimated_operating_energy_kwh": round(extended_kwh,1), "estimated_operating_emissions_kgco2e": round(operating_emissions,1), "assumed_embodied_emissions_avoided_kgco2e": embodied_kg, "net_vs_replacement_kgco2e": round(replacement_embodied_avoided-operating_emissions,1), "methodology": {"boundary": "operational energy during extension versus assumed avoided replacement embodied emissions", "utilization_factor": .55, "hours_per_day":12,"grid_intensity_kgco2e_per_kwh":grid_kg_per_kwh,"embodied_emissions_kgco2e":embodied_kg,"limitation":"Scenario estimate only; no certified lifecycle assessment or facility overhead included."}}


def canonical_hash(payload: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
