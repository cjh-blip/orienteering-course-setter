"""
Multi-format course exporter:
  1. course_export.json   - Normalized dual-origin SW/NW JSON (O-SIM compatible)
  2. course.ppen          - Purple Pen XML (with <special-object kind="out-of-bounds">)
  3. course_iof3.xml      - IOF XML 3.0 CourseData
  4. course_reviewer.html - Self-contained offline interactive HTML reviewer
  5. course_osim.json     - Optional O-SIM native 3D simulator JSON (--osim-area)
"""
from __future__ import annotations

import argparse
import base64
import json
import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from iof_cd_2024 import load_dictionary


CD_COLUMNS = ("C", "D", "E", "F", "G", "H")
CD_CODE_RE = re.compile(r"([0-9]+(?:\.[0-9]+)?)([NSEW]{1,2})?")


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


def _normalize_cd_cols(
    course: dict[str, Any],
    data: dict[str, Any],
    direct: dict[tuple[str, str], str],
    aliases: dict[tuple[str, str], set[str]],
) -> None:
    standard = _iof_standard(course)
    for point in course["points"]:
        cols = dict(point.get("iof_cols") or {})
        for column in CD_COLUMNS:
            parts = re.split(r"[,;/]", str(cols.get(column, "")))
            resolved_parts = []
            for part in parts:
                text = part.strip()
                if not text:
                    continue
                display, canonical = _resolve_cd_code(text, column, standard, data, direct, aliases)
                if canonical is None:
                    print(f"WARNING: unknown {standard} control description code {text!r} in Col {column}")
                resolved_parts.append(display)
            if parts:
                cols[column] = "/".join(resolved_parts)
        point["iof_cols"] = cols

def get_nw_y(pt: dict[str, Any]) -> float:
    return float(pt["y_m_from_north"] if "y_m_from_north" in pt else pt["y_m_nw"])


def polyline_len(pts: list) -> float:
    return sum(math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]) for i in range(len(pts) - 1))


def normalize_course(course: dict[str, Any]) -> dict[str, Any]:
    h_m = float(course["map_height_m"])
    out = dict(course)
    standard = _iof_standard(course)
    out["iof_standard"] = standard
    dictionary = load_dictionary()
    direct, aliases = _cd_indexes(dictionary)
    out.setdefault("iof_standard", "2024")
    norm_pts = []
    for p in course["points"]:
        d = dict(p)
        y_nw = get_nw_y(p)
        d["y_m_from_north"] = round(y_nw, 2)
        d["y_m"] = round(float(p["y_m"]) if "y_m" in p else (h_m - y_nw), 2)
        norm_pts.append(d)
    out["points"] = norm_pts
    _normalize_cd_cols(out, dictionary, direct, aliases)

    legs = []
    tot = 0.0
    for i in range(len(norm_pts) - 1):
        d = math.hypot(norm_pts[i + 1]["x_m"] - norm_pts[i]["x_m"], norm_pts[i + 1]["y_m_from_north"] - norm_pts[i]["y_m_from_north"])
        tot += d
        legs.append({"from": norm_pts[i]["id"], "to": norm_pts[i + 1]["id"], "distance_m": round(d, 1)})
    turns = []
    for i in range(1, len(norm_pts) - 1):
        p0 = (norm_pts[i - 1]["x_m"], norm_pts[i - 1]["y_m_from_north"])
        p1 = (norm_pts[i]["x_m"], norm_pts[i]["y_m_from_north"])
        p2 = (norm_pts[i + 1]["x_m"], norm_pts[i + 1]["y_m_from_north"])
        v1, v2 = (p0[0] - p1[0], p0[1] - p1[1]), (p2[0] - p1[0], p2[1] - p1[1])
        n1, n2 = math.hypot(*v1) or 1.0, math.hypot(*v2) or 1.0
        turns.append(math.degrees(math.acos(max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / (n1 * n2))))))

    taped = (course.get("start_taped_route") or {}).get("nw") or []
    taped_m = round(polyline_len(taped), 1)
    if taped and "sw" not in course.get("start_taped_route", {}):
        out["start_taped_route"] = {
            "nw": taped,
            "sw": [[round(x, 2), round(h_m - y, 2)] for x, y in taped],
            "distance_m": taped_m,
        }

    mask_nw = course.get("white_mask_polygon_nw") or []
    if mask_nw and "white_mask_polygon_sw" not in course:
        out["white_mask_polygon_sw"] = [[round(x, 2), round(h_m - y, 2)] for x, y in mask_nw]

    oobs_nw = course.get("forbidden_709_polygons_nw") or []
    if oobs_nw and "forbidden_709_polygons_sw" not in course:
        out["forbidden_709_polygons_sw"] = [
            {"id": o.get("id", f"709-{i+1}"), "name_cn": o.get("name_cn", ""), "poly_sw": [[round(x, 2), round(h_m - y, 2)] for x, y in o.get("poly_nw", o)]}
            for i, o in enumerate(oobs_nw)
        ]

    raw_ref_pts = course.get("refreshment_points") or []
    if raw_ref_pts:
        norm_refs = []
        for rp in raw_ref_pts:
            rd = dict(rp)
            ry_nw = get_nw_y(rp)
            rd["y_m_from_north"] = round(ry_nw, 2)
            rd["y_m"] = round(float(rp["y_m"]) if "y_m" in rp else (h_m - ry_nw), 2)
            norm_refs.append(rd)
        out["refreshment_points"] = norm_refs

    disc = course.get("discipline", "middle")
    detour = 1.42 if disc == "long" else (1.36 if disc == "sprint" else 1.28)
    out["summary"] = {
        "straight_distance_m": round(tot, 1),
        "straight_distance_km": round(tot / 1000.0, 2),
        "est_optimal_run_km": round(tot * detour / 1000.0, 2),
        "taped_start_m": taped_m,
        "control_count": len(norm_pts) - 2,
        "refreshment_count": len(out.get("refreshment_points") or []) + len(out.get("refreshment_ids") or []),
        "min_turn_deg": round(min(turns) if turns else 180.0, 1),
        "legs": legs,
    }
    return out


