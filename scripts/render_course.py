"""
Render ISOM 2017-2 (Middle/Long) & ISSprOM 2019-2 (Sprint) competition deliverables:
  1. pure_course_map.{pdf,png}      - Pure sculpted white-edge competition map (zero sidebar)
2. event_sheet.{pdf,png}          - Full event sheet (dark banner + IOF CD table + legend + scale + N arrow)
  3. verify_contact_sheet.png       - Per-control zoomed inspection grid (55x55 m sprint, 130x130 m forest)
"""
from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path
from typing import Any

import fitz
from PIL import Image, ImageDraw, ImageFont

from iof_cd_2024 import load_dictionary
from iof_symbols import IOFSymbolRenderer

MM_TO_PT = 72.0 / 25.4
IOF_PURPLE = (176 / 255.0, 28 / 255.0, 168 / 255.0)
STROKE_OPACITY = 0.84
HELV_DIGIT_CAP_RATIO = 0.718
CD_COLUMNS = ("C", "D", "E", "F", "G", "H")
CD_CODE_RE = re.compile(r"([0-9]+(?:\.[0-9]+)?)([NSEW]{1,2})?")
CD_RENDER_BASE_MAP = {
    "5.21": "5.23",
    "5.22": "5.24",
    "5.23": "5.25",
    "11.1": "11.7",
    "12.1": "11.1",
    "12.4": "11.4",
    "12.5": "11.5",
    "12.6": "11.6",
    "12.7": "11.8",
    "12.8": "11.9",
    "12.9": "11.10",
    "12.10": "11.11",
    "12.11": "11.12",
    "12.12": "11.14",
    "12.13": "11.13",
    "12.14": "11.15",
    "13.1": "12.1",
    "13.2": "12.2",
    "14.1": "13.6",
    "16.1": "14.1",
    "16.3": "14.3",
}
CD_RENDER_DIRECT_BASES = {
    "1.4", "1.6", "1.10", "1.11", "1.13", "1.14",
    "2.1", "2.4", "2.5", "2.6",
    "3.5", "3.11",
    "4.1", "4.3", "4.5", "4.6", "4.8", "4.9",
    "5.1", "5.2", "5.4", "5.8", "5.9", "5.10", "5.11", "5.12", "5.20",
    "10.1", "10.2",
}
CD_RENDER_DIRECTIONAL_BASES = {"11.1", "11.4", "11.5", "11.6", "11.8", "11.14"}


def _iof_standard(course: dict[str, Any]) -> str:
    raw = str(course.get("iof_standard", "2024")).strip()
    return "2018" if raw.lower() in ("2018", "legacy") else "2024"


def _cd_indexes(data: dict[str, Any]) -> tuple[dict[tuple[str, str], str], dict[tuple[str, str], set[str]]]:
    direct: dict[tuple[str, str], str] = {}
    aliases: dict[tuple[str, str], set[str]] = {}
    for symbol in data["symbols"]:
        code = str(symbol.get("code", ""))
        column = str(symbol.get("column", "")).upper()
        direct[(column, code)] = code
        for alias in symbol.get("aliases", []):
            aliases.setdefault((column, str(alias).upper()), set()).add(code)
    return direct, aliases


def _split_cd_code(raw: str) -> tuple[str, str]:
    text = str(raw or "").strip().upper()
    match = CD_CODE_RE.fullmatch(text)
    if not match:
        return text, ""
    return match.group(1), match.group(2) or ""


def _resolve_cd_code(
    raw: str,
    column: str,
    standard: str,
    data: dict[str, Any],
    direct: dict[tuple[str, str], str],
    aliases: dict[tuple[str, str], set[str]],
) -> tuple[str, str | None]:
    text = str(raw or "").strip().upper()
    base, direction = _split_cd_code(text)
    canonical_base = direct.get((column, base))
    if canonical_base is None:
        candidates = sorted(aliases.get((column, base), ()))
        canonical_base = candidates[0] if candidates else None
    if canonical_base is None:
        return text, None
    canonical = f"{canonical_base}{direction}"
    display = text if standard == "2018" else canonical
    return display, canonical


def _cd_render_code(canonical: str | None) -> str | None:
    if not canonical:
        return None
    base, direction = _split_cd_code(canonical)
    render_base = CD_RENDER_BASE_MAP.get(base)
    if render_base is None and base in CD_RENDER_DIRECT_BASES:
        render_base = base
    if render_base is None:
        return None
    if direction and render_base not in CD_RENDER_DIRECTIONAL_BASES:
        return None
    return f"{render_base}{direction}"


def _draw_unknown_cd(page: fitz.Page, text: str, cx_pt: float, cy_pt: float, cell: float) -> None:
    page.insert_text(
        fitz.Point(cx_pt - cell * 0.16, cy_pt + cell * 0.13),
        "?",
        fontname="hebo",
        fontsize=cell * 0.40,
        color=(0.68, 0.06, 0.06),
    )
    page.insert_text(
        fitz.Point(cx_pt - cell * 0.30, cy_pt + cell * 0.37),
        text[:10],
        fontname="helv",
        fontsize=cell * 0.13,
        color=(0.68, 0.06, 0.06),
    )


