# Security, privacy, and usage boundary

- No authentication, tenancy, or authorization is implemented. Do not expose this prototype to an untrusted network.
- CORS is configured from `CORS_ORIGINS`; defaults are local development origins.
- Pydantic bounds numeric inputs; route identifiers resolve against the known seeded fleet; SQL uses parameter binding.
- The SQLite DB and generated Ed25519 private key default to `.data/`, excluded from Git. Set `SILICONIQ_DATA_DIR`, `SILICONIQ_DB_PATH`, and `SILICONIQ_SIGNING_KEY` in deployment.
- The public key is embedded in an exported passport, so a passport can be self-verified. Trust in who issued it requires distributing a trusted public-key fingerprint separately; self-signing alone is not identity verification.
- Data in this demo remains local; the frontend uses system fonts and no external telemetry endpoints are configured.
- Log payloads may contain device identifiers and diagnostic information; treat exported data as potentially sensitive.
- Ed25519 signs the canonical SHA-256 digest over the passport evidence object. Verification checks the signature, recomputed digest, and key identifier. It does not attest to the truth of sensor readings.

SiliconIQ is experimental software without an operational warranty. It must not autonomously make production safety or capital allocation decisions.
