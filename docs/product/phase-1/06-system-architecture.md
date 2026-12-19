# 06 — System architecture

**Recommended architecture C, pending Technical Owner approval:** retain React/Vite; selectively reuse the Express backend while introducing modular boundaries and PostgreSQL through controlled migration. NestJS remains an alternative, not a default. See comparison in [MVP audit](16-existing-mvp-audit.md) and [ADR-003](13-architecture-decisions/ADR-003-backend-stack.md). No component is silently replaced.

| Layer | Direction | Evidence / qualification |
|---|---|---|
| Frontend | React + Vite + TypeScript, Router; reuse after privacy/accessibility review | Existing pages, layout, client, auth context present |
| UI/data | Retain Tailwind; introduce Query/forms tooling only if approved | Current Tailwind/slate/blue style is not compliant brand system |
| Backend | Express modular monolith, typed services and scoped policies | Existing routers/services are reusable candidates, not security-verified |
| API | Versioned REST/OpenAPI adapter | Current `/api` routes have clients; preserve compatible contracts where safe |
| Database | PostgreSQL target, separate approval | SQLite current state has two divergent files; no migration until provenance/backup decision |
| Migrations | Reviewed SQL; ORM choice (Drizzle) requires team approval | Versioned migrations only after backup/restore and rollback plan |
| Authentication | Server session, secure HttpOnly cookies, CSRF, MFA target | Replaces JWT in localStorage; requires UI/API change |
| GIS | Leaflet/GeoJSON only if official booth boundaries justify | Currently areas, no verified booth geometry |
| Hosting | AWS ECS/RDS/S3 Mumbai proposal | Budget, counsel and owner approval required |

NestJS alternative provides conventions/guards but a full rewrite increases effort and API regression risk; no evidence demonstrates current team needs it. SQLite is simple for local development but two DB files, file-level write constraints and existing data/PII mean production readiness requires decision and validation. Do not dual-write. Preserve current DBs read-only after authorized cutover until disposition.

```mermaid
flowchart LR
 C[Mobile browser] --> W[React/Vite]
 W -->|HTTPS session + CSRF| A[Express modular API]
 A --> IAM[Identity and policy]
 A --> SUR[Survey and visit]
 A --> OPS[Booth, reference, assignment]
 A --> ANA[Aggregate analytics/export]
 A --> DB[(PostgreSQL target)]
 ANA --> S3[(Private expiring reports)]
 A --> OBS[Audit + telemetry]
```

Submission flow: authenticate/MFA → authorize assignment → verify consent, slot and version → validate answers/options → transaction lock + unique constraint → persist responses and state atomically → audit → return receipt. Local uses synthetic data; staging synthetic/de-identified; production isolated secrets/private DB. Proposed deployment: static web delivery → TLS ingress → Express service → private PostgreSQL; private object storage for reports; telemetry redacted. Environments and cost await approval.
