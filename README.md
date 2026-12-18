# orienteering-course-setter

[English](README.md) | [简体中文](README.zh-CN.md)

**Normative, research-grounded orienteering course-setting, cartographic validation, and multi-format exchange skill (`v2.4.1`) for AI agents.** It covers **ISOM 2017-2 Forest Middle (`1:10,000`)**, **ISOM 2017-2 Forest Long (`1:15,000` / `1:10,000`)**, **ISSprOM 2019-2 Urban/Campus Sprint (`1:4,000` / `1:3,000`)**, and **Forest / Sprint Relay (`Farsta` / `Phi` forking)**.

Built from a reverse-engineering study of **34 verified international and national championship maps** alongside IOF rules and specifications, the skill replaces unconstrained "TSP perimeter loop" defaults with a deterministic engineering pipeline: Venue Soul extraction, sculpted white-edge cutouts, `60°–100°` butterfly crossings, zero dog-legs or Z-zigzags, native terrain/obstacle route choices (default zero fabricated `709` OOBs), vehicle-accessible event logistics (`702→707→701` starts and major-road/house `713` water stations), transparent 100-point `craft_score_100` auditing, vector-snapped control placement, and zoomed visual contact-sheet verification.

---

## Showcase (100% Original Synthetic Benchmarks)

| Forest Middle (`1:10,000` ISOM 2017-2) | Forest Long (`Championship Long` ISOM 2017-2) | Campus Sprint (`1:4,000` ISSprOM 2019-2) |
| :---: | :---: | :---: |
| ![Forest Middle Showcase](demos/showcase/forest_middle_event.png) | ![Forest Long Showcase](demos/showcase/forest_long_event.png) | ![Campus Sprint Showcase](demos/showcase/campus_sprint_event.png) |
| *Sculpted wings, `60°–100°` butterfly crossings, contour-first controls, strict `1:1` IOF 2024 descriptions (2018 legacy compatible).* | *Native terrain splitters, long A/B/C balanced legs, remote `702→707→701` start, bare purple `713` cup at crossroads.* | *`6.0 mm` `703` circles, legal `520`/`521`/`411`/`301` containment, exit-direction traps, white-outlined `704` labels.* |

---

## 1. Motivation: Failure Modes of Unconstrained AI Course Generation

Generic LLM and travelling-salesman (TSP) routing optimizes Euclidean path efficiency, which systematically violates the cognitive and cartographic principles of championship orienteering. Across uncalibrated baseline runs (`v1.2.2`), six structural defects recurred:

1. **Perimeter-Loop & Boxy-Canvas Bias**: Routing clockwise/counter-clockwise around the outer trail ring on uncut rectangular sheets eliminates navigation resets and directional variety.
2. **Trail Laziness (`31.3%–53.3%` roadside controls)**: Anchoring controls at road junctions, path bends, or bridge corners degenerates forest orienteering into trail running (verified WOC/NOC championships exhibit `0.0%–13.3%`).
3. **Uniform-Rhythm Autopilot (`leg_length_cv < 0.25`)**: Homogeneous `220–320 m` legs and consecutive straight railroading legs (`>= 3` turns `< 25°`) lock athletes into constant pace without speed-vs-precision transitions.
4. **Fabricated `709` Out-of-Bounds Polygons**: Drawing artificial purple OOB boxes across open forest or park lawns to manufacture route choices instead of exploiting native barriers (`410/411` dense vegetation, `520` olive green, `521` buildings, steep slopes, water bodies).
5. **Unverified Coordinate & Symbol Drift**: Estimating grid coordinates introduces `5–25 m` feature misses; naive vector rendering causes `closePath` artifacts, circled `702` map-issue marks, circled `713` cups, or mislabeled IOF `2.5` vs `2.6` rock codes.
6. **Impractical Event Logistics**: Placing `702` map-issue points or `713` refreshment stations on off-road boulders/pits rather than vehicle-accessible major road junctions, buildings, bridges, or arena hubs, or teasing the finish (`early_finish_tease`) mid-course.

---

## 2. Normative Standards & Cartographic Compliance

All geometry, overprint rendering, control descriptions, and exchange exports follow official IOF specifications and mapping ecosystem conventions:

| Standard / Ecosystem | Normative Scope Implemented |
| :--- | :--- |
| **IOF Competition Rules for Foot Orienteering** *(incl. Appendix 2 & Appendix 6, Rules 22.9–22.10)* | Discipline winning-time windows (`30–35 min` Middle, `90–100 min` Long, `12–15 min` Sprint); total climb normally `<= 4%–5%` of shortest reasonable route; remote timed-start separation (`702→707→701`) to eliminate route peeking; anti-following and equalized `route_choice` equity; non-deceptive `707` finish taping. |
| **ISOM 2017-2 (2nd ed.)** | Standard forest scales (`1:15,000` Long; `1:10,000` Middle / enlarged Long); vegetation runnability × visibility tiers (`401`–`410`); rock-feature disambiguation (`204/205` boulder, `207` boulder cluster, `208/209` boulder field); 700-series magenta overprint (`0.35 mm` line weight, transparent multiply/alpha over terrain detail). |
| **ISSprOM 2019-2 (2nd ed.)** | Standard sprint scale (`1:4,000`; `1:3,000` enlargement); mandatory **`6.0 mm`** (`24 m`) `703` circles (never `5.0 mm`); legal DQ uncrossable barriers (`520` olive green, `521` building, `515` wall, `518` fence, `411` hedge/impassable veg, `301` water); `0.15 mm` white halo on `704` numbers; multi-level disambiguation (`512.100`, `512.200`, `512.3xx`, `522`, `532`). |
| **IOF Specification for Control Descriptions (2024, default; 2018 legacy)** | Strict `1:1` (`6.0 × 6.0 mm`, `48.0 mm` total width) black-ink 8-column grid (`A`–`H`); bold horizontal dividers every 3 controls plus header/start/finish boundaries; full-width centered `13.6` (`702→701`), `14.1` (taped finish), and `14.3` (free finish); explicit open-path geometry (`closePath=False`); accurate rock glyphs (`2.4` single boulder, `2.5` boulder field = 5 triangles, `2.6` boulder cluster = 2 overlapping triangles) and control water (`12.2` in Col H). |
| **Mapping & Exchange Standards** | **OpenOrienteering Mapper (`.omap`)** generic XML engine with zero silent drops; **Purple Pen (`.ppen`)** with `<special-object kind="out-of-bounds" \| "water">` and `symbols.xml` integration; **IOF Data Standard XML 3.0 (`CourseData`)**; strict SW/NW dual-origin JSON (`y_m + y_m_from_north == map_height_m`) and optional O-SIM center-origin 3D JSON. |

### 700-Series Overprint & Control-Description Fidelity ([references/05-iof-overprint-and-cd.md](references/05-iof-overprint-and-cd.md))

| Code | Element | ISOM `1:15k` / `1:10k` / ISSprOM `1:4k` | Mandatory Cartographic Rule |
| :---: | :--- | :--- | :--- |
| **`701`** | Start Triangle | `6.0` / `7.0` / `7.0 mm` side (`0.35 mm` lw) | Equilateral triangle centered on feature; apex points strictly toward `#1`. |
| **`702`** | Map Issue Point | `3.75 × 0.90 mm` solid purple bar | Placed strictly perpendicular to start of `707`; **never rendered as a circle**. |
| **`703`** | Control Circle | `Ø 5.0` / `6.0` / `6.0 mm` (`0.35 mm` lw) | Centered on exact control feature; circle interior kept clear of leg lines. |
| **`704`** | Control Number | `4.0` / `6.0` / `4.0 mm` upright (`+ 0.15 mm` white halo in Sprint) | Printed cap height; positioned clear of incoming/outgoing `705` legs, numbers, and critical junctions. |
| **`705`** | Course Line | `0.35 mm` solid purple | Trimmed cleanly at `701` triangle and `703` circle perimeters. |
| **`706`** | Finish | `4.5/6.5` (`1:15k`) or `5.0/7.0 mm` (`1:10k`/`1:4k`) | Concentric double circle centered on open arena/square landing. |
| **`707`** | Marked Route | `0.35 mm` dashed purple (`>= 4.5 mm` / 2 dashes) | Routed 100% along legal paths/gates; terminates at outer edge of `701` triangle. |
| **`708` / `709` / `710`** | OOB Boundary / Area / Crossing | Boundary / hatched purple polygon / `( )` bracket | `708` = OOB boundary, `709` = hatched OOB area (default `0` fabricated), `710` = mandatory crossing. |
| **`712` / `713`** | First Aid / Refreshment Point | Cross (`3.0–3.5 mm`) / bare 3D oval-rim cup (`~2.7×3.5`–`3.1×4.0 mm`) | `713` used strictly for off-control water stations as a **bare purple 3D oval-rim cup (zero outer circle, zero white disc)**; control-hosted water goes solely in CD Column H (`12.2`). |