def build_ppen_xml(course: dict[str, Any], features_meta: dict[str, Any] | None, map_file: str) -> str:
    scale = int(course.get("scale", 10000))
    use_omap = bool(features_meta and features_meta.get("channel") == "omap" and "x0_um" in features_meta)

    def nw_to_ppen_mm(xm: float, ym_nw: float) -> tuple[float, float]:
        if use_omap:
            um_to_m = float(features_meta["um_to_m"])
            x_um = float(features_meta["x0_um"]) + xm / um_to_m
            y_um = float(features_meta["y0_um"]) + ym_nw / um_to_m
            return (round(x_um / 1000.0, 4), round(-y_um / 1000.0, 4))
        h_m = float(course["map_height_m"])
        return (round(xm * 1000.0 / scale, 4), round((h_m - ym_nw) * 1000.0 / scale, 4))

    xs, ys = [], []
    pts_ppen = []
    for pt in course["points"]:
        px, py = nw_to_ppen_mm(float(pt["x_m"]), float(pt["y_m_from_north"]))
        xs.append(px)
        ys.append(py)
        pts_ppen.append((pt, px, py))

    std_map = "Spr2019" if course.get("discipline") == "sprint" else "2017"
    lines = [
        "<course-scribe-event>",
        '  <event id="1">',
        f'    <title>{course.get("event_name", "Orienteering Event")}</title>',
        f'    <map kind="OCAD" scale="{scale}" ignore-missing-fonts="false" absolute-path="{map_file}">{map_file}</map>',
        f'    <standards map="{std_map}" description="{_iof_standard(course)}" />',
        f'    <all-controls print-scale="{scale}" description-kind="symbols" />',
        f'    <print-area automatic="false" restrict-to-page-size="true" left="{min(xs)-25:.2f}" top="{max(ys)+25:.2f}" right="{max(xs)+25:.2f}" bottom="{min(ys)-25:.2f}" page-width="1654" page-height="2339" page-margins="28" page-landscape="true" />',
        '    <numbering start="31" disallow-invertible="false" />',
        '    <course-appearance scale-sizes="RelativeToMap" scale-sizes-circle-gaps="true" number-font="Arial" auto-leg-gap-size="3.5" blend-purple="true" blend-style="layer" lower-purple-layer="13" />',
        "  </event>",
    ]
    for idx, (pt, px, py) in enumerate(pts_ppen, start=1):
        kind = "start" if pt["id"] == "S" else ("finish" if pt["id"] == "F" else "normal")
        lines.append(f'  <control id="{idx}" kind="{kind}">')
        if kind == "normal":
            lines.append(f'    <code>{pt["code"]}</code>')
        lines.append(f'    <location x="{px}" y="{py}" />')
        for b in CD_COLUMNS:
            v = (pt.get("iof_cols") or {}).get(b, "")
            if v:
                for part in re.split(r"[,;/]", str(v)):
                    part = part.strip()
                    if part:
                        lines.append(f'    <description box="{b}" iof-2004-ref="{part}" />')
        if kind == "finish":
            finish_code = "16.1" if course.get("taped_finish") else "16.3"
            if _iof_standard(course) == "2018":
                finish_code = "14.1" if course.get("taped_finish") else "14.3"
            lines.append(f'    <description box="all" iof-2004-ref="{finish_code}" />')
        lines.append("  </control>")

    lines.extend([
        '  <course id="1" kind="normal" order="1">',
        f'    <name>{course.get("class_name", "M21E")}</name>',
        '    <labels label-kind="sequence" />',
        '    <first course-control="1" />',
        f'    <options print-scale="{scale}" hide-from-reports="false" description-kind="symbols" />',
        "  </course>",
    ])
    for i in range(1, len(pts_ppen) + 1):
        if i < len(pts_ppen):
            lines.extend([f'  <course-control id="{i}" control="{i}">', f'    <next course-control="{i+1}" />', "  </course-control>"])
        else:
            lines.append(f'  <course-control id="{i}" control="{i}" />')

    sid = 1
    for oob in course.get("forbidden_709_polygons_nw", []):
        lines.append(f'  <special-object id="{sid}" kind="out-of-bounds">')
        for vx, vy in oob.get("poly_nw", oob):
            px, py = nw_to_ppen_mm(vx, vy)
            lines.append(f'    <location x="{px}" y="{py}" />')
        lines.append("  </special-object>")
        sid += 1

    for rp in course.get("refreshment_points", []):
        px, py = nw_to_ppen_mm(float(rp["x_m"]), get_nw_y(rp))
        lines.append(f'  <special-object id="{sid}" kind="water">')
        lines.append(f'    <location x="{px}" y="{py}" />')
        lines.append("  </special-object>")
        sid += 1

    lines.append("</course-scribe-event>")
    return "\n".join(lines) + "\n"


