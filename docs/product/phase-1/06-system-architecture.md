# 06 — System architecture (revised proposal)

**Revised target proposed:** React/Vite/TypeScript frontend + one Python FastAPI backend + PostgreSQL. **Status: pending explicit owner approval of revised ADR-003; no implementation authorization is implied.** This supersedes the earlier hybrid Express recommendation only if approved. Full Phase 2 remains subject to its authorization gate.

| Layer | Proposed technology | Rationale / status |
|---|---|---|
| Frontend | Existing React + Vite + TypeScript, Tailwind, Router | Preserve current UI and port API integration incrementally |
| Backend | Python 3.12+, FastAPI, Uvicorn, Pydantic v2/settings | One authoritative Python backend; Express is temporary legacy only until route parity verified |
| Persistence | PostgreSQL, SQLAlchemy 2, Psycopg 3, Alembic | Relational transactions and explicit migrations; no SQLite import absent signed data permission |
| Security | pwdlib Argon2id, DB-backed sessions, HttpOnly cookies, CSRF, TOTP | Key management and legal/policy approvals required |
| Quality | pytest, HTTPX/TestClient, Ruff, Mypy/Pyright, Playwright | Python API/security coverage plus frontend E2E |
| Analytics | PostgreSQL aggregates + Python deterministic services; optional Polars only if needed | Phase 4; no real survey analytics in Phase 2 |
| Environment | uv/pyproject/uv.lock; Docker local | Docker engine availability must be verified; no paid cloud |

```mermaid
flowchart LR
 B[Browser: React/Vite] -->|HTTPS session + CSRF| F[FastAPI modular monolith]
 F --> ID[Auth and policy]
 F --> OPS[Geography, references, assignments]
 F --> AUD[Audit and health]
 F --> DB[(PostgreSQL)]
 F -. Phase 4 aggregate read ports .-> INT[Python Intelligence domain]
 E[Legacy Express] -. temporary, no dual-write .-> MIG[Parity and retirement gate]
```

Migration is incremental: inventory current `/api` endpoints and service rules; specify Python equivalents and compatibility; implement/verify parity; switch frontend only after tests; retire Express only after explicit review. Never run both as competing authorities or dual-write. Preserve existing React and Express source until parity/rollback approved. Keep operational aggregate access separate from individual responses. PostGIS only if approved booth geometries and spatial queries justify it. No Redis/Kafka/microservices.