def _find_cjk_fontfile(bold: bool = False) -> str | None:
    candidates = (
        [
            r"C:\Windows\Fonts\msyhbd.ttc",
            r"C:\Windows\Fonts\simhei.ttf",
            r"C:\Windows\Fonts\msyh.ttc",
            "/System/Library/Fonts/PingFang.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        ]
        if bold
        else [
            r"C:\Windows\Fonts\msyh.ttc",
            r"C:\Windows\Fonts\simhei.ttf",
            r"C:\Windows\Fonts\simsun.ttc",
            "/System/Library/Fonts/PingFang.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        ]
    )
    for fp in candidates:
        if Path(fp).exists():
            return fp
    return None


def _has_non_ascii(text: str) -> bool:
    return any(ord(ch) > 0x7F for ch in text)


def _setup_cjk_fonts(page: fitz.Page) -> dict[bool, tuple[str, fitz.Font | None]]:
    """Register CJK fonts on page if available and return (fontname, fitz.Font) by bold flag."""
    reg_ff = _find_cjk_fontfile(bold=False)
    bold_ff = _find_cjk_fontfile(bold=True) or reg_ff
    mapping: dict[bool, tuple[str, fitz.Font | None]] = {}
    if reg_ff:
        page.insert_font(fontname="cjk_reg", fontfile=reg_ff)
        mapping[False] = ("cjk_reg", fitz.Font(fontfile=reg_ff))
    else:
        mapping[False] = ("helv", None)
    if bold_ff:
        page.insert_font(fontname="cjk_bold", fontfile=bold_ff)
        mapping[True] = ("cjk_bold", fitz.Font(fontfile=bold_ff))
    else:
        mapping[True] = ("hebo", None)
    return mapping


def _measure_text(text: str, fs: float, bold: bool, cjk_fonts: dict[bool, tuple[str, fitz.Font | None]]) -> tuple[str, float]:
    if _has_non_ascii(text):
        fname, fobj = cjk_fonts.get(bold, ("hebo" if bold else "helv", None))
        if fobj is not None:
            return fname, fobj.text_length(text, fontsize=fs)
    fname = "hebo" if bold else "helv"
    return fname, fitz.get_text_length(text, fontname=fname, fontsize=fs)


def _select_scale_bar_m(m_per_mm: float, fit_scale: float) -> tuple[int, float]:
    """Select scale bar length in meters so rendered bar stays <= 46 mm and near 38 mm."""
    candidates = [50, 100, 200, 250, 400, 500, 800, 1000, 1200, 1500]
    valid = []
    for cand in candidates:
        w_mm = (cand / m_per_mm) * fit_scale
        if w_mm <= 46.0:
            valid.append((abs(w_mm - 38.0), cand, w_mm))
    if valid:
        valid.sort(key=lambda x: x[0])
        _, best_m, best_w = valid[0]
        return best_m, best_w
    fallback_m = 50
    return fallback_m, (fallback_m / m_per_mm) * fit_scale


def load_ui_font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    candidates = [
        r"C:\Windows\Fonts\msyhbd.ttc" if bold else r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
        "/System/Library/Fonts/PingFang.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc" if bold else "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for fp in candidates:
        if Path(fp).exists():
            try:
                return ImageFont.truetype(fp, size)
            except OSError:
                pass
    return ImageFont.load_default()


def get_nw_y(pt: dict[str, Any]) -> float:
    return float(pt["y_m_from_north"] if "y_m_from_north" in pt else pt["y_m_nw"])


def overprint_specs(scale: int) -> dict[str, float]:
    if scale >= 14000:  # ISOM 1:15,000
        return {
            "start_r": 6.0 / math.sqrt(3.0),
            "ctrl_r": 2.5,
            "fin_in": 2.25,
            "fin_out": 3.25,
            "lw": 0.35,
            "num_cap_mm": 4.0,
            "num_halo_mm": 0.25,
        }
    if scale >= 8000:  # ISOM 1:10,000 (150% enlargement)
        return {
            "start_r": 7.0 / math.sqrt(3.0),
            "ctrl_r": 3.0,
            "fin_in": 2.5,
            "fin_out": 3.5,
            "lw": 0.35,
            "num_cap_mm": 6.0,
            "num_halo_mm": 0.25,
        }
    # ISSprOM 1:4,000
    return {
        "start_r": 7.0 / math.sqrt(3.0),
        "ctrl_r": 3.0,
        "fin_in": 2.5,
        "fin_out": 3.5,
        "lw": 0.35,
        "num_cap_mm": 4.0,
        "num_halo_mm": 0.15,
    }


def compute_course_stats(course: dict[str, Any]) -> dict[str, Any]:
    pts = course["points"]
    legs = []
    total = 0.0
    for i in range(len(pts) - 1):
        d = math.hypot(float(pts[i + 1]["x_m"]) - float(pts[i]["x_m"]), get_nw_y(pts[i + 1]) - get_nw_y(pts[i]))
        total += d
        legs.append({"from": pts[i]["id"], "to": pts[i + 1]["id"], "distance_m": round(d, 1)})
    turns = []
    for i in range(1, len(pts) - 1):
        p0 = (float(pts[i - 1]["x_m"]), get_nw_y(pts[i - 1]))
        p1 = (float(pts[i]["x_m"]), get_nw_y(pts[i]))
        p2 = (float(pts[i + 1]["x_m"]), get_nw_y(pts[i + 1]))
        v1, v2 = (p0[0] - p1[0], p0[1] - p1[1]), (p2[0] - p1[0], p2[1] - p1[1])
        n1, n2 = math.hypot(*v1) or 1.0, math.hypot(*v2) or 1.0
        turns.append(math.degrees(math.acos(max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / (n1 * n2))))))
    taped_pts = (course.get("start_taped_route") or {}).get("nw") or []
    taped_m = sum(math.hypot(taped_pts[i + 1][0] - taped_pts[i][0], taped_pts[i + 1][1] - taped_pts[i][1]) for i in range(len(taped_pts) - 1))
    disc = course.get("discipline", "middle")
    detour = 1.42 if disc == "long" else (1.36 if disc == "sprint" else 1.28)
    return {
        "straight_distance_m": round(total, 1),
        "straight_distance_km": round(total / 1000.0, 2),
        "est_run_km": round(total * detour / 1000.0, 2),
        "taped_start_m": round(taped_m, 1),
        "control_count": len(pts) - 2,
        "min_turn_deg": round(min(turns) if turns else 180.0, 1),
        "legs": legs,
    }


def compute_label_positions(points: list[dict[str, Any]], offset_m: float) -> dict[int, tuple[float, float]]:
    out = {}
    for idx in range(1, len(points) - 1):
        px, py = float(points[idx]["x_m"]), get_nw_y(points[idx])
        v1 = (float(points[idx - 1]["x_m"]) - px, get_nw_y(points[idx - 1]) - py)
        v2 = (float(points[idx + 1]["x_m"]) - px, get_nw_y(points[idx + 1]) - py)
        n1, n2 = math.hypot(*v1) or 1.0, math.hypot(*v2) or 1.0
        u1, u2 = (v1[0] / n1, v1[1] / n1), (v2[0] / n2, v2[1] / n2)
        bx, by = -(u1[0] + u2[0]), -(u1[1] + u2[1])
        bn = math.hypot(bx, by)
        bx, by = (-u1[1], u1[0]) if bn < 0.25 else (bx / bn, by / bn)
        best, best_sc = (px + bx * offset_m, py + by * offset_m), -1e9
        for k in range(12):
            ang = math.atan2(by, bx) + (k - 6) * (math.pi / 6.0)
            cx, cy = px + math.cos(ang) * offset_m, py + math.sin(ang) * offset_m
            d_pts = min(math.hypot(cx - float(points[j]["x_m"]), cy - get_nw_y(points[j])) for j in range(len(points)) if j != idx)
            d_in = abs((cx - px) * (-u1[1]) + (cy - py) * u1[0])
            d_out = abs((cx - px) * (-u2[1]) + (cy - py) * u2[0])
            sc = min(d_pts, offset_m * 1.8) + min(d_in, d_out) * 1.4 + max(0.0, math.cos(ang) * bx + math.sin(ang) * by) * (offset_m * 0.3)
            if sc > best_sc:
                best_sc, best = sc, (cx, cy)
        out[idx] = best
    return out


def apply_white_edge_mask(page: fitz.Page, mask_nw: list, m_to_pt, map_rect: fitz.Rect) -> None:
    if not mask_nw:
        return
    mask_pts = [m_to_pt(x, y) for x, y in mask_nw]
    shape = page.new_shape()
    outer = [
        fitz.Point(map_rect.x0 - 3, map_rect.y0 - 3), fitz.Point(map_rect.x1 + 3, map_rect.y0 - 3),
        fitz.Point(map_rect.x1 + 3, map_rect.y1 + 3), fitz.Point(map_rect.x0 - 3, map_rect.y1 + 3),
    ]
    shape.draw_polyline(outer)
    shape.draw_line(outer[-1], outer[0])
    shape.draw_polyline(mask_pts)
    shape.draw_line(mask_pts[-1], mask_pts[0])
    shape.finish(color=None, fill=(1, 1, 1), even_odd=True, closePath=True)
    shape.draw_polyline(mask_pts)
    shape.finish(color=(0.45, 0.48, 0.52), width=0.45, closePath=True)
    shape.commit(overlay=True)


def draw_713_refreshment(shape: fitz.Shape, cpt: fitz.Point, mm_scale: float, scale: int) -> None:
    """Draw clean-room analytical ISOM 2017-2 symbol 713: bare purple 3D oval-rim cup, zero outer circle."""
    k = (1.0 if scale >= 14000 else 1.15) * mm_scale
    lw = 0.35 * k
    kappa = 4.0 * (math.sqrt(2.0) - 1.0) / 3.0
    rx, ry, y_top = 1.35, 0.36, -1.38
    bot_rx, bot_ry, y_bot = 0.80, 0.28, 1.36
    kx, ky = rx * kappa, ry * kappa
    bkx, bky = bot_rx * kappa, bot_ry * kappa

    def pt(dx_mm: float, dy_mm: float) -> fitz.Point:
        return fitz.Point(cpt.x + dx_mm * k, cpt.y + dy_mm * k)

    shape.draw_bezier(pt(0.0, y_top - ry), pt(kx, y_top - ry), pt(rx, y_top - ky), pt(rx, y_top))
    shape.draw_bezier(pt(rx, y_top), pt(rx, y_top + ky), pt(kx, y_top + ry), pt(0.0, y_top + ry))
    shape.draw_bezier(pt(0.0, y_top + ry), pt(-kx, y_top + ry), pt(-rx, y_top + ky), pt(-rx, y_top))
    shape.draw_bezier(pt(-rx, y_top), pt(-rx, y_top - ky), pt(-kx, y_top - ry), pt(0.0, y_top - ry))
    shape.finish(color=IOF_PURPLE, width=lw, stroke_opacity=0.90, lineJoin=1, closePath=True)
    shape.draw_line(pt(-rx, y_top), pt(-bot_rx, y_bot))
    shape.finish(color=IOF_PURPLE, width=lw, stroke_opacity=0.90, lineCap=1, closePath=False)
    shape.draw_line(pt(rx, y_top), pt(bot_rx, y_bot))
    shape.finish(color=IOF_PURPLE, width=lw, stroke_opacity=0.90, lineCap=1, closePath=False)
    shape.draw_bezier(pt(-bot_rx, y_bot), pt(-bot_rx, y_bot + bky), pt(-bkx, y_bot + bot_ry), pt(0.0, y_bot + bot_ry))
    shape.draw_bezier(pt(0.0, y_bot + bot_ry), pt(bkx, y_bot + bot_ry), pt(bot_rx, y_bot + bky), pt(bot_rx, y_bot))
    shape.finish(color=IOF_PURPLE, width=lw, stroke_opacity=0.90, lineCap=1, closePath=False)


def draw_overprint(
    page: fitz.Page,
    course: dict[str, Any],
    m_to_pt,
    mm_scale: float,
    sym_lib: IOFSymbolRenderer,
    label_pos: dict[int, tuple[float, float]],
) -> None:
    spec = overprint_specs(int(course.get("scale", 10000)))
    shape = page.new_shape()
    lw_pt = spec["lw"] * mm_scale
    ctrl_r_pt = spec["ctrl_r"] * mm_scale
    start_r_pt = spec["start_r"] * mm_scale
    fin_in_pt = spec["fin_in"] * mm_scale
    fin_out_pt = spec["fin_out"] * mm_scale
    points = course["points"]

    # 1. Temporary 709 Out-of-Bounds polygons
    for oob in course.get("forbidden_709_polygons_nw", []):
        poly_pt = [m_to_pt(x, y) for x, y in oob.get("poly_nw", oob)]
        if len(poly_pt) < 3:
            continue
        min_x, max_x = min(p.x for p in poly_pt), max(p.x for p in poly_pt)
        min_y, max_y = min(p.y for p in poly_pt), max(p.y for p in poly_pt)
        step = (1.25 if course.get("scale", 10000) <= 5000 else 1.7) * mm_scale
        for diag_dir in (1, -1):
            c = (min_x - max_y) if diag_dir == 1 else (min_x + min_y)
            c_end = (max_x - min_y) if diag_dir == 1 else (max_x + max_y)
            while c <= c_end:
                hits = []
                n = len(poly_pt)
                for i in range(n):
                    p1, p2 = poly_pt[i], poly_pt[(i + 1) % n]
                    f1 = (p1.x - p1.y - c) if diag_dir == 1 else (p1.x + p1.y - c)
                    f2 = (p2.x - p2.y - c) if diag_dir == 1 else (p2.x + p2.y - c)
                    if (f1 <= 0 < f2) or (f2 <= 0 < f1):
                        t = f1 / (f1 - f2)
                        hits.append((p1.x + t * (p2.x - p1.x), p1.y + t * (p2.y - p1.y)))
                hits.sort()
                for k in range(0, len(hits) - 1, 2):
                    shape.draw_line(fitz.Point(*hits[k]), fitz.Point(*hits[k + 1]))
                c += step
            shape.finish(color=IOF_PURPLE, width=0.24 * mm_scale, stroke_opacity=0.72, closePath=False)
        shape.draw_polyline(poly_pt)
        shape.finish(color=IOF_PURPLE, width=0.32 * mm_scale, stroke_opacity=0.88, closePath=True, lineJoin=1)

    pts_pt = [m_to_pt(float(p["x_m"]), get_nw_y(p)) for p in points]

    # 2. Start Triangle (701) & Optional 702->707 Taped Route
    s_pt, c1_pt = pts_pt[0], pts_pt[1]
    ang0 = math.atan2(c1_pt.y - s_pt.y, c1_pt.x - s_pt.x)
    tri_pts = [fitz.Point(s_pt.x + start_r_pt * math.cos(ang0 + k * 2.0 * math.pi / 3.0),
                          s_pt.y + start_r_pt * math.sin(ang0 + k * 2.0 * math.pi / 3.0)) for k in range(3)]

    taped_nw = (course.get("start_taped_route") or {}).get("nw") or []
    if len(taped_nw) >= 2:
        taped_pt = [m_to_pt(x, y) for x, y in taped_nw]
        t0, t1 = taped_pt[0], taped_pt[1]
        tlen = math.hypot(t1.x - t0.x, t1.y - t0.y) or 1.0
        nx, ny = -(t1.y - t0.y) / tlen, (t1.x - t0.x) / tlen
        bh = 1.875 * mm_scale  # 3.75 mm perpendicular purple bar (NEVER a circle!)
        shape.draw_line(fitz.Point(t0.x - nx * bh, t0.y - ny * bh), fitz.Point(t0.x + nx * bh, t0.y + ny * bh))
        shape.finish(color=IOF_PURPLE, width=0.90 * mm_scale, stroke_opacity=0.92, lineCap=0, closePath=False)

        la, lb = taped_pt[-2], taped_pt[-1]
        rx, ry = lb.x - la.x, lb.y - la.y
        best_t = 1.0
        for k in range(3):
            e1, e2 = tri_pts[k], tri_pts[(k + 1) % 3]
            ex, ey = e2.x - e1.x, e2.y - e1.y
            denom = rx * ey - ry * ex
            if abs(denom) > 1e-6:
                dx_ac, dy_ac = e1.x - la.x, e1.y - la.y
                t = (dx_ac * ey - dy_ac * ex) / denom
                u = (dx_ac * ry - dy_ac * rx) / denom
                if 0.0 <= t <= 1.0 and 0.0 <= u <= 1.0 and t < best_t:
                    best_t = t
        t_adj = max(0.0, best_t - (0.3 * mm_scale) / (math.hypot(rx, ry) or 1.0))
        t_end = fitz.Point(la.x + t_adj * rx, la.y + t_adj * ry)
        shape.draw_polyline([*taped_pt[:-1], t_end])
        shape.finish(color=IOF_PURPLE, width=lw_pt, stroke_opacity=STROKE_OPACITY, dashes="[4.2 2.2] 0", lineCap=1, closePath=False)

    shape.draw_polyline(tri_pts)
    shape.finish(color=IOF_PURPLE, width=lw_pt, stroke_opacity=STROKE_OPACITY, closePath=True, lineJoin=1)

    # 3. Control circles (703) & Finish (706)
    for p_pt in pts_pt[1:-1]:
        shape.draw_circle(p_pt, ctrl_r_pt)
        shape.finish(color=IOF_PURPLE, width=lw_pt, stroke_opacity=STROKE_OPACITY)
    shape.draw_circle(pts_pt[-1], fin_out_pt)
    shape.finish(color=IOF_PURPLE, width=lw_pt, stroke_opacity=STROKE_OPACITY)
    shape.draw_circle(pts_pt[-1], fin_in_pt)
    shape.finish(color=IOF_PURPLE, width=lw_pt, stroke_opacity=STROKE_OPACITY)

    # 4. Legs (705)
    taped_finish = bool(course.get("taped_finish", False))
    for i in range(len(pts_pt) - 1):
        p1, p2 = pts_pt[i], pts_pt[i + 1]
        d_pt = math.hypot(p2.x - p1.x, p2.y - p1.y) or 1.0
        ux, uy = (p2.x - p1.x) / d_pt, (p2.y - p1.y) / d_pt
        g1 = start_r_pt * 0.85 if i == 0 else ctrl_r_pt
        g2 = fin_out_pt if i == len(pts_pt) - 2 else ctrl_r_pt
        if d_pt > g1 + g2 + 0.5:
            shape.draw_line(fitz.Point(p1.x + ux * g1, p1.y + uy * g1), fitz.Point(p2.x - ux * g2, p2.y - uy * g2))
            dashes = "[4.2 2.2] 0" if (i == len(pts_pt) - 2 and taped_finish) else None
            shape.finish(color=IOF_PURPLE, width=lw_pt, stroke_opacity=STROKE_OPACITY, dashes=dashes, lineCap=1, closePath=False)

    # 5. Standalone ISOM 713 Refreshment point (bare purple 3D oval-rim cup, zero outer circle)
    # Note: control-hosted refreshments (refreshment_ids) appear in CD Col H (12.2), not as circled map badges.
    scale_i = int(course.get("scale", 10000))
    for rp in course.get("refreshment_points", []):
        draw_713_refreshment(shape, m_to_pt(float(rp["x_m"]), get_nw_y(rp)), mm_scale, scale_i)

    shape.commit(overlay=True)

    # 6. Control numbers (704) with crisp white halo.
    # IOF specifies printed digit cap height, not the PDF em-square font size.
    fs_pt = spec["num_cap_mm"] * mm_scale / HELV_DIGIT_CAP_RATIO
    halo_pt = spec["num_halo_mm"] * mm_scale
    halo_diag = halo_pt / math.sqrt(2.0)
    for idx in range(1, len(points) - 1):
        lbl = str(points[idx]["id"])
        lp = m_to_pt(*label_pos[idx])
        tw = fitz.get_text_length(lbl, fontname="helv", fontsize=fs_pt)
        tx = lp.x - tw * 0.5
        ty = lp.y + fs_pt * (HELV_DIGIT_CAP_RATIO / 2.0)
        for ox, oy in [
            (-halo_pt, 0),
            (halo_pt, 0),
            (0, -halo_pt),
            (0, halo_pt),
            (-halo_diag, -halo_diag),
            (halo_diag, halo_diag),
            (-halo_diag, halo_diag),
            (halo_diag, -halo_diag),
        ]:
            page.insert_text(fitz.Point(tx + ox, ty + oy), lbl, fontname="helv", fontsize=fs_pt, color=(1, 1, 1), fill_opacity=0.90)
        page.insert_text(fitz.Point(tx, ty), lbl, fontname="helv", fontsize=fs_pt, color=IOF_PURPLE, fill_opacity=0.96)


def draw_cd_table(
    page: fitz.Page,
    sym_lib: IOFSymbolRenderer,
    course: dict[str, Any],
    stats: dict[str, Any],
    x0: float,
    y0: float,
    cell_pt: float,
    cjk_fonts: dict[bool, tuple[str, fitz.Font | None]] | None = None,
) -> float:
    """Draw an IOF 2018/2024 graphical control description sheet (strict 1:1 square cells, black ink)."""
    if cjk_fonts is None:
        cjk_fonts = _setup_cjk_fonts(page)
    points = course["points"]
    standard = _iof_standard(course)
    dictionary = load_dictionary()
    direct, aliases = _cd_indexes(dictionary)
    cell = cell_pt
    row_h = cell
    col_w = 8.0 * cell
    ink = (0.05, 0.05, 0.06)
    has_taped_start = stats["taped_start_m"] > 0
    header_rows = 3 if has_taped_start else 2
    total_rows = header_rows + len(points)
    total_h = total_rows * row_h

    def put_center(text: str, cx_pt: float, ry: float, fs: float, bold: bool = False, color=ink):
        fn, tw = _measure_text(text, fs, bold, cjk_fonts)
        tx = cx_pt - tw * 0.5
        ty = ry + 0.5 * row_h + fs * 0.34
        page.insert_text(fitz.Point(tx, ty), text, fontname=fn, fontsize=fs, color=color)

    def put_span(text: str, col_i: int, r_y: float, span: int = 1, fs: float = 8.5, bold: bool = False, color=ink):
        max_w = span * cell - 3.0
        cur_fs = fs
        while cur_fs > 5.8 and _measure_text(text, cur_fs, bold, cjk_fonts)[1] > max_w:
            cur_fs -= 0.4
        cx_pt = x0 + (col_i + 0.5 * span) * cell
        put_center(text, cx_pt, r_y, cur_fs, bold=bold, color=color)

    shape = page.new_shape()
    shape.draw_rect(fitz.Rect(x0, y0, x0 + col_w, y0 + total_h))
    shape.finish(color=None, fill=(1.0, 1.0, 1.0))

    # Horizontal rules: thick after Title(1), Class(2), optional 13.6(3), Start, every 3rd control, and before Finish
    last_ctrl_border_r = total_rows - 1
    start_border_r = header_rows + 1
    major_rows = set(range(1, start_border_r + 1)) | {last_ctrl_border_r}
    for r in range(1, total_rows):
        ry = y0 + r * row_h
        ctrl_num = r - start_border_r  # 1..control_count below controls 1..N
        is_major = r in major_rows
        is_tri = (1 <= ctrl_num < stats["control_count"] and ctrl_num % 3 == 0)
        lw = 1.05 if is_major else (1.10 if is_tri else 0.45)
        shape.draw_line(fitz.Point(x0, ry), fitz.Point(x0 + col_w, ry))
        shape.finish(color=ink, width=lw, closePath=False)

    # Row 2 (Class | Distance | Climb): cols at c=2 and c=5 only
    for c in (2, 5):
        cx = x0 + c * cell
        shape.draw_line(fitz.Point(cx, y0 + 1.0 * row_h), fitz.Point(cx, y0 + 2.0 * row_h))
        shape.finish(color=ink, width=0.55, closePath=False)

    # Control rows (S and 1..N): columns A..H (c=1..7), skipping full-width Row 1, optional Row 3, and Finish row
    y_ctrl_start = y0 + header_rows * row_h
    y_ctrl_end = y0 + (total_rows - 1) * row_h
    for c in range(1, 8):
        cx = x0 + c * cell
        shape.draw_line(fitz.Point(cx, y_ctrl_start), fitz.Point(cx, y_ctrl_end))
        shape.finish(color=ink, width=0.65 if c == 2 else 0.45, closePath=False)

    if has_taped_start:
        ry_13_6 = y0 + 2.0 * row_h
        sym_lib.draw_symbol(shape, "13.6", x0 + 4.0 * cell, ry_13_6 + 0.5 * row_h, cell, color=ink)
        if standard == "2024":
            put_center("14.1", x0 + 4.0 * cell, ry_13_6, fs=cell * 0.16, color=ink)

    fin_sym = "14.1" if course.get("taped_finish") else "14.3"
    fin_display = ("16.1" if course.get("taped_finish") else "16.3") if standard == "2024" else fin_sym
    for idx, pt in enumerate(points):
        ry = y0 + (header_rows + idx) * row_h
        cols = pt.get("iof_cols", {})
        if pt["id"] == "S":
            sym_lib.draw_symbol(shape, "start", x0 + 0.5 * cell, ry + 0.5 * row_h, cell * 0.90, color=ink)
        elif pt["id"] == "F":
            sym_lib.draw_symbol(shape, fin_sym, x0 + 4.0 * cell, ry + 0.5 * row_h, cell, color=ink)
            if standard == "2024":
                put_center(fin_display, x0 + 4.0 * cell, ry, fs=cell * 0.16, color=ink)
        for ci, key in enumerate(CD_COLUMNS):
            val = cols.get(key, "")
            if val:
                center_x = x0 + (2 + ci + 0.5) * cell
                center_y = ry + 0.5 * row_h
                display, canonical = _resolve_cd_code(val, key, standard, dictionary, direct, aliases)
                render_code = _cd_render_code(canonical)
                if render_code:
                    sym_lib.draw_symbol(shape, render_code, center_x, center_y, cell * 0.92, color=ink)
                else:
                    print(f"WARNING: unknown {standard} control description code {val!r} in Col {key}; rendered visible marker")
                    _draw_unknown_cd(page, display, center_x, center_y, cell)

    shape.draw_rect(fitz.Rect(x0, y0, x0 + col_w, y0 + total_h))
    shape.finish(color=ink, fill=None, width=1.25)
    shape.commit(overlay=True)

    title_txt = course.get("short_title") or course.get("event_name", "ORIENTEERING")[:24]
    climb_m = int(round(float(course.get("climb_m", 0))))
    put_span(title_txt, 0, y0, span=8, fs=9.5, bold=True)
    put_span(course.get("class_name", "M21E"), 0, y0 + row_h, span=2, fs=8.5, bold=True)
    put_span(f"{stats['straight_distance_km']:.1f} km", 2, y0 + row_h, span=3, fs=8.5, bold=True)
    put_span(f"{climb_m} m", 5, y0 + row_h, span=3, fs=8.5, bold=True)
    if has_taped_start:
        put_center(f"{int(round(stats['taped_start_m']))} m", x0 + 4.0 * cell, y0 + 2.0 * row_h, fs=8.0, bold=True)

    for idx, pt in enumerate(points):
        ry = y0 + (header_rows + idx) * row_h
        if pt["id"] == "S":
            continue
        if pt["id"] == "F":
            fin_dist = int(round(stats["legs"][-1]["distance_m"]))
            put_center(f"{fin_dist} m", x0 + 4.0 * cell, ry, fs=8.0, bold=True)
        else:
            put_span(str(pt["id"]), 0, ry, fs=9.0, bold=True)
            put_span(str(pt["code"]), 1, ry, fs=9.0, bold=False)
    return y0 + total_h


def render_contact_sheet(course: dict[str, Any], stats: dict[str, Any], pure_pdf: Path, out_png: Path, crop_x0: float, crop_y0: float, crop_w: float, crop_h: float) -> None:
    doc = fitz.open(pure_pdf)
    page = doc[0]
    w_pt, h_pt = page.rect.width, page.rect.height
    pad_mm = 6.0
    m_to_pt_r = (w_pt - 2 * pad_mm * MM_TO_PT) / crop_w

    taped_nw = (course.get("start_taped_route") or {}).get("nw") or []
    items = []
    if taped_nw:
        items.append({"id": "702", "code": "领图", "x_m": taped_nw[0][0], "y_m_from_north": taped_nw[0][1], "feature_cn": "702领图横杠"})
    items.extend(course["points"])
    for ri, rp in enumerate(course.get("refreshment_points", []), start=1):
        items.append({
            "id": str(rp.get("id", f"W{ri}")),
            "code": "713",
            "x_m": float(rp["x_m"]),
            "y_m_from_north": get_nw_y(rp),
            "feature_cn": rp.get("feature_cn", "713补水站"),
        })

    cols = 5
    rows = max(1, math.ceil((len(items) + 1) / cols))
    tile_px = 320
    scale_i = int(course.get("scale", 10000))
    crop_m = 35.0 if scale_i <= 2500 else (55.0 if scale_i <= 5000 else 130.0)
    pad, header_h = 10, 42
    canvas = Image.new("RGB", (cols * tile_px + (cols + 1) * pad, header_h + rows * tile_px + (rows + 1) * pad), (24, 27, 32))
    draw = ImageDraw.Draw(canvas)
    f_t, f_b, f_s = load_ui_font(18, True), load_ui_font(13, True), load_ui_font(14, False)
    draw.text((pad, 10), f"{course.get('event_name', 'Course')} | Contact Sheet ({int(crop_m)}m x {int(crop_m)}m)", fill=(245, 247, 250), font=f_t)

    for idx, pt in enumerate(items):
        r, c = divmod(idx, cols)
        cx = pad_mm * MM_TO_PT + (float(pt["x_m"]) - crop_x0) * m_to_pt_r
        cy = pad_mm * MM_TO_PT + (get_nw_y(pt) - crop_y0) * m_to_pt_r
        hp = (crop_m * 0.5) * m_to_pt_r
        clip = fitz.Rect(cx - hp, cy - hp, cx + hp, cy + hp)
        pix = page.get_pixmap(matrix=fitz.Matrix(tile_px / clip.width, tile_px / clip.width), clip=clip, alpha=False)
        tile = Image.frombytes("RGB", [pix.width, pix.height], pix.samples).resize((tile_px, tile_px), Image.Resampling.LANCZOS)
        td = ImageDraw.Draw(tile)
        mid = tile_px // 2
        td.line([(mid - 11, mid), (mid + 11, mid)], fill=(0, 175, 255), width=2)
        td.line([(mid, mid - 11), (mid, mid + 11)], fill=(0, 175, 255), width=2)
        lbl = f"{pt['id']} ({pt['code']}) {pt.get('feature_cn', '')[:12]}"
        bb = td.textbbox((0, 0), lbl, font=f_b)
        td.rectangle([5, 5, 16 + bb[2] - bb[0], 13 + bb[3] - bb[1]], fill=(20, 22, 26))
        td.text((10, 8), lbl, fill=(255, 255, 255), font=f_b)
        canvas.paste(tile, (pad + c * (tile_px + pad), header_h + pad + r * (tile_px + pad)))

    r, c = divmod(len(items), cols)
    ox, oy = pad + c * (tile_px + pad), header_h + pad + r * (tile_px + pad)
    draw.rectangle([ox, oy, ox + tile_px, oy + tile_px], fill=(34, 38, 46), outline=(82, 92, 108), width=2)
    n_water = len(course.get("refreshment_points", [])) + len(course.get("refreshment_ids", []))
    sy = oy + 20
    for ln in [
        f"Straight: {stats['straight_distance_km']:.2f} km",
        f"Est. run: ~{stats['est_run_km']:.2f} km",
        f"Controls: {stats['control_count']}",
        f"Min turn: {stats['min_turn_deg']} deg",
        f"709 OOBs: {len(course.get('forbidden_709_polygons_nw', []))}",
        f"713 Water: {n_water}",
    ]:
        draw.text((ox + 16, sy), ln, fill=(220, 228, 238), font=f_s)
        sy += 34
    doc.close()
    canvas.save(out_png)


def main() -> None:
    ap = argparse.ArgumentParser(description="Render pure map, IOF 2018/2024 event sheet, and verification contact sheet")
    ap.add_argument("--course", required=True, type=Path)
    ap.add_argument("--base-pdf", required=True, type=Path)
    ap.add_argument("--out-dir", required=True, type=Path)
    ap.add_argument("--symbols-xml", type=Path, default=None)
    ap.add_argument("--dpi", type=int, default=200)
    args = ap.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    course = json.loads(args.course.read_text(encoding="utf-8"))
    scale = int(course.get("scale", 10000))
    map_w_m, map_h_m = float(course["map_width_m"]), float(course["map_height_m"])
    stats = compute_course_stats(course)
    m_per_mm = scale / 1000.0
    spec = overprint_specs(scale)
    label_offset_mm = max(5.6, spec["ctrl_r"] + spec["num_cap_mm"] / 2.0 + 1.0)
    label_pos = compute_label_positions(course["points"], offset_m=label_offset_mm * m_per_mm)
    sym_lib = IOFSymbolRenderer(args.symbols_xml)

    base_doc = fitz.open(args.base_pdf)
    bw_pt, bh_pt = base_doc[0].rect.width, base_doc[0].rect.height
    m_to_base_pt = bw_pt / map_w_m

    mask_nw = course.get("white_mask_polygon_nw") or []
    if mask_nw:
        xs, ys = [p[0] for p in mask_nw], [p[1] for p in mask_nw]
        cx0, cy0 = max(0.0, min(xs) - 10.0), max(0.0, min(ys) - 10.0)
        cw = min(map_w_m - cx0, max(xs) - cx0 + 10.0)
        ch = min(map_h_m - cy0, max(ys) - cy0 + 10.0)
    else:
        cx0, cy0, cw, ch = 0.0, 0.0, map_w_m, map_h_m
    crop_base = fitz.Rect(cx0 * m_to_base_pt, cy0 * m_to_base_pt, (cx0 + cw) * m_to_base_pt, (cy0 + ch) * m_to_base_pt)

    # 1. Pure competition map (zero sidebar)
    pad_mm = 6.0
    map_w_mm, map_h_mm = cw / m_per_mm, ch / m_per_mm
    pure_doc = fitz.open()
    ppage = pure_doc.new_page(width=(map_w_mm + 2 * pad_mm) * MM_TO_PT, height=(map_h_mm + 2 * pad_mm) * MM_TO_PT)
    ppage.draw_rect(ppage.rect, color=None, fill=(1, 1, 1))
    t_pure = fitz.Rect(pad_mm * MM_TO_PT, pad_mm * MM_TO_PT, (map_w_mm + pad_mm) * MM_TO_PT, (map_h_mm + pad_mm) * MM_TO_PT)
    ppage.show_pdf_page(t_pure, base_doc, 0, clip=crop_base)

    to_pure = lambda xm, ym: fitz.Point(t_pure.x0 + (xm - cx0) / cw * t_pure.width, t_pure.y0 + (ym - cy0) / ch * t_pure.height)
    apply_white_edge_mask(ppage, mask_nw, to_pure, t_pure)
    draw_overprint(ppage, course, to_pure, MM_TO_PT, sym_lib, label_pos)
    pure_pdf, pure_png = args.out_dir / "pure_course_map.pdf", args.out_dir / "pure_course_map.png"
    pure_doc.save(pure_pdf)
    ppage.get_pixmap(dpi=args.dpi, alpha=False).save(pure_png)
    pure_doc.close()

    # 2. Full Event Sheet (strict 48.0 mm IOF 2018 square-cell CD table)
    table_cell_mm = 6.0
    table_w_mm = table_cell_mm * 8.0  # 48.0 mm
    left_mm, banner_mm, margin_mm = 54.0, 13.0, 6.0
    header_rows = 3 if stats["taped_start_m"] > 0 else 2
    est_table_h_mm = (header_rows + len(course["points"])) * table_cell_mm
    left_tot_mm = est_table_h_mm + 46.0
    # Fit large forest maps cleanly while preserving exact scale on pure_course_map
    fit_scale = 1.0
    if map_w_mm > 320.0 or map_h_mm > 220.0:
        fit_scale = min(220.0 / map_w_mm, 210.0 / map_h_mm)
    disp_w_mm, disp_h_mm = map_w_mm * fit_scale, map_h_mm * fit_scale
    sheet_w_mm = margin_mm + left_mm + 6.0 + disp_w_mm + margin_mm
    sheet_h_mm = banner_mm + max(left_tot_mm + 8.0, disp_h_mm + 16.0)

    ev_doc = fitz.open()
    epage = ev_doc.new_page(width=sheet_w_mm * MM_TO_PT, height=sheet_h_mm * MM_TO_PT)
    cjk_ev_fonts = _setup_cjk_fonts(epage)
    epage.draw_rect(epage.rect, color=None, fill=(1, 1, 1))
    mx0 = margin_mm + left_mm + 6.0
    my0 = banner_mm + (sheet_h_mm - banner_mm - disp_h_mm) * 0.5
    t_ev = fitz.Rect(mx0 * MM_TO_PT, my0 * MM_TO_PT, (mx0 + disp_w_mm) * MM_TO_PT, (my0 + disp_h_mm) * MM_TO_PT)
    epage.show_pdf_page(t_ev, base_doc, 0, clip=crop_base)
    to_ev = lambda xm, ym: fitz.Point(t_ev.x0 + (xm - cx0) / cw * t_ev.width, t_ev.y0 + (ym - cy0) / ch * t_ev.height)

    # Mask + overprint FIRST, then banner + table + legend!
    apply_white_edge_mask(epage, mask_nw, to_ev, t_ev)
    draw_overprint(epage, course, to_ev, MM_TO_PT * fit_scale, sym_lib, label_pos)

    bshape = epage.new_shape()
    bshape.draw_rect(fitz.Rect(0, 0, sheet_w_mm * MM_TO_PT, banner_mm * MM_TO_PT))
    bshape.finish(color=None, fill=(15 / 255.0, 23 / 255.0, 42 / 255.0))
    bshape.draw_line(fitz.Point(0, banner_mm * MM_TO_PT), fitz.Point(sheet_w_mm * MM_TO_PT, banner_mm * MM_TO_PT))
    bshape.finish(color=IOF_PURPLE, width=1.6, closePath=False)
    bshape.commit(overlay=True)
    banner_title = f"{course.get('event_name', 'ORIENTEERING EVENT')}  |  {course.get('standard', 'ISOM 2017-2')}"
    if not _has_non_ascii(banner_title):
        banner_title = banner_title.upper()
    contour_part = f"   Contour {course['contour_interval_m']}m" if course.get("contour_interval_m") else ""
    meta_txt = f"Scale 1:{scale:,}{contour_part}   {course.get('discipline', '').upper()}"
    meta_fn, meta_w = _measure_text(meta_txt, 9.5, False, cjk_ev_fonts)
    max_banner_w = max(80.0, (sheet_w_mm - 2.0 * margin_mm) * MM_TO_PT - meta_w - 14.0)
    banner_fs = 12.5
    banner_fn, banner_w = _measure_text(banner_title, banner_fs, True, cjk_ev_fonts)
    while banner_fs > 8.0 and banner_w > max_banner_w:
        banner_fs -= 0.5
        banner_fn, banner_w = _measure_text(banner_title, banner_fs, True, cjk_ev_fonts)
    epage.insert_text(fitz.Point(margin_mm * MM_TO_PT, 8.6 * MM_TO_PT), banner_title, fontname=banner_fn, fontsize=banner_fs, color=(1, 1, 1))
    epage.insert_text(fitz.Point((sheet_w_mm - margin_mm) * MM_TO_PT - meta_w, 8.2 * MM_TO_PT), meta_txt, fontname=meta_fn, fontsize=9.5, color=(0.86, 0.90, 0.96))

    tbl_bot = draw_cd_table(epage, sym_lib, course, stats, margin_mm * MM_TO_PT, (banner_mm + 4.0) * MM_TO_PT, table_cell_mm * MM_TO_PT, cjk_fonts=cjk_ev_fonts)
    lx, ly = margin_mm * MM_TO_PT, tbl_bot + 4.0 * MM_TO_PT
    lshape = epage.new_shape()
    gap_pt = 2.0
    bw = (table_w_mm * MM_TO_PT - 2.0 * gap_pt) / 3.0
    ink = (0.05, 0.05, 0.06)
    for ri in range(3):
        bx = lx + ri * (bw + gap_pt)
        lshape.draw_rect(fitz.Rect(bx, ly, bx + bw, ly + 8.5 * MM_TO_PT))
        lshape.finish(color=ink, width=0.6)
        epage.insert_text(fitz.Point(bx + 2.5, ly + 6.5), f"R{ri+1}", fontname="hebo", fontsize=7.0, color=ink)

    sy = ly + 13.0 * MM_TO_PT
    total_bar_m, bar_disp_mm = _select_scale_bar_m(m_per_mm, fit_scale)
    seg_disp_mm = bar_disp_mm / 4.0
    for k in range(4):
        sxk = lx + k * seg_disp_mm * MM_TO_PT
        lshape.draw_rect(fitz.Rect(sxk, sy, sxk + seg_disp_mm * MM_TO_PT, sy + 2.2 * MM_TO_PT))
        lshape.finish(color=(0.1, 0.1, 0.12), fill=(0.1, 0.1, 0.12) if k % 2 == 0 else (1, 1, 1), width=0.5)

    ny_leg = sy + 11.5 * MM_TO_PT
    nx_a, ny_a = lx + 47.0 * MM_TO_PT, ny_leg + 4.2 * MM_TO_PT
    lshape.draw_polyline([fitz.Point(nx_a, ny_a - 6.0 * MM_TO_PT), fitz.Point(nx_a - 2.6 * MM_TO_PT, ny_a + 3.0 * MM_TO_PT), fitz.Point(nx_a, ny_a + 1.0 * MM_TO_PT)])
    lshape.finish(color=None, fill=(0.05, 0.35, 0.72), closePath=True)
    lshape.draw_polyline([fitz.Point(nx_a, ny_a - 6.0 * MM_TO_PT), fitz.Point(nx_a + 2.6 * MM_TO_PT, ny_a + 3.0 * MM_TO_PT), fitz.Point(nx_a, ny_a + 1.0 * MM_TO_PT)])
    lshape.finish(color=(0.05, 0.35, 0.72), fill=(1, 1, 1), width=0.6, closePath=True)
    lshape.commit(overlay=True)

    tick_indices = (0, 2, 4) if seg_disp_mm < 8.5 else (0, 1, 2, 3, 4)
    for k in tick_indices:
        lbl = f"{int(k * total_bar_m / 4)}" + ("m" if k == 4 else "")
        tw = fitz.get_text_length(lbl, fontname="helv", fontsize=6.5)
        tx = lx + k * seg_disp_mm * MM_TO_PT - (tw if k == 4 else tw * 0.5)
        epage.insert_text(fitz.Point(max(lx, tx), sy + 6.0 * MM_TO_PT), lbl, fontname="helv", fontsize=6.5, color=(0.15, 0.18, 0.22))
    epage.insert_text(fitz.Point(nx_a - 2.4, ny_a + 7.2 * MM_TO_PT), "N", fontname="hebo", fontsize=8.0, color=(0.05, 0.35, 0.72))

    epage.insert_text(fitz.Point(lx, ny_leg), f"Course: {stats['straight_distance_km']:.2f} km", fontname="hebo", fontsize=7.0, color=IOF_PURPLE)
    epage.insert_text(fitz.Point(lx, ny_leg + 9.0), f"Est. run: ~{stats['est_run_km']:.2f} km", fontname="helv", fontsize=6.4, color=(0.25, 0.28, 0.32))
    has_oob = bool(course.get("forbidden_709_polygons_nw"))
    has_water = bool(course.get("refreshment_points"))
    climb_val = int(round(float(course.get("climb_m", 0))))
    if has_oob and has_water:
        leg_note = "713 Cup = Water | 709 Hatch = OOB"
    elif has_water:
        leg_note = "Cup (713) = Water Station"
    elif has_oob:
        leg_note = "Hatch (709) = Out-of-Bounds"
    elif climb_val > 0:
        leg_note = f"Controls: {stats['control_count']} | Climb: {climb_val} m"
    else:
        leg_note = f"Controls: {stats['control_count']} | Zero temp 709"
    epage.insert_text(fitz.Point(lx, ny_leg + 17.0), leg_note, fontname="helv", fontsize=6.2, color=(0.25, 0.28, 0.32))

    ev_pdf, ev_png = args.out_dir / "event_sheet.pdf", args.out_dir / "event_sheet.png"
    ev_doc.save(ev_pdf)
    ev_page_pix = epage.get_pixmap(dpi=args.dpi, alpha=False)
    ev_page_pix.save(ev_png)
    ev_doc.close()
    base_doc.close()

    # Standalone 300 DPI IOF 2018 Control Description Sheet
    cd_pad_mm = 4.0
    cd_doc = fitz.open()
    cd_page = cd_doc.new_page(width=(table_w_mm + 2.0 * cd_pad_mm) * MM_TO_PT, height=(est_table_h_mm + 2.0 * cd_pad_mm) * MM_TO_PT)
    cjk_cd_fonts = _setup_cjk_fonts(cd_page)
    cd_page.draw_rect(cd_page.rect, color=None, fill=(1.0, 1.0, 1.0))
    draw_cd_table(cd_page, sym_lib, course, stats, cd_pad_mm * MM_TO_PT, cd_pad_mm * MM_TO_PT, table_cell_mm * MM_TO_PT, cjk_fonts=cjk_cd_fonts)
    cd_doc.save(args.out_dir / "control_descriptions.pdf")
    cd_page.get_pixmap(dpi=300, alpha=False).save(args.out_dir / "control_descriptions.png")
    cd_doc.close()

    # 3. Contact sheet
    render_contact_sheet(course, stats, pure_pdf, args.out_dir / "verify_contact_sheet.png", cx0, cy0, cw, ch)
    print(f"Rendered pure map, event sheet, and contact sheet -> {args.out_dir}")


if __name__ == "__main__":
    main()
