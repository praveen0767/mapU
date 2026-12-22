# mapU — Enterprise Design System Blueprint

**Version:** 2026 Enterprise v1.1  
**Implementation Files:** `frontend/tailwind.config.js`, `frontend/src/app/globals.css`, `frontend/src/components/ui/EnterprisePrimitives.tsx`

---

## 1. Brand & Surface Tokens

| Token | CSS / Tailwind Key | Hex Value | Intended Usage |
|---|---|---|---|
| Primary Navy | `mapu-navy` | `#0B1F49` | Primary buttons, active borders, KPI numerals, primary headings |
| Deep Navy | `mapu-deep` | `#061637` | Institutional sidebar surface, high-emphasis headers |
| Secondary Navy | `mapu-secondary` | `#102A5C` | Hover states on navy controls, active sidebar rail fill |
| Gold Accent | `mapu-gold` | `#D4B875` | Active rail bar, restrained focus/highlight accents |
| Light Gold | `mapu-gold-container` | `#E0D0A8` | Provisional badges, restrained highlight containers |
| Accessible Gold Text | `mapu-gold-text` | `#76591F` | WCAG-compliant text on light/gold containers |
| Canvas | `mapu-canvas` | `#F5F7FB` | Authenticated workspace background |
| Surface | `mapu-surface` / `#FFFFFF` | `#FFFFFF` | Primary panels, tables, drawers, modals |
| Primary Text | `mapu-text` | `#172033` | Body text, table cells |
| Muted Text | `mapu-muted` | `#667085` | Subtitles, timestamps, metadata, captions |
| Hairline Border | `mapu-border` | `#E2E7EF` | 1px panel, table, and divider borders |
| Error / Destructive | `mapu-red` | `#A1130C` | Error alerts, deactivation confirmations, failed outcomes |

---

## 2. Typography & 8-Point Spacing Rhythm

- **Font Stack:** `Inter` (Latin) + `Noto Sans Devanagari` (Konkani & Hindi) + monospace (`tabular-nums`) for all metric values, booth codes (`AC01-001`), SHA-256 digests, and timestamps.
- **Scale:**
  - `H1` (PageHeader title): `20px / 28px`, bold, tracking `-0.015em`
  - `H2` (Section header): `14px / 20px`, bold, `mapu-navy`
  - `Body`: `13px–14px / 20px`, `mapu-text`
  - `Label / Table Header`: `11px / 16px`, uppercase, `0.06em` tracking, semibold, `mapu-muted`
  - `Numeric KPI`: `24px / 30px`, bold, `tabular-nums`
- **Layout Dimensions:**
  - Expanded Sidebar: `248px`; Collapsed Sidebar: `68px`
  - Top Application Bar: `56px` (`h-14`)
  - Workspace Padding: `16px` mobile / `24px` desktop (`p-4 sm:p-6`), max width `1440px`
  - Section Gap: `24px` (`space-y-6`); Grid Gap: `16px` (`gap-4`); Card Padding: `16px–20px`
  - Slide-Over Drawer: `440px` (`max-w-md`) standard / `560px` (`max-w-xl`) detail / `760px` expanded GAPPA

---

## 3. Elevation & Surface Hierarchy

- `shadow-xs`: Subtle hairline lift for segmented buttons and inputs
- `shadow-card` (`.mapu-panel`): `1px solid #E2E7EF` + subtle neutral elevation on `#FFFFFF`
- `shadow-elevated`: Dropdown popovers, Command Palette (`Ctrl+K`), System Status & Notifications popovers
- `shadow-drawer`: Right-side contextual detail drawers (`SlideOverDrawer`) and confirmation modals (`ConfirmDialog`)

---

## 4. Unified Status & Data-Quality Vocabulary (`DataQualityBadge` & `StatusPill`)

Workflow status and data-quality status are strictly separated:

| Status | Visual Tone | Meaning |
|---|---|---|
| `verified` / `completed` / `available` | Emerald (`bg-emerald-50 text-emerald-800 border-emerald-200`) | Verified official source or completed workflow |
| `provisional` / `pending` / `needs_review` / `partial` | Gold (`bg-amber-50 text-mapu-gold-text border-mapu-gold/60`) | Provisional data (e.g. DataMeet geometry, `N=10` threshold, Draft Roll) or pending action |
| `unverified` / `unavailable` / `missing` / `no_records` | Neutral Slate (`bg-slate-100 text-slate-700 border-slate-200`) | Missing source data or unstarted workflow — **never shown in green or substituted with zero** |
| `in_progress` / `source_referenced` | Navy (`bg-mapu-tint text-mapu-navy border-mapu-navy/20`) | Active operational state or source-linked metadata |
| `failed` / `restricted` / `stale` | Red (`bg-red-50 text-mapu-red border-red-200`) | Error, access denial, or failed validation |

---

## 5. Shared Reusable Component Library (`frontend/src/components/ui/EnterprisePrimitives.tsx`)

- **Layout & Headers:** `PageHeader`, `SlideOverDrawer`, `ConfirmDialog`
- **Metrics & Quality:** `KpiTile`, `CircularRing`, `StatusPill`, `DataQualityBadge`, `SourceProvenanceBar`
- **Feedback:** `SkeletonBlock`, `TableSkeleton`, `EmptyStatePanel`, `ErrorStatePanel`
- **Shell & AI:** `Layout` (Sidebar, Topbar, Breadcrumbs, Command Palette `Ctrl+K`, System Status Popover, Real Notifications Popover), `GappaDrawer` (side & expanded modes, `answer_basis`, `tool_trace`, expandable citations)
