# Mandrem Constituency (AC-01) — Official 48-Booth Registry & Aggregate Data Acquisition Report

**Updated:** 2026-12-20  
**Scope:** `01 - Mandrem` Assembly Constituency (`AC-01-MANDREM`), North Goa District, Goa  
**Strict Data Boundary:** Zero electoral-roll PDFs downloaded; zero voter names, EPIC numbers, personal addresses, or family relationships extracted or stored.

---

## 1. Acquisition & Validation Status Summary

| Component | Status | Direct Evidence |
|---|---|---|
| Constituency Identity (`1 - Mandrem`, AC-01) | **PASS** | Verified from Chief Electoral Officer, Goa (`https://ceo.goa.gov.in/`). |
| Official 48-Booth Directory (`Draft Roll 2027`) | **PASS** | Exactly **48** sequential polling stations (`1..48`), `0` missing, `0` duplicates, `32,922` aggregate electors (`M=16,256`, `F=16,666`, `TG=0`). |
| Structured Registry Exports (`CSV` + `JSON`) | **PASS** | `data/reference/mandrem/processed/mandrem_booth_registry.csv` and `.json`. |
| PostgreSQL Booth Import (`import_booth_registry`) | **PASS** | `status=VERIFIED`, `48` booths imported (`AC01-001`..`AC01-048`), all `48` source-attributed; second run `created=0, unchanged=48` (idempotent); `SYN-PILOT-01` untouched. |
| 2017 & 2012 Form 20 Aggregate Extraction & Reconciliation | **PASS** | Both PDFs machine-readable; **100% exact reconciliation** across all `46` historical booths (`mandrem_2017_form20.csv/.json`, `mandrem_2012_form20.csv/.json`); constituency `election_events` imported. |
| 2022 AC-01 Elector & Turnout Summary | **PASS** | Verified from `goa_2022_voter_turnout.pdf` (`32,723` electors, `87.51%` turnout); `election_events` row imported with `total_votes_polled=NULL` (no fabricated integer). |
| 2022 Form 20 Booth-Level Extraction | **BLOCKED** | `mandrem_2022_form20.pdf` is a 3-page scanned image PDF (`0` embedded text chars); no OCR/invented values used. |
| 2019 Bye-Election Form 20 Extraction | **BLOCKED** | `mandrem_2019_byeelection_form20.pdf` has a corrupt OCR text layer; no values fabricated. |
| Historical Booth-Level DB Rows (`booth_election_results`) | **PARTIAL / BLOCKED** | `0` rows imported into `booth_election_results`: 2022 Form 20 is scanned (`BLOCKED`), and 2017/2012 used a pre-split **46-booth** numbering (2 splits: `2017 #37→2027 #37+#38`, `2017 #43→2027 #44+#45` + 8 venue relocations) that cannot be mapped 1-to-1 into the 48-booth `booths` table without inventing split ratios. |

---

## 2. Authoritative Official Sources & Checksum Manifest

**Official documents acquired:** `6` (tracked in `data/reference/mandrem/manifests/sources.json`, stored in `data/reference/mandrem/raw/`).

