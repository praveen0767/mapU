# AC-01 Mandrem — Polling-Station Coordinate Reconciliation Report

**Generated:** 2026-12-22  
**Constituency:** `AC-01-MANDREM` (`1 - Mandrem`, North Goa)  
**Authoritative Booth Directory Source:** Chief Electoral Officer, Goa — Polling Station Voter Count Directory (Draft Roll 2027)  
**Source URL:** `https://ceo.goa.gov.in/polling-station-voter-count/`  
**Source File:** `data/reference/mandrem/raw/ceo_goa_polling_station_voter_count.html` (SHA-256 `28e1188674474e7c9cce6f7ec370f80397957b89020c54252c4a22094c2c2a2b`)  
**Boundary Reference:** `IN-GA-AC-1` (`frontend/public/geodata/goa_assembly_constituencies.geojson`, DataMeet `India_AC.shp`, `provisional`, bbox `[73.675382, 15.622527, 73.823621, 15.730098]`)  

---

## 1. Completeness Summary

| Metric | Count | Notes |
|---|---:|---|
| Expected Mandrem polling stations | **48** | `AC01-001` through `AC01-048` |
| Official polling-station names verified | **48** | Reconciled against CEO Goa Draft Roll 2027 |
| Coordinates available | **0** | CEO Goa static HTML publishes names & aggregate elector totals, not GPS coordinates |
| Verified coordinates | **0** | Zero fabricated or unverified coordinates inserted |
| Candidate coordinates | **0** | OpenStreetMap Overpass audit returned 41 school/panchayat elements in bbox, none with unambiguous exact building match to the 48 statutory polling stations |
| Unavailable locations (queued for verification) | **48** | All 48 booths queued in the Admin Coordinate Verification Workspace |
| Duplicate coordinates | **0** | Monitored automatically by backend once coordinates are verified |
| Locations outside boundary | **0** | Polygon containment check enforced automatically by backend |

---

## 2. Source Investigation Findings

1. **CEO Goa Draft Roll 2027 HTML (`ceo_goa_polling_station_voter_count.html`):** Programmatic scan of all `2,305,561` bytes confirmed `0` embedded latitude/longitude pairs or Google Maps coordinate links. The document contains exact statutory booth numbers (`1–48`), official building/wing names, and non-personal aggregate elector totals summing to `32,922` (`16,256` male, `16,666` female, `0` third gender).
2. **ECI / CEO Goa Official GIS & Nazri Naksha:** Individual polling-station GPS coordinates for 01-Mandrem are maintained dynamically inside ECI Voter Service Portal / BLO field apps and are not published as a bulk public GeoJSON/KML download.
3. **OpenStreetMap Overpass Audit (`overpass.openstreetmap.fr`):** Queried all `amenity=school|townhall|community_centre|kindergarten`, `building=school`, and named school/panchayat features within `(15.615, 73.670, 15.735, 73.830)`. Returned 41 elements, including 13 inside `IN-GA-AC-1` (e.g., `node/13176550805` *Mandrem Panchayat Office*, `node/6684205792` *Village Panchayat Tuem*, `way/1210118540` *Don Bosco High School*, `way/1223561667` *Our Lady of the Rosary High School*, and unnamed `way/239957345` *High school*). None match the exact official building names of the 48 Mandrem polling stations without field/Nazri-Naksha confirmation. Per strict non-fabrication policy, zero approximate points were assigned.
4. **UDISE+ Public Registry:** Confirms school identity codes (e.g., `30010100201` for Our Lady of Mount Carmel High School, Arambol; `30010100409` for Ramakant D. Khalap High School, Mandrem) without exposing downloadable GPS coordinates.
5. **Shared-Building Note:** Several statutory polling stations represent East/West/North/South wings or numbered rooms within the same school building (e.g., `AC01-002`/`AC01-003`, `AC01-009`–`AC01-012` & `AC01-015`, `AC01-020`/`AC01-021`). Once verified from official CEO Goa Nazri Naksha or field GPS capture via the Admin Coordinate Verification Workspace, shared-building wings will be flagged transparently in the duplicate-coordinate audit.

---

## 3. Complete 48-Booth Reconciliation Table (`AC01-001` – `AC01-048`)

