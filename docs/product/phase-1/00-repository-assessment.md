# 00 — Repository assessment

## Observed facts

- Workspace root is `D:\mapU`. Git reports this is not a worktree; branch, history, tracked state and existing user changes cannot be enumerated.
- Frontend: React 19, Vite 6, TypeScript, Tailwind, React Router, Recharts, Lucide. Pages include login, coordinator survey/submissions, household profile, admin dashboard/households/coordinators/survey builder/exports. Reusable pieces: `Layout`, `VisitStatusBadge`, `getHouseholdStageLabel`, `AuthContext`, `api/client`, `ProtectedRoute`.
- Backend: Express 4 + TypeScript, Zod, bcryptjs, JWT, better-sqlite3. Routers: auth, areas, coordinators, households, assignments, surveys, visits, analytics, exports, admin. Services: visit lifecycle and analytics. Middleware: JWT authentication/admin role. Migration runner and seed run at server startup.
- Existing API mounted under `/api`: auth login/logout/me; areas; coordinators; households CRUD/import/profile/visits; assignments; surveys active/versions/questions; visits list/detail/draft/submit; analytics overview/areas/problems/benefits/comparison/trends; admin overview/responses/questions; exports households/responses/assignments/visits/areas.
- Current auth: bcryptjs password hash, JWT bearer token stored in browser localStorage, stateless logout, two roles only. UI guards supplement but do not authorize API. CSV exports include identifying household fields and raw answers. Existing screens support coordinator workflow, household/coordinator/assignment administration, question/version management, dashboard and CSVs. No consent gate, five-role policy, audit ledger, export expiration or small-cell suppression verified.
- Schema evidence and counts are in [MVP audit](16-existing-mvp-audit.md) and [migration plan](17-database-preservation-and-migration-plan.md). Existing schema includes direct household name/address/contact and visit notes. These fields conflict with proposed data minimization; do not migrate by default.
- Existing CSS uses slate and bright blue; no app source references `logo.png`. Current logo placement is a drawn Activity icon and text.
- Both local SQLite files and WAL/SHM sidecars, `backend/dist`, `frontend/dist`, installed dependencies and build metadata are present. DB inspection was read-only; no record content was selected or exposed. `.env` was not read.

## Logo verification

`D:\mapU\logo.png` exists, is readable PNG, 4,382,019 bytes, 2048×2048, square with white canvas, and visually matches the supplied navy circular mark, red location/U, gold arcs and wordmark, and white descriptor. SHA-256 is recorded in document 19. The original remains unchanged. Git tracking is unknown without `.git`.

## Database/repository status

`mapu.db` (4,096 bytes) and `fieldpulse.db` (147,456 bytes) differ in row counts. Both report SQLite 3.54.1, integrity `ok`, and zero foreign-key violations. Their active status, provenance and owner are unknown. See document 17 for schemas, indexes, counts, and preservation runbook.

## Recommendation

Recommend hybrid option C, pending Technical Owner approval: retain React/Vite and selectively reuse reviewed Express behavior, define modular boundaries, and adopt PostgreSQL only after data provenance and backup decisions. No silent rewrite. Preserve both SQLite sources until owner-approved disposition. Phase 2 requires a controlled Git baseline, verified backup/restore, signed architecture and data decisions, privacy/legal review, and budget approval.