| # | Filename | Publisher | Publication / Year | Size (bytes) | SHA-256 | Official Source URL | Status |
|---|---|---|---|---:|---|---|---|
| 1 | `ceo_goa_polling_station_voter_count.html` | Chief Electoral Officer, Goa | Draft Roll 2027 | 2,306,829 | `28e1188674474e7c9cce6f7ec370f80397957b89020c54252c4a22094c2c2a2b` | `https://ceo.goa.gov.in/polling-station-voter-count/` | **PASS** (48 booths) |
| 2 | `mandrem_2022_form20.pdf` | Chief Electoral Officer, Goa | 14/02/2022 (2022) | 190,202 | `c453783d4ec2518b321c49d3653410bc2c24fcb4be510d161327ac3aa238a9a1` | `https://ceo.goa.gov.in/backend/uploads/form20n21/ae89015262ceb435b4886be78edeeda3.pdf` | **BLOCKED** (scanned PDF) |
| 3 | `goa_2022_voter_turnout.pdf` | Chief Electoral Officer, Goa | 2022 | 33,394 | `0b135e5700913edf4bdd7a1c9d33dd8b0f94e1f4df9334b35ffabe201e41562c` | `https://ceo.goa.gov.in/wp-content/uploads/2025/03/Voter-Turnout-GE-2022.pdf` | **PASS** (AC summary) |
| 4 | `mandrem_2019_byeelection_form20.pdf` | Chief Electoral Officer, Goa | 23/05/2019 (2019) | 813,025 | `1bc617ee0b166a12c6da5552d6ba25c7905097094cc0ac467c93fc25ff105e83` | `https://ceo.goa.gov.in/backend/uploads/form20n21/14f16e05d1c62ca9cf0b4fac43e1eea2.pdf` | **BLOCKED** (corrupt OCR) |
| 5 | `mandrem_2017_form20.pdf` | Chief Electoral Officer, Goa | 11/03/2017 (2017) | 47,622 | `0027d026f7a0ac053e8f7b5e64ed3cdc305551c59178d949a1189654de25cbc7` | `https://ceo.goa.gov.in/backend/uploads/form20n21/c5bbdb9ddb9a210fd74f90b060a41445.pdf` | **PASS** (46 booths reconciled) |
| 6 | `mandrem_2012_form20.pdf` | Chief Electoral Officer, Goa | 06/03/2012 (2012) | 53,479 | `01744db22e7140f82139fc293772fe606fa7ac814cadfe8f57d3f7d605d6c30f` | `https://ceo.goa.gov.in/backend/uploads/form20n21/392b57487b3fdfb9f0bb6590b54903d8.pdf` | **PASS** (46 booths reconciled) |

---

## 3. Complete Verified 48-Booth Inventory (`AC-01-MANDREM`, Draft Roll 2027)

- **Verified Booth Count:** `48` (matches expected `48`)
- **Missing Booth Numbers:** `None` (`[]`)
- **Duplicate Booth Numbers / Codes:** `None` (`[]`)
- **Conflicting Records:** `None` (`[]`)