---

## 3. Empirical Research Basis (34 Verified Championship & Elite Maps)

The course-craft heuristics and `validate_course.py` thresholds are calibrated against independent reverse-engineering analysis of **34 verified maps** (**15 international**, **19 domestic & regional**, detailed in [references/08-real-event-case-studies.md](references/08-real-event-case-studies.md) and [references/07-athlete-testing-and-terrain-craft.md](references/07-athlete-testing-and-terrain-craft.md)). **Zero third-party competition maps are stored or redistributed in this repository**; only aggregate quantitative metrics and structural patterns are referenced.

- **International Corpus (15 publicly archived maps)**: WOC 2021 Czechia (Sprint Terezín, Sprint Relay Doksy, Middle Buková, Forest Relay Martinská stěna, Long Husa), WOC 2023 Switzerland (Middle Flims, Relay La Mutta), WOC 2025 Finland (Long Kuopio Neulaniemi), EOC 2026 Lithuania (Long Petroškų Miškas), JWOC 2021 Turkey (Middle Mudarlı), World Cup 2023 Czechia (Sprint & Sprint Relay Česká Lípa), 71st Jukola 2019 Finland (Kangasala), and Swedish National Team Selection races (KO-Sprint & Stockholm Sprint with QuickRoute GPS pace telemetry).
- **National & Regional Corpus (19 maps: 15 public archives + 4 anonymized championship testbeds)**: 2025 Chengdu World Games (Middle Gaotacun & Sprint Relay), HKOC WRE (Tai Tong Middle, Chai Wan Sprint), Beidou Cup (2020/2025 Huoshan, Longtang, Tuocheng North, Wenguan), Guangdong Ancient Post Road WRE (Yanzhou Island, Huangpu Port, Xiqiao Mountain, Haizhu Wetland), and 4 anonymized 2026 national championship testbeds (Testbeds A–D).

### Empirical Benchmark vs. Uncalibrated Baseline Outputs

| Event / Dataset | Discipline & Scale | Course Specs (`dist / climb / controls`) | Measured `trail_control_ratio` | Codified Structural Craft Signature |
| :--- | :--- | :--- | :---: | :--- |
| **WOC 2021 Buková** *(CZE)* | Forest Middle `1:10k` | `5.4 km / 320 m / 24` | **`~0.0%`** | Zero trail controls; repeated `60°–100°` butterfly entries into core rocky slope (`#1–#13`) + `180 m` arena pass (`#19→#20`). |
| **WOC 2023 Flims** *(SUI)* | Forest Middle `1:10k` | `22 controls` | **`~0.0%`** | Zero-warmup alpine moraine start (`#1–#4`), long gear-shift (`4→5`), dense karst micro-relief (`5–14`), lakeside pressure finale. |
| **2025 TWG Chengdu Gaotacun** | Forest Middle `1:10k` | `6.0 km / 180 m / 20` | **`5.0%` (`1/20`)** | Only `#20` on path; controls `#1–#19` anchored strictly on re-entrants, spurs, earth banks, and micro-features. |
| **2012 HKOC Tai Tong WRE** | Forest Middle `1:10k` | `3.3 km / 235 m / 15` | **`0.0%` (`0/15`)** | 100% steep-slope landform/rock features; zero trail controls. |
| **National Champ. Testbed D (2026, anonymized)** | Forest Middle `1:10k` | `4.1 km / 135 m / 15` | **`13.3%` (`2/15`)** | Contour-first NW spurs/re-entrants with butterfly crossings; trail junctions used solely as valley transitions (`#8`, `#10`). |
| **WOC 2021 Husa** *(CZE)* | Forest Long `1:15k` | `13.6 km / 1050 m / 29` | **Minimal** | Sandstone labyrinth, multiple `1.0–2.5 km` equal-time monster legs, `240 m` arena passage (`#25→#26`), post-long-leg technical brakes. |
| **National Champ. Testbed C (2026, anonymized)** | Forest Long `1:10k` | `4.6 km / 120 m / 14` | **`0.0%` (`0/14`)** | Real central marsh `709` splits macro route choices; all controls off-trail on micro-relief/rocks. |
| **2020/2025 Beidou Longtang** | Forest Long `1:15k` | `9.6 km / 31` · `8.9 km / 26` | **`3.2%–3.8%`** | Sustained elevation changes and cross-valley route choices without road-junction filler. |
| **National Champ. Testbed B (2026, anonymized)** | Forest Relay `1:10k` | `4.8 km / 90 m / 15` | **`6.7%` (`1/15`)** | Zero trail controls across forest `#1–#12`; town streets reserved strictly for high-visibility finish spectator run-in. |
| *Uncalibrated `v1.2.2` AI Baseline* | *Testbeds A–D (2026)* | *`4.9–8.3 km`* | *`31.3%–53.3%`* | *4-in-a-row town/trail runs, perimeter grazing, bypassed urban courtyards (corrected via `v2.0.0–v2.2.1` rubric).* |

