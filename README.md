# orienteering-course-setter

[English](README.md) | [简体中文](README.zh-CN.md)

Championship-grade orienteering course setting skill for AI coding agents — covering **ISOM Forest Middle (`1:10,000`)**, **ISOM Forest Long (`1:15,000` / `1:10,000`)**, **ISSprOM Urban / Campus Sprint (`1:4,000`)**, and **Forest / Sprint Relay (`Farsta / Phi` forking)**.

Built to break naive AI "TSP perimeter loop" defaults by enforcing real international course-setting principles: sculpted white-edge cutouts, `60°–100°` butterfly crossings, zero dog-legs or Z-zigzags, native terrain/obstacle route choices (zero invented `709` OOBs), vehicle-accessible event logistics (`702→707→701` starts & major-road/house `708` water stations), anti-finish-tease / anti-shuttle flow, `craft_metrics` 100-point rubric auditing, vector-snapped control placement, and zoomed visual contact-sheet verification.

---

## Showcase (100% Original Synthetic Demo Maps)

| Forest Middle (`1:10,000` ISOM) | Forest Long (`EOC Master` ISOM) | Campus Sprint (`1:4,000` ISSprOM) |
| :---: | :---: | :---: |
| ![Forest Middle](demos/showcase/forest_middle_event.png) | ![Forest Long](demos/showcase/forest_long_event.png) | ![Campus Sprint](demos/showcase/campus_sprint_event.png) |

---

## Key Capabilities

1. **Three Input Base-Map Channels (`scripts/parse_map.py`)**
   - **OpenOrienteering Mapper (`.omap`)**: Faithful generic OOM XML renderer (0 silent drops, `--strict-omap` audit + `symbol_coverage.md`), supporting CMYK Z-order priority, cubic Bezier sampling, courtyard hole rings (`even-odd`), `flags & 2` open/closed subpath fidelity, exact XML `dash_length`/`break_length` cycles, generic `start`/`end`/`mid`/`dash_symbol` placement (`mid_symbols_per_spot`, `rotatable`), `pattern type="2"` 2D point-lattice clipping, `text_symbol` CJK rendering, optional `--base-pdf` hybrid bypass, and semantic feature extraction (`521`, `520`, `411`, `301`, `512`, `522`, `532`, `515`, `518`, `513`, `519`, `417`).
   - **Vector PDF (`.pdf`)**: Exact scale-to-meter mapping + automatic extraction of water, olive green, dense forest, buildings, cliffs, and boulders.
   - **Raster PNG / JPG**: Grid-overlay wrapping + coarse obstacle cell clustering for collision checks.

2. **Two-Stage Human-in-the-Loop Gate (with Full-Auto Override)**
   - **Stage 1 (Venue Soul & Storyboard)**: Parses the map, renders `base_grid.png`, runs Venue Soul Extraction & 5-zone terrain diagnosis (`references/07-athlete-testing-and-terrain-craft.md`), and proposes an organic white-edge mask, native obstacle splitters (default `0` added `709`), and chapter flow for the lead course setter to approve.
   - **Stage 2 (Precision Snap → Craft Audit → 4-Piece Delivery)**: Snaps controls to extracted features, runs `validate_course.py` hard redlines plus `craft_metrics` (`craft_score_100`, trail-control ratio, leg-length CV, straight-leg / finish-tease / shuttle / water-station logistics checks), renders zoomed per-control & `708` contact sheets (`55×55 m` sprint / `130×130 m` forest) for drift inspection, and exports all deliverables.

3. **Complete 4-Piece Championship Output Suite (`scripts/render_course.py`, `scripts/export_formats.py`)**
   - **Competition Maps**: Pure sculpted white-edge course map (`pure_course_map.{pdf,png}`), full landscape event sheet with strict `1:1` square-cell IOF 2018 graphical control descriptions (`event_sheet.{pdf,png}`), standalone 300 DPI control-description sheet (`control_descriptions.{pdf,png}`), and zoomed verification grid (`verify_contact_sheet.png`).
   - **Interactive Offline HTML Reviewer (`course_reviewer.html`)**: White-edge toggle, multi-`709` OOB overlay, standalone `708` water-station layer (`refreshment_points`), A/B/C route-choice comparison, and live dual-origin coordinate HUD.
   - **Dual-Origin & 3D Simulator JSON (`course_export.json`, optional `course_osim.json`)**: Maintains strict `y_m + y_m_from_north == map_height_m` conservation across controls and standalone `refreshment_points`, with optional `--osim-area` center-origin JSON export for 3D orienteering simulators.
   - **Standard Exchange Formats**: **Purple Pen (`.ppen`)** with `<special-object kind="out-of-bounds">` & `<special-object kind="water">` + **IOF XML 3.0 (`CourseData`)**.

---

## Repository Structure

```text
orienteering-course-setter/
├── SKILL.md                    # Core agent workflow, discipline matrix & anti-AI redlines
├── references/
│   ├── 01-anti-ai-redlines.md
│   ├── 02-isom-forest-middle.md
│   ├── 03-isom-forest-long.md
│   ├── 04-issprom-sprint.md
│   ├── 05-iof-overprint-and-cd.md
│   ├── 06-export-schemas.md
│   ├── 07-athlete-testing-and-terrain-craft.md
│   ├── 08-real-event-case-studies.md
│   └── diagrams/               # Tactical SVG illustrations
├── scripts/
│   ├── parse_map.py            # .omap / .pdf / .png|.jpg parser
│   ├── validate_course.py      # Anti-AI hard redlines & craft_metrics validator
│   ├── render_course.py        # Pure map, IOF 2018 event sheet & contact sheet renderer
│   ├── export_formats.py       # JSON / .ppen / IOF XML 3.0 / HTML reviewer exporter
│   ├── iof_symbols.py          # MIT geometric IOF 2018 control-description glyphs
│   └── generate_demo_maps.py   # Original synthetic forest & campus test generator
├── demos/                      # Synthetic test maps & showcase renders
└── evals/                      # E2E & negative regression suite (run_evals.py)
```

---

## Installation & Quickstart

### Install as an Agent Skill
Copy this directory into your agent's skill folder (e.g. `~/.agents/skills/orienteering-course-setter/`), or install via:
```bash
git clone https://github.com/cjh-blip/orienteering-course-setter.git ~/.agents/skills/orienteering-course-setter
```

### Dependencies
```bash
pip install pymupdf pillow
```
*(Optional: Node.js for automated JS syntax checking of generated HTML reviewers.)*

### Run CLI Pipeline Manually / Verify Evals
```bash
# Run full E2E + negative regression suite on synthetic fixtures
python evals/run_evals.py

# Or process your own map
python scripts/parse_map.py --input path/to/map.omap --out-dir ./work
python scripts/render_course.py --course my_course.json --base-pdf ./work/base_clean.pdf --out-dir ./out
python scripts/export_formats.py --course my_course.json --base-png ./work/base_clean.png --features ./work/features.json --out-dir ./out
python scripts/validate_course.py --course ./out/course_export.json --features ./work/features.json --ppen ./out/course.ppen --iof3 ./out/course_iof3.xml --html ./out/course_reviewer.html
```

---

## License

MIT License — see [LICENSE](LICENSE). All included demo maps, SVG tactical diagrams, and built-in IOF 2018 geometric pictograms are 100% original.
