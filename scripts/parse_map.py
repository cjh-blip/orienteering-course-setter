"""
Unified 3-channel orienteering base map parser & gridded visualizer:
  Channel A: OpenOrienteering Mapper (.omap XML) -> clean vector PDF/PNG + grid + features.json
             (faithful generic OOM XML renderer with 0 silent drops + optional --base-pdf bypass)
  Channel B: Vector PDF (.pdf) -> clean vector PDF/PNG + grid + color-classified features.json
  Channel C: Raster image (.png/.jpg/.jpeg) -> wrapped PDF/PNG + grid + coarse RGB obstacle cells

All coordinates in `features.json` use local NW meters: x_m east, y_m south (0 at top-left).
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from typing import Any

import fitz  # PyMuPDF
from PIL import Image

OOM_NS = {"m": "http://openorienteering.org/apps/mapper/xml/v2"}
UM_TO_MM = 1.0 / 1000.0
MM_TO_PT = 72.0 / 25.4
UM_TO_PT = UM_TO_MM * MM_TO_PT


def _cmyk_to_rgb(c: float, m: float, y: float, k: float) -> tuple[float, float, float]:
    return (
        round(max(0.0, min(1.0, (1.0 - c) * (1.0 - k))), 4),
        round(max(0.0, min(1.0, (1.0 - m) * (1.0 - k))), 4),
        round(max(0.0, min(1.0, (1.0 - y) * (1.0 - k))), 4),
    )


def _sample_cubic(p0, p1, p2, p3, steps: int = 7) -> list[tuple[float, float]]:
    pts = []
    for i in range(1, steps + 1):
        t = i / steps
        mt = 1.0 - t
        pts.append((
            (mt**3) * p0[0] + 3 * (mt**2) * t * p1[0] + 3 * mt * (t**2) * p2[0] + (t**3) * p3[0],
            (mt**3) * p0[1] + 3 * (mt**2) * t * p1[1] + 3 * mt * (t**2) * p2[1] + (t**3) * p3[1],
        ))
    return pts


def _expand_subpath(pts: list[tuple[float, float, int]]) -> list[tuple[float, float]]:
    out: list[tuple[float, float]] = []
    n = len(pts)
    i = 0
    while i < n:
        x, y, flg = pts[i]
        if not out:
            out.append((x, y))
        if (flg & 1) and i + 3 < n:
            out.extend(_sample_cubic((x, y), pts[i + 1][:2], pts[i + 2][:2], pts[i + 3][:2], steps=7))
            i += 3
        else:
            if out[-1] != (x, y):
                out.append((x, y))
            i += 1
    return out


def _parse_oom_coords(text: str | None) -> list[tuple[list[tuple[float, float]], bool, list[int]]]:
    """Return list of (points_um, is_closed, raw_flags) per subpath."""
    if not text:
        return []
    raw: list[tuple[float, float, int]] = []
    for tok in text.strip().split(";"):
        tok = tok.strip()
        if not tok:
            continue
        parts = tok.split()
        if len(parts) < 2:
            continue
        raw.append((float(parts[0]), float(parts[1]), int(parts[2]) if len(parts) >= 3 else 0))
    if not raw:
        return []
    subpaths: list[tuple[list[tuple[float, float]], bool, list[int]]] = []
    cur: list[tuple[float, float, int]] = []
    for x, y, flg in raw:
        cur.append((x, y, flg))
        if flg & 16:  # HolePoint / subpath break
            subpaths.append((_expand_subpath(cur), bool(cur[-1][2] & 2), [p[2] for p in cur]))
            cur = []
    if cur:
        subpaths.append((_expand_subpath(cur), bool(cur[-1][2] & 2), [p[2] for p in cur]))
    return [(sp, cl, fl) for sp, cl, fl in subpaths if len(sp) >= 1]


def _poly_area_centroid(ring: list[tuple[float, float]]) -> tuple[float, float, float]:
    if len(ring) < 3:
        xs, ys = [p[0] for p in ring], [p[1] for p in ring]
        return (0.0, sum(xs) / len(xs), sum(ys) / len(ys))
    a = cx = cy = 0.0
    n = len(ring)
    for i in range(n):
        x0, y0 = ring[i]
        x1, y1 = ring[(i + 1) % n]
        cross = x0 * y1 - x1 * y0
        a += cross
        cx += (x0 + x1) * cross
        cy += (y0 + y1) * cross
    a *= 0.5
    if abs(a) < 1e-6:
        xs, ys = [p[0] for p in ring], [p[1] for p in ring]
        return (0.0, sum(xs) / len(xs), sum(ys) / len(ys))
    return (abs(a), cx / (6.0 * a), cy / (6.0 * a))


def _clip_line_to_poly_scan(y_val: float, ring: list[tuple[float, float]]) -> list[float]:
    xs: list[float] = []
    n = len(ring)
    for i in range(n):
        x1, y1 = ring[i]
        x2, y2 = ring[(i + 1) % n]
        if (y1 <= y_val < y2) or (y2 <= y_val < y1):
            xs.append(x1 + (y_val - y1) * (x2 - x1) / (y2 - y1))
    xs.sort()
    return xs


def _hatch_subpaths(subpaths_pt, angle_rad: float, spacing_pt: float, lw_pt: float, rgb, shape: fitz.Shape):
    if spacing_pt <= 0.1 or not subpaths_pt:
        return
    ca, sa = math.cos(-angle_rad), math.sin(-angle_rad)
    ica, isa = math.cos(angle_rad), math.sin(angle_rad)
    rot_rings = []
    min_y, max_y = float("inf"), float("-inf")
    for ring in subpaths_pt:
        if len(ring) < 3:
            continue
        rr = []
        for x, y in ring:
            rx, ry = x * ca - y * sa, x * sa + y * ca
            rr.append((rx, ry))
            min_y, max_y = min(min_y, ry), max(max_y, ry)
        rot_rings.append(rr)
    if not rot_rings or max_y <= min_y:
        return
    y = math.floor(min_y / spacing_pt) * spacing_pt
    while y <= max_y:
        xs: list[float] = []
        for rr in rot_rings:
            xs.extend(_clip_line_to_poly_scan(y, rr))
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            xa, xb = xs[k], xs[k + 1]
            if xb - xa >= 0.2:
                shape.draw_line(
                    fitz.Point(xa * ica - y * isa, xa * isa + y * ica),
                    fitz.Point(xb * ica - y * isa, xb * isa + y * ica),
                )
        y += spacing_pt
    shape.finish(color=rgb, width=max(0.22, lw_pt), lineCap=0, closePath=False)


def _build_dashes_spec(line_el: ET.Element) -> str | None:
    """Convert OOM XML dash_length/break_length/dashes_in_group/in_group_break_length into PDF dash array."""
    if line_el.attrib.get("dashed") != "true":
        return None
    dash_pt = max(0.25, float(line_el.attrib.get("dash_length", "4000")) * UM_TO_PT)
    brk_pt = max(0.20, float(line_el.attrib.get("break_length", "1000")) * UM_TO_PT)
    n_grp = max(1, int(line_el.attrib.get("dashes_in_group", "1")))
    in_brk_pt = max(0.20, float(line_el.attrib.get("in_group_break_length", "500")) * UM_TO_PT)
    if n_grp <= 1:
        return f"[{dash_pt:.3f} {brk_pt:.3f}] 0"
    arr = []
    for k in range(n_grp):
        arr.append(f"{dash_pt:.3f}")
        arr.append(f"{(in_brk_pt if k < n_grp - 1 else brk_pt):.3f}")
    return "[" + " ".join(arr) + "] 0"


def _polyline_arc_positions(pts: list[tuple[float, float]]) -> tuple[list[float], float]:
    acc = [0.0]
    for i in range(len(pts) - 1):
        d = math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1])
        acc.append(acc[-1] + d)
    return acc, acc[-1]


def _sample_along_polyline(pts: list[tuple[float, float]], acc: list[float], dist: float) -> tuple[float, float, float]:
    """Return (x, y, tangent_angle_rad) in OOM Y-down coords at arc length `dist`."""
    total = acc[-1]
    if total <= 1e-6 or len(pts) < 2:
        return pts[0][0], pts[0][1], 0.0
    d = max(0.0, min(total, dist))
    for i in range(len(pts) - 1):
        if d <= acc[i + 1] + 1e-6 or i == len(pts) - 2:
            seg = acc[i + 1] - acc[i]
            if seg < 1e-6:
                continue
            t = max(0.0, min(1.0, (d - acc[i]) / seg))
            x = pts[i][0] + t * (pts[i + 1][0] - pts[i][0])
            y = pts[i][1] + t * (pts[i + 1][1] - pts[i][1])
            ang = math.atan2(pts[i + 1][1] - pts[i][1], pts[i + 1][0] - pts[i][0])
            return x, y, ang
    ang = math.atan2(pts[-1][1] - pts[-2][1], pts[-1][0] - pts[-2][0])
    return pts[-1][0], pts[-1][1], ang


def _compute_mid_symbol_spots(
    total_len: float,
    is_closed: bool,
    seg_len: float,
    end_len: float,
    per_spot: int,
    mid_dist: float,
    show_at_least_one: bool,
    min_count: int,
) -> list[float]:
    """Match upstream OpenOrienteering/mapper `LineSymbol::createMidSymbolRenderables` spot placement."""
    if per_spot <= 0 or seg_len <= 0 or total_len <= 1e-6:
        return []
    mid_len = (per_spot - 1) * mid_dist
    spots: list[float] = []

    if end_len == 0.0:
        if not is_closed:
            spots.append(0.0)
        avail = max(0.0, total_len - mid_len)
        raw = max(1.0, avail / (seg_len + mid_len))
        cnt = max(min_count, int(round(raw)))
        if cnt > 0:
            step = total_len / cnt
            for k in range(1, cnt + (0 if is_closed else 1)):
                s = k * step
                if s <= total_len + 1e-6:
                    spots.append(min(total_len, s))
        return spots

    if total_len <= mid_len:
        return [0.5 * total_len] if show_at_least_one else []
    segmented = max(0.0, total_len - 2.0 * end_len) - mid_len
    if segmented <= 1e-6:
        return [0.5 * total_len] if (show_at_least_one or min_count > 0) else []

    raw = segmented / (seg_len + mid_len)
    lo = int(math.floor(raw))
    hi = int(math.ceil(raw))
    if lo == 0:
        seg_count = 1 if (show_at_least_one or raw >= 0.5) else 0
    else:
        err_lo = abs(segmented / max(1, lo) - (seg_len + mid_len))
        err_hi = abs(segmented / max(1, hi) - (seg_len + mid_len))
        seg_count = lo if err_lo <= err_hi else hi
    seg_count = max(min_count, seg_count)
    if seg_count <= 0:
        return []
    if seg_count == 1:
        return [0.5 * total_len]
    first_center = end_len + 0.5 * mid_len
    last_center = total_len - end_len - 0.5 * mid_len
    if last_center < first_center:
        return [0.5 * total_len]
    step = (last_center - first_center) / (seg_count - 1)
    return [first_center + k * step for k in range(seg_count)]


def _stamp_point_symbol(
    pt_sym_el: ET.Element,
    cx_um: float,
    cy_um: float,
    rot_rad: float,
    sym_by_id: dict[str, ET.Element],
    colors: dict[int, tuple[float, float, float]],
    cmds: list[tuple[int, str, dict[str, Any]]],
    code_ctx: str,
) -> None:
    """Stamp a type='1' point_symbol at (cx_um, cy_um) rotated by rot_rad (exact OOM Y-down rotation)."""
    pt = pt_sym_el.find("./m:point_symbol", OOM_NS)
    if pt is None:
        return
    rotatable = pt.attrib.get("rotatable", "false") == "true"
    eff_rot = rot_rad if rotatable else 0.0
    cosr, sinr = math.cos(eff_rot), math.sin(eff_rot)

    ir = float(pt.attrib.get("inner_radius", "0"))
    ic = int(pt.attrib.get("inner_color", "-1"))
    ow = float(pt.attrib.get("outer_width", "0"))
    oc = int(pt.attrib.get("outer_color", "-1"))
    if ic >= 0 and ir > 0 and ic in colors:
        cmds.append((ic, "pt_circle", {"x": cx_um, "y": cy_um, "r_um": ir, "fill": colors[ic], "stroke": None, "w_um": 0, "code": code_ctx}))
    if oc >= 0 and ow > 0 and oc in colors:
        cmds.append((oc, "pt_circle", {"x": cx_um, "y": cy_um, "r_um": ir + ow * 0.5, "fill": None, "stroke": colors[oc], "w_um": ow, "code": code_ctx}))

    for el in pt.findall("./m:element", OOM_NS):
        sub_s = el.find("./m:symbol", OOM_NS)
        sub_o = el.find("./m:object", OOM_NS)
        if sub_s is None or sub_o is None:
            continue
        cs_el = sub_o.find("./m:coords", OOM_NS)
        sub_cs = _parse_oom_coords(cs_el.text if cs_el is not None else "")
        if not sub_cs:
            continue
        trans = []
        for sp, cl, fl in sub_cs:
            tsp = [(cx_um + px * cosr - py * sinr, cy_um + px * sinr + py * cosr) for px, py in sp]
            trans.append((tsp, cl, fl))
        _collect_oom_cmds(sub_s, trans, 0.0, sym_by_id, colors, cmds, code_ctx, text_str=None)


def _collect_oom_cmds(
    sym_el: ET.Element,
    subpaths_um: list[tuple[list[tuple[float, float]], bool, list[int]]],
    rotation: float,
    sym_by_id: dict[str, ET.Element],
    colors: dict[int, tuple[float, float, float]],
    cmds: list[tuple[int, str, dict[str, Any]]],
    code_override: str | None = None,
    text_str: str | None = None,
    h_align: int = 0,
    v_align: int = 0,
) -> int:
    """Collect PyMuPDF draw primitives for any OOM symbol. Returns count of primitives emitted."""
    stype = sym_el.attrib.get("type")
    code = code_override or sym_el.attrib.get("code", "")
    before = len(cmds)

    if stype == "16":  # Combined symbol
        comb = sym_el.find("./m:combined_symbol", OOM_NS)
        if comb is not None:
            for part in comb.findall("./m:part", OOM_NS):
                if part.attrib.get("private") == "true":
                    sub = part.find("./m:symbol", OOM_NS)
                    if sub is not None:
                        _collect_oom_cmds(sub, subpaths_um, rotation, sym_by_id, colors, cmds, code)
                else:
                    ref = part.attrib.get("symbol")
                    if ref and ref in sym_by_id:
                        _collect_oom_cmds(sym_by_id[ref], subpaths_um, rotation, sym_by_id, colors, cmds, code)
        return len(cmds) - before

    if stype == "4":  # Area symbol
        area = sym_el.find("./m:area_symbol", OOM_NS)
        if area is None:
            return 0
        ic = int(area.attrib.get("inner_color", "-1"))
        if ic >= 0 and ic in colors:
            cmds.append((ic, "area_fill", {"subpaths": subpaths_um, "rgb": colors[ic], "code": code}))
        for pat in area.findall("./m:pattern", OOM_NS):
            ptype = pat.attrib.get("type", "1")
            if ptype == "1":
                pc = int(pat.attrib.get("color", "-1"))
                if pc >= 0 and pc in colors:
                    cmds.append((pc, "area_hatch", {
                        "subpaths": subpaths_um,
                        "rgb": colors[pc],
                        "angle": float(pat.attrib.get("angle", "0")),
                        "spacing_um": float(pat.attrib.get("line_spacing", "1000")),
                        "width_um": float(pat.attrib.get("line_width", "150")),
                        "code": code,
                    }))
            elif ptype == "2":
                pat_sym = pat.find("./m:symbol", OOM_NS)
                if pat_sym is not None:
                    angle = float(pat.attrib.get("angle", "0"))
                    line_sp = max(120.0, float(pat.attrib.get("line_spacing", "750")))
                    line_off = float(pat.attrib.get("line_offset", "0"))
                    off_along = float(pat.attrib.get("offset_along_line", "0"))
                    pt_dist = max(120.0, float(pat.attrib.get("point_distance", "750")))
                    ca, sa = math.cos(-angle), math.sin(-angle)
                    ica, isa = math.cos(angle), math.sin(angle)
                    rot_rings = []
                    min_y, max_y = float("inf"), float("-inf")
                    for sp, _cl, _fl in subpaths_um:
                        if len(sp) < 3:
                            continue
                        rr = []
                        for x, y in sp:
                            rx, ry = x * ca - y * sa, x * sa + y * ca
                            rr.append((rx, ry))
                            min_y, max_y = min(min_y, ry), max(max_y, ry)
                        rot_rings.append(rr)
                    if rot_rings and max_y > min_y:
                        ry = math.floor((min_y - line_off) / line_sp) * line_sp + line_off
                        while ry <= max_y:
                            xs: list[float] = []
                            for rr in rot_rings:
                                xs.extend(_clip_line_to_poly_scan(ry, rr))
                            xs.sort()
                            for k in range(0, len(xs) - 1, 2):
                                xa, xb = xs[k], xs[k + 1]
                                rx = math.ceil((xa - off_along) / pt_dist) * pt_dist + off_along
                                while rx <= xb:
                                    wx = rx * ica - ry * isa
                                    wy = rx * isa + ry * ica
                                    _stamp_point_symbol(pat_sym, wx, wy, angle, sym_by_id, colors, cmds, f"{code}:pat2")
                                    rx += pt_dist
                            ry += line_sp
        return len(cmds) - before

    if stype == "2":  # Line symbol
        line = sym_el.find("./m:line_symbol", OOM_NS)
        if line is None:
            return 0
        lc = int(line.attrib.get("color", "-1"))
        lw = float(line.attrib.get("line_width", "0"))
        dashes_spec = _build_dashes_spec(line)
        cap_style = int(line.attrib.get("cap_style", "0"))
        join_style = int(line.attrib.get("join_style", "1"))
        if lc >= 0 and lw > 0 and lc in colors:
            cmds.append((lc, "line", {
                "subpaths": subpaths_um, "rgb": colors[lc], "width_um": lw,
                "dashes": dashes_spec, "cap": cap_style, "join": join_style, "code": code,
            }))
        borders = line.find("./m:borders", OOM_NS)
        if borders is not None:
            for bd in borders.findall("./m:border", OOM_NS):
                bc = int(bd.attrib.get("color", "-1"))
                bw = float(bd.attrib.get("width", "100"))
                bshift = float(bd.attrib.get("shift", "0"))
                if bc >= 0 and bw > 0 and bc in colors:
                    cmds.append((bc, "line_border", {
                        "subpaths": subpaths_um, "rgb": colors[bc], "width_um": bw,
                        "shift_um": lw * 0.5 + bshift, "code": code,
                    }))

        start_sym = line.find("./m:start_symbol/m:symbol", OOM_NS)
        end_sym = line.find("./m:end_symbol/m:symbol", OOM_NS)
        mid_sym = line.find("./m:mid_symbol/m:symbol", OOM_NS)
        dash_sym = line.find("./m:dash_symbol/m:symbol", OOM_NS)

        seg_len = float(line.attrib.get("segment_length", "4000"))
        end_len = float(line.attrib.get("end_length", "0"))
        per_spot = int(line.attrib.get("mid_symbols_per_spot", "1"))
        mid_dist = float(line.attrib.get("mid_symbol_distance", "0"))
        show_one = line.attrib.get("show_at_least_one_symbol", "true") == "true"
        min_cnt = int(line.attrib.get("minimum_mid_symbol_count", "0"))
        min_cnt_closed = int(line.attrib.get("minimum_mid_symbol_count_when_closed", "0"))

        for sp, is_closed, _fl in subpaths_um:
            if len(sp) < 2:
                continue
            acc, total_len = _polyline_arc_positions(sp)
            if start_sym is not None:
                sx, sy, sang = _sample_along_polyline(sp, acc, 0.0)
                _stamp_point_symbol(start_sym, sx, sy, sang, sym_by_id, colors, cmds, f"{code}:start")
            if end_sym is not None:
                ex, ey, eang = _sample_along_polyline(sp, acc, total_len)
                _stamp_point_symbol(end_sym, ex, ey, eang, sym_by_id, colors, cmds, f"{code}:end")
            if mid_sym is not None and seg_len > 0 and per_spot > 0:
                spots = _compute_mid_symbol_spots(
                    total_len, is_closed, seg_len, end_len, per_spot, mid_dist,
                    show_one, min_cnt_closed if is_closed else min_cnt,
                )
                mid_span = (per_spot - 1) * mid_dist
                for sc in spots:
                    for k in range(per_spot):
                        sk = sc - 0.5 * mid_span + k * mid_dist
                        mx, my, mang = _sample_along_polyline(sp, acc, sk)
                        _stamp_point_symbol(mid_sym, mx, my, mang, sym_by_id, colors, cmds, f"{code}:mid")
            if dash_sym is not None:
                for vx, vy in sp:
                    _stamp_point_symbol(dash_sym, vx, vy, 0.0, sym_by_id, colors, cmds, f"{code}:dash")
        return len(cmds) - before

    if stype == "1":  # Standalone Point symbol
        x0, y0 = subpaths_um[0][0][0]
        _stamp_point_symbol(sym_el, x0, y0, rotation, sym_by_id, colors, cmds, code)
        return len(cmds) - before

    if stype == "8" and text_str:  # Text symbol
        ts = sym_el.find("./m:text_symbol", OOM_NS)
        if ts is not None:
            font_el = ts.find("./m:font", OOM_NS)
            txt_el = ts.find("./m:text", OOM_NS)
            tc = int(txt_el.attrib.get("color", "11")) if txt_el is not None else 11
            size_um = float(font_el.attrib.get("size", "4000")) if font_el is not None else 4000.0
            if tc in colors:
                x0, y0 = subpaths_um[0][0][0]
                cmds.append((tc, "text", {
                    "x": x0, "y": y0, "size_um": size_um, "rgb": colors[tc],
                    "text": text_str, "h_align": h_align, "v_align": v_align, "code": code,
                }))
        return len(cmds) - before

    return 0


def _describe_symbol_xml(sym_el: ET.Element, sym_by_id: dict[str, ET.Element]) -> str:
    st = sym_el.attrib.get("type")
    if st == "16":
        parts = []
        for p in sym_el.findall("./m:combined_symbol/m:part", OOM_NS):
            if p.attrib.get("private") == "true":
                sub = p.find("./m:symbol", OOM_NS)
                if sub is not None:
                    parts.append(_describe_symbol_xml(sub, sym_by_id))
            else:
                ref = p.attrib.get("symbol")
                if ref in sym_by_id:
                    parts.append(_describe_symbol_xml(sym_by_id[ref], sym_by_id))
        return " + ".join(parts)
    if st == "4":
        ar = sym_el.find("./m:area_symbol", OOM_NS)
        tags = []
        if ar is not None:
            if int(ar.attrib.get("inner_color", "-1")) >= 0:
                tags.append("area_fill")
            for pt in ar.findall("./m:pattern", OOM_NS):
                tags.append(f"pattern_type_{pt.attrib.get('type')}")
        return ", ".join(tags) or "area(empty)"
    if st == "2":
        ln = sym_el.find("./m:line_symbol", OOM_NS)
        if ln is None:
            return "line(empty)"
        tags = []
        if int(ln.attrib.get("color", "-1")) >= 0 and float(ln.attrib.get("line_width", "0")) > 0:
            if ln.attrib.get("dashed") == "true":
                tags.append(f"dashed({ln.attrib.get('dash_length')}/{ln.attrib.get('break_length')})")
            else:
                tags.append(f"line(w={ln.attrib.get('line_width')})")
        if ln.find("./m:borders", OOM_NS) is not None:
            tags.append("borders")
        if ln.find("./m:mid_symbol", OOM_NS) is not None:
            seg = ln.attrib.get("segment_length", "0")
            per = ln.attrib.get("mid_symbols_per_spot", "1")
            if float(seg) > 0 and int(per) > 0:
                tags.append(f"mid_sym(per={per},seg={seg})")
            else:
                tags.append(f"mid_sym_disabled(per={per},seg={seg})")
        return ", ".join(tags) or "line(invisible)"
    if st == "1":
        return "point_symbol"
    if st == "8":
        return "text_symbol"
    return f"type_{st}"


def _write_symbol_coverage_report(
    sym_counts: Counter,
    sym_by_id: dict[str, ET.Element],
    emitted_by_sid: Counter[str],
    silent_drops: list[tuple[str, str]],
    out_md: Path,
    omap_name: str,
) -> None:
    lines = [
        f"# `{omap_name}` Symbol Coverage Audit (silent_drops={len(silent_drops)})",
        "",
        "| ID | Code | Name | Type | Objects | Primitives | XML Features | Status |",
        "|---:|---|---|---:|---:|---:|---|---|",
    ]
    for sid, cnt in sym_counts.most_common():
        if sid in (None, "-3") or sid not in sym_by_id:
            continue
        el = sym_by_id[sid]
        code = el.attrib.get("code", "")
        name = (el.attrib.get("name", "") or "Text").replace("|", "/")
        st = el.attrib.get("type", "")
        desc = _describe_symbol_xml(el, sym_by_id).replace("|", "/")
        emitted = emitted_by_sid.get(sid, 0)
        status = "RENDERED" if emitted > 0 else "DROPPED"
        lines.append(f"| `{sid}` | `{code}` | {name} | {st} | {cnt} | {emitted} | `{desc}` | **{status}** |")
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _render_grid_png(clean_pdf: Path, out_grid: Path, w_m: float, h_m: float, grid_step_m: float, dpi: int = 160) -> None:
    doc = fitz.open(clean_pdf)
    page = doc[0]
    w_pt, h_pt = page.rect.width, page.rect.height
    m_to_pt = w_pt / w_m
    shape = page.new_shape()
    step = int(grid_step_m)
    major = step * 5
    for gx in range(0, int(w_m) + 1, step):
        xp = gx * m_to_pt
        shape.draw_line(fitz.Point(xp, 0), fitz.Point(xp, h_pt))
        shape.finish(color=(0.0, 0.35, 0.78) if gx % major == 0 else (0.15, 0.55, 0.85),
                     width=0.75 if gx % major == 0 else 0.3, stroke_opacity=0.6, closePath=False)
        page.insert_text(fitz.Point(xp + 2, 11), f"{gx}", fontsize=8, color=(0, 0.25, 0.6))
    for gy in range(0, int(h_m) + 1, step):
        yp = gy * m_to_pt
        shape.draw_line(fitz.Point(0, yp), fitz.Point(w_pt, yp))
        shape.finish(color=(0.0, 0.35, 0.78) if gy % major == 0 else (0.15, 0.55, 0.85),
                     width=0.75 if gy % major == 0 else 0.3, stroke_opacity=0.6, closePath=False)
        page.insert_text(fitz.Point(3, yp + 9), f"{gy}", fontsize=8, color=(0, 0.25, 0.6))
    shape.commit()
    page.get_pixmap(dpi=dpi, alpha=False).save(out_grid)
    doc.close()


def _empty_features() -> dict[str, list]:
    return {
        "buildings_521": [], "oob_520": [], "impassable_veg_411": [], "water_301": [],
        "existing_oob_709": [], "underpasses_512": [], "canopies_522": [], "stairs_532": [],
        "impassable_walls_515": [], "impassable_fences_518": [], "passable_walls_513": [],
        "prominent_trees_417": [], "manmade_531": [], "crossing_points_519": [],
        "boulders_204": [], "cliffs_201": [], "raster_obstacles": [], "inpainted_patches": [],
    }


def _find_cjk_fontfile() -> str | None:
    for fp in (
        "C:/Windows/Fonts/msyh.ttc",
        "C:/Windows/Fonts/simhei.ttf",
        "C:/Windows/Fonts/simsun.ttc",
        "/System/Library/Fonts/PingFang.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    ):
        if Path(fp).exists():
            return fp
    return None


def parse_omap(
    in_path: Path,
    out_dir: Path,
    scale_override: int | None,
    grid_step: float,
    base_pdf: Path | None = None,
    strict_omap: bool = False,
    omap_part: str = "auto",
) -> dict[str, Any]:
    root = ET.parse(in_path).getroot()
    georef = root.find(".//m:georeferencing", OOM_NS)
    scale = scale_override or (int(georef.attrib.get("scale", "4000")) if georef is not None else 4000)
    um_to_m = scale * 1e-6

    colors = {
        int(c.attrib["priority"]): _cmyk_to_rgb(float(c.attrib["c"]), float(c.attrib["m"]), float(c.attrib["y"]), float(c.attrib["k"]))
        for c in root.findall(".//m:colors/m:color", OOM_NS)
    }
    sym_by_id = {s.attrib["id"]: s for s in root.findall(".//m:symbols/m:symbol", OOM_NS) if "id" in s.attrib}
    parts = root.findall(".//m:parts/m:part", OOM_NS)
    omap_parts: list[dict[str, Any]] = []
    selected_part: dict[str, Any] | None = None
    if parts:
        part_objs = [
            (i, p.attrib.get("name", ""), p.findall("./m:objects/m:object", OOM_NS) or p.findall(".//m:object", OOM_NS))
            for i, p in enumerate(parts)
        ]
        omap_parts = [{"index": i, "name": nm, "objects": len(po)} for i, nm, po in part_objs]
        if omap_part == "auto":
            best = max(part_objs, key=lambda x: len(x[2]))
            selected_part = {"index": best[0], "name": best[1], "objects": len(best[2])}
            objs = best[2]
        elif omap_part == "all":
            objs = [o for _i, _nm, po in part_objs for o in po]
            selected_part = {"index": "all", "name": "all", "objects": len(objs)}
        elif omap_part.isdigit():
            idx = int(omap_part)
            if not (0 <= idx < len(part_objs)):
                raise SystemExit(f"Invalid --omap-part index {idx}; file has {len(part_objs)} parts")
            chosen = part_objs[idx]
            selected_part = {"index": chosen[0], "name": chosen[1], "objects": len(chosen[2])}
            objs = chosen[2]
        else:
            matches = [x for x in part_objs if x[1] == omap_part]
            if not matches:
                raise SystemExit(f"Invalid --omap-part name {omap_part!r}; available={[x[1] for x in part_objs]}")
            chosen = matches[0]
            selected_part = {"index": chosen[0], "name": chosen[1], "objects": len(chosen[2])}
            objs = chosen[2]
    else:
        objs = root.findall(".//m:object", OOM_NS)

    raw_objs, raw_x, raw_y = [], [], []
    sym_counts: Counter[str | None] = Counter(o.attrib.get("symbol") for o in objs)
    for o in objs:
        sid = o.attrib.get("symbol")
        if sid is None or sid == "-3":
            continue
        cs_el = o.find("./m:coords", OOM_NS)
        subpaths = _parse_oom_coords(cs_el.text if cs_el is not None else None)
        if not subpaths:
            continue
        rot = float(o.attrib.get("rotation", "0") or 0.0)
        txt_el = o.find("./m:text", OOM_NS)
        txt_val = txt_el.text if txt_el is not None else None
        h_al = int(o.attrib.get("h_align", "0"))
        v_al = int(o.attrib.get("v_align", "0"))
        raw_objs.append((sid, subpaths, rot, txt_val, h_al, v_al))
        for sp, _cl, _fl in subpaths:
            for x, y in sp:
                raw_x.append(x)
                raw_y.append(y)

    rx_s, ry_s = sorted(raw_x), sorted(raw_y)
    qx1, qx99 = rx_s[int(0.005 * len(rx_s))], rx_s[min(len(rx_s) - 1, int(0.995 * len(rx_s)))]
    qy1, qy99 = ry_s[int(0.005 * len(ry_s))], ry_s[min(len(ry_s) - 1, int(0.995 * len(ry_s)))]
    buf_um = 80.0 / um_to_m
    parsed_objs, all_x, all_y = [], [], []
    for item in raw_objs:
        sid, subpaths, rot, txt_val, h_al, v_al = item
        xs_o = [x for sp, _, _ in subpaths for x, _ in sp]
        ys_o = [y for sp, _, _ in subpaths for _, y in sp]
        if min(xs_o) < qx1 - buf_um or max(xs_o) > qx99 + buf_um or min(ys_o) < qy1 - buf_um or max(ys_o) > qy99 + buf_um:
            continue
        parsed_objs.append(item)
        all_x.extend(xs_o)
        all_y.extend(ys_o)

    pad_um = int(round(10.0 / um_to_m))
    x0_um, y0_um = min(all_x) - pad_um, min(all_y) - pad_um
    w_um, h_um = (max(all_x) - min(all_x)) + 2 * pad_um, (max(all_y) - min(all_y)) + 2 * pad_um
    w_m, h_m = round(w_um * um_to_m, 2), round(h_um * um_to_m, 2)
    w_pt, h_pt = w_um * UM_TO_PT, h_um * UM_TO_PT

    to_pt = lambda xu, yu: fitz.Point((xu - x0_um) * UM_TO_PT, (yu - y0_um) * UM_TO_PT)
    to_m = lambda xu, yu: (round((xu - x0_um) * um_to_m, 2), round((yu - y0_um) * um_to_m, 2))

    cmds: list[tuple[int, str, dict[str, Any]]] = []
    emitted_by_sid: Counter[str] = Counter()
    silent_drops: list[tuple[str, str]] = []
    features = _empty_features()

    for sid, subpaths, rot, txt_val, h_al, v_al in parsed_objs:
        sym = sym_by_id.get(sid)
        if sym is None:
            continue
        code = sym.attrib.get("code", "")
        if base_pdf is None:
            n_emitted = _collect_oom_cmds(sym, subpaths, rot, sym_by_id, colors, cmds, code, txt_val, h_al, v_al)
            emitted_by_sid[sid] += n_emitted
            if n_emitted == 0:
                silent_drops.append((sid, code))

        outer = subpaths[0][0]
        outer_m = [to_m(x, y) for x, y in outer]
        if code.startswith("521") and len(outer) >= 3:
            a, cx, cy = _poly_area_centroid(outer)
            features["buildings_521"].append({"cx": to_m(cx, cy)[0], "cy": to_m(cx, cy)[1], "pts": outer_m})
        elif code.startswith("520") and len(outer) >= 3:
            a, cx, cy = _poly_area_centroid(outer)
            features["oob_520"].append({"cx": to_m(cx, cy)[0], "cy": to_m(cx, cy)[1], "pts": outer_m})
        elif code.startswith("411") and len(outer) >= 3:
            a, cx, cy = _poly_area_centroid(outer)
            features["impassable_veg_411"].append({"cx": to_m(cx, cy)[0], "cy": to_m(cx, cy)[1], "pts": outer_m})
        elif code.startswith("301") and len(outer) >= 3:
            a, cx, cy = _poly_area_centroid(outer)
            features["water_301"].append({"cx": to_m(cx, cy)[0], "cy": to_m(cx, cy)[1], "pts": outer_m})
        elif (code.startswith("709") or code.startswith("708")) and len(outer) >= 3:
            a, cx, cy = _poly_area_centroid(outer)
            features["existing_oob_709"].append({"code": code, "cx": to_m(cx, cy)[0], "cy": to_m(cx, cy)[1], "pts": outer_m})
        elif code.startswith("512"):
            features["underpasses_512"].append({"code": code, "pts": outer_m})
        elif code.startswith("522") and len(outer) >= 3:
            features["canopies_522"].append({"pts": outer_m})
        elif code.startswith("532"):
            features["stairs_532"].append({"pts": outer_m})
        elif code.startswith("515"):
            features["impassable_walls_515"].append({"pts": outer_m})
        elif code.startswith("518"):
            features["impassable_fences_518"].append({"pts": outer_m})
        elif code.startswith("513"):
            features["passable_walls_513"].append({"pts": outer_m})
        elif code.startswith("417"):
            features["prominent_trees_417"].append({"x": outer_m[0][0], "y": outer_m[0][1]})
        elif code.startswith("531"):
            features["manmade_531"].append({"x": outer_m[0][0], "y": outer_m[0][1]})
        elif code.startswith("519"):
            features["crossing_points_519"].append({"x": outer_m[0][0], "y": outer_m[0][1]})

    clean_pdf, clean_png, grid_png = out_dir / "base_clean.pdf", out_dir / "base_clean.png", out_dir / "base_grid.png"

    if base_pdf is not None:
        shutil.copy2(base_pdf, clean_pdf)
        ext_doc = fitz.open(clean_pdf)
        ext_doc[0].get_pixmap(dpi=180, alpha=False).save(clean_png)
        ext_doc.close()
        _render_grid_png(clean_pdf, grid_png, w_m, h_m, grid_step)
        return {
            "channel": "omap", "render_backend": "external_base_pdf", "silent_drops": 0,
            "omap_parts": omap_parts, "selected_part": selected_part,
            "source": str(in_path), "scale": scale, "um_to_m": um_to_m,
            "x0_um": x0_um, "y0_um": y0_um, "width_m": w_m, "height_m": h_m,
            "width_mm": round(w_um * UM_TO_MM, 2), "height_mm": round(h_um * UM_TO_MM, 2),
            "counts": {k: len(v) for k, v in features.items()}, "features": features,
        }

    if strict_omap and silent_drops:
        sample = ", ".join(f"(sid={sid}, code={code})" for sid, code in silent_drops[:10])
        raise SystemExit(f"[strict-omap] {len(silent_drops)} silent drops detected: {sample}")

    cmds.sort(key=lambda item: item[0], reverse=True)
    doc = fitz.open()
    page = doc.new_page(width=w_pt, height=h_pt)
    page.draw_rect(page.rect, color=None, fill=(1, 1, 1))
    shape = page.new_shape()
    text_cmds = []

    for _p, kind, d in cmds:
        if kind == "area_fill":
            sps = [[to_pt(x, y) for x, y in sp] for sp, _cl, _fl in d["subpaths"] if len(sp) >= 3]
            if not sps:
                continue
            for sp in sps:
                shape.draw_polyline(sp)
                shape.draw_line(sp[-1], sp[0])
            shape.finish(color=None, fill=d["rgb"], even_odd=True, closePath=True)
        elif kind == "area_hatch":
            sps = [[(to_pt(x, y).x, to_pt(x, y).y) for x, y in sp] for sp, _cl, _fl in d["subpaths"] if len(sp) >= 3]
            _hatch_subpaths(sps, d["angle"], d["spacing_um"] * UM_TO_PT, d["width_um"] * UM_TO_PT, d["rgb"], shape)
        elif kind == "line":
            w_l = max(0.22, d["width_um"] * UM_TO_PT)
            for sp, is_closed, _fl in d["subpaths"]:
                if len(sp) >= 2:
                    shape.draw_polyline([to_pt(x, y) for x, y in sp])
                    shape.finish(
                        color=d["rgb"], width=w_l, dashes=d["dashes"],
                        lineJoin=1 if d["join"] == 1 else 0,
                        lineCap=1 if d["cap"] == 1 else 0,
                        closePath=is_closed,
                    )
        elif kind == "line_border":
            sh_pt = d["shift_um"] * UM_TO_PT
            w_bd = max(0.22, d["width_um"] * UM_TO_PT)
            for sp, is_closed, _fl in d["subpaths"]:
                if len(sp) < 2:
                    continue
                pts = [to_pt(x, y) for x, y in sp]
                for side in (-1.0, 1.0):
                    off = []
                    for i, pt_i in enumerate(pts):
                        dx = pts[min(len(pts) - 1, i + 1)].x - pts[max(0, i - 1)].x
                        dy = pts[min(len(pts) - 1, i + 1)].y - pts[max(0, i - 1)].y
                        ln = math.hypot(dx, dy) or 1.0
                        off.append(fitz.Point(pt_i.x + side * sh_pt * (-dy / ln), pt_i.y + side * sh_pt * (dx / ln)))
                    shape.draw_polyline(off)
                    shape.finish(color=d["rgb"], width=w_bd, lineJoin=1, lineCap=0, closePath=is_closed)
        elif kind == "pt_circle":
            shape.draw_circle(to_pt(d["x"], d["y"]), max(0.25, d["r_um"] * UM_TO_PT))
            shape.finish(
                color=d["stroke"], fill=d["fill"],
                width=max(0.22, d["w_um"] * UM_TO_PT) if d["stroke"] else 0,
            )
        elif kind == "text":
            text_cmds.append(d)

    shape.commit()
    cjk_ff = _find_cjk_fontfile()
    cjk_fontname = None
    if cjk_ff:
        page.insert_font(fontname="cjk", fontfile=cjk_ff)
        cjk_fontname = "cjk"
    for td in text_cmds:
        pt = to_pt(td["x"], td["y"])
        fs = td["size_um"] * UM_TO_PT
        has_cjk = any(ord(ch) > 0x7F for ch in (td["text"] or ""))
        fname = cjk_fontname if (has_cjk and cjk_fontname) else "helv"
        for li, line_s in enumerate((td["text"] or "").splitlines()):
            page.insert_text(fitz.Point(pt.x, pt.y + li * fs * 1.1), line_s, fontsize=fs, fontname=fname, color=td["rgb"])

    doc.save(clean_pdf)
    page.get_pixmap(dpi=180, alpha=False).save(clean_png)
    doc.close()
    _render_grid_png(clean_pdf, grid_png, w_m, h_m, grid_step)
    _write_symbol_coverage_report(sym_counts, sym_by_id, emitted_by_sid, silent_drops, out_dir / "symbol_coverage.md", in_path.name)
    return {
        "channel": "omap", "render_backend": "python_oom_xml", "silent_drops": len(silent_drops),
        "omap_parts": omap_parts, "selected_part": selected_part,
        "source": str(in_path), "scale": scale, "um_to_m": um_to_m,
        "x0_um": x0_um, "y0_um": y0_um, "width_m": w_m, "height_m": h_m,
        "width_mm": round(w_um * UM_TO_MM, 2), "height_mm": round(h_um * UM_TO_MM, 2),
        "counts": {k: len(v) for k, v in features.items()}, "features": features,
    }


def parse_pdf(in_path: Path, out_dir: Path, scale: int, width_m_ov: float | None, height_m_ov: float | None, grid_step: float) -> dict[str, Any]:
    doc = fitz.open(in_path)
    page = doc[0]
    w_pt, h_pt = page.rect.width, page.rect.height
    w_mm, h_mm = w_pt / MM_TO_PT, h_pt / MM_TO_PT
    w_m = width_m_ov or round(w_mm * scale / 1000.0, 2)
    h_m = height_m_ov or round(h_mm * scale / 1000.0, 2)
    pt_to_m_x, pt_to_m_y = w_m / w_pt, h_m / h_pt
    min_veg_area_m2 = max(25.0, (scale / 1000.0) ** 2 * 1.2)

    features = _empty_features()
    for d in page.get_drawings():
        fill = d.get("fill")
        stroke = d.get("color")
        rect = d.get("rect")
        if rect is None:
            continue
        rw_m, rh_m = rect.width * pt_to_m_x, rect.height * pt_to_m_y
        pts_m = []
        for item in d.get("items", []):
            if item[0] == "l":
                pts_m.append((round(item[1].x * pt_to_m_x, 2), round(item[1].y * pt_to_m_y, 2)))
                pts_m.append((round(item[2].x * pt_to_m_x, 2), round(item[2].y * pt_to_m_y, 2)))
            elif item[0] == "re":
                r = item[1]
                pts_m = [(round(r.x0 * pt_to_m_x, 2), round(r.y0 * pt_to_m_y, 2)),
                         (round(r.x1 * pt_to_m_x, 2), round(r.y0 * pt_to_m_y, 2)),
                         (round(r.x1 * pt_to_m_x, 2), round(r.y1 * pt_to_m_y, 2)),
                         (round(r.x0 * pt_to_m_x, 2), round(r.y1 * pt_to_m_y, 2))]
        if not pts_m:
            pts_m = [(round(rect.x0 * pt_to_m_x, 2), round(rect.y0 * pt_to_m_y, 2)),
                     (round(rect.x1 * pt_to_m_x, 2), round(rect.y0 * pt_to_m_y, 2)),
                     (round(rect.x1 * pt_to_m_x, 2), round(rect.y1 * pt_to_m_y, 2)),
                     (round(rect.x0 * pt_to_m_x, 2), round(rect.y1 * pt_to_m_y, 2))]
        cx_m = round(((rect.x0 + rect.x1) * 0.5) * pt_to_m_x, 2)
        cy_m = round(((rect.y0 + rect.y1) * 0.5) * pt_to_m_y, 2)

        if fill:
            r, g, b = fill[:3]
            if b > 0.65 and r < 0.35:
                features["water_301"].append({"cx": cx_m, "cy": cy_m, "pts": pts_m})
            elif 0.25 <= r <= 0.65 and 0.35 <= g <= 0.65 and b < 0.22 and g >= r:
                features["oob_520"].append({"cx": cx_m, "cy": cy_m, "pts": pts_m})
            elif g > 0.45 and r < 0.25 and b < 0.35 and rw_m * rh_m > min_veg_area_m2:
                features["impassable_veg_411"].append({"cx": cx_m, "cy": cy_m, "pts": pts_m})
            elif r < 0.25 and g < 0.25 and b < 0.25 and rw_m < 14 and rh_m < 14:
                features["boulders_204"].append({"x": cx_m, "y": cy_m})
            elif 0.35 <= r <= 0.65 and abs(r - g) < 0.08 and abs(g - b) < 0.08 and rw_m * rh_m > 30:
                features["buildings_521"].append({"cx": cx_m, "cy": cy_m, "pts": pts_m})
        elif stroke:
            r, g, b = stroke[:3]
            if r < 0.2 and g < 0.2 and b < 0.2 and (d.get("width") or 0) >= 1.2:
                features["cliffs_201"].append({"pts": pts_m})

    clean_pdf, clean_png, grid_png = out_dir / "base_clean.pdf", out_dir / "base_clean.png", out_dir / "base_grid.png"
    if clean_pdf.exists():
        clean_pdf.chmod(0o666)
    shutil.copyfile(in_path, clean_pdf)
    page.get_pixmap(dpi=180, alpha=False).save(clean_png)
    doc.close()
    _render_grid_png(clean_pdf, grid_png, w_m, h_m, grid_step)
    return {
        "channel": "pdf", "source": str(in_path), "scale": scale,
        "width_m": w_m, "height_m": h_m, "width_mm": round(w_mm, 2), "height_mm": round(h_mm, 2),
        "counts": {k: len(v) for k, v in features.items()}, "features": features,
    }


def parse_raster(in_path: Path, out_dir: Path, scale: int, width_m_ov: float | None, height_m_ov: float | None, grid_step: float) -> dict[str, Any]:
    im = Image.open(in_path).convert("RGB")
    pw, ph = im.size
    if width_m_ov and height_m_ov:
        w_m, h_m = width_m_ov, height_m_ov
        w_mm, h_mm = w_m * 1000.0 / scale, h_m * 1000.0 / scale
    else:
        dpi_x = (im.info.get("dpi") or (200, 200))[0] or 200
        w_mm = pw * 25.4 / dpi_x
        h_mm = ph * 25.4 / dpi_x
        w_m = width_m_ov or round(w_mm * scale / 1000.0, 2)
        h_m = height_m_ov or round(h_mm * scale / 1000.0, 2)

    w_pt, h_pt = w_mm * MM_TO_PT, h_mm * MM_TO_PT
    clean_pdf, clean_png, grid_png = out_dir / "base_clean.pdf", out_dir / "base_clean.png", out_dir / "base_grid.png"
    im.save(clean_png)

    doc = fitz.open()
    page = doc.new_page(width=w_pt, height=h_pt)
    page.insert_image(page.rect, filename=str(clean_png))
    doc.save(clean_pdf)
    doc.close()
    _render_grid_png(clean_pdf, grid_png, w_m, h_m, grid_step)

    features = _empty_features()
    cell_m = 4.0 if scale <= 12000 else 6.0
    cols = max(1, int(w_m / cell_m))
    rows = max(1, int(h_m / cell_m))
    small = im.resize((cols, rows), Image.Resampling.BILINEAR)
    px = small.load()
    for r_i in range(rows):
        for c_i in range(cols):
            r, g, b = px[c_i, r_i]
            kind = None
            if b > 175 and r < 90:
                kind = "water"
            elif 85 <= r <= 185 and 100 <= g <= 198 and b <= 105 and g >= r - 5 and (g - b) >= 45:
                kind = "olive_520"
            elif r < 95 and 90 <= g <= 190 and b < 115 and (g - r) >= 30 and (g - b) >= 20:
                kind = "dense_veg_410"
            elif 62 <= r <= 155 and abs(r - g) <= 15 and abs(g - b) <= 15:
                kind = "building"
            if kind:
                x_m = round((c_i + 0.5) * cell_m, 2)
                y_m = round((r_i + 0.5) * cell_m, 2)
                features["raster_obstacles"].append({"kind": kind, "x": x_m, "y": y_m, "radius_m": cell_m * 0.6})

    return {
        "channel": "raster", "source": str(in_path), "scale": scale, "raster_cell_m": cell_m,
        "width_m": w_m, "height_m": h_m, "width_mm": round(w_mm, 2), "height_mm": round(h_mm, 2),
        "counts": {k: len(v) for k, v in features.items()}, "features": features,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Parse .omap, vector .pdf, or raster image into unified base + features.json")
    ap.add_argument("--input", required=True, type=Path, help="Input map (.omap, .pdf, .png, .jpg)")
    ap.add_argument("--out-dir", required=True, type=Path, help="Output directory")
    ap.add_argument("--scale", type=int, default=None, help="Map scale denominator (e.g. 10000, 15000, 4000)")
    ap.add_argument("--width-m", type=float, default=None, help="Override map ground width in meters")
    ap.add_argument("--height-m", type=float, default=None, help="Override map ground height in meters")
    ap.add_argument("--grid-step", type=float, default=100.0, help="Coordinate grid spacing in meters (default 100)")
    ap.add_argument("--base-pdf", type=Path, default=None, help="Optional OOM-exported vector PDF to bypass Python .omap rendering")
    ap.add_argument("--strict-omap", action="store_true", help="Exit non-zero if any .omap symbol produces 0 rendered primitives")
    ap.add_argument("--omap-part", type=str, default="auto", help="Which .omap <part> to parse: auto (largest), all, index, or name")
    ap.add_argument("--inpainted-patches", type=Path, default=None, help="Optional JSON of stripped-overprint inpainted patches")
    ap.add_argument("--emit-tiles", action="store_true", help="Also render zoomed fine-grid tiles into <out_dir>/tiles/")
    args = ap.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    ext = args.input.suffix.lower()
    if ext == ".omap":
        meta = parse_omap(args.input, args.out_dir, args.scale, args.grid_step, base_pdf=args.base_pdf, strict_omap=args.strict_omap, omap_part=args.omap_part)
    elif ext == ".pdf":
        meta = parse_pdf(args.input, args.out_dir, args.scale or 10000, args.width_m, args.height_m, args.grid_step)
    elif ext in (".png", ".jpg", ".jpeg", ".bmp"):
        meta = parse_raster(args.input, args.out_dir, args.scale or 4000, args.width_m, args.height_m, args.grid_step)
    else:
        raise SystemExit(f"Unsupported map format: {ext}")

    if args.inpainted_patches and args.inpainted_patches.exists():
        patches = json.loads(args.inpainted_patches.read_text(encoding="utf-8"))
        if isinstance(patches, list):
            meta["features"]["inpainted_patches"] = patches
            meta["counts"]["inpainted_patches"] = len(patches)

    (args.out_dir / "features.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    if args.emit_tiles:
        from slice_tiles import render_tiles
        render_tiles(
            args.out_dir / "base_clean.pdf",
            float(meta["width_m"]),
            float(meta["height_m"]),
            args.out_dir / "tiles",
            scale=int(meta.get("scale", 10000)),
        )
    print(f"Parsed [{meta['channel']}] 1:{meta['scale']} ({meta['width_m']}x{meta['height_m']} m) -> {args.out_dir}")
    print("Feature counts:", {k: v for k, v in meta["counts"].items() if v > 0})


if __name__ == "__main__":
    main()