### Five Empirically Codified Craft Principles
1. **Venue Soul Extraction**: Map the five terrain zones before placing `#1`; commit `60%–75%` of technical difficulty and butterfly chapters to the venue's signature terrain rather than peripheral roads.
2. **Trail-Laziness Suppression**: Enforce `trail_control_ratio <= 0.20` (Middle) / `<= 0.25` (Long) targets and forbid `>= 3` consecutive trail controls.
3. **Speed-vs-Precision Gear-Shifting**: Alternate compressed technical micro-legs with `450–1,500 m` macro legs (`leg_length_cv >= 0.35`–`0.50`), always placing a high-precision micro-feature brake immediately after long legs to punish overshoot.
4. **Native Route-Choice Equity (`< 10%–15%` time differential)**: Use existing `410/411` deep green, slopes, water, and `520/521` barriers to force balanced A/B/C options (climb vs flat road detour vs mid-contour traverse) with **zero fabricated `709`**.
5. **Sprint Exit-Direction Traps & Relay Forking**: Anchor sprint controls inside courtyard corners, hedge ends, and stairways where the natural incoming tangent is blocked (`90°–150°` reverse exits) alongside `50–110 m` ↔ `220–450 m` sawtooth legs; use early `#1–#3` `Farsta`/`Phi` splits in relays.

---

## 4. Discipline Specification Matrix

Detailed handbooks: [Middle](references/02-isom-forest-middle.md), [Long](references/03-isom-forest-long.md), [Sprint](references/04-issprom-sprint.md), and [Terrain Craft & Relay](references/07-athlete-testing-and-terrain-craft.md).

| Discipline | Standard & Scale | `703` Circle | IOF Winning Time | Typical Straight / Controls | `trail_control_ratio` Target / Warn | `leg_length_cv` & Topology Rules |
| :--- | :--- | :---: | :---: | :--- | :---: | :--- |
| **Forest Middle** | ISOM `1:10,000` | `6.0 mm` (`60 m`) | `30–35 min` | `4.2–5.5 km` / **`17–22`** (`200–280 m` avg; `< 3` legs `> 500 m`) | **`<= 20%`** / `> 35%` WARN | `>= 0.35`; `2–4` local `60°–100°` butterfly crossings (`150–350 m` chapters); `<= 4%` climb; zero warmup; micro-finale. |
| **Forest Long** | ISOM `1:15,000` (`1:10,000`) | `5.0 mm` (`6.0 mm`) | `90–100 min` | `9.0–15.0 km` (`8–11 km` compact) / `18–26` | **`<= 25%`** / `> 35%` WARN | `>= 0.50`; `2–4` monster legs (`1.0–2.5 km`); post-leg precision brakes; `2+` vehicle-accessible `713`/`12.2` water stations. |
| **Urban / Campus Sprint** | ISSprOM `1:4,000` (`1:3,000`) | **`6.0 mm`** (`24 m`) | `12–15 min` | `2.5–3.5 km` (`1.30–1.45×` run) / `16–24` | Sprint tech ratio checked (`>= 2` legs `<= 110 m` + `>= 1` `>= 200 m`) | `>= 0.40`; `0–1` crossings dense urban (`0–2` open campus); zero `520`/`521`/`515`/`518`/`411`/`301` violations; exit-direction traps. |
| **Forest / Sprint Relay** | ISOM `1:10k` / ISSprOM `1:4k` | `6.0 mm` | `30–40` / `12–15 min`/leg | Per base discipline + fork tree | Matches base discipline | Early `#1–#3` `Farsta` (forest) / `Phi` or `Diamond` (sprint) splits; common-control loop length diff `<= 15–30 m`; shared `S`/`F` arena. |

