# Changelog

All notable changes to `orienteering-course-setter` are documented in this file.

## [2.4.1] - 2026-12-18

- **Official Source Register & Version Boundary**: Add `references/13-iof-official-source-register.md` to pin current versions (`ISOM 2017-2 Rev 6 Jan 2024`, `ISSprOM 2019-2 Rev 6 Jan 2024`, Control Descriptions 2024), legacy status (2018), and observation-only status (`ISInOM 2027`, `ISOM 2030`, `ISSprOM 2031`). Stable IOF/O-Map entry pages are recorded; expiring `listtoken` session links are deliberately excluded.
- **Overprint Geometry Audit**: Add `references/14-overprint-geometry-audit.md` documenting Upper/Lower Purple, `709` boundary width `0.25 -> 0.4 mm` from `2024-02-01`, line-style semantics, and break-line/break-circle de-noising requirements as audit items rather than unimplemented code claims.
- **Dictionary Provenance**: Add source metadata (`standard_version`, `source_page`, `source_url`, `accessed`, `review_status`) to `references/iof-2024-cd-symbols.json` without changing the 124 symbol entries.
- **Export Honesty**: State explicitly that locally valid `IOF XML 3.0` is an engineering implementation and does not prove IOF Eventor import compatibility.
## [2.4.0] - 2026-12-17

- **IOF 2024 Control-Description Dictionary**: Default control descriptions now follow IOF 2024, with a machine-readable 124-entry A-H dictionary (`references/iof-2024-cd-symbols.json`), full page-indexed reference (`references/09-iof-2024-control-descriptions-dictionary.md`), migration notes (`references/12-iof-2018-to-2024-migration.md`), and explicit legacy opt-in via `"iof_standard": "2018"`.
- **Dictionary-Style Lookup & Reverse Recipes**: Add `scripts/iof_cd_2024.py` and `scripts/lookup_iof_symbol.py` to resolve codes, aliases, English/Chinese names and base-map symbols (`201/202 -> 2.1`, `204/205 -> 2.4`, `417/418 -> 4.9`, etc.); add `references/10-iof-2024-feature-recipes.md` and `references/11-iof-2024-visual-atlas.md`, while keeping all official PDF graphics external to the repository.
- **Generator, Validator & Designer-Gap Coverage**: Documentation and scripts now preserve the 2024/2018 standard through render/export/validate, document the three O-SIM designer issues (insert control, black cliff feature selection, tree/boulder bearing edits), and mark unknown control codes visibly instead of silently drawing them.
- **704 Cap-Height Correction**: `render_course.py` converts printed digit cap height to PDF font size via `num_cap_mm / 0.718`, aligning actual digit heights with IOF 2024/ISSprOM (`4.0 mm`) and enlarged middle-distance maps (`5.0-5.5 mm`).

## [2.3.0] - 2026-12-16

- **Raster Prep, Zoomed Tiles & Side-by-Side Comparison Tools**:
  - Add `scripts/prep_raster_map.py` for scanned/published competition maps: measured north-line meter calibration (`--px-per-mm` / `--north-line-px`), exterior mask cleanup, conservative purple overprint Telea stripping (`--strip-overprint`), visual mask overlay preview (`inpaint_mask_preview.png`), and `inpainted_patches.json` blind-spot export for stripped `709` OOB areas.
  - Add `scripts/slice_tiles.py` (and `parse_map.py --emit-tiles`) to render zoomed overlapping fine-grid inspection tiles (`20 m` / `50 m` / `100 m`) for sub-5 m coordinate picking.
  - Add `scripts/compare_courses.py` to generate normalized side-by-side comparison PNGs between expert originals and newly set courses.
- **Renderer Fixes (`scripts/render_course.py`)**:
  - Embed system CJK fonts for non-ASCII `event_name` and CD titles so Chinese titles render cleanly without `...` fallback.
  - Make scale bar selection adaptive to `fit_scale` and drop alternate `k=1,3` tick labels when segment width `< 8.5 mm`, preventing `1:15,000` tick label overlap (`375`/`500m`).
  - Omit `"Hatch (709) = Out-of-Bounds"` legend note when `forbidden_709_polygons_nw` and `refreshment_points` are both empty.
- **Parser & Validator Craft Upgrades (`parse_map.py`, `validate_course.py`, `references/`)**:
  - Upgrade Channel C raster parser to scale-adaptive cell size (`4 m` for `<=1:12k`, `6 m` for `1:15k`) with mutually exclusive `dense_veg_410` detection, and replace linear raster scanning in `validate_course.py` with a spatial bucket grid index.
  - Add non-breaking `craft_metrics` diagnostics for repetitive feature overuse (`dominant_feature_code`, `dominant_feature_ratio > 0.30`), dense/choppy sprint spacing (`mean < 105 m`), missing block-crossing sprint legs (`< 260 m`), `taped_finish` chute sanity (`finish_leg_m`), fast semi-open Middle speed profile (`terrain_profile: "fast_semi_open"`), `dense_veg_410` controls, and `inpainted_patches` hits.
  - Document Long class volume tiers (`WOC M21E` vs `W21E`/national), late-race `arena_pass` spectator loops, and sandstone/karst `1.7` cleft & `2.1` cliff tactics.

## [2.2.1] - 2026-12-16

- Render ISOM 2017-2 symbol `713` (off-control refreshment point) accurately as the bare purple 3D oval-rim cup without outer circle or opaque white disc, matching official OOM / Purple Pen / WOC / NOC cartography.
- Fix built-in IOF 2018 `12.2` refreshment cup fallback glyph in `iof_symbols.py` and HTML reviewer cup renderer in `export_formats.py`.
- Distinguish IOF 2018 CD `2.5` (boulder field, 5 triangles) vs `2.6` (boulder cluster, 2 overlapping triangles) in `iof_symbols.py` and add `"2.6": "cluster"` O-SIM kind mapping in `export_formats.py`.
- Correct refreshment point symbol code references from `708` (OOB boundary) to `713` across scripts and documentation, keeping control-hosted water (`refreshment_ids`) strictly in CD column H (`12.2`).

## [2.2.0] - 2026-12-16

- Support standalone vehicle-accessible `713` water stations (`refreshment_points`) across `render_course.py`, `export_formats.py` (Purple Pen `<special-object kind="water">`, HTML reviewer toggle, dual-origin JSON), and `validate_course.py` (bounds/mask/obstacle checks).
- Add non-breaking `713` water-station logistics audit (`refreshment_station_count`, `inaccessible_refreshment_count`): warn when refreshments are placed on off-road micro-terrain (boulders, pits, knolls, cliffs, trees) instead of major road junctions, houses/buildings, bridges, or arena hubs.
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