def build_iof3_xml(course: dict[str, Any]) -> str:
    scale = int(course.get("scale", 10000))
    w_mm = round(float(course["map_width_m"]) * 1000.0 / scale, 2)
    h_mm = round(float(course["map_height_m"]) * 1000.0 / scale, 2)
    summary = course["summary"]

    def nw_to_mm(xm: float, ym_nw: float) -> tuple[float, float]:
        return (round(xm * 1000.0 / scale, 3), round(h_mm - ym_nw * 1000.0 / scale, 3))

    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<CourseData xmlns="http://www.orienteering.org/datastandard/3.0" iofVersion="3.0" creator="orienteering-course-setter">',
        f'  <Event><Name>{course.get("event_name", "Orienteering Event")}</Name></Event>',
        "  <RaceCourseData>",
        f'    <Map><Scale>{scale}</Scale><MapPositionTopLeft x="0.0" y="{h_mm:.2f}" unit="mm" /><MapPositionBottomRight x="{w_mm:.2f}" y="0.0" unit="mm" /></Map>',
    ]
    for pt in course["points"]:
        cid = "S1" if pt["id"] == "S" else ("F1" if pt["id"] == "F" else str(pt["code"]))
        ctype = "Start" if pt["id"] == "S" else ("Finish" if pt["id"] == "F" else "Control")
        mx, my = nw_to_mm(float(pt["x_m"]), float(pt["y_m_from_north"]))
        lines.extend([f'    <Control type="{ctype}"><Id>{cid}</Id><MapPosition x="{mx}" y="{my}" unit="mm" /></Control>'])

    lines.extend([
        "    <Course>",
        f'      <Name>{course.get("class_name", "M21E")}</Name>',
        f'      <Length>{int(round(summary["straight_distance_m"]))}</Length>',
    ])
    for idx, pt in enumerate(course["points"]):
        cid = "S1" if pt["id"] == "S" else ("F1" if pt["id"] == "F" else str(pt["code"]))
        ctype = "Start" if pt["id"] == "S" else ("Finish" if pt["id"] == "F" else "Control")
        leg_el = f'<LegLength>{int(round(summary["legs"][idx - 1]["distance_m"]))}</LegLength>' if idx > 0 else ""
        lines.append(f'      <CourseControl type="{ctype}"><Control>{cid}</Control>{leg_el}</CourseControl>')
    lines.extend(["    </Course>", "  </RaceCourseData>", "</CourseData>"])
    return "\n".join(lines) + "\n"


