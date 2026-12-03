from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization

from .collector import collect_nvidia
from .domain import (analyze_degradation, canonical_hash, decide, estimate_rul,
                    make_fleet, score_health, sustainability, value_asset)

DATA_DIR = Path(os.getenv("SILICONIQ_DATA_DIR", ".data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = Path(os.getenv("SILICONIQ_DB_PATH", str(DATA_DIR / "siliconiq.db")))
KEY_PATH = Path(os.getenv("SILICONIQ_SIGNING_KEY", str(DATA_DIR / "passport-ed25519.pem")))
SEED = int(os.getenv("SILICONIQ_SEED", "42"))
FLEET = make_fleet(SEED)

app = FastAPI(title="SiliconIQ API", version="0.1.0", description="Experimental GPU lifecycle intelligence. Synthetic telemetry is explicitly marked.")
origins = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=False, allow_methods=["GET", "POST"], allow_headers=["*"])

class ScenarioInput(BaseModel):
    asset_id: str
    workload_intensity: float = Field(ge=0, le=1)
    thermal_stress: float = Field(ge=0, le=1)
    memory_errors: int = Field(ge=0, le=100)
    maintenance_months: int = Field(ge=0, le=24)
    depreciation_rate: float = Field(ge=0, le=.8)
    seed: int = Field(default=42, ge=0, le=2**32-1)

class ValueInput(BaseModel):
    reference_price_usd: float = Field(gt=0, le=100000)
    annual_depreciation: float = Field(ge=0, le=.8)
    repair_cost_usd: float = Field(ge=0, le=100000)
    resale_expense_pct: float = Field(ge=0, le=.5)
    market_uncertainty_pct: float = Field(ge=0, le=.6)

class PassportInput(BaseModel):
    asset_id: str

class VerifyInput(BaseModel):
    passport: dict[str, Any]

@contextmanager
def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()

def initialize_db():
    with db() as con:
        con.execute("CREATE TABLE IF NOT EXISTS evidence (id TEXT PRIMARY KEY, asset_id TEXT NOT NULL, kind TEXT NOT NULL, created_at TEXT NOT NULL, sha256 TEXT NOT NULL, payload TEXT NOT NULL)")
        con.execute("CREATE INDEX IF NOT EXISTS ix_evidence_asset_created ON evidence(asset_id, created_at DESC)")
        con.execute("CREATE TABLE IF NOT EXISTS scenarios (id TEXT PRIMARY KEY, asset_id TEXT NOT NULL, created_at TEXT NOT NULL, seed INTEGER NOT NULL, payload TEXT NOT NULL)")
        con.execute("CREATE INDEX IF NOT EXISTS ix_scenarios_created ON scenarios(created_at DESC)")

initialize_db()

def asset_or_404(asset_id: str) -> dict:
    asset = next((a for a in FLEET if a["asset_id"].lower() == asset_id.lower()), None)
    if not asset: raise HTTPException(404, detail={"code":"asset_not_found", "message":f"Asset {asset_id} was not found."})
    return asset

def record(asset_id: str, kind: str, payload: dict):
    created = datetime.now(timezone.utc).isoformat()
    # Snapshot before returning the record so callers can embed it without a cycle.
    snapshot = json.loads(json.dumps(payload, sort_keys=True))
    item_id, digest = str(uuid4()), canonical_hash(snapshot)
    with db() as con:
        con.execute("INSERT INTO evidence VALUES (?, ?, ?, ?, ?, ?)", (item_id, asset_id, kind, created, digest, json.dumps(snapshot, sort_keys=True)))
    return {"id": item_id, "asset_id": asset_id, "kind": kind, "created_at": created, "sha256": digest, "payload": snapshot}

def get_private_key():
    if KEY_PATH.exists():
        return serialization.load_pem_private_key(KEY_PATH.read_bytes(), password=None)
    key = Ed25519PrivateKey.generate()
    KEY_PATH.parent.mkdir(parents=True, exist_ok=True)
    KEY_PATH.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    try: KEY_PATH.chmod(0o600)
    except OSError: pass
    return key

@app.exception_handler(ValueError)
async def value_error_handler(_, exc: ValueError):
    return JSONResponse(status_code=422, content={"error":{"code":"invalid_input","message":str(exc)}})

@app.get("/api/healthz")
def healthz(): return {"status":"ok", "mode":"simulation", "version":app.version}

@app.get("/api/readyz")
def readyz():
    try:
        with db() as con: con.execute("SELECT 1")
        return {"status":"ready", "database":"sqlite", "assets":len(FLEET)}
    except sqlite3.Error as exc: raise HTTPException(503, detail={"code":"database_unavailable", "message":str(exc)})

@app.get("/api/system")
def system():
    hw = collect_nvidia()
    return {"app":"SiliconIQ", "version":app.version, "mode":"simulation", "simulation_seed":SEED, "hardware_probe":hw, "database":"sqlite", "privacy":"Telemetry remains local to this prototype; no external telemetry service is configured."}

@app.get("/api/assets")
def assets(search: str = "", grade: str = "all", scenario: str = "all", page: int = 1, page_size: int = 100):
    if page < 1 or not 1 <= page_size <= 200: raise HTTPException(422, detail={"code":"invalid_pagination", "message":"Page must be positive and page_size 1–200."})
    found = [a for a in FLEET if (not search or search.lower() in (a["asset_id"]+a["model"]+a["site"]).lower()) and (grade == "all" or a["health"]["grade"] == grade) and (scenario == "all" or a["scenario"] == scenario)]
    return {"items":[{k:v for k,v in a.items() if k != "history"} for a in found[(page-1)*page_size:page*page_size]], "total":len(found), "page":page, "page_size":page_size, "mode":"simulation"}

@app.get("/api/assets/{asset_id}")
def get_asset(asset_id: str): return asset_or_404(asset_id)

@app.get("/api/assets/{asset_id}/diagnostic")
def diagnostic(asset_id: str):
    a = asset_or_404(asset_id); result = {"asset_id":asset_id, "mode":a["mode"], "health":score_health(a["history"]), "captured_at":a["telemetry"]["timestamp"], "telemetry":a["telemetry"], "methodology_version":"health-v1"}
    result["evidence"] = record(asset_id, "diagnostic", result)
    return result

@app.get("/api/assets/{asset_id}/degradation")
def degradation(asset_id: str):
    a=asset_or_404(asset_id); return {"asset_id":asset_id, **analyze_degradation(a["history"]), "history":a["history"][::24]}

@app.get("/api/rul")
def rul(seed: int = SEED): return estimate_rul(FLEET, seed)

@app.get("/api/assets/{asset_id}/valuation")
def valuation(asset_id: str): return value_asset(asset_or_404(asset_id))

@app.post("/api/assets/{asset_id}/valuation")
def valuation_with_assumptions(asset_id: str, assumptions: ValueInput): return value_asset(asset_or_404(asset_id), assumptions.model_dump())

@app.get("/api/assets/{asset_id}/lifecycle")
def lifecycle(asset_id: str, energy_price: float = .12, hours_per_day: float = 12):
    if not 0 <= energy_price <= 5 or not 0 <= hours_per_day <= 24: raise HTTPException(422, detail={"code":"invalid_assumption", "message":"Energy price or operating hours out of range."})
    a=asset_or_404(asset_id); return {"asset_id":asset_id, **decide(a, value_asset(a), energy_price, hours_per_day)}

@app.get("/api/assets/{asset_id}/sustainability")
def sustain(asset_id: str, extension_months: int = 12, grid_kg_per_kwh: float = .45): return sustainability(asset_or_404(asset_id), extension_months, grid_kg_per_kwh)

@app.post("/api/scenarios/run")
def run_scenario(inp: ScenarioInput):
    a=asset_or_404(inp.asset_id); latest=a["telemetry"].copy()
    latest["utilization_pct"] = round(min(100, max(0, inp.workload_intensity*100)),1)
    latest["temperature_c"] = round(latest["temperature_c"] + inp.thermal_stress*24,1)
    latest["ecc_correctable"] += inp.memory_errors
    samples = a["history"][-24:] + [latest]
    health=score_health(samples); adjusted={**a,"telemetry":latest,"health":health,"age_months":max(0,a["age_months"]-inp.maintenance_months)}
    valuation = value_asset(adjusted, {"annual_depreciation":inp.depreciation_rate})
    output={"scenario_id":str(uuid4()),"asset_id":a["asset_id"],"seed":inp.seed,"parameters":inp.model_dump(),"telemetry":latest,"health":health,"valuation":valuation,"lifecycle":decide(adjusted,valuation),"sustainability":sustainability(adjusted),"note":"Scenario output is simulated and does not modify asset history."}
    with db() as con: con.execute("INSERT INTO scenarios VALUES (?, ?, ?, ?, ?)",(output["scenario_id"],a["asset_id"],datetime.now(timezone.utc).isoformat(),inp.seed,json.dumps(output,sort_keys=True)))
    return output

@app.get("/api/passports")
def passports():
    with db() as con: rows=con.execute("SELECT id, asset_id, created_at, sha256 FROM evidence WHERE kind='passport' ORDER BY created_at DESC LIMIT 100").fetchall()
    return {"items":[dict(x) for x in rows]}

@app.post("/api/passports")
def create_passport(inp: PassportInput):
    a=asset_or_404(inp.asset_id); key=get_private_key(); public=key.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()
    evidence={"asset_id":a["asset_id"],"model":a["model"],"diagnostic_timestamp":datetime.now(timezone.utc).isoformat(),"mode":"simulation","health":score_health(a["history"]),"evidence_references":[{"history_samples":len(a["history"]),"telemetry_window":"30 days, hourly synthetic samples"}],"methodology_version":"health-v1","data_provenance":"seeded synthetic digital twin","limitations":"Experimental diagnostic record; not an accredited certification."}
    digest=canonical_hash(evidence); pub_id=canonical_hash({"public_key":public})[:16]; signature=key.sign(bytes.fromhex(digest)).hex()
    passport={"schema":"siliconiq.passport.v1","evidence":evidence,"evidence_sha256":digest,"signature_ed25519":signature,"public_key_hex":public,"public_key_id":pub_id}
    passport["record"] = record(a["asset_id"],"passport",passport)
    return passport

@app.post("/api/passports/verify")
def verify_passport(inp: VerifyInput):
    p=inp.passport
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        evidence=p["evidence"]; digest=canonical_hash(evidence); pub=bytes.fromhex(p["public_key_hex"])
        Ed25519PublicKey.from_public_bytes(pub).verify(bytes.fromhex(p["signature_ed25519"]),bytes.fromhex(p["evidence_sha256"]))
        valid=digest == p["evidence_sha256"] and canonical_hash({"public_key":p["public_key_hex"]})[:16] == p["public_key_id"]
    except Exception: valid=False
    result={"valid":valid,"evidence_hash_matches":bool(valid and digest == p.get("evidence_sha256")),"status":"Signature and evidence verified" if valid else "Verification failed: passport is malformed, signed by a different key, or has been modified."}
    record(p.get("evidence",{}).get("asset_id","unknown"),"verification",{"result":result,"passport_hash":canonical_hash(p)})
    return result

@app.get("/api/evidence")
def evidence(asset_id: str | None = None, kind: str | None = None, limit: int = 100):
    if not 1 <= limit <= 500: raise HTTPException(422, detail={"code":"invalid_limit", "message":"Limit must be 1–500."})
    q="SELECT id, asset_id, kind, created_at, sha256, payload FROM evidence WHERE 1=1"; args=[]
    if asset_id: q += " AND asset_id=?"; args.append(asset_id)
    if kind: q += " AND kind=?"; args.append(kind)
    q += " ORDER BY created_at DESC LIMIT ?"; args.append(limit)
    with db() as con: rows=con.execute(q,args).fetchall()
    return {"items":[{**dict(x),"payload":json.loads(x["payload"])} for x in rows],"total":len(rows)}

@app.get("/api/audit")
def audit(limit: int = 100):
    with db() as con:
        ev=con.execute("SELECT id,asset_id,kind,created_at,sha256 FROM evidence ORDER BY created_at DESC LIMIT ?",(limit,)).fetchall()
        sc=con.execute("SELECT id,asset_id,created_at,seed FROM scenarios ORDER BY created_at DESC LIMIT ?",(limit,)).fetchall()
    return {"evidence":[dict(x) for x in ev],"scenarios":[dict(x) for x in sc]}

@app.get("/api/collector")
def collector(): return collect_nvidia()