---

## 5. Engineering Architecture & Two-Stage Human-in-the-Loop Pipeline

### Three Base-Map Ingestion Channels (`scripts/parse_map.py`)
- **OpenOrienteering Mapper (`.omap`)**: Generic XML vector renderer achieving **zero silent symbol drops** (verifiable via `--strict-omap` and generated `symbol_coverage.md`). Handles multi-part selection (`--omap-part`), CMYK Z-ordering, cubic Bezier sampling, courtyard hole rings (`even-odd`), `flags & 2` open/closed path control, XML `dash_length`/`break_length` cycles, generic `start`/`end`/`mid`/`dash_symbol` tangential mounting (`mid_symbols_per_spot`, `rotatable`), `pattern type="2"` 2D lattice fills, `text_symbol` CJK labels, hybrid `--base-pdf` bypass, and semantic obstacle/feature extraction (`521`, `520`, `411`, `301`, `512`, `522`, `532`, `515`, `518`, `513`, `519`, `417`).
- **Vector PDF (`.pdf`)**: Exact scale-to-meter transformation plus color-semantic extraction of water, buildings, olive green, dense vegetation, cliffs, and boulders.
- **Raster PNG / JPG**: Metered reference-grid overlay (`base_grid.png`) and spatial obstacle clustering (`raster_obstacles`).

### Two-Stage Human-in-the-Loop Gate (with Full-Auto Override)
- **Stage 1 — Venue Soul & Storyboard Approval**: Parses the base map, inspects `base_grid.png` visually, diagnoses the 5 terrain zones, proposes an organic sculpted white-edge mask, identifies native splitters (default `0` added `709`), sets logistics anchors (`702`, `713`, `F`), and outlines chapter flow + route-choice legs for the lead course setter to approve.
- **Stage 2 — Vector Snapping → Automated Audit → Zoomed Visual Inspection → 4-Piece Delivery**: Snaps controls to extracted vector features, validates all hard redlines and `craft_metrics`, renders zoomed `55×55 m` (Sprint) / `130×130 m` (Forest) contact sheets around every control and standalone `713` water station for drift inspection, and exports the complete deliverable suite.

### Complete 4-Piece Deliverable Suite (`scripts/render_course.py`, `scripts/export_formats.py`)
1. **Competition Maps**: Pure sculpted white-edge competition sheet (`pure_course_map.{pdf,png}`), full landscape event sheet with strict `1:1` square-cell IOF 2024 control descriptions (2018 legacy compatible) and dynamic `713` legend (`event_sheet.{pdf,png}`), standalone 300 DPI control-description card (`control_descriptions.{pdf,png}`), and zoomed verification contact sheet (`verify_contact_sheet.png`).
2. **Offline Interactive HTML Reviewer (`course_reviewer.html`)**: White-edge mask toggle, multi-`709` OOB overlay, standalone `713` cup toggle (`refreshment_points`), A/B/C route-choice overlay comparison, and live SW/NW dual-origin coordinate HUD.
3. **Dual-Origin & 3D Simulator JSON (`course_export.json`, optional `course_osim.json`)**: Strict `y_m + y_m_from_north == map_height_m` conservation across controls, mask vertices, route choices, and `refreshment_points`; optional `--osim-area` center-origin JSON for 3D simulators.
4. **Industry Standard Formats**: **Purple Pen (`.ppen`)** (emitting `<special-object kind="out-of-bounds">` and `<special-object kind="water">`) and **IOF Data Standard XML 3.0 (`CourseData`)**.