| Part | Booth Code | Official Polling Station Name | Male | Female | Third Gender | Total Electors |
|---:|---|---|---:|---:|---:|---:|
| 1 | `AC01-001` | Government Primary School, Tiracol | 97 | 78 | 0 | 175 |
| 2 | `AC01-002` | Government Primary School, Talwada, Querim (East Wing) | 440 | 455 | 0 | 895 |
| 3 | `AC01-003` | Government Primary School, Talwada, Querim (West Wing) | 278 | 274 | 0 | 552 |
| 4 | `AC01-004` | Government Primary School, Madhalawada, Querim (East Wing) | 321 | 292 | 0 | 613 |
| 5 | `AC01-005` | Government Primary School, Madhalawada, Querim (west Wing) | 274 | 300 | 0 | 574 |
| 6 | `AC01-006` | Government Primary School, Madhalawada, Paliem (East Wing) | 428 | 425 | 0 | 853 |
| 7 | `AC01-007` | Government Primary School, Madhalawada, Paliem (West Wing) | 341 | 362 | 0 | 703 |
| 8 | `AC01-008` | Government Primary School, Bhandarwada, Paliem | 425 | 471 | 0 | 896 |
| 9 | `AC01-009` | Our Lady Of Mount Carmel High School, Madhalawada, Arambol (North Wing) | 372 | 347 | 0 | 719 |
| 10 | `AC01-010` | Our Lady Of Mount Carmel High School, Madhalawada, Arambol (South Wing) | 287 | 313 | 0 | 600 |
| 11 | `AC01-011` | Our Lady Of Mount Carmel High School, Madhalawada, Arambol, West North (Room No. 1) | 354 | 378 | 0 | 732 |
| 12 | `AC01-012` | Our Lady Of Mount Carmel High School, Madhalawada, Arambol, West North (Room No. 2) | 291 | 273 | 0 | 564 |
| 13 | `AC01-013` | Government Primary School, Parsekarwada, Arambol | 372 | 388 | 0 | 760 |
| 14 | `AC01-014` | Government Primary School, Deulwada, Arambol | 426 | 430 | 0 | 856 |
| 15 | `AC01-015` | Our Lady Of Mount Carmel High School, Madhalawada, Arambol West North (Room No. 4) | 323 | 341 | 0 | 664 |
| 16 | `AC01-016` | Government Primary School, Sawantwada, Mandrem | 453 | 448 | 0 | 901 |
| 17 | `AC01-017` | Government Primary School, Dandoswada, Mandrem | 458 | 443 | 0 | 901 |
| 18 | `AC01-018` | Government Primary School, Junaswada, Mandrem | 420 | 447 | 0 | 867 |
| 19 | `AC01-019` | Government Primary School, Naikwada, Mandrem | 334 | 368 | 0 | 702 |
| 20 | `AC01-020` | Ramakant D. Khalap High School, Madhalamaj, Mandrem, Pernem -Goa(South Wing) | 373 | 415 | 0 | 788 |
| 21 | `AC01-021` | Ramakant D. Khalap High School, Madhalamaj, Mandrem, Pernem -Goa(North Wing) | 415 | 420 | 0 | 835 |
| 22 | `AC01-022` | Government Primary School, Asvewada, Mandrem | 459 | 472 | 0 | 931 |
| 23 | `AC01-023` | Mandrem High School, Mandrem | 271 | 290 | 0 | 561 |
| 24 | `AC01-024` | Jeejamata Bal Vikas Kendra, Askawada, Mandrem | 462 | 448 | 0 | 910 |
| 25 | `AC01-025` | Government Primary School, Deulwada, Morjim | 364 | 370 | 0 | 734 |
| 26 | `AC01-026` | Village Panchayat, Morjim | 228 | 226 | 0 | 454 |
| 27 | `AC01-027` | Government Primary School, Mardiwada, Morjim (East Wing) | 374 | 376 | 0 | 750 |
| 28 | `AC01-028` | Government Primary School, Mardiwada, Morjim (West Wing) | 346 | 380 | 0 | 726 |
| 29 | `AC01-029` | Government Primary School, Kannaikwada, Morjim (East Wing) | 358 | 361 | 0 | 719 |
| 30 | `AC01-030` | Government Primary School, Kannaikwada, Morjim (West Wing) | 275 | 286 | 0 | 561 |
| 31 | `AC01-031` | Government Primary School, Pokewada, Morjim | 447 | 445 | 0 | 892 |
| 32 | `AC01-032` | Vidyaprasarak Primary School, Morjim-Goa (South Wing) | 371 | 370 | 0 | 741 |
| 33 | `AC01-033` | Vidyaprasarak Primary School, Morjim-Goa (North Wing) | 217 | 207 | 0 | 424 |
| 34 | `AC01-034` | Government Primary School, Chopdem | 331 | 369 | 0 | 700 |
| 35 | `AC01-035` | Government Primary School, Agarwada (East Wing) | 274 | 301 | 0 | 575 |
| 36 | `AC01-036` | Government Primary School, Agarwada (West Wing) | 256 | 297 | 0 | 553 |
| 37 | `AC01-037` | Government Primary School, Chonsai, Parcem (North Wing) | 264 | 270 | 0 | 534 |
| 38 | `AC01-038` | Government Primary School, Chonsai, Parcem (South Wing) | 226 | 223 | 0 | 449 |
| 39 | `AC01-039` | Government Primary School, B.D.L Madhalawada, Parcem | 461 | 474 | 0 | 935 |
| 40 | `AC01-040` | Government Primary School, Chawdewada, Parcem (East Wing) | 239 | 258 | 0 | 497 |
| 41 | `AC01-041` | Government Primary School, Chawdewada, Parcem (West Wing) | 466 | 424 | 0 | 890 |
| 42 | `AC01-042` | Government Primary School, Vaidongar, Parcem | 288 | 283 | 0 | 571 |
| 43 | `AC01-043` | Government Primary and Middle School, Murmuse, Tuem, Pernem Goa | 418 | 459 | 0 | 877 |
| 44 | `AC01-044` | Government Primary Middle School, Gaonkarwada, Tuem (West Wing) | 287 | 276 | 0 | 563 |
| 45 | `AC01-045` | Government Primary Middle School, Gaonkarwada, Tuem (East Wing) | 319 | 325 | 0 | 644 |
| 46 | `AC01-046` | Government Primary School, Bandarwada, Tuem | 290 | 316 | 0 | 606 |
| 47 | `AC01-047` | Government Primary School, Virnora (East Wing) | 149 | 142 | 0 | 291 |
| 48 | `AC01-048` | Government Primary School, Virnora (West Wing) | 334 | 350 | 0 | 684 |
| **Total** | **48 booths** | **01-Mandrem (Draft Roll 2027)** | **16,256** | **16,666** | **0** | **32,922** |

---

## 4. Aggregate Election Reconciliation Results

