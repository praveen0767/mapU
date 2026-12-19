# 08 — Security, privacy and compliance

Threat controls: MFA privileged users, Argon2id, rate limits and revocable rotated sessions; deny-by-default role plus assignment scope on every query; parameterized SQL, output encoding/CSP, schema validation and CSRF; aggregate-only exports with suppression, step-up auth, private encryption, short expiry and audit; minimize fields, random refs and no identity join; encrypted backups, restore drills, short sessions and no answer cache on shared devices. Classify public/internal/restricted response/security data. TLS in transit, managed encryption at rest, secrets manager, redact logs. Retention/deletion schedule and lawful basis must be approved before collection. No free text by default. Pseudonymous references can still re-identify in context.

## Indian source review — checked 2026-12-19

| Official source | Status and applicability |
|---|---|
| [DPDP Act 2023, s.1(2)](https://www.meity.gov.in/static/uploads/2024/06/2bf1f0e9f04e6fb4f8fef35e82c42aa5.pdf), Gazette 11 Aug 2023 | Commencement by separate notification, provisions may commence on different dates. Counsel must map operative sections; do not imply all provisions are in force. |
| [DPDP Rules 2025, G.S.R. 846(E)](https://www.meity.gov.in/static/uploads/2025/11/53450e6e5dc0bfa85ebd78686cadad39.pdf), Gazette 13 Nov 2025 | Rule 1 phases: Rules 1,2,17–21 immediate; Rule 4 after one year; Rules 3,5–16,22–23 after eighteen months. Confirm date/application with counsel. |
| [CERT-In Directions under IT Act s.70B(6), 28 Apr 2022](https://www.cert-in.org.in/PDF/CERT-In_Directions_70B_28.04.2022.pdf) | Directions say effective after 60 days; extension notice 27 Jun 2022. Entity applicability, incident reporting and log duties require counsel/security review. |
| [Election Commission of India](https://www.eci.gov.in/) | No specific election-data rule verified for this design in this pass; obtain counsel/ECI review for election period and campaign use. |

Mumbai hosting is a preference requiring approval, not a blanket localization claim. Counsel to review DPDP commencement/rules and amendments, IT/SPDI transition, CERT-In scope, election rules, consent text, retention, breach handling, processor terms and export policy. Not a legal opinion. Recheck sources before Phase 2 and launch.