def build_html_reviewer(course: dict[str, Any], base_png: Path) -> str:
    b64 = base64.b64encode(base_png.read_bytes()).decode("ascii")
    c_json = json.dumps(course, ensure_ascii=False)
    title = course.get("event_name", "Orienteering Course Reviewer")
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>{title}</title>
<style>
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif; background:#0f172a; color:#e5e7eb; display:flex; height:100vh; overflow:hidden; }}
  aside {{ width:355px; background:#111827; border-right:1px solid #374151; padding:14px; display:flex; flex-direction:column; gap:10px; overflow-y:auto; }}
  h1 {{ margin:0; font-size:15px; color:#f8fafc; }}
  .stats {{ display:grid; grid-template-columns:1fr 1fr; gap:8px; }}
  .stat {{ background:#1f2937; padding:8px; border-radius:8px; font-size:12px; }}
  .stat b {{ display:block; font-size:14px; color:#f472b6; }}
  .row {{ display:flex; flex-wrap:wrap; gap:6px; }}
  label.btn {{ background:#1f2937; border:1px solid #374151; padding:5px 9px; border-radius:6px; font-size:12px; cursor:pointer; display:flex; align-items:center; gap:5px; }}
  select {{ width:100%; padding:6px; border-radius:6px; background:#1f2937; color:#e5e7eb; border:1px solid #374151; font-size:12px; }}
  table {{ width:100%; border-collapse:collapse; font-size:11.5px; }}
  th, td {{ border-bottom:1px solid #374151; padding:4px; text-align:left; }}
  th {{ color:#f472b6; position:sticky; top:0; background:#111827; }}
  main {{ flex:1; display:flex; align-items:center; justify-content:center; background:#1e293b; overflow:auto; }}
  canvas {{ max-width:98%; max-height:98%; cursor:crosshair; box-shadow:0 10px 30px rgba(0,0,0,.45); }}
  #hud {{ position:fixed; right:14px; bottom:12px; background:rgba(15,23,42,.88); padding:6px 10px; border-radius:6px; font-size:12px; border:1px solid #475569; }}
</style>
</head>
<body>
<aside>
  <h1>{title}</h1>
  <div class="stats">
    <div class="stat">直线总长<b id="st-dist"></b></div>
    <div class="stat">预估实跑<b id="st-run"></b></div>
    <div class="stat">点位 / 最小折角<b id="st-ctrl"></b></div>
    <div class="stat">起跑彩带<b id="st-start"></b></div>
  </div>
  <div class="row">
    <label class="btn"><input type="checkbox" id="chk-mask" checked /> 白边裁切</label>
    <label class="btn"><input type="checkbox" id="chk-oob" checked /> 709 禁区</label>
    <label class="btn"><input type="checkbox" id="chk-water" checked /> 713 水站</label>
    <label class="btn"><input type="checkbox" id="chk-rc" checked /> 选路对比</label>
  </div>
  <select id="sel-leg"><option value="ALL">显示全部选路对比</option></select>
  <table><thead><tr><th>#</th><th>号</th><th>地物特征</th><th>腿长</th></tr></thead><tbody id="tbody"></tbody></table>
</aside>
<main><canvas id="cv"></canvas></main>
<div id="hud">移动鼠标查看双口径坐标</div>
<script>
const COURSE = {c_json};
const img = new Image();
const cv = document.getElementById("cv");
const ctx = cv.getContext("2d");

document.getElementById("st-dist").textContent = COURSE.summary.straight_distance_km.toFixed(2) + " km";
document.getElementById("st-run").textContent = "~" + COURSE.summary.est_optimal_run_km.toFixed(2) + " km";
document.getElementById("st-ctrl").textContent = COURSE.summary.control_count + " 点 / " + COURSE.summary.min_turn_deg + "°";
document.getElementById("st-start").textContent = COURSE.summary.taped_start_m + " m";

const sel = document.getElementById("sel-leg");
(COURSE.route_choices || []).forEach((rc, i) => {{
  const o = document.createElement("option");
  o.value = String(i);
  o.textContent = rc.title || rc.leg_id;
  sel.appendChild(o);
}});

const tbody = document.getElementById("tbody");
COURSE.points.forEach((p, idx) => {{
  const tr = document.createElement("tr");
  const leg = idx === 0 ? "—" : COURSE.summary.legs[idx - 1].distance_m + " m";
  tr.innerHTML = `<td>${{p.id}}</td><td>${{p.code}}</td><td>${{p.feature_cn || ""}}</td><td>${{leg}}</td>`;
  tbody.appendChild(tr);
}});
(COURSE.refreshment_points || []).forEach((rp, idx) => {{
  const tr = document.createElement("tr");
  const rid = rp.id || ("W" + (idx + 1));
  tr.innerHTML = `<td>${{rid}}</td><td>713</td><td>${{rp.feature_cn || "补水站"}}</td><td>补水</td>`;
  tbody.appendChild(tr);
}});

function render() {{
  if (!img.width) return;
  cv.width = img.width; cv.height = img.height;
  ctx.drawImage(img, 0, 0);
  const sx = cv.width / COURSE.map_width_m, sy = cv.height / COURSE.map_height_m;
  const toX = x => x * sx, toY = y => y * sy;

  const mask = COURSE.white_mask_polygon_nw || [];
  if (document.getElementById("chk-mask").checked && mask.length >= 3) {{
    ctx.save(); ctx.beginPath(); ctx.rect(0, 0, cv.width, cv.height);
    mask.forEach((p, i) => i ? ctx.lineTo(toX(p[0]), toY(p[1])) : ctx.moveTo(toX(p[0]), toY(p[1])));
    ctx.closePath(); ctx.fillStyle = "#fff"; ctx.fill("evenodd"); ctx.restore();
  }}
  if (document.getElementById("chk-oob").checked) {{
    (COURSE.forbidden_709_polygons_nw || []).forEach(o => {{
      const poly = o.poly_nw || o;
      ctx.save(); ctx.beginPath();
      poly.forEach((p, i) => i ? ctx.lineTo(toX(p[0]), toY(p[1])) : ctx.moveTo(toX(p[0]), toY(p[1])));
      ctx.closePath(); ctx.fillStyle = "rgba(176,28,168,0.22)"; ctx.fill();
      ctx.strokeStyle = "#b01ca8"; ctx.lineWidth = 2; ctx.stroke(); ctx.restore();
    }});
  }}
  if (document.getElementById("chk-rc").checked) {{
    const choice = sel.value;
    (COURSE.route_choices || []).forEach((rc, i) => {{
      if (choice !== "ALL" && String(i) !== choice) return;
      (rc.options || []).forEach(opt => {{
        ctx.save(); ctx.beginPath();
        (opt.pts_nw || []).forEach((p, k) => k ? ctx.lineTo(toX(p[0]), toY(p[1])) : ctx.moveTo(toX(p[0]), toY(p[1])));
        ctx.strokeStyle = opt.color || "#16a34a"; ctx.lineWidth = 3; ctx.setLineDash([8, 5]); ctx.stroke(); ctx.restore();
      }});
    }});
  }}
  const taped = (COURSE.start_taped_route || {{}}).nw || [];
  if (taped.length >= 2) {{
    ctx.save(); ctx.beginPath();
    taped.forEach((p, i) => i ? ctx.lineTo(toX(p[0]), toY(p[1])) : ctx.moveTo(toX(p[0]), toY(p[1])));
    ctx.strokeStyle = "#b01ca8"; ctx.lineWidth = 2.4; ctx.setLineDash([6, 4]); ctx.stroke(); ctx.restore();
  }}
  const rPx = ((COURSE.scale >= 14000 ? 2.5 : 3.0) * COURSE.scale / 1000.0) * sx;
  const pts = COURSE.points;
  for (let i = 0; i < pts.length - 1; i++) {{
    const x1 = toX(pts[i].x_m), y1 = toY(pts[i].y_m_from_north), x2 = toX(pts[i+1].x_m), y2 = toY(pts[i+1].y_m_from_north);
    const d = Math.hypot(x2 - x1, y2 - y1) || 1;
    if (d > 2 * rPx + 2) {{
      ctx.beginPath(); ctx.moveTo(x1 + (x2-x1)/d * rPx, y1 + (y2-y1)/d * rPx); ctx.lineTo(x2 - (x2-x1)/d * rPx, y2 - (y2-y1)/d * rPx);
      ctx.strokeStyle = "rgba(176,28,168,0.88)"; ctx.lineWidth = 2.2; ctx.stroke();
    }}
  }}
  pts.forEach(p => {{
    const cx = toX(p.x_m), cy = toY(p.y_m_from_north);
    ctx.strokeStyle = "#b01ca8"; ctx.lineWidth = 2.2;
    if (p.id === "S") {{
      const ang = Math.atan2(pts[1].y_m_from_north - p.y_m_from_north, pts[1].x_m - p.x_m);
      ctx.beginPath();
      for (let k = 0; k < 3; k++) {{
        const a = ang + k * 2 * Math.PI / 3;
        const px = cx + rPx * 1.3 * Math.cos(a), py = cy + rPx * 1.3 * Math.sin(a);
        k ? ctx.lineTo(px, py) : ctx.moveTo(px, py);
      }}
      ctx.closePath(); ctx.stroke();
    }} else if (p.id === "F") {{
      ctx.beginPath(); ctx.arc(cx, cy, rPx * 1.15, 0, Math.PI * 2); ctx.stroke();
      ctx.beginPath(); ctx.arc(cx, cy, rPx * 0.82, 0, Math.PI * 2); ctx.stroke();
    }} else {{
      ctx.beginPath(); ctx.arc(cx, cy, rPx, 0, Math.PI * 2); ctx.stroke();
      ctx.font = "bold 14px sans-serif";
      ctx.fillStyle = "#fff"; ctx.fillText(p.id, cx + rPx + 4, cy - 3);
      ctx.fillStyle = "#b01ca8"; ctx.fillText(p.id, cx + rPx + 3, cy - 4);
    }}
  }});
  if (document.getElementById("chk-water").checked) {{
    const draw713Cup = (wx, wy, label) => {{
      const s = Math.max(7.5, rPx * 0.56);
      ctx.save();
      ctx.strokeStyle = "#b01ca8";
      ctx.lineWidth = Math.max(1.8, rPx * 0.14);
      ctx.lineCap = "round";
      ctx.lineJoin = "round";
      ctx.beginPath();
      ctx.ellipse(wx, wy - s * 0.80, s * 0.78, s * 0.22, 0, 0, Math.PI * 2);
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(wx - s * 0.78, wy - s * 0.80);
      ctx.lineTo(wx - s * 0.48, wy + s * 0.80);
      ctx.bezierCurveTo(wx - s * 0.40, wy + s * 0.98, wx + s * 0.40, wy + s * 0.98, wx + s * 0.48, wy + s * 0.80);
      ctx.lineTo(wx + s * 0.78, wy - s * 0.80);
      ctx.stroke();
      if (label) {{
        ctx.font = "bold 11px sans-serif";
        ctx.fillStyle = "#fff";
        ctx.fillText(label, wx + s + 4, wy + 5);
        ctx.fillStyle = "#b01ca8";
        ctx.fillText(label, wx + s + 3, wy + 4);
      }}
      ctx.restore();
    }};
    (COURSE.refreshment_points || []).forEach((rp, idx) => {{
      draw713Cup(toX(rp.x_m), toY(rp.y_m_from_north), rp.id || ("W" + (idx + 1)));
    }});
  }}
}}

cv.addEventListener("mousemove", e => {{
  const rect = cv.getBoundingClientRect();
  const x = ((e.clientX - rect.left) / rect.width) * COURSE.map_width_m;
  const yNw = ((e.clientY - rect.top) / rect.height) * COURSE.map_height_m;
  document.getElementById("hud").textContent = `NW=(${{x.toFixed(1)}}, ${{yNw.toFixed(1)}}) m | SW=(${{x.toFixed(1)}}, ${{(COURSE.map_height_m - yNw).toFixed(1)}}) m`;
}});
["chk-mask", "chk-oob", "chk-water", "chk-rc", "sel-leg"].forEach(id => document.getElementById(id).addEventListener("change", render));
img.onload = render;
img.src = "data:image/png;base64,{b64}";
</script>
</body>
</html>
"""


def infer_osim_kind(pt: dict[str, Any]) -> str:
    """Map IOF CD code / Chinese feature name to O-SIM native kind enum."""
    if pt.get("osim_kind"):
        return str(pt["osim_kind"])
    d_col = str((pt.get("iof_cols") or {}).get("D") or "").strip()
    text = f"{pt.get('feature_cn', '')} {pt.get('feature_en', '')}".lower()

    d_map = {
        "1.10": "knoll",
        "1.13": "smallDepression",
        "1.14": "pit",
        "1.6": "earthBank",
        "2.1": "cliff",
        "2.4": "boulder",
        "2.5": "cluster",
        "2.6": "cluster",
        "4.9": "tree",
        "4.17": "tree",
        "5.1": "road",
        "5.2": "road",
        "5.11": "building",
        "5.21": "building",
        "5.22": "building",
        "5.23": "field",
        "5.24": "road",
    }
    for prefix, kind in d_map.items():
        if d_col == prefix or d_col.startswith(prefix + "."):
            return kind

    kw_rules = (
        (("石群", "石堆", "cluster"), "cluster"),
        (("巨石", "大石", "孤石", "boulder"), "boulder"),
        (("小洼地", "浅洼", "depression"), "smallDepression"),
        (("土坑", "深坑", "pit"), "pit"),
        (("土丘", "山头", "knoll"), "knoll"),
        (("土坎", "earthbank", "bank"), "earthBank"),
        (("陡崖", "峭壁", "岩壁", "cliff"), "cliff"),
        (("树", "tree"), "tree"),
        (("道路", "小路", "岔口", "road", "path", "track"), "road"),
        (("水", "池", "溪", "pond", "water"), "water"),
        (("楼", "亭", "building"), "building"),
    )
    for kws, kind in kw_rules:
        if any(k in text for k in kws):
            return kind
    return "field"


def build_osim_json(course: dict[str, Any], area: str, group: str, title: str | None = None) -> dict[str, Any]:
    """Export O-SIM native center-origin (x East, z South) 3D simulator course JSON."""
    w_m = float(course["map_width_m"])
    h_m = float(course["map_height_m"])
    cx0, cz0 = w_m / 2.0, h_m / 2.0

    def to_osim_pt(pt: dict[str, Any]) -> dict[str, Any]:
        return {
            "x": round(float(pt["x_m"]) - cx0, 2),
            "z": round(get_nw_y(pt) - cz0, 2),
            "code": str(pt["code"]),
            "kind": infer_osim_kind(pt),
            "level": int(pt.get("level", 0)),
            "description": str(pt.get("feature_cn") or pt.get("description") or pt["id"]),
        }

    pts = course["points"]
    return {
        "version": 1,
        "area": area,
        "group": group,
        "title": title or str(course.get("event_name") or course.get("short_title") or "Orienteering Course"),
        "scale": int(course.get("scale", 10000)),
        "controls": [to_osim_pt(p) for p in pts[1:-1]],
        "zones": [],
        "start": to_osim_pt(pts[0]),
        "finish": to_osim_pt(pts[-1]),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Export course JSON, Purple Pen .ppen, IOF XML 3.0, and HTML reviewer")
    ap.add_argument("--course", required=True, type=Path)
    ap.add_argument("--base-png", required=True, type=Path)
    ap.add_argument("--out-dir", required=True, type=Path)
    ap.add_argument("--features", type=Path, default=None)
    ap.add_argument("--map-file", type=str, default="base_map.omap")
    ap.add_argument("--osim-area", type=str, default=None, help="If set, also export O-SIM native course_osim.json")
    ap.add_argument("--osim-group", type=str, default=None, help="O-SIM group tag (default S for sprint else M)")
    args = ap.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    raw = json.loads(args.course.read_text(encoding="utf-8"))
    course = normalize_course(raw)
    f_meta = json.loads(args.features.read_text(encoding="utf-8")) if args.features and args.features.exists() else None

    (args.out_dir / "course_export.json").write_text(json.dumps(course, ensure_ascii=False, indent=2), encoding="utf-8")
    (args.out_dir / "course.ppen").write_text(build_ppen_xml(course, f_meta, args.map_file), encoding="utf-8")
    (args.out_dir / "course_iof3.xml").write_text(build_iof3_xml(course), encoding="utf-8")
    (args.out_dir / "course_reviewer.html").write_text(build_html_reviewer(course, args.base_png), encoding="utf-8")
    if args.osim_area:
        group = args.osim_group or ("S" if str(course.get("discipline", "")).lower() == "sprint" else "M")
        osim_obj = build_osim_json(course, args.osim_area, group)
        (args.out_dir / "course_osim.json").write_text(json.dumps(osim_obj, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Exported JSON / .ppen / IOF XML 3.0 / HTML reviewer -> {args.out_dir}")


if __name__ == "__main__":
    main()