- **2017 General Election (`mandrem_2017_form20.pdf` → `processed/mandrem_2017_form20.csv/.json`):** **EXACT MATCH (`PASS`)**
  - `46` polling stations, `7` candidates, `31,369` electors.
  - Sum of booth valid votes = `27,000` (exact match to official PS valid total); PS NOTA = `411`; PS total = `27,411`; Postal = `660` (`551` valid, `105` rejected, `4` NOTA); Grand Total = `28,071`. Every candidate's booth sum matches the official Form 20 PS total (`16,225 / 9,097 / 234 / 671 / 57 / 616 / 100`).
- **2012 General Election (`mandrem_2012_form20.pdf` → `processed/mandrem_2012_form20.csv/.json`):** **EXACT MATCH (`PASS`)**
  - `46` polling stations, `6` candidates, `29,341` electors.
  - Sum of booth valid votes = `25,487` (exact match); Postal = `479` (`441` valid, `38` rejected); Grand Total = `25,966`. Every candidate's booth sum matches the official Form 20 PS total (`8,350 / 11,725 / 294 / 4,553 / 275 / 290`).
- **2022 General Election (`goa_2022_voter_turnout.pdf` + `mandrem_2022_form20.pdf`):** **PARTIAL / BLOCKED**
  - Constituency summary verified: `32,723` electors (`M=16,213`, `F=16,510`, `TG=0`), `87.51%` voter turnout.
  - Booth-level Form 20 extraction remains **BLOCKED** (3-page scanned PDF, `0` embedded text chars).

---

## 5. PostgreSQL Inventory & Idempotency Verification

Executed via `scripts/import_mandrem_registry.py` against local `mapu_dev` (`PostgreSQL 17.12` on `127.0.0.1:5433`):
- **Constituencies (`2` rows):** `AC-01-MANDREM` (`1 - Mandrem`, `48` booths, all `48` with `source_reference`) + preserved `SYN-PILOT-01` (`1` synthetic booth).
- **Constituency Elector Summaries (`constituency_elector_summaries`, Alembic `34db492753ca`):** `1` verified snapshot imported (`Draft Roll 2027`, `AC-01-MANDREM`, `total_electors=32,922`, `male_electors=16,256`, `female_electors=16,666`, `third_gender_electors=0`, `publisher='Chief Electoral Officer, Goa'`, `source_sha256=28e1188674474e7c9cce6f7ec370f80397957b89020c54252c4a22094c2c2a2b`, `verification_status='verified'`), enforced by DB `CHECK` constraint `total_electors = male_electors + female_electors + third_gender_electors`. Reconciled directly from `data/reference/mandrem/raw/ceo_goa_polling_station_voter_count.html` (`48` `Draft Roll 2027` rows for `01-Mandrem`).
- **Election Events (`3` rows):** `2012` (`29,341` electors / `25,966` votes), `2017` (`31,369` electors / `28,071` votes), `2022` (`32,723` electors / `NULL` votes polled).
- **Booth Election Results (`0` rows):** Intentionally kept at `0` so Intelligence & Reporting never show fabricated 2022 counts or misattributed pre-split 46-booth historical totals.
- **Idempotency:** Second consecutive run returned `created=0, unchanged=48` booths, `created=0, unchanged=3` election events, and `created=0, unchanged=1` elector summary (`0` duplicates).
- **Intelligence API:** `GET /api/v1/intelligence/elector-summary` and enhanced `GET /api/v1/intelligence/historical-context` (separating `constituency_aggregate_status` vs `booth_level_status`) verified with geographic RBAC and `39` passing API tests (`0` skipped).

---

## 6. Remaining Blockers

1. **2022 Form 20 Machine-Readable Source (`BLOCKED`):** Official CEO Goa 2022 Form 20 PDF is scanned (`0` text chars); requires an official machine-readable CSV/PDF publication or verified manual/dual-key transcription before importing 2022 booth results.
2. **2019 Bye-Election Form 20 (`BLOCKED`):** Official PDF contains a corrupt OCR layer.
3. **46-to-48 Historical Booth Crosswalk (`PARTIAL`):** Linking reconciled 2012/2017 46-booth Form 20 CSV/JSON datasets into `booth_election_results` requires an approved historical booth-lineage schema handling the two splits (`Chonsai Parcem` and `Gaonkarwada Tuem`).