---

## 6. Automated Governance: Hard Redlines & `craft_score_100` Rubric

`scripts/validate_course.py` enforces non-negotiable geometric/IOF hard redlines alongside a transparent 100-point craft audit (`evals/run_evals.py` verifies all rules end-to-end).

### Hard Redlines (Any Trigger Fails Validation & Caps `craft_score_100 <= 45.0`)
- **Geometry & Backtracking**: Adjacent leg inner turn `< 35°` (dog-leg FAIL); opposite-side `< 55°` consecutive Z-zigzag FAIL; non-adjacent leg piercing any control circle `< 0.55 × r_circle` FAIL; zero-crossing perimeter tendency (`< 45°` shallow crossing), `< 50°` hairpin, `< 60°` yo-yo backtrack, and `< 1.0 × r_circle` grazing emit structured warnings.
- **Mask, OOB & Obstacle Containment**: Controls, `refreshment_points`, or route-choice vertices outside `white_mask_polygon_nw` or inside `709` OOB polygons; points landing `> 1.5 m` inside `521`, `520`, `411`, `301`, `existing_oob_709`, or dense raster obstacle clusters; `707` taped start cutting through barriers away from mapped `519` gates.
- **Coordinate, Text & Exchange Integrity**: Any `|y_m + y_m_from_north - map_height_m| > 0.05 m`; unresolved placeholders (`TODO`/`TBD`/`placeholder`/`待核对`); non-empty checks and consistency assertions for `.ppen` (`kind="water"` / `out-of-bounds`), IOF XML 3.0 (`CourseData`), HTML reviewer (`node --check`), and `--osim` center-origin residuals.

### Transparent 100-Point `craft_score_100` Rubric (`validate_course.py`)

| Dimension Key | Max Pts | Evaluation Criteria |
| :--- | :---: | :--- |
| `terrain_and_feature_purity_25` | **25** | Penalizes `trail_control_ratio > 0.15` (full 25 pts at `<= 0.15`, linear drop to `18.0` at `0.35`, steep penalty above `0.35`; `-4.0` if discrete `terrain_feature_ratio < 0.45`); Sprint evaluates `sprint_tech_ratio` toward `0.75`. |
| `rhythm_and_speed_change_20` | **20** | Up to `10.0` pts for leg-length variation (`leg_length_cv >= 0.45`) + `5.0` pts for short technical legs (`<= 180/250/110 m`) + `5.0` pts for long macro legs (`>= 450/700/200 m`); `-4.0` penalty for Middle low density (`< 17` controls or `>= 3` legs `> 500 m`). |
| `geometry_and_anti_following_20` | **20** | Deducts for `< 50°` sharp hairpins (`-2` each, max `-6`), `>= 3` consecutive straight legs (`-5`), zero crossings in non-sprint courses (`-6`), lack of `55°–115°` butterfly crossings (`-2`), excessive sprint crossings (`>= 3`: `-4`), `golden_turn_ratio < 0.55` (`-3`), and `early_finish_tease_count` / `macro_shuttle_swings` (`-5` each, max `-8`). |
| `route_choice_equity_20` | **20** | Evaluates `route_choices` with `max/min` length ratio `<= 1.35` (`20.0` pts for `>= 2` balanced in Long / `>= 1` in Middle & Sprint); `-5.0` penalty for unbalanced pseudo-route-choices (`ratio > 1.45`). |
| `cartographic_and_safety_15` | **15** | Sculpted white mask (`+5` vs `+1`), clear controls (`+3`), map-edge margin (`+4`, `-2` per edge warning), anti-templated direction diversity (`+3`), minus `2.0` per off-road `inaccessible_refreshment_count` (`713`/`12.2` on rocks/pits instead of road junctions/houses/arenas). |

**Grading Tiers**: `master` (`>= 85.0`) · `championship` (`75.0–84.9`) · `passing` (`60.0–74.9`) · `needs_work` (`< 60.0`, or any hard failure).