| Booth ID | Official Polling-Station Name | Draft Roll 2027 Electors | Longitude | Latitude | Coordinate Status | Verification Queue |
|---|---|---:|---:|---:|---|---|
| `AC01-001` | Government Primary School, Tiracol | 175 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-002` | Government Primary School, Talwada, Querim (East Wing) | 895 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-003` | Government Primary School, Talwada, Querim (West Wing) | 552 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-004` | Government Primary School, Madhalawada, Querim (East Wing) | 613 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-005` | Government Primary School, Madhalawada, Querim (west Wing) | 574 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-006` | Government Primary School, Madhalawada, Paliem (East Wing) | 853 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-007` | Government Primary School, Madhalawada, Paliem (West Wing) | 703 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-008` | Government Primary School, Bhandarwada, Paliem | 896 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-009` | Our Lady Of Mount Carmel High School, Madhalawada, Arambol (North Wing) | 719 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-010` | Our Lady Of Mount Carmel High School, Madhalawada, Arambol (South Wing) | 600 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-011` | Our Lady Of Mount Carmel High School, Madhalawada, Arambol, West North (Room No. 1) | 732 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-012` | Our Lady Of Mount Carmel High School, Madhalawada, Arambol, West North (Room No. 2) | 564 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-013` | Government Primary School, Parsekarwada, Arambol | 760 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-014` | Government Primary School, Deulwada, Arambol | 856 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-015` | Our Lady Of Mount Carmel High School, Madhalawada, Arambol West North (Room No. 4) | 664 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-016` | Government Primary School, Sawantwada, Mandrem | 901 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-017` | Government Primary School, Dandoswada, Mandrem | 901 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-018` | Government Primary School, Junaswada, Mandrem | 867 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-019` | Government Primary School, Naikwada, Mandrem | 702 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-020` | Ramakant D. Khalap High School, Madhalamaj, Mandrem, Pernem -Goa(South Wing) | 788 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-021` | Ramakant D. Khalap High School, Madhalamaj, Mandrem, Pernem -Goa(North Wing) | 835 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-022` | Government Primary School, Asvewada, Mandrem | 931 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-023` | Mandrem High School, Mandrem | 561 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-024` | Jeejamata Bal Vikas Kendra, Askawada, Mandrem | 910 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-025` | Government Primary School, Deulwada, Morjim | 734 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-026` | Village Panchayat, Morjim | 454 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-027` | Government Primary School, Mardiwada, Morjim (East Wing) | 750 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-028` | Government Primary School, Mardiwada, Morjim (West Wing) | 726 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-029` | Government Primary School, Kannaikwada, Morjim (East Wing) | 719 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-030` | Government Primary School, Kannaikwada, Morjim (West Wing) | 561 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-031` | Government Primary School, Pokewada, Morjim | 892 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-032` | Vidyaprasarak Primary School, Morjim-Goa (South Wing) | 741 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-033` | Vidyaprasarak Primary School, Morjim-Goa (North Wing) | 424 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-034` | Government Primary School, Chopdem | 700 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-035` | Government Primary School, Agarwada (East Wing) | 575 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-036` | Government Primary School, Agarwada (West Wing) | 553 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-037` | Government Primary School, Chonsai, Parcem (North Wing) | 534 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-038` | Government Primary School, Chonsai, Parcem (South Wing) | 449 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-039` | Government Primary School, B.D.L Madhalawada, Parcem | 935 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-040` | Government Primary School, Chawdewada, Parcem (East Wing) | 497 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-041` | Government Primary School, Chawdewada, Parcem (West Wing) | 890 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-042` | Government Primary School, Vaidongar, Parcem | 571 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-043` | Government Primary and Middle School, Murmuse, Tuem, Pernem Goa | 877 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-044` | Government Primary Middle School, Gaonkarwada, Tuem (West Wing) | 563 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-045` | Government Primary Middle School, Gaonkarwada, Tuem (East Wing) | 644 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-046` | Government Primary School, Bandarwada, Tuem | 606 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-047` | Government Primary School, Virnora (East Wing) | 291 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
| `AC01-048` | Government Primary School, Virnora (West Wing) | 684 | `UNAVAILABLE` | `UNAVAILABLE` | `unavailable` | Queued for Admin verification |
