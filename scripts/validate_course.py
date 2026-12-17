"""
Hard-redline course validator across ISOM (Middle/Long) and ISSprOM (Sprint).

Checks:
1. Dual-origin coordinate conservation (SW y_m + NW y_m_from_north == map_height_m)
2. White-edge mask containment for all controls & route-choice waypoints
3. Impassable polygon & raster obstacle collisions (buildings, 520 olive, 411 veg, water, 709 OOB)
4. Dog-leg prohibition (min interior turn angle >= 35.0 deg, Z-zigzag fail, yo-yo warning) & crossing quality
5. Optional XML (.ppen / IOF XML 3.0) well-formedness & HTML <script> node --check
"""
from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from typing import Any

try:
    from iof_cd_2024 import validate_cd_cols
except ImportError:  # pragma: no cover - validator may be copied without scripts dir on PYTHONPATH
    validate_cd_cols = None


def _build_raster_grid(robs: list[dict[str, Any]], bucket_m: float = 10.0) -> dict[tuple[int, int], list[dict[str, Any]]]:
    grid: dict[tuple[int, int], list[dict[str, Any]]] = {}
    for c in robs:
        bx = int(math.floor(float(c["x"]) / bucket_m))
        by = int(math.floor(float(c["y"]) / bucket_m))
        grid.setdefault((bx, by), []).append(c)
    return grid


def _query_raster_near(
    grid: dict[tuple[int, int], list[dict[str, Any]]],
    px: float,
    py: float,
    radius_m: float,
    bucket_m: float = 10.0,
) -> list[dict[str, Any]]:
    if not grid:
        return []
    span = int(math.ceil(radius_m / bucket_m))
    bx = int(math.floor(px / bucket_m))
    by = int(math.floor(py / bucket_m))
    out: list[dict[str, Any]] = []
    for ix in range(bx - span, bx + span + 1):
        for iy in range(by - span, by + span + 1):
            for c in grid.get((ix, iy), ()):
                if math.hypot(float(c["x"]) - px, float(c["y"]) - py) <= radius_m:
                    out.append(c)
    return out


def _is_raster_cluster(cells: list[dict[str, Any]], px: float, py: float, sep_m: float = 1.5) -> bool:
    if not cells:
        return False
    return len(cells) >= 5 or (
        any(c["x"] < px - sep_m for c in cells)
        and any(c["x"] > px + sep_m for c in cells)
        and any(c["y"] < py - sep_m for c in cells)
        and any(c["y"] > py + sep_m for c in cells)
    )


def pt_in_poly(x: float, y: float, poly: list) -> bool:
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            xint = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x < xint:
                inside = not inside
    return inside


def dist_to_poly_edges(x: float, y: float, poly: list) -> float:
    best = 1e9
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        dx, dy = x2 - x1, y2 - y1
        l2 = dx * dx + dy * dy
        t = 0.0 if l2 < 1e-12 else max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / l2))
        best = min(best, math.hypot(x - (x1 + t * dx), y - (y1 + t * dy)))
    return best


def seg_intersect(a: tuple[float, float], b: tuple[float, float], c: tuple[float, float], d: tuple[float, float]) -> tuple[float, float] | None:
    """Return intersection (x, y) if closed segments ab and cd intersect, else None."""
    r = (b[0] - a[0], b[1] - a[1])
    s = (d[0] - c[0], d[1] - c[1])
    denom = r[0] * s[1] - r[1] * s[0]
    if abs(denom) < 1e-9:
        return None
    ca = (c[0] - a[0], c[1] - a[1])
    t = (ca[0] * s[1] - ca[1] * s[0]) / denom
    u = (ca[0] * r[1] - ca[1] * r[0]) / denom
    if 0.0 <= t <= 1.0 and 0.0 <= u <= 1.0:
        return (a[0] + t * r[0], a[1] + t * r[1])
    return None


def get_nw_y(pt: dict[str, Any]) -> float:
    if "y_m_from_north" in pt:
        return float(pt["y_m_from_north"])
    return float(pt["y_m_nw"])