### Automated Regression Suite (`evals/run_evals.py`)
Executing `python evals/run_evals.py` verifies:
- **4 Ingestion Channels**: `.pdf`, `.omap --strict-omap` (`silent_drops == 0` + `symbol_coverage.md`), `.png` raster obstacle extraction, and `--base-pdf` hybrid `.omap` workflow.
- **5 End-to-End Pipelines**: Middle, Long (`--osim-area` + `.ppen` `<special-object kind="water">`), Sprint (`.omap`, `.png`, hybrid `.omap`), each reaching `validate_course.py` exit code `0`.
- **9 Negative Hard-Failure Traps + 3 Craft/Logistics Warning Suites**: Interior building collision, `< 35°` dog-leg, opposite-side Z-zigzag, non-adjacent circle piercing, dual-origin mismatch, out-of-mask control, out-of-mask water station, illegal `707` wall crossing, unresolved `TODO` text, plus non-breaking checks for `craft_metrics`, `early_finish_tease`/`macro_shuttle_swing`, and off-road `Inaccessible water station` warnings.

---

## 7. Repository Structure, Installation & CLI Quickstart

```text
orienteering-course-setter/
├── SKILL.md                    # Agent workflow, discipline matrix & anti-AI redlines
├── CHANGELOG.md                # Release history (v1.0.0 – v2.2.1)
├── THIRD_PARTY_NOTICES.md      # AGPLv3 dependency notice, trademark & IP disclaimers
├── LICENSE                     # MIT License
├── references/
│   ├── 01-anti-ai-redlines.md
│   ├── 02-isom-forest-middle.md
│   ├── 03-isom-forest-long.md
│   ├── 04-issprom-sprint.md
│   ├── 05-iof-overprint-and-cd.md
│   ├── 06-export-schemas.md
│   ├── 07-athlete-testing-and-terrain-craft.md
│   ├── 08-real-event-case-studies.md
│   ├── 09-iof-2024-control-descriptions-dictionary.md  # A-H dictionary, page index, hard rules
│   ├── 10-iof-2024-feature-recipes.md  # Map-symbol reverse lookup & designer-gap notes
│   ├── 11-iof-2024-visual-atlas.md     # Clean-room visual/pictogram index (no PDF extracts)
│   ├── 12-iof-2018-to-2024-migration.md
│   ├── 13-iof-official-source-register.md  # Official sources, version status, no session-token links
│   └── 14-overprint-geometry-audit.md      # Upper/Lower Purple, 709 line width/style audit
│   ├── iof-2024-cd-symbols.json # Machine-readable 2024 dictionary with 2018 aliases
│   └── diagrams/               # Original tactical SVG illustrations
├── scripts/
│   ├── parse_map.py            # .omap / .pdf / .png|.jpg parser & strict XML renderer
│   ├── validate_course.py      # Anti-AI hard redlines & craft_score_100 validator
│   ├── render_course.py        # Pure map, IOF 2024/2018 legacy event sheets & contact-sheet renderer
│   ├── export_formats.py       # Dual-origin / O-SIM JSON, .ppen, IOF XML 3.0 & HTML reviewer
│   ├── iof_symbols.py          # MIT geometric legacy control-description pictograms
│   ├── generate_demo_maps.py   # Original synthetic forest & campus test suite generator
│   ├── iof_cd_2024.py          # Dictionary loader, code normalization & column validator
│   └── lookup_iof_symbol.py    # CLI dictionary lookup by code, alias, name or map symbol
├── demos/                      # Synthetic .omap/.pdf/.png maps, demo courses & showcase PNGs
└── evals/                      # E2E & negative regression suite (run_evals.py)
```

### Installation & Dependencies
```bash
git clone https://github.com/cjh-blip/orienteering-course-setter.git ~/.agents/skills/orienteering-course-setter
pip install pymupdf pillow
```
*(Requires Python 3.10+, PyMuPDF, and Pillow; Node.js is optional for automated JS syntax verification of generated `course_reviewer.html`.)*

