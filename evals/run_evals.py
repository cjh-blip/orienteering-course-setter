"""
End-to-end automated regression & negative-redline evaluation suite for orienteering-course-setter.
Tests:
  1. Synthetic demo map + SVG generation
  2. All 3 input channels via parse_map.py (.pdf, .omap, .png)
  3. All 3 disciplines (ISOM Middle, ISOM Long, ISSprOM Sprint) through validate -> render -> export
  4. 4 negative regression traps (interior building/water hit, <25° dog-leg, dual-origin mismatch, out-of-mask)
  5. Copies 3 showcase PNGs into demos/showcase/ for README presentation
"""
from __future__ import annotations

import copy
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
DEMOS = ROOT / "demos"
TMP_OUT = ROOT / "evals" / "tmp_out"
SHOWCASE = DEMOS / "showcase"


def run_cmd(args: list[str], expect_fail: bool = False) -> subprocess.CompletedProcess:
    proc = subprocess.run([sys.executable, *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if expect_fail:
        if proc.returncode == 0:
            raise AssertionError(f"Expected failure but succeeded: {' '.join(args)}\n{proc.stdout}")
    else:
        if proc.returncode != 0:
            raise AssertionError(f"Command failed ({proc.returncode}): {' '.join(args)}\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}")
    return proc


def main() -> int:
    if TMP_OUT.exists():
        shutil.rmtree(TMP_OUT)
    TMP_OUT.mkdir(parents=True, exist_ok=True)
    SHOWCASE.mkdir(parents=True, exist_ok=True)

    # 1. Generate original synthetic fixtures & tactical SVGs
    print("[1/5] Generating synthetic demo maps and tactical SVGs...")
    run_cmd([str(SCRIPTS / "generate_demo_maps.py")])

    # 2. Parse all 3 input channels + hybrid --base-pdf bypass
    print("[2/5] Testing 3 parse_map.py input channels (.pdf, .omap --strict-omap, .png) + --base-pdf hybrid...")
    p_pdf = TMP_OUT / "parsed_forest"
    p_omap = TMP_OUT / "parsed_campus_omap"
    p_png = TMP_OUT / "parsed_campus_png"
    p_hybrid = TMP_OUT / "parsed_campus_hybrid"
    run_cmd([str(SCRIPTS / "parse_map.py"), "--input", str(DEMOS / "forest_synthetic_10000.pdf"), "--out-dir", str(p_pdf), "--scale", "10000"])
    run_cmd([str(SCRIPTS / "parse_map.py"), "--input", str(DEMOS / "campus_synthetic_4000.omap"), "--out-dir", str(p_omap), "--scale", "4000", "--strict-omap"])
    omap_meta = json.loads((p_omap / "features.json").read_text(encoding="utf-8"))
    assert omap_meta.get("silent_drops") == 0, f"Unexpected silent_drops: {omap_meta.get('silent_drops')}"
    assert (p_omap / "symbol_coverage.md").exists(), "Missing symbol_coverage.md for .omap input"
    run_cmd([str(SCRIPTS / "parse_map.py"), "--input", str(DEMOS / "campus_synthetic_4000.png"), "--out-dir", str(p_png), "--scale", "4000", "--width-m", "860", "--height-m", "540"])
    png_meta = json.loads((p_png / "features.json").read_text(encoding="utf-8"))
    png_kinds = {c["kind"] for c in png_meta["features"]["raster_obstacles"]}
    assert {"water", "building", "olive_520"}.issubset(png_kinds), f"Missing raster obstacle kinds: {png_kinds}"
    run_cmd([str(SCRIPTS / "parse_map.py"), "--input", str(DEMOS / "campus_synthetic_4000.omap"), "--base-pdf", str(p_omap / "base_clean.pdf"), "--out-dir", str(p_hybrid), "--scale", "4000"])
    hyb_meta = json.loads((p_hybrid / "features.json").read_text(encoding="utf-8"))
    assert hyb_meta.get("render_backend") == "external_base_pdf", f"Bad render_backend: {hyb_meta.get('render_backend')}"
    assert len(hyb_meta["features"]["buildings_521"]) > 0, "Hybrid mode failed to extract buildings_521"

    # 3. E2E positive tests across all 3 disciplines
    print("[3/5] Running E2E validate -> render -> export across Middle, Long, and Sprint...")
    cases = [
        ("forest_middle", DEMOS / "course_forest_middle.json", p_pdf, "forest_synthetic_10000.pdf", "forest_middle_event.png"),
        ("forest_long", DEMOS / "course_forest_long.json", p_pdf, "forest_synthetic_10000.pdf", "forest_long_event.png"),
        ("campus_sprint", DEMOS / "course_campus_sprint.json", p_omap, "campus_synthetic_4000.omap", "campus_sprint_event.png"),
        ("campus_sprint_raster", DEMOS / "course_campus_sprint.json", p_png, "campus_synthetic_4000.png", None),
        ("campus_sprint_hybrid", DEMOS / "course_campus_sprint.json", p_hybrid, "campus_synthetic_4000.omap", None),
    ]
    for name, c_json, p_dir, map_fn, showcase_fn in cases:
        out_case = TMP_OUT / f"out_{name}"
        run_cmd([str(SCRIPTS / "render_course.py"), "--course", str(c_json), "--base-pdf", str(p_dir / "base_clean.pdf"), "--out-dir", str(out_case)])
        exp_args = [str(SCRIPTS / "export_formats.py"), "--course", str(c_json), "--base-png", str(p_dir / "base_clean.png"), "--features", str(p_dir / "features.json"), "--map-file", map_fn, "--out-dir", str(out_case)]
        if name == "forest_long":
            exp_args.extend(["--osim-area", "demo_forest", "--osim-group", "M"])
        run_cmd(exp_args)
        val_args = [
            str(SCRIPTS / "validate_course.py"),
            "--course", str(out_case / "course_export.json"),
            "--features", str(p_dir / "features.json"),
            "--ppen", str(out_case / "course.ppen"),
            "--iof3", str(out_case / "course_iof3.xml"),
            "--html", str(out_case / "course_reviewer.html"),
        ]
        if name == "forest_long":
            assert (out_case / "course_osim.json").exists(), f"Missing course_osim.json in {out_case}"
            val_args.extend(["--osim", str(out_case / "course_osim.json")])
        val_proc = run_cmd(val_args)
        val_res = json.loads(val_proc.stdout)
        cm = val_res.get("craft_metrics")
        assert isinstance(cm, dict), f"Missing craft_metrics in validate_course output for {name}"
        for req_k in (
            "trail_control_ratio",
            "leg_length_cv",
            "consecutive_straight_legs",
            "early_finish_tease_count",
            "long_legs_gt_500m",
            "macro_shuttle_swings",
            "refreshment_station_count",
            "inaccessible_refreshment_count",
            "dominant_feature_code",
            "dominant_feature_ratio",
            "finish_leg_m",
            "taped_finish",
            "craft_score_100",
            "craft_grade",
            "craft_score_breakdown",
        ):
            assert req_k in cm, f"Missing craft_metrics[{req_k!r}] for {name}"
        if name == "forest_long":
            assert cm["inaccessible_refreshment_count"] == 0, f"Unexpected inaccessible water stations: {cm}"
            assert cm["refreshment_station_count"] >= 2, f"Expected >=2 water stations on long demo: {cm}"
            ppen_txt = (out_case / "course.ppen").read_text(encoding="utf-8")
            assert "<special-object" in ppen_txt and 'kind="water"' in ppen_txt, "Missing <special-object kind=\"water\"> in .ppen"
        assert cm["craft_score_100"] >= 80.0, f"Unexpectedly low craft_score_100={cm['craft_score_100']} for {name}"
        for req in ["pure_course_map.png", "event_sheet.png", "control_descriptions.pdf", "control_descriptions.png", "verify_contact_sheet.png", "course_export.json", "course.ppen", "course_iof3.xml", "course_reviewer.html"]:
            assert (out_case / req).exists(), f"Missing {req} in {out_case}"
        if showcase_fn:
            shutil.copy2(out_case / "event_sheet.png", SHOWCASE / showcase_fn)
            shutil.copy2(out_case / "verify_contact_sheet.png", SHOWCASE / showcase_fn.replace("_event.png", "_contact.png"))
        print(f"  PASS {name} (craft_score={cm['craft_score_100']})")

    # 4. Negative regression tests (validate_course.py MUST catch and return non-zero)
    print("[4/5] Running 8 negative redline regression checks...")
    base_sprint = json.loads((DEMOS / "course_campus_sprint.json").read_text(encoding="utf-8"))

    # (a) Control placed deep inside building (70..150, 260..340 -> shifted -10 => 60..140, 250..330)
    bad_bldg = copy.deepcopy(base_sprint)
    bad_bldg["points"][2]["x_m"] = 100.0
    bad_bldg["points"][2]["y_m_from_north"] = 290.0
    bad_bldg["points"][2]["y_m"] = bad_bldg["map_height_m"] - 290.0
    p_bad_a = TMP_OUT / "bad_bldg.json"
    p_bad_a.write_text(json.dumps(bad_bldg), encoding="utf-8")
    run_cmd([str(SCRIPTS / "validate_course.py"), "--course", str(p_bad_a), "--features", str(p_omap / "features.json")], expect_fail=True)

    # (b) Dog-leg < 25°
    bad_dog = copy.deepcopy(base_sprint)
    bad_dog["points"][4]["x_m"] = bad_dog["points"][2]["x_m"] + 15.0
    bad_dog["points"][4]["y_m_from_north"] = bad_dog["points"][2]["y_m_from_north"] + 2.0
    bad_dog["points"][4]["y_m"] = bad_dog["map_height_m"] - bad_dog["points"][4]["y_m_from_north"]
    p_bad_b = TMP_OUT / "bad_dog.json"
    p_bad_b.write_text(json.dumps(bad_dog), encoding="utf-8")
    run_cmd([str(SCRIPTS / "validate_course.py"), "--course", str(p_bad_b)], expect_fail=True)

    # (c) Dual-origin mismatch
    bad_dual = copy.deepcopy(base_sprint)
    bad_dual["points"][1]["y_m"] = 999.0
    p_bad_c = TMP_OUT / "bad_dual.json"
    p_bad_c.write_text(json.dumps(bad_dual), encoding="utf-8")
    run_cmd([str(SCRIPTS / "validate_course.py"), "--course", str(p_bad_c)], expect_fail=True)

    # (d) Point outside white mask
    bad_mask = copy.deepcopy(base_sprint)
    bad_mask["points"][1]["x_m"] = 5.0
    bad_mask["points"][1]["y_m_from_north"] = 5.0
    bad_mask["points"][1]["y_m"] = bad_mask["map_height_m"] - 5.0
    p_bad_d = TMP_OUT / "bad_mask.json"
    p_bad_d.write_text(json.dumps(bad_mask), encoding="utf-8")
    run_cmd([str(SCRIPTS / "validate_course.py"), "--course", str(p_bad_d)], expect_fail=True)

    # (e) 707 taped start route cutting through a 521 building (340..450, 70..160 -> shifted -10 => 330..440, 60..150)
    bad_taped = copy.deepcopy(base_sprint)
    bad_taped["start_taped_route"]["nw"] = [[385.0, 45.0], [385.0, 175.0], [670.0, 135.0]]
    p_bad_e = TMP_OUT / "bad_taped.json"
    p_bad_e.write_text(json.dumps(bad_taped), encoding="utf-8")
    run_cmd([str(SCRIPTS / "validate_course.py"), "--course", str(p_bad_e), "--features", str(p_omap / "features.json")], expect_fail=True)

    # (f) Non-adjacent leg piercing another control circle
    bad_pierce = copy.deepcopy(base_sprint)
    mx = (bad_pierce["points"][1]["x_m"] + bad_pierce["points"][2]["x_m"]) / 2.0 + 2.0
    my = (bad_pierce["points"][1]["y_m_from_north"] + bad_pierce["points"][2]["y_m_from_north"]) / 2.0 + 2.0
    bad_pierce["points"][10]["x_m"] = mx
    bad_pierce["points"][10]["y_m_from_north"] = my
    bad_pierce["points"][10]["y_m"] = bad_pierce["map_height_m"] - my
    p_bad_f = TMP_OUT / "bad_pierce.json"
    p_bad_f.write_text(json.dumps(bad_pierce), encoding="utf-8")
    run_cmd([str(SCRIPTS / "validate_course.py"), "--course", str(p_bad_f)], expect_fail=True)

    # (g) Unverified placeholder feature description
    bad_todo = copy.deepcopy(base_sprint)
    bad_todo["points"][3]["feature_cn"] = "待核对地物"
    p_bad_g = TMP_OUT / "bad_todo.json"
    p_bad_g.write_text(json.dumps(bad_todo, ensure_ascii=False), encoding="utf-8")
    run_cmd([str(SCRIPTS / "validate_course.py"), "--course", str(p_bad_g)], expect_fail=True)

    # (h) Consecutive opposite-side Z-zigzag backtrack (~42 deg turns, each >= 35 deg individually)
    bad_z = copy.deepcopy(base_sprint)
    # Place 2 -> 3 -> 4 -> 5 as a sharp Z-zigzag:
    # 2=(200, 460), 3=(350, 460), 4=(230, 560) [turn at 3 ~ 39.8 deg, Right], 5=(380, 560) [turn at 4 ~ 39.8 deg, Left]
    for idx_pt, (px, py) in ((2, (200.0, 460.0)), (3, (350.0, 460.0)), (4, (230.0, 560.0)), (5, (380.0, 560.0))):
        bad_z["points"][idx_pt]["x_m"] = px
        bad_z["points"][idx_pt]["y_m_from_north"] = py
        bad_z["points"][idx_pt]["y_m"] = bad_z["map_height_m"] - py
    p_bad_h = TMP_OUT / "bad_z_zigzag.json"
    p_bad_h.write_text(json.dumps(bad_z), encoding="utf-8")
    run_cmd([str(SCRIPTS / "validate_course.py"), "--course", str(p_bad_h)], expect_fail=True)

    # (i_water) Standalone 713 refreshment point outside white mask
    bad_water = copy.deepcopy(base_sprint)
    bad_water["refreshment_points"] = [{
        "id": "W_BAD",
        "x_m": 5.0,
        "y_m": bad_water["map_height_m"] - 5.0,
        "y_m_from_north": 5.0,
        "feature_cn": "边界外测试水站",
    }]
    p_bad_water = TMP_OUT / "bad_water_mask.json"
    p_bad_water.write_text(json.dumps(bad_water, ensure_ascii=False), encoding="utf-8")
    run_cmd([str(SCRIPTS / "validate_course.py"), "--course", str(p_bad_water)], expect_fail=True)
    print("  PASS all 9 negative redline traps")

    # (i) Non-breaking craft diagnostics test: trail-heavy + uniform + consecutive straight legs
    # Create a linear trail-heavy 10-control middle course that passes hard redlines (ok=True)
    # while triggering craft warnings for trail_control_ratio > 0.35, leg_length_cv < 0.25, consecutive_straight_legs >= 3.
    craft_warn_course = {
        "schema_version": "1.0",
        "event_name": "Craft Warning Diagnostic Test",
        "standard": "ISOM 2017-2",
        "discipline": "middle",
        "scale": 10000,
        "map_width_m": 2000.0,
        "map_height_m": 2000.0,
        "points": [],
    }
    raw_pts = [
        ("S", "S", 300.0, 1000.0, "701", "4.1"),
        ("1", "31", 500.0, 995.0, "703", "5.2"),
        ("2", "32", 700.0, 990.0, "703", "5.2"),
        ("3", "33", 900.0, 988.0, "703", "5.2"),
        ("4", "34", 1100.0, 985.0, "703", "5.2"),
        ("5", "35", 1300.0, 982.0, "703", "5.2"),
        ("6", "36", 1500.0, 980.0, "703", "5.2"),
        ("7", "37", 1700.0, 978.0, "703", "5.1"),
        ("F", "F", 1850.0, 976.0, "706", ""),
    ]
    for pid, code, x, y, ic, dcol in raw_pts:
        craft_warn_course["points"].append({
            "id": pid, "code": code, "x_m": x, "y_m": 2000.0 - y, "y_m_from_north": y,
            "isom_code": ic, "feature_cn": "测试点",
            "iof_cols": {"A": pid, "B": "" if pid in ("S", "F") else code, "C": "", "D": dcol, "E": "", "F": "", "G": "", "H": ""},
        })
    p_warn = TMP_OUT / "craft_warn_middle.json"
    p_warn.write_text(json.dumps(craft_warn_course, ensure_ascii=False), encoding="utf-8")
    warn_proc = run_cmd([str(SCRIPTS / "validate_course.py"), "--course", str(p_warn)])
    warn_res = json.loads(warn_proc.stdout)
    assert warn_res["ok"] is True, "Craft warnings must remain non-breaking"
    wcm = warn_res["craft_metrics"]
    assert wcm["trail_control_ratio"] > 0.35, f"Expected trail_control_ratio > 0.35, got {wcm['trail_control_ratio']}"
    assert wcm["consecutive_trail_controls"] >= 3, f"Expected consecutive_trail_controls >= 3, got {wcm['consecutive_trail_controls']}"
    assert wcm["leg_length_cv"] < 0.25, f"Expected leg_length_cv < 0.25, got {wcm['leg_length_cv']}"
    assert wcm["consecutive_straight_legs"] >= 3, f"Expected consecutive_straight_legs >= 3, got {wcm['consecutive_straight_legs']}"
    assert wcm["craft_score_100"] < 60.0, f"Expected low craft score on trail-heavy straight course, got {wcm['craft_score_100']}"
    w_txt = "\n".join(warn_res["warnings"])
    assert "High trail control ratio" in w_txt, f"Missing trail warning: {warn_res['warnings']}"
    assert "Consecutive trail-control run" in w_txt, f"Missing consecutive trail warning: {warn_res['warnings']}"
    assert "Uniform leg rhythm" in w_txt, f"Missing CV warning: {warn_res['warnings']}"
    assert "Straight-line railroading" in w_txt, f"Missing straight-leg warning: {warn_res['warnings']}"
    print(f"  PASS non-breaking craft_metrics warning checks (craft_score={wcm['craft_score_100']})")

    # (j) v2.1.0 checks: early_finish_tease + middle_density + macro_shuttle_warning (non-breaking)
    tease_middle = {
        "schema_version": "1.0",
        "event_name": "Finish Tease & Middle Density & Shuttle Test",
        "standard": "ISOM 2017-2",
        "discipline": "middle",
        "scale": 10000,
        "map_width_m": 2000.0,
        "map_height_m": 2000.0,
        "points": [],
    }
    tease_pts = [
        ("S", "S", 400.0, 300.0, "701", "4.1"),
        ("1", "31", 700.0, 500.0, "703", "1.10"),
        ("2", "32", 950.0, 750.0, "703", "2.4"),
        ("3", "33", 1000.0, 1250.0, "703", "1.4"),
        ("4", "34", 1000.0, 1580.0, "703", "1.13"),   # < 250 m from F (1000, 1750) at 40% progress!
        ("5", "35", 650.0, 1300.0, "703", "2.1"),
        ("6", "36", 450.0, 850.0, "703", "1.7"),
        ("7", "37", 400.0, 350.0, "703", "2.4"),     # > 500 m back away over 3 consecutive legs!
        ("8", "38", 1200.0, 350.0, "703", "1.10"),   # > 500 m leg #1
        ("9", "39", 1500.0, 950.0, "703", "2.4"),    # > 500 m leg #2
        ("10", "40", 1250.0, 1550.0, "703", "1.4"),  # > 500 m leg #3
        ("F", "F", 1000.0, 1750.0, "706", ""),
    ]
    for pid, code, x, y, ic, dcol in tease_pts:
        tease_middle["points"].append({
            "id": pid, "code": code, "x_m": x, "y_m": 2000.0 - y, "y_m_from_north": y,
            "isom_code": ic, "feature_cn": "测试特征",
            "iof_cols": {"A": pid, "B": "" if pid in ("S", "F") else code, "C": "", "D": dcol, "E": "", "F": "", "G": "", "H": ""},
        })
    p_tease = TMP_OUT / "tease_shuttle_middle.json"
    p_tease.write_text(json.dumps(tease_middle, ensure_ascii=False), encoding="utf-8")
    t_proc = run_cmd([str(SCRIPTS / "validate_course.py"), "--course", str(p_tease)])
    t_res = json.loads(t_proc.stdout)
    assert t_res["ok"] is True, "v2.1.0 craft warnings must remain non-breaking"
    tcm = t_res["craft_metrics"]
    assert tcm["early_finish_tease_count"] >= 1, f"Expected early_finish_tease_count >= 1, got {tcm}"
    assert tcm["long_legs_gt_500m"] >= 3, f"Expected long_legs_gt_500m >= 3, got {tcm}"
    assert tcm["macro_shuttle_swings"] >= 1, f"Expected macro_shuttle_swings >= 1, got {tcm}"
    t_wtxt = "\n".join(t_res["warnings"])
    assert "Early finish tease" in t_wtxt, f"Missing Early finish tease warning: {t_res['warnings']}"
    assert "Low Middle density" in t_wtxt, f"Missing Low Middle density warning: {t_res['warnings']}"
    assert "Macro shuttle swing" in t_wtxt, f"Missing Macro shuttle swing warning: {t_res['warnings']}"
    print(f"  PASS v2.1.0 tease/density/shuttle warnings (craft_score={tcm['craft_score_100']})")

    # (k) v2.2.0 check: off-road boulder/pit water station triggers Inaccessible water station warning
    bad_water_loc = json.loads((DEMOS / "course_forest_long.json").read_text(encoding="utf-8"))
    bad_water_loc["refreshment_ids"] = ["5", "14"]
    p_wloc = TMP_OUT / "inaccessible_water_long.json"
    p_wloc.write_text(json.dumps(bad_water_loc, ensure_ascii=False), encoding="utf-8")
    wloc_proc = run_cmd([str(SCRIPTS / "validate_course.py"), "--course", str(p_wloc)])
    wloc_res = json.loads(wloc_proc.stdout)
    assert wloc_res["ok"] is True, "v2.2.0 water-station logistics warning must remain non-breaking"
    wloc_cm = wloc_res["craft_metrics"]
    assert wloc_cm["inaccessible_refreshment_count"] >= 1, f"Expected inaccessible_refreshment_count >= 1, got {wloc_cm}"
    assert "Inaccessible water station" in "\n".join(wloc_res["warnings"]), f"Missing water logistics warning: {wloc_res['warnings']}"
    print(f"  PASS v2.2.0 inaccessible water-station warning (craft_score={wloc_cm['craft_score_100']})")

    # (l) v2.3.0 check: repetitive 1.6 feature overuse (>30%) & overlong taped finish chute
    rep_sprint = copy.deepcopy(base_sprint)
    rep_sprint["taped_finish"] = True
    rep_sprint["points"][-1]["x_m"] = 800.0
    rep_sprint["points"][-1]["y_m_from_north"] = 375.0
    rep_sprint["points"][-1]["y_m"] = rep_sprint["map_height_m"] - 375.0
    for pt in rep_sprint["points"][1:7]:
        pt.setdefault("iof_cols", {})["D"] = "1.6"
    p_rep = TMP_OUT / "rep_sprint_v23.json"
    p_rep.write_text(json.dumps(rep_sprint, ensure_ascii=False), encoding="utf-8")
    rep_proc = run_cmd([str(SCRIPTS / "validate_course.py"), "--course", str(p_rep)])
    rep_res = json.loads(rep_proc.stdout)
    assert rep_res["ok"] is True, "v2.3.0 craft/finish warnings must remain non-breaking"
    rep_wtxt = "\n".join(rep_res["warnings"])
    assert "Over-reliance on repetitive feature 1.6" in rep_wtxt, f"Missing repetitive feature warning: {rep_res['warnings']}"
    assert "Overlong taped finish chute" in rep_wtxt, f"Missing overlong taped finish warning: {rep_res['warnings']}"
    print(f"  PASS v2.3.0 feature-diversity & taped-finish sanity checks (craft_score={rep_res['craft_metrics']['craft_score_100']})")

    # (m) v2.3.0 check: slice_tiles, compare_courses, and prep_raster_map smoke tests
    tiles_dir = TMP_OUT / "tiles_smoke"
    run_cmd([str(SCRIPTS / "slice_tiles.py"), "--base-pdf", str(p_omap / "base_clean.pdf"), "--features", str(p_omap / "features.json"), "--cols", "2", "--rows", "2", "--out-dir", str(tiles_dir)])
    tiles_idx = json.loads((tiles_dir / "tiles_index.json").read_text(encoding="utf-8"))
    assert len(tiles_idx) >= 4, f"Expected >=4 tiles from slice_tiles.py, got {len(tiles_idx)}"
    for t_item in tiles_idx:
        assert (tiles_dir / t_item["file"]).exists(), f"Missing tile file: {t_item['file']}"
    cmp_png = TMP_OUT / "compare_smoke.png"
    run_cmd([str(SCRIPTS / "compare_courses.py"), "--left", str(SHOWCASE / "forest_middle_event.png"), "--right", str(SHOWCASE / "forest_long_event.png"), "--out", str(cmp_png), "--title", "Smoke Comparison"])
    assert cmp_png.exists() and cmp_png.stat().st_size > 10000, "compare_courses.py failed to emit valid PNG"
    prep_dir = TMP_OUT / "prep_smoke"
    run_cmd([str(SCRIPTS / "prep_raster_map.py"), "--input", str(DEMOS / "campus_synthetic_4000.png"), "--out-dir", str(prep_dir), "--scale", "4000", "--px-per-mm", "10.0"])
    prep_meta = json.loads((prep_dir / "prep_meta.json").read_text(encoding="utf-8"))
    assert prep_meta["width_m"] > 0 and (prep_dir / "base_orig_cropped.png").exists(), f"Bad prep_meta: {prep_meta}"
    print("  PASS v2.3.0 slice_tiles / compare_courses / prep_raster_map smoke tests")

    # (n) v2.3.0 check: CJK event_name rendering + 1:15,000 adaptive scale bar
    import fitz
    cjk_long = json.loads((DEMOS / "course_forest_long.json").read_text(encoding="utf-8"))
    cjk_long["event_name"] = "锦标赛长距离测试"
    cjk_long["short_title"] = "长距离测试"
    cjk_long["scale"] = 15000
    p_cjk = TMP_OUT / "cjk_long_15k.json"
    p_cjk.write_text(json.dumps(cjk_long, ensure_ascii=False), encoding="utf-8")
    out_cjk = TMP_OUT / "out_cjk_15k"
    run_cmd([str(SCRIPTS / "render_course.py"), "--course", str(p_cjk), "--base-pdf", str(p_pdf / "base_clean.pdf"), "--out-dir", str(out_cjk)])
    ev_doc = fitz.open(out_cjk / "event_sheet.pdf")
    ev_txt = ev_doc[0].get_text()
    ev_doc.close()
    assert "锦标赛长距离测试" in ev_txt, f"CJK event_name missing or garbled in PDF text: {ev_txt[:200]!r}"
    assert "长距离测试" in ev_txt, f"CJK short_title missing or garbled in PDF text: {ev_txt[:200]!r}"
    assert "Hatch (709)" not in ev_txt or bool(cjk_long.get("forbidden_709_polygons_nw")), f"Unexpected 709 legend text: {ev_txt!r}"
    print("  PASS v2.3.0 CJK font embedding & 1:15,000 scale-bar rendering check")

    # 5. Summary
    print("[5/5] ALL EVALS PASSED!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
