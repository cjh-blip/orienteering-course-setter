# Changelog

All notable changes to `orienteering-course-setter` are documented in this file.

## [2.2.0] - 2026-12-16

- Support standalone vehicle-accessible `708` water stations (`refreshment_points`) across `render_course.py`, `export_formats.py` (Purple Pen `<special-object kind="water">`, HTML reviewer toggle, dual-origin JSON), and `validate_course.py` (bounds/mask/obstacle checks).
- Add non-breaking `708` water-station logistics audit (`refreshment_station_count`, `inaccessible_refreshment_count`): warn when refreshments are placed on off-road micro-terrain (boulders, pits, knolls, cliffs, trees) instead of major road junctions, houses/buildings, bridges, or arena hubs.
- Update synthetic Forest Long demo to move its second water station from an off-road boulder to a track T-junction and add positive/negative/craft tests in `evals/run_evals.py`.

## [2.1.0] - 2026-12-16

- Enforce real event logistics reachability (`702` map-issue point on accessible roads/squares; `F` on open arena meadows).
- Add `validate_course.py` diagnostics for anti-finish-tease (`early_finish_tease_count`), anti-macro-shuttle flow (`macro_shuttle_swings`), and Middle control density (`17–22` controls, `<3` legs `>500 m`).
- Expand automated negative & craft regression checks in `evals/run_evals.py`.

## [2.0.0] - 2026-12-16

- Introduce Venue Soul Extraction and 5-zone terrain diagnosis (`references/07-athlete-testing-and-terrain-craft.md`).
- Add transparent 100-point `craft_metrics` rubric (`craft_score_100`, trail-control ratio, leg-length CV, consecutive straight-leg & route-choice balance checks) in `validate_course.py`.
- Add Forest / Sprint Relay (`Farsta` / `Phi`) forking design rules and real event case studies (`references/08-real-event-case-studies.md`).

## [1.2.2] - 2026-12-16

- Tighten anti-backtrack redlines: `35°` dog-leg hard floor, opposite-side Z-zigzag hard FAIL, and yo-yo backtrack warning.

## [1.2.1] - 2026-12-16

- Ban invented `709` out-of-bounds polygons by default; rely on native `410/411` dense vegetation, `520` olive, water, and building barriers.

## [1.2.0] - 2026-12-15

- Add pro course-setter compressed micro-terrain finale guidance and non-adjacent leg-piercing redline checks.
- Support O-SIM native center-origin 3D simulator JSON export (`--osim-area`, `--osim-group`, `--osim` validation).

## [1.1.1] - 2026-12-15

- Add multi-part `.omap` auto-selection (`--omap-part`), refined raster `520`/`521` obstacle thresholds, and `1:2,000` scale bar rendering.

## [1.1.0] - 2026-12-15

- Implement generic OOM XML renderer (`0` silent drops, `--strict-omap`, `symbol_coverage.md` audit, `--base-pdf` hybrid bypass).
- Render standalone 300 DPI strict `1:1` square-cell black-ink IOF 2018 control-description sheets (`control_descriptions.{pdf,png}`).

## [1.0.0] - 2026-12-15

- Initial release covering ISOM Forest Middle, ISOM Forest Long, and ISSprOM Sprint across `.omap`, vector `.pdf`, and raster channels, with Purple Pen `.ppen`, IOF XML 3.0, offline HTML reviewer, synthetic demos, and E2E evals.