### Quickstart & Regression Verification
```bash
# Run full E2E + negative regression suite
python evals/run_evals.py

# Look up IOF 2024 control-description symbols like a dictionary
python scripts/lookup_iof_symbol.py --q cliff
python scripts/lookup_iof_symbol.py --q 417
python scripts/lookup_iof_symbol.py --code 11.15 --standard 2018

# Or process your own map (.omap / .pdf / .png)
python scripts/parse_map.py --input path/to/map.omap --out-dir ./work --strict-omap
python scripts/render_course.py --course my_course.json --base-pdf ./work/base_clean.pdf --out-dir ./out
python scripts/export_formats.py --course my_course.json --base-png ./work/base_clean.png --features ./work/features.json --out-dir ./out
python scripts/validate_course.py --course ./out/course_export.json --features ./work/features.json --ppen ./out/course.ppen --iof3 ./out/course_iof3.xml --html ./out/course_reviewer.html
```

---

## 8. Normative Standards & Authoritative References

1. **International Orienteering Federation (IOF)**, *Competition Rules for Foot Orienteering Events* (including Appendix 2: *Control Descriptions*, Appendix 6: *Competition Formats*, and Start Rules 22.9–22.10).
2. **International Orienteering Federation (IOF)**, *ISOM 2017-2: International Specification for Orienteering Maps* (2nd edition).
3. **International Orienteering Federation (IOF)**, *ISSprOM 2019-2: International Specification for Sprint Orienteering Maps* (2nd edition).
4. **International Orienteering Federation (IOF)**, *International Specification for Control Descriptions* (2018).
5. **International Orienteering Federation (IOF)**, *IOF Data Standard 3.0 (`CourseData` XML Schema)*.
6. **OpenOrienteering Mapper (OOM)**, *`.omap` XML Map Specification and Official `ISOM 2017-2` / `ISSprOM 2019-2` / `Course_Design` Symbol Sets*.
7. **Purple Pen (`.ppen`)**, Course Setting Exchange Schema and `symbols.xml` IOF 2018 Pictogram Definitions.
8. **World of O**, *Course of the Year* & *Route to Christmas* Archives (WOC 2021–2025, EOC 2026, JWOC 2021, World Cup 2023).
9. **National Federation Course-Setting Handbooks**: British Orienteering (*Course Planning Guidelines*), Orienteering Australia (ONSW / OACT), Orienteering New Zealand (ONZ), and Chinese Orienteering Association (COA) Competition Rules.

---

## 9. Intellectual Property, Trademarks & Third-Party Licenses

See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for the complete legal and licensing notice.

- **Clean-Room MIT Repository**: All source code, synthetic demo maps (`demos/`), tactical SVGs (`references/diagrams/`), and built-in analytical geometric glyphs (`scripts/iof_symbols.py`, `draw_713_refreshment` in `scripts/render_course.py`) are original clean-room implementations under the **MIT License** ([LICENSE](LICENSE)). **Zero** copyrighted competition maps, **zero** IOF PDF extracts, and **zero** GPLv3 OpenOrienteering Mapper or Purple Pen symbol-set files are bundled or redistributed.
- **Unbundled AGPLv3 Runtime Dependency (PyMuPDF)**: PDF parsing and rendering use `pymupdf` (`fitz`, powered by MuPDF), which is licensed separately under **GNU AGPLv3** (or a commercial Artifex license). Users install it independently and must comply with AGPLv3 terms (especially for networked/SaaS deployments).
- **Trademarks & Non-Affiliation**: This project is independent and **not affiliated with, endorsed by, or certified by** the International Orienteering Federation (`IOF`, `ISOM`, `ISSprOM`, `WOC`, `JWOC`, `EOC`), OpenOrienteering, Purple Pen, World of O, Jukola, IWGA (`The World Games`), O-SIM, or any cited national federation or event organizer.
- **User Base-Map Responsibility**: When running the CLI on external `.omap`, `.pdf`, `.png`/`.jpg`, or `--symbols-xml` inputs, users remain solely responsible for holding appropriate map copyrights or organizer permissions and complying with upstream licenses.

---

## License

Released under the **MIT License** — see [LICENSE](LICENSE). All bundled synthetic base maps, tactical SVG diagrams, and built-in analytical, original geometric control-description glyphs are 100% original.
