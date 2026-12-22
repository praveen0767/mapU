# ADR-003 — Python backend transition

- Status: **Proposed; owner approval required before implementation**
- Context: Existing verified MVP uses Express/SQLite. Updated project direction specifies one Python backend while preserving React/Vite. Prior ADR recommended modular Express/PostgreSQL; this supersedes that recommendation only when the project owner explicitly accepts this revised ADR.
- Problem: Select a single backend target and controlled transition.
- Decision proposed: FastAPI + Python 3.12+, SQLAlchemy 2, Psycopg 3, Alembic, PostgreSQL, managed with `uv`; retain React/Vite. Express remains recoverable legacy until route parity, persistence, tests and cutover are verified. No dual-write or destructive deletion.
- Alternatives: retain Express; hybrid Express/Postgres; full Python rewrite without staged parity. Python target centralizes API/business/data/analytics logic in one language; adds porting, operational and team-training cost.
- Consequences: New Python packages and tests; all existing routes/payloads need mapping; frontend auth/API changes; migration/rollback risks; no legacy record import without separate Data Owner approval. Intelligence remains Phase 4.
- Risks: team Python expertise unknown, larger migration surface, auth/session compatibility and behavioral drift. Mitigate with route inventory, contract tests, parity gates and preserved Express source.
- Owner decision: APPROVED / REJECTED / CONDITIONAL / DEFERRED ______; approver name/authority ______; date ______; evidence ______; conditions ______. No approval recorded yet.
