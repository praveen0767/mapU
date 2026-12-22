# mapU — Competitive & Enterprise UX Analysis

**Date:** 2026-12-21  
**Workspace:** `D:\mapU`  
**Scope:** Publicly accessible product documentation and marketing pages only. No authenticated or restricted competitor applications were inspected; no proprietary assets, branding, or layouts were copied.

---

## Classification Legend

Every observation below is classified as:
1. **Publicly observed feature** — explicitly described on the vendor's public site.
2. **Product-design pattern** — transferable enterprise UX/IA principle.
3. **mapU adaptation** — concrete, privacy-compliant pattern implemented in mapU.
4. **Excluded / unverified claim** — marketing claim not independently verified, or capability deliberately rejected under mapU's strict non-profiling privacy boundary.

---

## 1. Comparative Product Matrix

| Reference | Navigation & IA | Hierarchy & Workspaces | Tables, Analytics & Detail Views | Workflows, Governance & Trust | mapU Adaptation vs. Explicit Exclusion |
|---|---|---|---|---|---|
| **Jarvis Consulting** (`jarvis.consulting`, `/products/`) | Multi-product suite (*Saral*, *Sangathan*) under a unified organisational identity *(1)*. | Connects internal workforce directory, accounts, and field logistics *(1, 2)*. | Structured record directories + automated operational reporting *(1, 2)*. | Internal HR/staff alignment and structured team reporting *(2)*. | **Adapt (3):** Internal staff directory, 5-role RBAC onboarding wizard, and connected operations/reporting shell. **Exclude (4):** Political-cadre voter mobilization claims outside mapU's authorised 5-role scope. |
| **ATIR PoliTech** (`atirpolitech.com`, `/campaign-management`) | Command-centre hub linking constituency overview down to booth operational nodes *(1, 2)*. | Summary-to-booth drill-down with bottleneck highlighting *(2)*. | Booth readiness tables, task assignment views, leadership dashboards *(1, 2)*. | Task scheduling, rapid-response operational visibility *(2)*. | **Adapt (3):** Command Centre → Constituency Explorer → 48-booth registry drill-down and actionable Attention Required queue. **Exclude (4):** Individual voter sentiment tagging (supporter/swing/opposition), personal GPS tracking of workers, and predictive turnout/persuasion claims. |
| **Political Space** (`politicalspace.in`) | Modular domain suite (*ElectionData*, *ManifestoHub*, *Policy Zone*, *GovtSchemes*, *ProSpace AI*) under one shell *(1, 2)*. | Distinct domain workspaces sharing multilingual UX *(1, 2)*. | Dedicated election analytics separated from policy/knowledge portals *(2)*. | Multilingual access across Indian languages *(1, 2)*. | **Adapt (3):** Separate **Intelligence**, **Data Hub**, and **Policy & Knowledge** (`/knowledge`) workspaces plus global English/Konkani/Hindi parity. **Exclude (4):** Unverified AI predictive modeling claims and un-sourced manifesto promises (manifesto tracker stays honestly unavailable until sourced). |
| **Palantir Foundry** (`palantir.com/platforms/foundry`) | Operating-system shell connecting Data Integration, Ontology, Lineage, and Analytics *(1, 2)*. | Dense, calm workspaces linking objects, geospatial views, and operational actions *(2)*. | Table-first exploration, object detail drawers, interactive lineage graphs *(1, 2)*. | Active metadata, security markings, and transparent data provenance *(1, 2)*. | **Adapt (3):** **Data Hub** provenance lineage (`Source → Importer → PostgreSQL → API/UI`), right-side contextual drawers, explicit verification/provisional badges, and GAPPA `tool_trace` + `answer_basis`. **Exclude (4):** Proprietary low-code Workshop/Ontology runtime. |
| **Meltwater** (`meltwater.com/en/platform`) | Unified intelligence workspace across monitoring, analytics, alerts, and reporting *(1, 2)*. | Cross-domain insight-to-report flow with executive summaries *(2)*. | Trend views, unified KPI measurement, customizable exportable briefs *(1, 2)*. | Real-time alerting and source-aware attribution *(1, 2)*. | **Adapt (3):** Real notification popover + Attention Required queue backed by `/governance/data-sources` warnings, insight-to-XLSX reporting flow, and source attribution. **Exclude (4):** Political sentiment profiling or social-listening voter tracking. |
| **Zoho People** (`zoho.com/people`) | Persistent left sidebar with logical collapsible groups, top search/profile bar, and self-service navigation *(1, 2)*. | Role-based workspaces with consistent forms, tables, and drawers *(1, 2)*. | Searchable directory tables, column controls, contextual profile tabs, BI reporting *(1, 2)*. | Granular RBAC, multi-step onboarding/approvals, audit-ready record history *(1, 2)*. | **Adapt (3):** 6-group collapsible shell, `Ctrl+K` command palette, internal User Directory + `AccountDetailDrawer` + 5-step `CreateAccountWizard`, 5-role capability matrix, and consistent loading/empty/error states. |

---

## 2. How mapU Is Differentiated

1. **Verifiable Truth Over Marketing Claims:** Every metric, booth count (`48`), and elector aggregate (`32,922`, Draft Roll 2027) is queried from PostgreSQL with SHA-256 provenance and explicit unavailable/provisional badges.
2. **Responsible Democratic Operations:** Zero individual voter profiles, EPIC search, personal addresses, family graphs, or persuasion scores — only approved aggregate civic intelligence and internal workflow management.
3. **Transparent AI Grounding (GAPPA):** Every GAPPA answer explicitly states its `answer_basis` (`PostgreSQL`, `Qdrant RAG`, `PostgreSQL + Qdrant`, or `General Explanation`) and exposes the exact executed `tool_trace`.
4. **Native Multilingual Parity:** Global English, Devanagari Konkani, and Hindi UI (`100%` dictionary parity) with Devanagari typography and Romi Konkani GAPPA routing.
