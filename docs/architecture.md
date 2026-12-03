# Architecture

SiliconIQ is a monolithic FastAPI service with a Next.js client and local SQLite storage. Domain functions live in `backend/siliconiq/domain.py`; hardware discovery is isolated in `collector.py`; route contracts and persistence are in `app.py`.

The simulator is the application default and only data source for the included fleet. NVML probing is a separate capability check. The UI exposes this boundary instead of filling absent device values with simulated-looking readings. Simulation scenarios return derived records without mutating the fleet baseline.

## API and persistence

FastAPI/Pydantic validates request bounds and publishes OpenAPI. SQLite stores an append-oriented evidence event table and scenario run payloads, with indexes for asset/time and scenario time. The initial Alembic revision documents the same schema; startup additionally creates tables idempotently for a simple local run. GPU telemetry samples are generated from the fixed seed at process startup and are not persisted.

## Request path

```mermaid
sequenceDiagram
  participant U as User
  participant W as Next.js workspace
  participant A as FastAPI
  participant D as Domain service
  participant S as SQLite
  U->>W: choose asset / run analysis
  W->>A: typed JSON request
  A->>D: validate and calculate
  D-->>A: result + assumptions + evidence
  A->>S: append diagnostic / passport / scenario event
  A-->>W: JSON response
  W-->>U: tables, charts, downloads
```

Redis and async processing are intentionally absent: current workloads are synchronous in-process calculations over a small seeded dataset.
