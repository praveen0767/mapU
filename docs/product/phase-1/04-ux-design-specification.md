# 04 — UX design specification

## mapU Brand Application

Official source: `D:\mapU\logo.png`; present and visually verified (2048×2048 PNG; Git tracking unknown because repository metadata is absent). Preserve exact file and aspect ratio, generous clear space, inspect white background before use. Planned Phase 2 asset: `public/brand/mapu-logo.png` after single-app Vite structure confirmation; do not create a symbol-only derivative.

Use exact tokens: navy `#0B1F49`, deep navy `#061637`, secondary navy `#102A5C`, navy tint `#EAF0F8`, gold `#D4B875`, light gold `#E0D0A8`, accessible gold text `#76591F`, restrained red `#A1130C`, canvas `#F5F7FB`, white, text `#172033`, muted `#667085`, border `#E2E7EF`, success `#16845B`, warning `#B7791F`, error `#B42318`, info `#245B9A`. Gold is accent only on light surfaces; never small text on white. Semantic state always has icon/label as well as color.

Typography: clean sans-serif with system fallback; 16px body baseline, 1.5 line height, compact labels, 8px spacing scale; cards white with subtle border/shadow. Admin nav deep navy, active row secondary navy with gold indicator. Coordinator form minimal chrome, numbered questions, large controls and navy primary action; gold only valid accent. Dashboard charts use restrained navy/gold and semantic palette, label series and status; no red/green political interpretation. Verify WCAG 2.2 AA contrast for each text/state pairing before implementation; visible 2px focus ring, keyboard access, ≥44px touch targets. Gold contrast exception documented: `#D4B875` decorative/icon accent on dark only, not small body copy.

## Screen contracts

| Screen | Purpose/roles; hierarchy and data | Actions/validation and states | Responsive, brand, accessibility |
|---|---|---|---|
| Login/MFA | All; logo, title, credentials | Login, MFA; generic failure, lockout | Single column; navy/gold |
| New Survey/reference picker | Coordinator; next action, assigned random refs, visit status | choose eligible; empty assignment/error | Mobile-first cards; 44px controls |
| Consent/form | Coordinator; purpose/consent first, progress, 10–15 questions | consent gate; required/options; refusal exits without answers | Scroll form; sticky save/submit; labels/errors |
| Draft/resume | Coordinator; own drafts and sync state | resume/discard request; conflict/network states | Offline decision pending; visible sync |
| Visit confirmation/history | Coordinator; receipt/status/date, own metadata | return to next task; no cross-user search | Compact cards; announced confirmation |
| Executive dashboard | Admin; constituency/date, assigned/completed/pending, aggregates | filter by authorized scope; denominator/errors | Responsive cards/chart-to-table fallback |
| Constituency/booth | Admin/Researcher scoped; counts by booth | drill into operational aggregates only | Table becomes cards; keyboard sortable |
| Reference management | Admin; random code/status/booth | create/assign/deactivate; duplicate validation | Search/pagination; no names/contact |
| Coordinator management | Admin; account/status/assignment | invite, role, deactivate; confirmation | Table/card; no secrets exposed |
| Question management | Admin; version, question, option/order | draft edit/publish; immutable after publish | Stepwise editor; fieldset/legend |
| Analytics/reports | Admin/Researcher authorized; issue counts and methodology | date/scope/filter/export approved aggregate | Charts with data table; suppression explanation |
| Researcher workspace | Researcher; authorized aggregate only | filter and view | no response drill-through |
| Field worker workspace | Field Worker; activity/status only | permitted coverage update | large touch actions |
| Auditor workspace | Auditor; event metadata, health | filter/export if authorized | keyboard table; payload redaction |
| User/role admin | Admin; account and scope | least privilege edits; reauth sensitive action | clear warnings, no color-only state |
| Settings | Admin; survey/config/retention controls | change requires audit and confirmation | grouped forms, visible focus |

Low-fi coordinator: `Navy header [logo] | Step 1 of 12 | consent card | numbered question + radio options | Save draft (secondary) Submit visit (navy)`. Admin: `Navy sidebar [proportional logo] | date/scope | 3 KPI cards | booth coverage table/map (only if boundaries supplied) | aggregate issue chart + sample/denominator`. These are design sketches, not screens.

