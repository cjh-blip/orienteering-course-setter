"""
Hard-redline course validator across ISOM (Middle/Long) and ISSprOM (Sprint).

Checks:
1. Dual-origin coordinate conservation (SW y_m + NW y_m_from_north == map_height_m)
2. White-edge mask containment for all controls & route-choice waypoints
3. Impassable polygon & raster obstacle collisions (buildings, 520 olive, 411 veg, water, 709 OOB)
4. Dog-leg prohibition (min interior turn angle >= 25.0 deg) & crossing quality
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
) -> dict[str, Any]:
    course = json.loads(course_path.read_text(encoding="utf-8"))
    h_m = float(course["map_height_m"])
    w_m = float(course["map_width_m"])
    points = course["points"]
    failures: list[str] = []
    warnings: list[str] = []

    # 1. Dual-origin & bounds check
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
    for i in range(1, len(points) - 1):
        p0 = (float(points[i - 1]["x_m"]), get_nw_y(points[i - 1]))
        p1 = (float(points[i]["x_m"]), get_nw_y(points[i]))
        p2 = (float(points[i + 1]["x_m"]), get_nw_y(points[i + 1]))
        v1 = (p0[0] - p1[0], p0[1] - p1[1])
        v2 = (p2[0] - p1[0], p2[1] - p1[1])
        n1, n2 = math.hypot(*v1) or 1.0, math.hypot(*v2) or 1.0
        ang = math.degrees(math.acos(max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / (n1 * n2)))))
        min_turn = min(min_turn, ang)
        if ang < 25.0:
            failures.append(f"Dog-leg detected at {points[i]['id']}: interior angle {ang:.1f} deg (< 25 deg)")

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
    if len(points) >= 12 and len(crossings) == 0:
        warnings.append("Zero non-adjacent crossings detected — beware of AI perimeter-loop tendency")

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
    ap.add_argument("--json-out", type=Path, default=None)
    args = ap.parse_args()

    res = validate(args.course, args.features, args.ppen, args.iof3, args.html)
    if args.json_out:
        args.json_out.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