def validate(
    course_path: Path,
    features_path: Path | None = None,
    ppen_path: Path | None = None,
    iof3_path: Path | None = None,
    html_path: Path | None = None,
    osim_path: Path | None = None,
) -> dict[str, Any]:
    course = json.loads(course_path.read_text(encoding="utf-8"))
    h_m = float(course["map_height_m"])
    w_m = float(course["map_width_m"])
    scale = int(course.get("scale", 10000))
    discipline = str(course.get("discipline", "middle")).lower()
    circle_r_m = (2.5 if scale >= 14000 else 3.0) * scale / 1000.0
    points = course["points"]
    failures: list[str] = []
    warnings: list[str] = []

    cd_standard = str(course.get("iof_standard", "2024"))
    if cd_standard not in ("2024", "2018", "legacy"):
        warnings.append(f"Unknown iof_standard {cd_standard!r}; using IOF 2024 dictionary")
        cd_standard = "2024"
    if validate_cd_cols is not None:
        for pt in points:
            if pt.get("id") == "F":
                continue
            cols = dict(pt.get("iof_cols") or {})
            if cd_standard == "2018" and str(cols.get("G") or "") in ("10.2", "11.7"):
                cols["F"], cols["G"] = str(cols.get("G")), ""
            if cd_standard == "2018" and str(cols.get("F") or "") in ("10.1", "10.2") and not cols.get("E"):
                cols["E"] = "5.2"
            result = validate_cd_cols(cols, standard=cd_standard)
            failures.extend(f"Point {pt['id']}: {msg}" for msg in result["errors"])
            warnings.extend(f"Point {pt['id']}: {msg}" for msg in result["warnings"])

    # 1. Dual-origin, bounds, placeholder & edge-margin check
    placeholder_re = re.compile(r"(待核对|\btodo\b|\btbd\b|\bplaceholder\b)", re.IGNORECASE)
    margin_thresh = 15.0 if discipline == "sprint" else 50.0
    dir_counts: dict[str, int] = {"N": 0, "S": 0, "E": 0, "W": 0}
    dir_total = 0

    for pt in points:
        x = float(pt["x_m"])
        y_nw = get_nw_y(pt)
        if "y_m" not in pt:
            failures.append(f"Point {pt['id']} missing SW y_m")
            continue
        y_sw = float(pt["y_m"])
        if abs((y_sw + y_nw) - h_m) > 0.06:
            failures.append(f"Dual-origin mismatch at {pt['id']}: {y_sw}+{y_nw} != {h_m}")
        if not (0.0 <= x <= w_m and 0.0 <= y_nw <= h_m):
            failures.append(f"Point {pt['id']} ({x},{y_nw}) outside map bounds ({w_m}x{h_m})")

        for fld in ("feature_cn", "feature_en", "iof_text", "description"):
            val = str(pt.get(fld) or "")
            if val and placeholder_re.search(val):
                failures.append(f"Point {pt['id']} contains unverified placeholder in {fld}: {val!r}")

        if pt.get("id") not in ("S", "F"):
            edge_dist = min(x, w_m - x, y_nw, h_m - y_nw)
            if edge_dist < margin_thresh:
                warnings.append(
                    f"Point {pt['id']} is only {edge_dist:.1f} m from map edge (< {margin_thresh:.0f} m)"
                )
            text_desc = f"{pt.get('feature_cn', '')} {pt.get('description', '')}"
            matched_dir = None
            for cn_word, d_key in (("北侧", "N"), ("南侧", "S"), ("东侧", "E"), ("西侧", "W")):
                if cn_word in text_desc:
                    matched_dir = d_key
                    break
            if matched_dir is None:
                g_col = str((pt.get("iof_cols") or {}).get("G") or "").strip().upper()
                m_dir = re.search(r"(?:^|[^A-Z])([NSEW])$", g_col)
                if m_dir:
                    matched_dir = m_dir.group(1)
            if matched_dir:
                dir_counts[matched_dir] += 1
                dir_total += 1

    if dir_total >= 4:
        top_dir, top_cnt = max(dir_counts.items(), key=lambda kv: kv[1])
        if top_cnt / dir_total >= 0.80:
            warnings.append(
                f"Templated control direction: {top_cnt}/{dir_total} directional controls face {top_dir} (>= 80%)"
            )

    mask = course.get("white_mask_polygon_nw") or []
    mask_sw = course.get("white_mask_polygon_sw") or []
    if mask:
        if mask_sw and len(mask) == len(mask_sw):
            for i, (pnw, psw) in enumerate(zip(mask, mask_sw)):
                if abs((pnw[1] + psw[1]) - h_m) > 0.06:
                    failures.append(f"white_mask vertex {i} dual-origin mismatch")
        for pt in points:
            if not pt_in_poly(float(pt["x_m"]), get_nw_y(pt), mask):
                failures.append(f"Point {pt['id']} outside white_mask_polygon_nw")

    oobs_nw = course.get("forbidden_709_polygons_nw") or []
    for oob in oobs_nw:
        poly = oob.get("poly_nw", oob)
        for pt in points:
            if len(poly) >= 3 and pt_in_poly(float(pt["x_m"]), get_nw_y(pt), poly):
                failures.append(f"Point {pt['id']} inside forbidden 709 {oob.get('id', '')}")

    # 1b. Standalone 713 refreshment points validation
    refresh_pts = course.get("refreshment_points") or []
    for ri, rp in enumerate(refresh_pts, start=1):
        rid = rp.get("id", f"W{ri}")
        rx = float(rp["x_m"])
        ry_nw = get_nw_y(rp)
        if "y_m" not in rp:
            failures.append(f"Refreshment {rid} missing SW y_m")
            continue
        ry_sw = float(rp["y_m"])
        if abs((ry_sw + ry_nw) - h_m) > 0.06:
            failures.append(f"Dual-origin mismatch at refreshment {rid}: {ry_sw}+{ry_nw} != {h_m}")
        if not (0.0 <= rx <= w_m and 0.0 <= ry_nw <= h_m):
            failures.append(f"Refreshment {rid} ({rx},{ry_nw}) outside map bounds ({w_m}x{h_m})")
        if mask and not pt_in_poly(rx, ry_nw, mask):
            failures.append(f"Refreshment {rid} outside white_mask_polygon_nw")
        for oob in oobs_nw:
            poly = oob.get("poly_nw", oob)
            if len(poly) >= 3 and pt_in_poly(rx, ry_nw, poly):
                failures.append(f"Refreshment {rid} inside forbidden 709 {oob.get('id', '')}")

    # 2. Leg lengths, dog-legs, crossings
    total_m = 0.0
    leg_lengths: list[float] = []
    for i in range(len(points) - 1):
        d = math.hypot(float(points[i + 1]["x_m"]) - float(points[i]["x_m"]),
                       get_nw_y(points[i + 1]) - get_nw_y(points[i]))
        if d < 12.0:
            failures.append(f"Duplicate/too-short leg {points[i]['id']}->{points[i+1]['id']}: {d:.1f} m")
        leg_lengths.append(d)
        total_m += d

    min_turn = 180.0
    turn_records: list[tuple[str, float, int]] = []
    for i in range(1, len(points) - 1):
        p0 = (float(points[i - 1]["x_m"]), get_nw_y(points[i - 1]))
        p1 = (float(points[i]["x_m"]), get_nw_y(points[i]))
        p2 = (float(points[i + 1]["x_m"]), get_nw_y(points[i + 1]))
        v1 = (p0[0] - p1[0], p0[1] - p1[1])
        v2 = (p2[0] - p1[0], p2[1] - p1[1])
        n1, n2 = math.hypot(*v1) or 1.0, math.hypot(*v2) or 1.0
        ang = math.degrees(math.acos(max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / (n1 * n2)))))
        inc = (p1[0] - p0[0], p1[1] - p0[1])
        out = (p2[0] - p1[0], p2[1] - p1[1])
        cross = inc[0] * out[1] - inc[1] * out[0]
        side = 1 if cross > 0 else (-1 if cross < 0 else 0)
        turn_records.append((str(points[i]["id"]), ang, side))
        min_turn = min(min_turn, ang)
        if ang < 35.0:
            failures.append(f"Dog-leg / needle hairpin at {points[i]['id']}: interior angle {ang:.1f} deg (< 35 deg)")
        elif ang < 50.0:
            warnings.append(
                f"Sharp hairpin turn at {points[i]['id']}: {ang:.1f} deg (< 50 deg) — verify terrain barrier justifies turnback; avoid pointless backtracking"
            )

    max_consec_straight = 0
    cur_consec_straight = 0
    for _, ang, _ in turn_records:
        if ang > 155.0:
            cur_consec_straight += 1
            max_consec_straight = max(max_consec_straight, cur_consec_straight)
        else:
            cur_consec_straight = 0
    if max_consec_straight >= 3:
        warnings.append(
            f"Straight-line railroading: {max_consec_straight} consecutive interior angles > 155 deg (>= 3) — inject directional transitions"
        )

    for idx in range(len(turn_records) - 1):
        id_k, ang_k, side_k = turn_records[idx]
        id_k1, ang_k1, side_k1 = turn_records[idx + 1]
        if ang_k < 55.0 and ang_k1 < 55.0 and side_k != 0 and side_k1 != 0 and side_k != side_k1:
            failures.append(
                f"Illogical Z-zigzag backtrack across {id_k} ({ang_k:.1f} deg) -> {id_k1} ({ang_k1:.1f} deg) with opposite turns"
            )

    for i in range(len(points) - 3):
        p1 = points[i + 1]
        p2 = points[i + 2]
        p3 = points[i + 3]
        x1, y1 = float(p1["x_m"]), get_nw_y(p1)
        x2, y2 = float(p2["x_m"]), get_nw_y(p2)
        x3, y3 = float(p3["x_m"]), get_nw_y(p3)
        d12 = math.hypot(x2 - x1, y2 - y1)
        d23 = math.hypot(x3 - x2, y3 - y2)
        d13 = math.hypot(x3 - x1, y3 - y1)
        ang_p2 = turn_records[i + 1][1]
        if ang_p2 < 60.0 and min(d12, d23) >= 1.8 * circle_r_m and d13 < 0.42 * (d12 + d23):
            warnings.append(
                f"Potential yo-yo backtrack {p1['id']}->{p2['id']}->{p3['id']}: lands {d13:.0f} m from {p1['id']} after {d12 + d23:.0f} m (turn {ang_p2:.1f} deg) — prefer wide flowing loop"
            )

    crossings = []
    for i in range(len(points) - 1):
        for j in range(i + 2, len(points) - 1):
            a = (float(points[i]["x_m"]), get_nw_y(points[i]))
            b = (float(points[i + 1]["x_m"]), get_nw_y(points[i + 1]))
            c = (float(points[j]["x_m"]), get_nw_y(points[j]))
            d = (float(points[j + 1]["x_m"]), get_nw_y(points[j + 1]))

            def ccw(p1, p2, p3):
                return (p3[1] - p1[1]) * (p2[0] - p1[0]) > (p2[1] - p1[1]) * (p3[0] - p1[0])

            if ccw(a, c, d) != ccw(b, c, d) and ccw(a, b, c) != ccw(a, b, d):
                v1 = (b[0] - a[0], b[1] - a[1])
                v2 = (d[0] - c[0], d[1] - c[1])
                ang = math.degrees(math.acos(min(1.0, abs(v1[0] * v2[0] + v1[1] * v2[1]) / ((math.hypot(*v1) or 1.0) * (math.hypot(*v2) or 1.0)))))
                crossings.append({"legs": f"{points[i]['id']}->{points[i+1]['id']} x {points[j]['id']}->{points[j+1]['id']}", "angle_deg": round(ang, 1)})
    if discipline != "sprint" and len(points) >= 12 and len(crossings) == 0:
        warnings.append("Zero non-adjacent crossings detected — beware of AI perimeter-loop tendency")
    if discipline == "sprint" and len(crossings) >= 3:
        warnings.append(
            f"Too many crossings in sprint ({len(crossings)} >= 3) — purple lines may obscure narrow alleys/buildings"
        )
    for cr in crossings:
        if cr["angle_deg"] < 45.0:
            warnings.append(f"Shallow crossing {cr['legs']}: angle {cr['angle_deg']} deg (< 45 deg)")

    # 2b. Non-adjacent leg piercing / grazing another control circle
    for i in range(len(points) - 1):
        ax, ay = float(points[i]["x_m"]), get_nw_y(points[i])
        bx, by = float(points[i + 1]["x_m"]), get_nw_y(points[i + 1])
        vx, vy = bx - ax, by - ay
        l2 = vx * vx + vy * vy
        if l2 < 1e-12:
            continue
        for k, pt in enumerate(points):
            if k in (i, i + 1) or pt.get("id") in ("S", "F"):
                continue
            px, py = float(pt["x_m"]), get_nw_y(pt)
            if math.hypot(px - ax, py - ay) < circle_r_m * 1.1 or math.hypot(px - bx, py - by) < circle_r_m * 1.1:
                continue
            t = ((px - ax) * vx + (py - ay) * vy) / l2
            if 0.05 < t < 0.95:
                d_leg = math.hypot(px - (ax + t * vx), py - (ay + t * vy))
                leg_lbl = f"{points[i]['id']}->{points[i+1]['id']}"
                if d_leg < 0.55 * circle_r_m:
                    failures.append(
                        f"Leg {leg_lbl} pierces control {pt['id']} circle ({d_leg:.1f} m < {0.55 * circle_r_m:.1f} m)"
                    )
                elif d_leg < circle_r_m:
                    warnings.append(
                        f"Leg {leg_lbl} grazes control {pt['id']} circle ({d_leg:.1f} m < {circle_r_m:.1f} m)"
                    )

    # 3. Route choices containment, OOB & equity check
    balanced_route_choices = 0
    route_choice_ratios: list[float] = []
    for rc in course.get("route_choices", []):
        opt_lens: list[float] = []
        for opt in rc.get("options", []):
            pts_nw = opt.get("pts_nw", [])
            for px, py in pts_nw:
                if mask and not pt_in_poly(px, py, mask):
                    failures.append(f"RouteChoice {rc['leg_id']} {opt['name']} ({px},{py}) outside white mask")
                for oob in oobs_nw:
                    poly = oob.get("poly_nw", oob)
                    if len(poly) >= 3 and pt_in_poly(px, py, poly):
                        failures.append(f"RouteChoice {rc['leg_id']} {opt['name']} ({px},{py}) inside {oob.get('id', '709')}")
            if len(pts_nw) >= 2:
                olen = sum(
                    math.hypot(float(pts_nw[k + 1][0]) - float(pts_nw[k][0]), float(pts_nw[k + 1][1]) - float(pts_nw[k][1]))
                    for k in range(len(pts_nw) - 1)
                )
                opt_lens.append(olen)
        if len(opt_lens) >= 2 and min(opt_lens) > 10.0:
            ratio = max(opt_lens) / min(opt_lens)
            route_choice_ratios.append(round(ratio, 2))
            if ratio <= 1.35:
                balanced_route_choices += 1
            elif ratio > 1.45:
                warnings.append(
                    f"Pseudo route-choice on {rc.get('leg_id', '?')}: option length ratio {ratio:.2f} > 1.45 — check time/climb compensation"
                )

    # 4. Feature collision audit (vector & raster)
    dense_forest_control_count = 0
    inpainted_patch_hits = 0
    if features_path and features_path.exists():
        meta = json.loads(features_path.read_text(encoding="utf-8"))
        feats = meta.get("features", {})
        robs_all = feats.get("raster_obstacles", [])
        raster_cell_m = float(meta.get("raster_cell_m") or (robs_all[0].get("radius_m", 2.4) / 0.6 if robs_all else 4.0))
        rad_m = raster_cell_m * 1.15
        sep_m = raster_cell_m * 0.375
        robs_hard = [c for c in robs_all if c.get("kind") != "dense_veg_410"]
        robs_dense = [c for c in robs_all if c.get("kind") == "dense_veg_410"]
        grid_hard = _build_raster_grid(robs_hard)
        grid_dense = _build_raster_grid(robs_dense)
        patches = feats.get("inpainted_patches") or []

        audit_items = [(str(pt["id"]), "Point", float(pt["x_m"]), get_nw_y(pt)) for pt in points]
        for ri, rp in enumerate(refresh_pts, start=1):
            audit_items.append((str(rp.get("id", f"W{ri}")), "Refreshment", float(rp["x_m"]), get_nw_y(rp)))
        for item_id, label_prefix, px, py in audit_items:
            for key in ["buildings_521", "oob_520", "impassable_veg_411", "water_301", "existing_oob_709"]:
                for idx, item in enumerate(feats.get(key, [])):
                    poly = item.get("pts", [])
                    if len(poly) >= 3 and pt_in_poly(px, py, poly):
                        de = dist_to_poly_edges(px, py, poly)
                        if de > 1.5:
                            failures.append(f"{label_prefix} {item_id} deep inside {key}[{idx}] (d_edge={de:.2f} m)")
            # Raster hard obstacle fallback check
            near_cells = _query_raster_near(grid_hard, px, py, rad_m)
            if _is_raster_cluster(near_cells, px, py, sep_m=sep_m):
                kinds = sorted({c["kind"] for c in near_cells})
                failures.append(f"{label_prefix} {item_id} sits inside raster obstacle cluster ({','.join(kinds)})")
            # Raster dense forest (410) soft audit for numbered controls
            if label_prefix == "Point" and item_id not in ("S", "F") and grid_dense:
                near_dense = _query_raster_near(grid_dense, px, py, rad_m)
                if _is_raster_cluster(near_dense, px, py, sep_m=sep_m):
                    dense_forest_control_count += 1
                    warnings.append(
                        f"Point {item_id} sits inside raster dense forest (dense_veg_410) — prefer white forest / open / edge features"
                    )
            # Inpainted stripped-overprint blind-spot patch audit
            for patch in patches:
                ppoly = patch.get("poly_nw") or []
                pbbox = patch.get("bbox_nw")
                hit_patch = (len(ppoly) >= 3 and pt_in_poly(px, py, ppoly)) or (
                    isinstance(pbbox, list) and len(pbbox) == 4 and pbbox[0] <= px <= pbbox[2] and pbbox[1] <= py <= pbbox[3]
                )
                if hit_patch:
                    inpainted_patch_hits += 1
                    warnings.append(
                        f"{label_prefix} {item_id} lies inside a large stripped-overprint inpainted patch — verify underlying terrain"
                    )
                    break

    # 4b. Taped start route (702 -> 707 -> 701) containment & obstacle clearance
    taped_nw = (course.get("start_taped_route") or {}).get("nw") or []
    if len(taped_nw) >= 2:
        for i, (tx, ty) in enumerate(taped_nw):
            if mask and not pt_in_poly(float(tx), float(ty), mask):
                failures.append(f"Taped start 707 vertex[{i}] ({tx},{ty}) outside white_mask_polygon_nw")
        if features_path and features_path.exists():
            meta = json.loads(features_path.read_text(encoding="utf-8"))
            feats = meta.get("features", {})
            s_pt = (float(points[0]["x_m"]), get_nw_y(points[0]))
            gates = [(float(g["x"]), float(g["y"])) for g in feats.get("crossing_points_519", [])] + [s_pt]
            robs_hard = [c for c in feats.get("raster_obstacles", []) if c.get("kind") != "dense_veg_410"]
            raster_cell_m = float(meta.get("raster_cell_m") or (robs_hard[0].get("radius_m", 2.4) / 0.6 if robs_hard else 4.0))
            rad_m = raster_cell_m * 1.15
            sep_m = raster_cell_m * 0.375
            grid_hard = _build_raster_grid(robs_hard)
            taped_hit = False
            for si in range(len(taped_nw) - 1):
                if taped_hit:
                    break
                p1 = (float(taped_nw[si][0]), float(taped_nw[si][1]))
                p2 = (float(taped_nw[si + 1][0]), float(taped_nw[si + 1][1]))
                seg_len = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
                steps = max(1, int(math.ceil(seg_len / 3.0)))
                for st_i in range(steps + 1):
                    t = st_i / steps
                    sx, sy = p1[0] + t * (p2[0] - p1[0]), p1[1] + t * (p2[1] - p1[1])
                    if math.hypot(sx - s_pt[0], sy - s_pt[1]) <= 3.0:
                        continue
                    for key in ["buildings_521", "oob_520", "water_301", "existing_oob_709"]:
                        for idx, item in enumerate(feats.get(key, [])):
                            poly = item.get("pts", [])
                            if len(poly) >= 3 and pt_in_poly(sx, sy, poly) and dist_to_poly_edges(sx, sy, poly) > 1.5:
                                failures.append(f"Taped start 707 cuts through {key}[{idx}] near ({sx:.1f},{sy:.1f})")
                                taped_hit = True
                                break
                        if taped_hit:
                            break
                    if taped_hit:
                        break
                    near_c = _query_raster_near(grid_hard, sx, sy, rad_m)
                    if _is_raster_cluster(near_c, sx, sy, sep_m=sep_m):
                        kinds = sorted({c["kind"] for c in near_c})
                        failures.append(f"Taped start 707 crosses raster obstacle ({','.join(kinds)}) near ({sx:.1f},{sy:.1f})")
                        taped_hit = True
                        break
                if not taped_hit:
                    for key in ["impassable_walls_515", "impassable_fences_518"]:
                        for idx, item in enumerate(feats.get(key, [])):
                            wpts = item.get("pts", [])
                            for wi in range(len(wpts) - 1):
                                hit_xy = seg_intersect(p1, p2, (wpts[wi][0], wpts[wi][1]), (wpts[wi + 1][0], wpts[wi + 1][1]))
                                if hit_xy and not any(math.hypot(hit_xy[0] - gx, hit_xy[1] - gy) <= 2.5 for gx, gy in gates):
                                    failures.append(f"Taped start 707 crosses {key}[{idx}] at ({hit_xy[0]:.1f},{hit_xy[1]:.1f})")
                                    taped_hit = True
                                    break
                            if taped_hit:
                                break
                        if taped_hit:
                            break

    # 5. Optional XML & HTML JS verification
    if ppen_path and ppen_path.exists():
        root = ET.parse(ppen_path).getroot()
        n_ctrl = len(root.findall("./control"))
        if n_ctrl != len(points):
            failures.append(f".ppen control count {n_ctrl} != {len(points)}")
        if refresh_pts:
            n_water = len([el for el in root.findall("./special-object") if el.get("kind") == "water"])
            if n_water != len(refresh_pts):
                failures.append(f".ppen water count {n_water} != {len(refresh_pts)}")
    if iof3_path and iof3_path.exists():
        root3 = ET.parse(iof3_path).getroot()
        ns3 = {"iof": "http://www.orienteering.org/datastandard/3.0"}
        n3 = len(root3.findall(".//iof:RaceCourseData/iof:Control", ns3))
        if n3 != len(points):
            failures.append(f"IOF XML 3.0 control count {n3} != {len(points)}")
    if html_path and html_path.exists():
        txt = html_path.read_text(encoding="utf-8")
        m = re.search(r"<script>(.*?)</script>", txt, re.S)
        if not m:
            failures.append("HTML reviewer missing <script>")
        elif shutil.which("node"):
            with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as tf:
                tf.write(m.group(1))
                tmp_js = Path(tf.name)
            try:
                res = subprocess.run(["node", "--check", str(tmp_js)], capture_output=True, text=True)
                if res.returncode != 0:
                    failures.append(f"HTML JS syntax error: {res.stderr.strip()}")
            finally:
                tmp_js.unlink(missing_ok=True)
    if osim_path and osim_path.exists():
        osim = json.loads(osim_path.read_text(encoding="utf-8"))
        if osim.get("version") != 1:
            failures.append(f"O-SIM version {osim.get('version')} != 1")
        if not isinstance(osim.get("start"), dict) or not isinstance(osim.get("finish"), dict):
            failures.append("O-SIM JSON missing start or finish object")
        else:
            ctrls = osim.get("controls") or []
            if len(ctrls) != len(points) - 2:
                failures.append(f"O-SIM control count {len(ctrls)} != {len(points) - 2}")
            else:
                osim_pts = [osim["start"], *ctrls, osim["finish"]]
                for pt, op in zip(points, osim_pts):
                    ox = float(op["x"]) + w_m / 2.0
                    oz = float(op["z"]) + h_m / 2.0
                    if math.hypot(ox - float(pt["x_m"]), oz - get_nw_y(pt)) > 0.06:
                        failures.append(
                            f"O-SIM coordinate mismatch at {pt['id']}: ({ox:.2f},{oz:.2f}) != ({pt['x_m']},{get_nw_y(pt)})"
                        )

    # 4c. Craft metrics & athlete-testing diagnostics (non-breaking)
    numbered_pts = [pt for pt in points if pt.get("id") not in ("S", "F")]
    n_ctrl = len(numbered_pts)
    trail_codes = {"5.1", "5.2", "5.3"}
    terrain_prefixes = ("1.", "2.", "3.", "4.", "6.")
    sprint_tech_codes = {"5.11", "5.23", "5.24", "5.8", "5.9", "4.6", "4.9", "5.20", "5.25", "5.10", "5.4", "5.12"}

    trail_control_count = 0
    terrain_feature_count = 0
    sprint_tech_count = 0
    max_consec_trail = 0
    cur_consec_trail = 0
    d_code_counts: Counter[str] = Counter()
    for pt in numbered_pts:
        d_col = str((pt.get("iof_cols") or {}).get("D") or "").strip()
        if d_col:
            d_code_counts[d_col] += 1
        if d_col in trail_codes:
            trail_control_count += 1
            cur_consec_trail += 1
            max_consec_trail = max(max_consec_trail, cur_consec_trail)
        else:
            cur_consec_trail = 0
        if d_col.startswith(terrain_prefixes):
            terrain_feature_count += 1
        if d_col in sprint_tech_codes:
            sprint_tech_count += 1

    trail_control_ratio = round(trail_control_count / n_ctrl, 3) if n_ctrl else 0.0
    terrain_feature_ratio = round(terrain_feature_count / n_ctrl, 3) if n_ctrl else 0.0
    sprint_tech_ratio = round(sprint_tech_count / n_ctrl, 3) if n_ctrl else 0.0

    dominant_feature_code = ""
    dominant_feature_ratio = 0.0
    if d_code_counts and n_ctrl:
        dominant_feature_code, dom_cnt = d_code_counts.most_common(1)[0]
        dominant_feature_ratio = round(dom_cnt / n_ctrl, 3)

    repetitive_linear_codes = {"1.6", "4.6", "1.3", "5.1", "5.2", "5.3", "1.2", "5.13"}
    repetitive_overuse_penalty = 0.0
    if n_ctrl >= 8:
        rep_hits = [(c, cnt) for c, cnt in d_code_counts.items() if c in repetitive_linear_codes]
        if rep_hits:
            rep_code, rep_cnt = max(rep_hits, key=lambda kv: kv[1])
            rep_ratio = rep_cnt / n_ctrl
            if rep_cnt >= 4 and rep_ratio > 0.30:
                repetitive_overuse_penalty = round(min(4.0, (rep_ratio - 0.30) * 20.0), 1)
                warnings.append(
                    f"Over-reliance on repetitive feature {rep_code}: {rep_cnt}/{n_ctrl} ({rep_ratio:.0%} > 30%) — diversify onto high-uniqueness discrete features"
                )

    if discipline in ("middle", "long", "relay") and trail_control_ratio > 0.35:
        warnings.append(
            f"High trail control ratio on {discipline}: {trail_control_count}/{n_ctrl} ({trail_control_ratio:.0%} > 35%) — anchor controls on contour/rock/vegetation features instead of roads/paths"
        )
    if discipline in ("middle", "long", "relay") and max_consec_trail >= 3:
        warnings.append(
            f"Consecutive trail-control run on {discipline}: {max_consec_trail} consecutive 5.1/5.2 controls (>= 3) — break road/path streaks with terrain controls"
        )

    leg_mean = statistics.mean(leg_lengths) if leg_lengths else 0.0
    leg_std = statistics.stdev(leg_lengths) if len(leg_lengths) >= 2 else 0.0
    leg_cv = round(leg_std / leg_mean, 3) if leg_mean > 0 else 0.0

    if discipline == "sprint":
        short_thresh_m, long_thresh_m = 110.0, 200.0
    elif discipline == "long":
        short_thresh_m = 250.0
        long_thresh_m = 900.0 if scale >= 14000 else 700.0
    else:
        short_thresh_m, long_thresh_m = 180.0, 450.0

    short_tech_legs = sum(1 for d in leg_lengths if d <= short_thresh_m)
    long_macro_legs = sum(1 for d in leg_lengths if d >= long_thresh_m)

    if discipline in ("middle", "long", "relay") and len(leg_lengths) >= 6:
        if leg_cv < 0.25:
            warnings.append(
                f"Uniform leg rhythm on {discipline}: leg_length_cv={leg_cv:.2f} (< 0.25) — mix short technical punches with longer transition/route-choice legs"
            )
        if short_tech_legs == 0:
            warnings.append(
                f"Missing short technical legs (<= {short_thresh_m:.0f} m) on {discipline} — add precision micro-terrain cluster"
            )
        if long_macro_legs == 0:
            warnings.append(
                f"Missing long macro/transition legs (>= {long_thresh_m:.0f} m) on {discipline} — add gear-shift or route-choice leg"
            )
    elif discipline == "sprint" and len(leg_lengths) >= 6:
        if leg_cv < 0.25:
            warnings.append(
                f"Uniform sprint rhythm: leg_length_cv={leg_cv:.2f} (< 0.25) — alternate 50-110 m micro-punches with >=200 m block-crossing legs"
            )
        if short_tech_legs < 2 or long_macro_legs == 0:
            warnings.append(
                f"Weak sprint tempo contrast: short_tech={short_tech_legs} (<=110 m), long_macro={long_macro_legs} (>=200 m)"
            )
    if discipline == "sprint":
        if n_ctrl >= 12 and leg_mean < 105.0:
            warnings.append(
                f"Dense/choppy sprint leg spacing: mean leg {leg_mean:.0f} m (< 105 m over {n_ctrl} controls) — consider trimming redundant controls"
            )
        map_diag = math.hypot(w_m, h_m)
        if map_diag >= 650.0 and leg_lengths and max(leg_lengths) < 260.0:
            warnings.append(
                f"Missing long block-crossing sprint leg: max leg {max(leg_lengths):.0f} m (< 260 m on {map_diag:.0f} m venue)"
            )

    golden_turns = sum(1 for _, ang, _ in turn_records if 50.0 <= ang <= 135.0)
    golden_turn_ratio = round(golden_turns / len(turn_records), 3) if turn_records else 1.0
    butterfly_crossings = sum(1 for cr in crossings if 55.0 <= cr["angle_deg"] <= 115.0)

    # 4d. Event logistics, anti-finish-tease, anti-vertical-shuttle, finish sanity & Middle density (v2.1.0 - v2.3.0)
    terrain_profile = str(course.get("terrain_profile", "forest")).lower()
    long_legs_gt_500m = sum(1 for d in leg_lengths if d > 500.0)
    middle_gt500_limit = 4 if terrain_profile == "fast_semi_open" else 3
    middle_density_warn = False
    if discipline == "middle" and total_m >= 4500.0:
        if n_ctrl < 17 or long_legs_gt_500m >= middle_gt500_limit:
            middle_density_warn = True
            warnings.append(
                f"Low Middle density: {n_ctrl} controls (target 17-22) and {long_legs_gt_500m} legs > 500 m (target < {middle_gt500_limit}) over {total_m / 1000.0:.2f} km"
            )

    finish_leg_m = round(leg_lengths[-1], 1) if leg_lengths else 0.0
    taped_finish = bool(course.get("taped_finish", False))
    taped_finish_warn = False
    taped_lim = 120.0 if discipline == "sprint" else 250.0
    if taped_finish and finish_leg_m > taped_lim:
        taped_finish_warn = True
        warnings.append(
            f"Overlong taped finish chute: {finish_leg_m:.0f} m (> {taped_lim:.0f} m) — shorten final leg into arena or set taped_finish=false (14.3 free nav)"
        )
    elif not taped_finish and discipline == "middle" and finish_leg_m > 350.0:
        warnings.append(
            f"Long un-taped finish leg on Middle: {finish_leg_m:.0f} m (> 350 m) — consider compressing final 20-30% controls closer to the arena"
        )

    early_finish_tease_count = 0
    macro_shuttle_swings = 0
    if len(points) >= 5:
        f_pt = points[-1]
        fx, fy = float(f_pt["x_m"]), get_nw_y(f_pt)
        dists_f = [math.hypot(float(pt["x_m"]) - fx, get_nw_y(pt) - fy) for pt in points]
        tease_near_m = 80.0 if discipline == "sprint" else 250.0
        tease_far_m = 180.0 if discipline == "sprint" else 500.0
        n_segs = max(1, len(points) - 1)
        for i_idx in range(1, len(points) - 1):
            pt_i = points[i_idx]
            frac = i_idx / n_segs
            if 0.25 <= frac <= 0.75 and not pt_i.get("arena_pass"):
                d_f = dists_f[i_idx]
                max_after_f = max(dists_f[i_idx + 1 : -1], default=0.0)
                if d_f < tease_near_m and max_after_f > tease_far_m:
                    early_finish_tease_count += 1
                    warnings.append(
                        f"Early finish tease at #{pt_i['id']}: {d_f:.0f} m from F (< {tease_near_m:.0f} m) at {frac:.0%} progress, then swings {max_after_f:.0f} m away (> {tease_far_m:.0f} m)"
                    )

        if discipline in ("middle", "long") and len(points) >= 6:
            ref_dim = min(w_m, h_m)
            prior_max = 0.0
            i_idx = 0
            while i_idx < len(points) - 1:
                pt_i = points[i_idx]
                if pt_i.get("arena_pass"):
                    prior_max = 0.0
                    i_idx += 1
                    continue
                d_i = dists_f[i_idx]
                if (
                    pt_i.get("id") not in ("S", "F")
                    and d_i <= 0.30 * ref_dim
                    and prior_max >= max(0.50 * ref_dim, d_i + 0.25 * ref_dim)
                ):
                    consec_out = 0
                    j = i_idx
                    max_away = d_i
                    while j < len(points) - 2:
                        if points[j + 1].get("arena_pass"):
                            break
                        if dists_f[j + 1] > dists_f[j]:
                            consec_out += 1
                            max_away = max(max_away, dists_f[j + 1])
                            j += 1
                        else:
                            break
                    swing_m = max_away - d_i
                    if consec_out >= 3 and swing_m > 0.45 * ref_dim:
                        macro_shuttle_swings += 1
                        warnings.append(
                            f"Macro shuttle swing from #{pt_i['id']}: approached within {d_i:.0f} m of F then swung back {swing_m:.0f} m away over {consec_out} consecutive legs (> 45% of {ref_dim:.0f} m)"
                        )
                        i_idx = j
                        prior_max = max_away
                        continue
                prior_max = max(prior_max, d_i)
                i_idx += 1

    # 4e. 713 Refreshment logistics check (prefer vehicle-accessible road junctions, houses, bridges, arena hubs)
    ref_id_set = set(str(x) for x in (course.get("refreshment_ids") or []))
    hosted_refreshment_ids: list[str] = []
    inaccessible_refreshment_count = 0
    offroad_prefixes = ("1.", "2.", "3.", "6.")
    offroad_exact = {"4.4", "4.5", "4.6", "4.7", "4.8", "4.9", "4.10", "4.17"}
    for pt in numbered_pts:
        pid = str(pt["id"])
        h_col = str((pt.get("iof_cols") or {}).get("H") or "").strip()
        if pid in ref_id_set or h_col in ("13.2", "12.2"):
            hosted_refreshment_ids.append(pid)
            if not pt.get("arena_pass"):
                d_col = str((pt.get("iof_cols") or {}).get("D") or "").strip()
                if d_col.startswith(offroad_prefixes) or d_col in offroad_exact:
                    inaccessible_refreshment_count += 1
                    warnings.append(
                        f"Inaccessible water station at #{pid} (D={d_col}, {pt.get('feature_cn', '')}): place 713 refreshment stations at major road junctions, buildings/houses, bridges, or arena hubs (prefer standalone refreshment_points over off-road micro-terrain controls)"
                    )

    refreshment_station_count = len(refresh_pts) + len(hosted_refreshment_ids)
    if discipline == "long" and total_m >= 7500.0 and refreshment_station_count == 0:
        warnings.append(
            "Long course >= 7.5 km has 0 refreshment stations — add 2+ vehicle-accessible 713 water stations at major road junctions, houses, or arena hubs"
        )

    # Transparent 100-point craft breakdown
    if discipline == "sprint":
        purity_pts = round(min(25.0, 10.0 + 15.0 * min(1.0, sprint_tech_ratio / 0.75)), 1)
    else:
        if trail_control_ratio <= 0.15:
            purity_pts = 25.0
        elif trail_control_ratio <= 0.35:
            purity_pts = round(25.0 - ((trail_control_ratio - 0.15) / 0.20) * 7.0, 1)
        else:
            purity_pts = round(max(0.0, 18.0 - ((trail_control_ratio - 0.35) / 0.35) * 18.0), 1)
        if terrain_feature_ratio >= 0.70:
            purity_pts = min(25.0, purity_pts)
        elif terrain_feature_ratio < 0.45:
            purity_pts = round(max(0.0, purity_pts - 4.0), 1)
    if repetitive_overuse_penalty > 0:
        purity_pts = round(max(0.0, purity_pts - repetitive_overuse_penalty), 1)

    cv_pts = 10.0 if leg_cv >= 0.45 else (8.0 if leg_cv >= 0.35 else (6.0 if leg_cv >= 0.25 else 2.0))
    mix_pts = 0.0
    if short_tech_legs >= (2 if discipline == "sprint" else 1):
        mix_pts += 5.0
    if long_macro_legs >= (2 if discipline == "long" else 1):
        mix_pts += 5.0
    elif long_macro_legs >= 1:
        mix_pts += 3.0
    if middle_density_warn:
        mix_pts = max(0.0, mix_pts - 4.0)
    rhythm_pts = round(cv_pts + mix_pts, 1)

    geom_pts = 20.0
    sharp_cnt = sum(1 for _, ang, _ in turn_records if ang < 50.0)
    geom_pts -= min(6.0, sharp_cnt * 2.0)
    if max_consec_straight >= 3:
        geom_pts -= 5.0
    if discipline != "sprint":
        if len(crossings) == 0 and len(points) >= 12:
            geom_pts -= 6.0
        elif butterfly_crossings == 0 and len(crossings) > 0:
            geom_pts -= 2.0
    else:
        if len(crossings) >= 3:
            geom_pts -= 4.0
    if golden_turn_ratio < 0.55:
        geom_pts -= 3.0
    geom_pts -= min(8.0, early_finish_tease_count * 5.0 + macro_shuttle_swings * 5.0)
    geom_pts = round(max(0.0, geom_pts), 1)

    rc_list = course.get("route_choices") or []
    if discipline == "long":
        rc_pts = 20.0 if balanced_route_choices >= 2 else (14.0 if balanced_route_choices == 1 or len(rc_list) >= 1 else 8.0)
    else:
        rc_pts = 20.0 if balanced_route_choices >= 1 else (15.0 if len(rc_list) >= 1 else 12.0)
    if any(r > 1.45 for r in route_choice_ratios):
        rc_pts = max(0.0, rc_pts - 5.0)
    rc_pts = round(rc_pts, 1)

    edge_warns = sum(1 for w in warnings if "from map edge" in w)
    templated_warn = any("Templated control direction" in w for w in warnings)
    safety_pts = (5.0 if mask else 1.0) + 3.0 + max(0.0, 4.0 - edge_warns * 2.0) + (0.0 if templated_warn else 3.0)
    safety_pts = max(0.0, safety_pts - min(4.0, inaccessible_refreshment_count * 2.0) - min(4.0, dense_forest_control_count * 2.0) - (2.0 if taped_finish_warn else 0.0))
    if failures:
        safety_pts = 0.0
    safety_pts = round(safety_pts, 1)

    craft_score_breakdown = {
        "terrain_and_feature_purity_25": purity_pts,
        "rhythm_and_speed_change_20": rhythm_pts,
        "geometry_and_anti_following_20": geom_pts,
        "route_choice_equity_20": rc_pts,
        "cartographic_and_safety_15": safety_pts,
    }
    craft_score_100 = round(max(0.0, min(100.0, sum(craft_score_breakdown.values()))), 1)
    if failures:
        craft_score_100 = round(min(craft_score_100, 45.0), 1)
    craft_grade = (
        "master" if craft_score_100 >= 85.0
        else ("championship" if craft_score_100 >= 75.0 else ("passing" if craft_score_100 >= 60.0 else "needs_work"))
    )

    craft_metrics = {
        "discipline": discipline,
        "trail_control_count": trail_control_count,
        "trail_control_ratio": trail_control_ratio,
        "consecutive_trail_controls": max_consec_trail,
        "terrain_feature_ratio": terrain_feature_ratio,
        "sprint_tech_ratio": sprint_tech_ratio,
        "leg_min_m": round(min(leg_lengths), 1) if leg_lengths else 0.0,
        "leg_max_m": round(max(leg_lengths), 1) if leg_lengths else 0.0,
        "leg_mean_m": round(leg_mean, 1),
        "leg_length_cv": leg_cv,
        "short_tech_legs": short_tech_legs,
        "short_tech_threshold_m": short_thresh_m,
        "long_macro_legs": long_macro_legs,
        "long_macro_threshold_m": long_thresh_m,
        "long_legs_gt_500m": long_legs_gt_500m,
        "consecutive_straight_legs": max_consec_straight,
        "early_finish_tease_count": early_finish_tease_count,
        "macro_shuttle_swings": macro_shuttle_swings,
        "golden_turn_ratio": golden_turn_ratio,
        "butterfly_crossings_55_115": butterfly_crossings,
        "route_choice_count": len(rc_list),
        "route_choice_length_ratios": route_choice_ratios,
        "refreshment_station_count": refreshment_station_count,
        "inaccessible_refreshment_count": inaccessible_refreshment_count,
        "dense_forest_control_count": dense_forest_control_count,
        "inpainted_patch_hits": inpainted_patch_hits,
        "dominant_feature_code": dominant_feature_code,
        "dominant_feature_ratio": dominant_feature_ratio,
        "finish_leg_m": finish_leg_m,
        "taped_finish": taped_finish,
        "craft_score_100": craft_score_100,
        "craft_grade": craft_grade,
        "craft_score_breakdown": craft_score_breakdown,
    }

    return {
        "ok": len(failures) == 0,
        "straight_distance_km": round(total_m / 1000.0, 2),
        "control_count": len(points) - 2,
        "min_turn_deg": round(min_turn, 1),
        "crossings": crossings,
        "craft_metrics": craft_metrics,
        "warnings": warnings,
        "failures": failures,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Validate orienteering course JSON against anti-AI & IOF redlines")
    ap.add_argument("--course", required=True, type=Path)
    ap.add_argument("--features", type=Path, default=None)
    ap.add_argument("--ppen", type=Path, default=None)
    ap.add_argument("--iof3", type=Path, default=None)
    ap.add_argument("--html", type=Path, default=None)
    ap.add_argument("--osim", type=Path, default=None)
    ap.add_argument("--json-out", type=Path, default=None)
    args = ap.parse_args()

    res = validate(args.course, args.features, args.ppen, args.iof3, args.html, args.osim)
    if args.json_out:
        args.json_out.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
