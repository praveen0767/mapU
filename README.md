# mapU — Household Field Survey & Customer Intelligence Platform

mapU is a local-first, full-stack field survey and customer intelligence MVP. Field coordinators visit assigned households twice (Visit 1 baseline and Visit 2 follow-up), record dynamic survey responses on a mobile-friendly web UI, and persist all data in a local SQLite database (`backend/data/mapu.db`) that powers an Admin Analytics Dashboard and CSV exports.

## Technology Stack

- **Frontend**: React 19, Vite, TypeScript, Tailwind CSS, React Router, Lucide React, Recharts
- **Backend**: Node.js, Express.js, TypeScript, Zod, bcryptjs, JWT (`jsonwebtoken`), `csv-parse`
- **Database**: SQLite (`better-sqlite3`) with SQL migrations and reporting views

## Project Structure

```text
mapu/
├── package.json                 # Root scripts (dev, build, migrate, seed, test)
├── .env.example                 # Environment variable template
├── .gitignore
├── README.md
├── backend/
│   ├── package.json
│   ├── tsconfig.json
│   ├── data/
│   │   └── mapu.db              # Persistent local SQLite database
│   ├── src/
│   │   ├── index.ts             # Express app & server entrypoint
│   │   ├── config/env.ts        # Environment configuration
│   │   ├── db/
│   │   │   ├── connection.ts    # Centralized SQLite connection (WAL + FK enabled)
│   │   │   ├── migrate.ts       # Idempotent SQL migration runner
│   │   │   ├── seed.ts          # Idempotent demo dataset seeder
│   │   │   └── migrations/
│   │   │       └── 001_initial_schema.sql
│   │   ├── middleware/
│   │   │   └── auth.ts          # JWT authentication & Admin role guard
│   │   ├── services/
│   │   │   ├── visitService.ts      # Transactional draft save & visit submission
│   │   │   └── analyticsService.ts  # SQL aggregation queries for BI & dashboards
│   │   ├── routes/
│   │   │   ├── auth.ts
│   │   │   ├── areas.ts
│   │   │   ├── coordinators.ts
│   │   │   ├── households.ts
│   │   │   ├── assignments.ts
│   │   │   ├── surveys.ts
│   │   │   ├── visits.ts
│   │   │   ├── analytics.ts
│   │   │   └── exports.ts
│   │   └── utils/errors.ts
│   └── tests/
│       └── api.test.ts          # End-to-end API & persistence tests
└── frontend/
    ├── package.json
    ├── vite.config.ts
    └── src/
        ├── api/client.ts        # Authenticated fetch & CSV download helpers
        ├── context/AuthContext.tsx
        ├── components/          # Layout (desktop sidebar + mobile nav), StatusBadge
        ├── pages/
        │   ├── LoginPage.tsx
        │   ├── CoordinatorDashboardPage.tsx
        │   ├── CoordinatorVisitsPage.tsx
        │   ├── HouseholdProfilePage.tsx
        │   ├── SurveyFormPage.tsx
        │   ├── AdminDashboardPage.tsx
        │   ├── AdminHouseholdsPage.tsx
        │   ├── AdminCoordinatorsPage.tsx
        │   ├── AdminSurveyBuilderPage.tsx
        │   └── AdminVisitsExportsPage.tsx
        └── types/index.ts
```

## Quick Start (Local Development)

1. **Install dependencies** (from the repository root):
   ```bash
   npm install
   npm --prefix backend install
   npm --prefix frontend install
   ```

2. **Initialize & seed the SQLite database** (also runs automatically on backend startup if empty):
   ```bash
   npm run migrate
   npm run seed
   ```

3. **Start both frontend and backend**:
   ```bash
   npm run dev
   ```
   - Frontend: http://localhost:5173
   - Backend API: http://localhost:3001
   - Health check: http://localhost:3001/api/health

4. **Stop the application**:
   Press `Ctrl + C` in the terminal running `npm run dev`.

## Demo Credentials (Local Development Only)

> **Warning**: These accounts are for local development and testing only. Do not use these passwords in production.

| Role | Email | Password |
| :--- | :--- | :--- |
| **Admin** | `admin@mapu.local` | `Admin123!` |
| **Coordinator 1** | `coordinator1@mapu.local` | `Coord123!` |
| **Coordinator 2** | `coordinator2@mapu.local` | `Coord123!` |

## Database Schema

Stored in `backend/data/mapu.db` with foreign keys enforced:
- `users`
- `areas`
- `households` (unique `household_code`)
- `household_assignments` (partial unique index ensuring one active coordinator per household)
- `survey_versions`
- `questions`
- `question_options`
- `visits` (unique `(household_id, visit_number)`, `visit_number IN (1, 2)`)
- `responses` (unique `(visit_id, question_id)`)
- `response_selected_options` (unique `(response_id, option_id)`)
- Reporting views: `v_household_status`, `v_submitted_option_responses`

## Scripts

- `npm run dev` — Starts Express API (`3001`) and Vite React app (`5173`) concurrently
- `npm run build` — Compiles backend TypeScript and builds frontend production bundle
- `npm test` — Runs backend API & database persistence integration tests
- `npm run migrate` — Applies pending SQL migrations
- `npm run seed` — Seeds demo data if the database has no users
