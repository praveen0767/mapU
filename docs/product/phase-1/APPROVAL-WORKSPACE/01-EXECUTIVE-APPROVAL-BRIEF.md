# Executive approval brief

mapU is planned as a secure field-operations tool for voluntary community issue surveys in one constituency with 48 booths. It helps coordinators organize assigned visits and helps the candidate and authorized team see broad operational coverage and community issues in aggregate.

A coordinator would sign in, select an assigned random household reference, explain the survey and ask permission before questions. If the person declines, no answers are recorded. With consent, the coordinator completes a short structured form, with a possible second visit only after the first is submitted.

The candidate/admin view is intended to show assigned work, completed and pending visits, booth coverage, and summarized issue feedback. Reports should state dates and sample sizes and hide very small groups. They will not show named respondents, voter matches, personal political profiles or individual predictions.

The proposed first usable survey MVP includes account/role foundation, one constituency and booth registry, random references and assignments, an approved 10–15 question form, consent, drafts and two visits. These features are not live as part of this approval packet.

The five planned phases are: discovery and design; secure foundation; core survey MVP; administration and aggregate intelligence; production hardening and controlled pilot. The current code already has a React web app and Express/SQLite MVP with login, coordinator/admin pages, two-visit workflow concepts, analytics and CSV exports. Its current database includes household names/contact/address and answer exports, so it needs a careful privacy and data decision before reuse.

The team recommends evolving the existing web app and selectively reusing reviewed Express functionality while considering PostgreSQL for stronger relational integrity. This is a recommendation, not a decision. Owners must decide architecture, whether any old data may be retained, languages/devices/offline needs, reports, legal/privacy controls and budget.

**Approval requested now:** confirm the product scope and accountable owners, decide the architecture and data-preservation approach, and commission required privacy/legal and hosting reviews. No implementation is authorized by this brief. Navy `#0B1F49`, restrained gold `#D4B875`, red `#A1130C`, white and neutral canvas guide the brand; supplied logo remains unchanged.
