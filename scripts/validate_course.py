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
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any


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

    # 2. Leg lengths, dog-legs, crossings
    total_m = 0.0
    for i in range(len(points) - 1):
        d = math.hypot(float(points[i + 1]["x_m"]) - float(points[i]["x_m"]),
                       get_nw_y(points[i + 1]) - get_nw_y(points[i]))
        if d < 12.0:
            failures.append(f"Duplicate/too-short leg {points[i]['id']}->{points[i+1]['id']}: {d:.1f} m")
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

    # 3. Route choices containment & OOB check
    for rc in course.get("route_choices", []):
        for opt in rc.get("options", []):
            for px, py in opt.get("pts_nw", []):
                if mask and not pt_in_poly(px, py, mask):
                    failures.append(f"RouteChoice {rc['leg_id']} {opt['name']} ({px},{py}) outside white mask")
                for oob in oobs_nw:
                    poly = oob.get("poly_nw", oob)
                    if len(poly) >= 3 and pt_in_poly(px, py, poly):
                        failures.append(f"RouteChoice {rc['leg_id']} {opt['name']} ({px},{py}) inside {oob.get('id', '709')}")

    # 4. Feature collision audit (vector & raster)
    if features_path and features_path.exists():
        feats = json.loads(features_path.read_text(encoding="utf-8")).get("features", {})
        for pt in points:
            px, py = float(pt["x_m"]), get_nw_y(pt)
            for key in ["buildings_521", "oob_520", "impassable_veg_411", "water_301", "existing_oob_709"]:
                for idx, item in enumerate(feats.get(key, [])):
                    poly = item.get("pts", [])
                    if len(poly) >= 3 and pt_in_poly(px, py, poly):
                        de = dist_to_poly_edges(px, py, poly)
                        if de > 1.5:
                            failures.append(f"Point {pt['id']} deep inside {key}[{idx}] (d_edge={de:.2f} m)")
            # Raster fallback check: require interior surrounding (>=5 cells within 4.5m or cells on opposite quadrants)
            near_cells = [c for c in feats.get("raster_obstacles", []) if math.hypot(c["x"] - px, c["y"] - py) <= 4.5]
            if len(near_cells) >= 5 or (
                any(c["x"] < px - 1.5 for c in near_cells) and any(c["x"] > px + 1.5 for c in near_cells)
                and any(c["y"] < py - 1.5 for c in near_cells) and any(c["y"] > py + 1.5 for c in near_cells)
            ):
                kinds = sorted({c["kind"] for c in near_cells})
                failures.append(f"Point {pt['id']} sits inside raster obstacle cluster ({','.join(kinds)})")

    # 4b. Taped start route (702 -> 707 -> 701) containment & obstacle clearance
    taped_nw = (course.get("start_taped_route") or {}).get("nw") or []
    if len(taped_nw) >= 2:
        for i, (tx, ty) in enumerate(taped_nw):
            if mask and not pt_in_poly(float(tx), float(ty), mask):
                failures.append(f"Taped start 707 vertex[{i}] ({tx},{ty}) outside white_mask_polygon_nw")
        if features_path and features_path.exists():
            feats = json.loads(features_path.read_text(encoding="utf-8")).get("features", {})
            s_pt = (float(points[0]["x_m"]), get_nw_y(points[0]))
            gates = [(float(g["x"]), float(g["y"])) for g in feats.get("crossing_points_519", [])] + [s_pt]
            robs = feats.get("raster_obstacles", [])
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
                    near_c = [c for c in robs if math.hypot(c["x"] - sx, c["y"] - sy) <= 4.5]
                    if len(near_c) >= 5 or (
                        any(c["x"] < sx - 1.5 for c in near_c) and any(c["x"] > sx + 1.5 for c in near_c)
                        and any(c["y"] < sy - 1.5 for c in near_c) and any(c["y"] > sy + 1.5 for c in near_c)
                    ):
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

    return {
        "ok": len(failures) == 0,
        "straight_distance_km": round(total_m / 1000.0, 2),
        "control_count": len(points) - 2,
        "min_turn_deg": round(min_turn, 1),
        "crossings": crossings,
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
