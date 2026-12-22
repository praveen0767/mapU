# mapU — Unified Information Architecture

**Date:** 2026-12-21  
**Design Principle:** One coherent authenticated application shell (`Layout.tsx`) organised into 6 logical, role-aware sidebar groups with consistent top-bar context, `Ctrl+K` command palette, real notifications, and global GAPPA layer.

---

## 1. Six-Group Role-Aware Navigation Hierarchy

| Sidebar Group | Modules & Routes | Authorised Roles |
|---|---|---|
| **Workspace** | Command Centre (`/command-centre`) | `ADMIN`, `RESEARCHER`, `AUDITOR` |
| **Explore** | Constituency Explorer (`/geospatial`), Intelligence (`/intelligence`) | `ADMIN`, `RESEARCHER` |
| **Research & Operations** | Questionnaires (`/researcher/questionnaires`), Assignments (`/coordinator`), My Assignments (`/field`), My Submissions (`/field/submissions`) | `RESEARCHER`/`ADMIN`, `COORDINATOR`/`ADMIN`, `FIELD_WORKER` |
| **Information** | Data Hub (`/data-hub`), Policy & Knowledge (`/knowledge`) | `ADMIN`, `RESEARCHER`, `AUDITOR` (+ `COORDINATOR` for Knowledge) |
| **Analysis** | Reports & Analytics (`/reports`) | `ADMIN`, `RESEARCHER` |
| **Control** | Administration (`/admin`), Governance & Oversight (`/governance`), Audit Explorer (`/auditor`) | `ADMIN`, `AUDITOR` |
| **Footer Utility** | Settings & Language (`/settings`), User Identity, Sign Out | All 5 authenticated roles |

---

## 2. Top Application Bar Contract

1. **Sidebar Toggle & Breadcrumbs:** Current group + active workspace title.
2. **Global Geographic Context Pill:** Shows active constituency or booth context from `GappaContext` (`AC-01-MANDREM`, etc.) without silently widening backend scope.
3. **Command Palette (`Ctrl+K` / `⌘K`):** Searches authorised workspaces, actions, language switches, GAPPA launcher, and (for authorised roles) live constituencies & 48 Mandrem booths (`AC01-001`..`AC01-048`) fetched lazily from PostgreSQL — zero individual voter records indexed.
4. **System Status Popover:** Live `/api/ready` status for PostgreSQL, Qdrant, and GAPPA LLM.
5. **Real Notifications Popover:** Displays actual `/governance/data-sources` warnings and `/governance/summary` open governance items for authorised roles; shows an honest empty state when none exist (zero manufactured alerts).
6. **Global Language Selector:** Switches English (`en`), Devanagari Konkani (`kok`), and Hindi (`hi`) globally without losing route or open GAPPA state.
7. **GAPPA Launcher:** Opens the contextual side/expanded AI workspace with live RAG indicator.

---

## 3. Role Landing Routes

- `ADMIN`, `RESEARCHER` → `/command-centre` (executive starting workspace)
- `COORDINATOR` → `/coordinator`
- `FIELD_WORKER` → `/field`
- `AUDITOR` → `/governance`
