"""
Generate 100% original, MIT-licensed synthetic test fixtures & tactical SVG diagrams:
1. 4 tactical SVG diagrams in references/diagrams/
2. Synthetic Forest 1:10,000 vector PDF (`demos/forest_synthetic_10000.pdf`)
   + `demos/course_forest_middle.json` & `demos/course_forest_long.json`
3. Synthetic Campus 1:4,000 valid `.omap` XML v9 (`demos/campus_synthetic_4000.omap` + `.png`)
   + `demos/course_campus_sprint.json`
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import fitz

ROOT = Path(__file__).resolve().parent.parent
DIAG_DIR = ROOT / "references" / "diagrams"
DEMO_DIR = ROOT / "demos"
MM_TO_PT = 72.0 / 25.4


def write_tactical_svgs() -> None:
    DIAG_DIR.mkdir(parents=True, exist_ok=True)

    # 1. White-edge sculpted wings vs boxy potato
    (DIAG_DIR / "01-white-edge-wings.svg").write_text("""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 260" font-family="sans-serif">
  <rect width="640" height="260" fill="#0f172a"/>
  <text x="20" y="28" fill="#f8fafc" font-size="15" font-weight="bold">White-Edge Masking: Boxy Canvas vs. Sculpted Twin-Wing Arena</text>
  <g transform="translate(24,48)">
    <rect width="265" height="190" rx="6" fill="#1e293b" stroke="#475569"/>
    <rect x="25" y="22" width="215" height="145" fill="#fde68a" stroke="#ef4444" stroke-width="2" stroke-dasharray="6,4"/>
    <path d="M40,45 L220,45 L220,145 L40,145 Z" fill="none" stroke="#c026d3" stroke-width="2.5"/>
    <text x="132" y="102" fill="#dc2626" font-size="13" font-weight="bold" text-anchor="middle">BAD: Full Box + Edge Loop</text>
    <text x="132" y="182" fill="#94a3b8" font-size="11" text-anchor="middle">Exposes dead corners &amp; invites perimeter ring</text>
  </g>
  <g transform="translate(345,48)">
    <rect width="270" height="190" rx="6" fill="#1e293b" stroke="#22c55e"/>
    <polygon points="22,60 95,22 125,85 160,85 190,24 248,55 245,155 155,168 42,158" fill="#fef3c7" stroke="#64748b" stroke-width="1.5"/>
    <path d="M55,135 L85,48 L195,140 L212,52 L105,125 Z" fill="none" stroke="#b01ca8" stroke-width="2.5"/>
    <text x="142" y="20" fill="#4ade80" font-size="12" font-weight="bold" text-anchor="middle">GOOD: Deep Bay Cuts Twin Wings</text>
    <text x="135" y="182" fill="#94a3b8" font-size="11" text-anchor="middle">White margin hides filler; frames valley jumps</text>
  </g>
</svg>
""", encoding="utf-8")

    # 2. Butterfly crossing vs perimeter loop
    (DIAG_DIR / "02-butterfly-vs-perimeter.svg").write_text("""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 260" font-family="sans-serif">
  <rect width="640" height="260" fill="#0f172a"/>
  <text x="20" y="28" fill="#f8fafc" font-size="15" font-weight="bold">Anti-Perimeter Rule: Break 0-Crossing Rings with 60–100° Butterflies</text>
  <g transform="translate(24,48)">
    <rect width="265" height="190" rx="6" fill="#1e293b" stroke="#ef4444"/>
    <circle cx="132" cy="95" r="40" fill="#86efac" opacity="0.25"/>
    <polygon points="40,55 130,30 225,55 230,135 135,160 40,135" fill="none" stroke="#c026d3" stroke-width="2.5"/>
    <text x="132" y="98" fill="#fca5a5" font-size="12" font-weight="bold" text-anchor="middle">Empty Core Terrain!</text>
    <text x="132" y="182" fill="#94a3b8" font-size="11" text-anchor="middle">BAD: AI TSP Ring (0 crossings)</text>
  </g>
  <g transform="translate(345,48)">
    <rect width="270" height="190" rx="6" fill="#1e293b" stroke="#22c55e"/>
    <circle cx="135" cy="95" r="46" fill="#86efac" opacity="0.25"/>
    <polyline points="42,140 120,45 215,135 150,150 92,48 225,55 130,145" fill="none" stroke="#b01ca8" stroke-width="2.5"/>
    <text x="135" y="96" fill="#4ade80" font-size="12" font-weight="bold" text-anchor="middle">75°–90° Multi-Angle Core</text>
    <text x="135" y="182" fill="#94a3b8" font-size="11" text-anchor="middle">GOOD: Repeated entry without Dog-legs (&gt;=35°)</text>
  </g>
</svg>
""", encoding="utf-8")

    # 3. 709 leg-splitting OOB
    (DIAG_DIR / "03-oob-709-leg-split.svg").write_text("""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 260" font-family="sans-serif">
  <rect width="640" height="260" fill="#0f172a"/>
  <text x="20" y="28" fill="#f8fafc" font-size="15" font-weight="bold">Strategic 709 OOB: Turning a Straight Compass Drag into A/B/C Dilemmas</text>
  <g transform="translate(24,48)">
    <rect width="265" height="190" rx="6" fill="#1e293b" stroke="#475569"/>
    <circle cx="48" cy="95" r="14" fill="none" stroke="#b01ca8" stroke-width="2.5"/>
    <circle cx="218" cy="95" r="14" fill="none" stroke="#b01ca8" stroke-width="2.5"/>
    <line x1="62" y1="95" x2="204" y2="95" stroke="#b01ca8" stroke-width="2.5"/>
    <text x="132" y="78" fill="#f87171" font-size="12" text-anchor="middle">Trivial Straight Line</text>
    <text x="132" y="182" fill="#94a3b8" font-size="11" text-anchor="middle">Zero route-choice decision</text>
  </g>
  <g transform="translate(345,48)">
    <rect width="270" height="190" rx="6" fill="#1e293b" stroke="#22c55e"/>
    <rect x="108" y="62" width="54" height="66" fill="#d946ef" fill-opacity="0.28" stroke="#d946ef" stroke-width="2"/>
    <text x="135" y="99" fill="#f5d0fe" font-size="11" font-weight="bold" text-anchor="middle">709 OOB</text>
    <circle cx="44" cy="95" r="13" fill="none" stroke="#b01ca8" stroke-width="2.5"/>
    <circle cx="226" cy="95" r="13" fill="none" stroke="#b01ca8" stroke-width="2.5"/>
    <path d="M55,86 Q135,20 215,86" fill="none" stroke="#22c55e" stroke-width="2.5" stroke-dasharray="6,4"/>
    <path d="M55,104 Q135,170 215,104" fill="none" stroke="#38bdf8" stroke-width="2.5" stroke-dasharray="6,4"/>
    <text x="135" y="34" fill="#4ade80" font-size="11" text-anchor="middle">Option A (Hilltop ~480m)</text>
    <text x="135" y="158" fill="#38bdf8" font-size="11" text-anchor="middle">Option B (Path ~495m)</text>
    <text x="135" y="182" fill="#94a3b8" font-size="11" text-anchor="middle">GOOD: Balanced split via tactical 709 barrier</text>
  </g>
</svg>
""", encoding="utf-8")

    # 4. Sprint building trap
    (DIAG_DIR / "04-sprint-building-trap.svg").write_text("""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 260" font-family="sans-serif">
  <rect width="640" height="260" fill="#0f172a"/>
  <text x="20" y="28" fill="#f8fafc" font-size="15" font-weight="bold">ISSprOM Sprint Rule: "Most Obvious Exit Is NOT Fastest"</text>
  <rect x="40" y="50" width="560" height="185" rx="6" fill="#f5d0a9"/>
  <rect x="175" y="88" width="120" height="65" fill="#737373" stroke="#111827" stroke-width="2"/>
  <rect x="330" y="75" width="75" height="90" fill="#7c8f32" stroke="#111827" stroke-width="2"/>
  <text x="367" y="124" fill="#fff" font-size="11" font-weight="bold" text-anchor="middle">520 Olive DQ</text>
  <rect x="295" y="153" width="35" height="32" fill="#d946ef" fill-opacity="0.35" stroke="#b01ca8" stroke-width="2"/>
  <circle cx="135" cy="120" r="14" fill="none" stroke="#b01ca8" stroke-width="2.5"/>
  <circle cx="465" cy="120" r="14" fill="none" stroke="#b01ca8" stroke-width="2.5"/>
  <path d="M148,112 L168,70 L425,70 L455,110" fill="none" stroke="#16a34a" stroke-width="3" stroke-dasharray="6,4"/>
  <path d="M135,134 L135,205 L465,205 L465,134" fill="none" stroke="#2563eb" stroke-width="3" stroke-dasharray="6,4"/>
  <text x="295" y="64" fill="#14532d" font-size="12" font-weight="bold" text-anchor="middle">Fastest: Immediate Reverse / North Alley</text>
  <text x="295" y="223" fill="#1e3a8a" font-size="12" font-weight="bold" text-anchor="middle">Trap: Direct South Corridor Blocked by 709</text>
</svg>
""", encoding="utf-8")


def _ring_points(cx: float, cy: float, rx: float, ry: float, n: int = 24, wobble: float = 0.14, phase: float = 0.0) -> list[tuple[float, float]]:
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        w = 1.0 + wobble * math.sin(3 * a + phase) + 0.08 * math.cos(5 * a - phase)
        pts.append((cx + rx * w * math.cos(a), cy + ry * w * math.sin(a)))
    return pts


def build_forest_synthetic() -> None:
    """Build original 1:10,000 vector Forest PDF + Middle & Long reference courses."""
    DEMO_DIR.mkdir(parents=True, exist_ok=True)
    w_m = h_m = 2000.0
    scale = 10000
    w_pt = (w_m / 10.0) * MM_TO_PT
    h_pt = (h_m / 10.0) * MM_TO_PT
    m2pt = w_pt / w_m

    doc = fitz.open()
    page = doc.new_page(width=w_pt, height=h_pt)
    page.draw_rect(page.rect, color=None, fill=(1, 1, 1))
    s = page.new_shape()

    def P(x, y):
        return fitz.Point(x * m2pt, y * m2pt)

    # 1. Open land yellow clearings (401 / 403)
    yellow_patches = [
        _ring_points(1650, 1740, 150, 110, 20, 0.10, 0.3),  # SE Arena open meadow
        _ring_points(460, 420, 140, 110, 20, 0.15, 1.1),    # NW Peak ridge open
        _ring_points(1480, 460, 130, 120, 20, 0.12, 2.0),   # NE Karst open
        _ring_points(460, 1480, 150, 120, 20, 0.14, 0.7),   # SW Ridge open
        _ring_points(1040, 960, 110, 90, 18, 0.12, 1.6),    # Central valley clearing
    ]
    for yp in yellow_patches:
        s.draw_polyline([P(x, y) for x, y in yp])
        s.finish(color=None, fill=(0.98, 0.84, 0.38), closePath=True)

    # 2. Slow-run / thick green vegetation patches (406 / 408)
    green_patches = [
        (_ring_points(760, 620, 120, 80, 18, 0.18, 0.4), (0.64, 0.89, 0.62)),
        (_ring_points(1260, 740, 140, 90, 18, 0.15, 1.2), (0.42, 0.78, 0.42)),
        (_ring_points(740, 1280, 130, 90, 18, 0.16, 2.2), (0.64, 0.89, 0.62)),
        (_ring_points(1280, 1320, 110, 85, 18, 0.14, 0.9), (0.42, 0.78, 0.42)),
    ]
    for gp, col in green_patches:
        s.draw_polyline([P(x, y) for x, y in gp])
        s.finish(color=None, fill=col, closePath=True)

    # 3. Lakes & Marshes (301 cyan water + 308 marsh)
    lakes = [
        _ring_points(720, 960, 95, 70, 22, 0.18, 0.5),
        _ring_points(1180, 1100, 75, 55, 20, 0.15, 1.8),
    ]
    for lk in lakes:
        s.draw_polyline([P(x, y) for x, y in lk])
        s.finish(color=(0.0, 0.45, 0.85), fill=(0.18, 0.84, 0.98), width=0.6, closePath=True)

    # 4. Contours (multi-ring hills + knolls, brown)
    hills = [
        (460, 420, 250, 210, 5, 0.2),   # NW Peak
        (1490, 440, 240, 200, 5, 1.1),  # NE Karst
        (480, 1460, 240, 190, 4, 2.0),  # SW Ridge
        (1340, 1460, 190, 160, 4, 0.7), # SE Knoll
        (980, 720, 150, 120, 3, 1.5),   # Central Spur
    ]
    for hx, hy, rx, ry, rings, ph in hills:
        for k in range(rings):
            sc = 1.0 - k * 0.18
            ring = _ring_points(hx, hy, rx * sc, ry * sc, 28, 0.16, ph + k * 0.2)
            s.draw_polyline([P(x, y) for x, y in ring])
            s.finish(color=(0.68, 0.36, 0.12), width=0.55 if k == 0 else 0.42, closePath=True)

    # 5. Footpath & track network (black dashed/solid)
    paths = [
        [(1650, 1740), (1540, 1580), (1380, 1360), (1140, 1240), (880, 1180), (540, 1360), (340, 1560)],
        [(1650, 1740), (1680, 1380), (1620, 960), (1560, 620), (1490, 440)],
        [(1490, 440), (1240, 520), (960, 640), (680, 520), (460, 420)],
        [(460, 420), (380, 780), (440, 1120), (480, 1460)],
        [(960, 640), (980, 960), (960, 1260)],
    ]
    for pth in paths:
        s.draw_polyline([P(x, y) for x, y in pth])
        s.finish(color=(0.15, 0.15, 0.15), width=0.85, dashes="[4 2] 0", closePath=False)

    # 6. Cliffs (201 thick black) & Boulders (204 black triangles/dots)
    cliffs = [
        [(520, 350), (558, 372)], [(1420, 380), (1460, 396)], [(420, 1380), (460, 1396)],
        [(1280, 1390), (1316, 1412)], [(920, 665), (954, 680)],
    ]
    for c in cliffs:
        s.draw_polyline([P(x, y) for x, y in c])
        s.finish(color=(0.05, 0.05, 0.05), width=1.45, closePath=False)

    boulders = [(485, 448), (610, 560), (1525, 480), (1375, 595), (535, 1490), (1040, 945), (1425, 1440), (840, 825), (1560, 960), (660, 1220), (1180, 1210)]
    for bx, by in boulders:
        s.draw_circle(P(bx, by), 2.1)
        s.finish(color=None, fill=(0.05, 0.05, 0.05))

    s.commit()
    pdf_path = DEMO_DIR / "forest_synthetic_10000.pdf"
    doc.save(pdf_path)
    doc.close()

    # Paired Middle Distance (~5.4 km, 17 controls, butterfly crossings, sculpted mask)
    mid_mask = [
        [240, 320], [580, 210], [820, 490], [1160, 500], [1500, 210], [1760, 360],
        [1820, 920], [1820, 1840], [1360, 1860], [1080, 1620], [540, 1680], [260, 1520],
    ]
    mid_pts_raw = [
        ("S", "S", 1620, 1660, "701", "山丘南缘小路岔口", "5.2", "10.2"),
        ("1", "31", 1425, 1440, "703", "东山头独立大石", "2.4", ""),
        ("2", "32", 1280, 1390, "703", "丛林西缘峭壁", "2.1", "11.14W"),
        ("3", "33", 1180, 1210, "703", "东谷南坡独立石", "2.4", ""),
        ("4", "34", 1040, 945, "703", "中谷林间独立石", "2.4", ""),
        ("5", "35", 980, 720, "703", "中北山嘴小山头", "1.10", ""),
        ("6", "36", 920, 665, "703", "北山嘴峭壁南脚", "2.1", "11.14S"),
        ("7", "37", 1375, 595, "703", "东北坡独立大石", "2.4", ""),
        ("8", "38", 1525, 480, "703", "东北喀斯特高地大石", "2.4", ""),
        ("9", "39", 1420, 380, "703", "喀斯特北坡峭壁", "2.1", "11.14N"),
        ("10", "40", 520, 350, "703", "主峰北壁陡崖下", "2.1", "11.14N"),
        ("11", "41", 485, 448, "703", "西北主峰山顶大石", "2.4", ""),
        ("12", "42", 610, 560, "703", "西北鞍部独立石", "2.4", ""),
        ("13", "43", 840, 825, "703", "中湖东北独立石", "2.4", ""),
        ("14", "44", 660, 1220, "703", "西南谷地独立石", "2.4", ""),
        ("15", "45", 960, 1260, "703", "南道尽头", "5.2", ""),
        ("16", "46", 1340, 1460, "703", "东南高地山头", "1.10", ""),
        ("17", "47", 1680, 1490, "703", "东谷林缘小路拐弯", "5.2", "11.7"),
        ("F", "F", 1650, 1740, "706", "会场草坪终点", "", ""),
    ]
    mid_json = {
        "schema_version": "1.0",
        "event_name": "Synthetic Forest Middle Championship",
        "short_title": "Forest Middle",
        "standard": "ISOM 2017-2",
        "iof_standard": "2018",
        "discipline": "middle",
        "class_name": "M21E",
        "scale": scale,
        "climb_m": 165,
        "contour_interval_m": 5,
        "map_width_m": w_m,
        "map_height_m": h_m,
        "taped_finish": True,
        "start_taped_route": {"nw": [[1675, 1730], [1650, 1690], [1620, 1660]]},
        "white_mask_polygon_nw": mid_mask,
        "forbidden_709_polygons_nw": [
            {"id": "709-A", "name_cn": "中谷禁入区（逼出 4→6 与 9→10 分流）", "poly_nw": [[990, 790], [1120, 790], [1120, 880], [990, 880]]}
        ],
        "points": [
            {
                "id": pid, "code": code, "x_m": float(x), "y_m": float(h_m - y), "y_m_from_north": float(y),
                "isom_code": ic, "feature_cn": fcn, "iof_cols": {"A": pid, "B": "" if pid in ("S", "F") else code, "C": "", "D": dcol, "E": "", "F": "", "G": gcol, "H": ""},
            }
            for pid, code, x, y, ic, fcn, dcol, gcol in mid_pts_raw
        ],
        "route_choices": [
            {
                "leg_id": "9->10",
                "title": "Leg 9→10 (900m) · 跨北谷中距离选路：山腰平切 vs 谷底快路",
                "options": [
                    {"name": "A案-走北小路快速平切", "color": "#16a34a", "pts_nw": [[1420, 380], [1240, 520], [960, 640], [680, 520], [520, 350]]},
                    {"name": "B案-绕过北湾中切", "color": "#2563eb", "pts_nw": [[1420, 380], [1260, 540], [1040, 540], [740, 520], [520, 350]]},
                ],
            }
        ],
    }
    (DEMO_DIR / "course_forest_middle.json").write_text(json.dumps(mid_json, ensure_ascii=False, indent=2), encoding="utf-8")

    # Paired Long Distance (~7.0 km, 17 controls, remote NE start, 3 709 OOBs, dual 713/12.2 drinks, 3 crossings)
    long_pts_raw = [
        ("S", "S", 1620, 460, "701", "东北喀斯特起跑三角", "4.1", "11.5W"),
        ("1", "51", 1525, 480, "703", "喀斯特大石", "2.4", ""),
        ("2", "52", 1420, 380, "703", "北坡峭壁", "2.1", "11.14N"),
        ("3", "53", 1375, 595, "703", "东坡大石", "2.4", ""),
        ("4", "54", 1560, 960, "703", "东山谷孤石", "2.4", ""),
        ("5", "55", 1650, 1740, "703", "主会场观众穿越点（补水）", "4.1", ""),
        ("6", "56", 1340, 1460, "703", "东南高地山头", "1.10", ""),
        ("7", "57", 535, 1490, "703", "西南脊主峰孤石", "2.4", ""),
        ("8", "58", 420, 1380, "703", "西南崖壁", "2.1", "11.14S"),
        ("9", "59", 660, 1220, "703", "西南谷大石", "2.4", ""),
        ("10", "60", 485, 448, "703", "西北峰大石", "2.4", ""),
        ("11", "61", 520, 350, "703", "西北峰北壁", "2.1", "11.14N"),
        ("12", "62", 610, 560, "703", "西北鞍部石", "2.4", ""),
        ("13", "63", 920, 665, "703", "中北山嘴峭壁", "2.1", "11.14S"),
        ("14", "64", 840, 825, "703", "中湖东北孤石", "2.4", ""),
        ("15", "65", 540, 1360, "703", "西南小路弯", "5.2", "11.7"),
        ("16", "66", 1280, 1390, "703", "东南丛林峭壁", "2.1", "11.14W"),
        ("17", "67", 1680, 1490, "703", "东谷林缘小路", "5.2", "11.7"),
        ("F", "F", 1650, 1765, "706", "会场终点", "", ""),
    ]
    long_json = {
        "schema_version": "1.0",
        "event_name": "Synthetic Forest Long Championship",
        "short_title": "Forest Long",
        "standard": "ISOM 2017-2",
        "iof_standard": "2018",
        "discipline": "long",
        "class_name": "M21E",
        "scale": scale,
        "climb_m": 340,
        "contour_interval_m": 5,
        "map_width_m": w_m,
        "map_height_m": h_m,
        "taped_finish": True,
        "refreshment_ids": ["5"],
        "refreshment_points": [
            {
                "id": "W1",
                "x_m": 964.0,
                "y_m": round(h_m - 1199.4, 2),
                "y_m_from_north": 1199.4,
                "kind": "road_junction",
                "feature_cn": "中央林道十字路口补水站",
                "feature_en": "Central track crossroads water",
            }
        ],
        "start_taped_route": {"nw": [[1710, 420], [1670, 435], [1620, 460]]},
        "white_mask_polygon_nw": mid_mask,
        "forbidden_709_polygons_nw": [
            {"id": "709-A", "name_cn": "中谷湿地禁区（劈开 6→7 与 14→15）", "poly_nw": [[890, 980], [1020, 980], [1020, 1110], [890, 1110]]},
            {"id": "709-B", "name_cn": "南坡农区禁区", "poly_nw": [[1120, 1460], [1230, 1460], [1230, 1580], [1120, 1580]]},
            {"id": "709-C", "name_cn": "东谷禁区", "poly_nw": [[1320, 880], [1420, 880], [1420, 990], [1320, 990]]},
        ],
        "points": [
            {
                "id": pid, "code": code, "x_m": float(x), "y_m": float(h_m - y), "y_m_from_north": float(y),
                "isom_code": ic, "feature_cn": fcn,
                **({"arena_pass": True} if pid == "5" else {}),
                "iof_cols": {"A": pid, "B": "" if pid in ("S", "F") else code, "C": "", "D": dcol, "E": "", "F": "", "G": gcol, "H": "12.2" if pid == "5" else ""},
            }
            for pid, code, x, y, ic, fcn, dcol, gcol in long_pts_raw
        ],
        "route_choices": [
            {
                "leg_id": "6->7",
                "title": "Leg 6→7 (806m) · 跨谷避 709-A/B 长选路：北绕湖滨 vs 南绕道路",
                "options": [
                    {"name": "A案-北绕中谷道避709-A", "color": "#16a34a", "pts_nw": [[1340, 1460], [1140, 1240], [880, 1180], [535, 1490]]},
                    {"name": "B案-南绕坡麓避709-B", "color": "#2563eb", "pts_nw": [[1340, 1460], [1280, 1590], [920, 1560], [535, 1490]]},
                ],
            },
            {
                "leg_id": "9->10",
                "title": "Leg 9→10 (792m) · 西北主峰爬升选路：西谷道绕 vs 直翻鞍部",
                "options": [
                    {"name": "A案-走西麓小路", "color": "#16a34a", "pts_nw": [[660, 1220], [440, 1120], [380, 780], [485, 448]]},
                    {"name": "B案-东绕湖东直切", "color": "#ea580c", "pts_nw": [[660, 1220], [850, 1020], [790, 680], [485, 448]]},
                ],
            },
        ],
    }
    (DEMO_DIR / "course_forest_long.json").write_text(json.dumps(long_json, ensure_ascii=False, indent=2), encoding="utf-8")


def build_campus_synthetic() -> None:
    """Build original 1:4,000 Campus .omap XML + PNG + Sprint reference course."""
    DEMO_DIR.mkdir(parents=True, exist_ok=True)
    w_m, h_m = 880.0, 560.0
    scale = 4000
    # 1 m = 250 um in .omap at 1:4000
    m_to_um = 250.0

    def ring_um(pts_m: list[tuple[float, float]]) -> str:
        parts = []
        for i, (x, y) in enumerate(pts_m):
            flg = " 2" if i == len(pts_m) - 1 else ""
            parts.append(f"{int(round(x * m_to_um))} {int(round(y * m_to_um))}{flg}")
        return ";".join(parts) + ";"

    def rect_m(x0, y0, x1, y1):
        return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]

    # ISSprOM colors (priority 0 = top, 42 = bottom base paved)
    colors_xml = [
        (5, "Black - underpass", 0, 0, 0, 1),
        (7, "Upper purple", 0.35, 0.85, 0, 0),
        (11, "Black", 0, 0, 0, 1),
        (12, "Green point", 0.8, 0, 1, 0),
        (16, "Brown stairs", 0.06, 0.23, 0.33, 0),
        (18, "White two-level", 0, 0, 0, 0),
        (22, "Black 50% building", 0, 0, 0, 0.5),
        (23, "Black 20% canopy", 0, 0, 0, 0.2),
        (25, "Blue 70% water", 0.7, 0, 0, 0),
        (29, "Upper paved bridge", 0.06, 0.23, 0.33, 0),
        (30, "Olive green 520", 0.38, 0.27, 1, 0),
        (31, "Dark green 411", 1, 0, 0.8, 0.3),
        (39, "Yellow open 401", 0, 0.27, 0.79, 0),
        (42, "Lower paved base", 0.06, 0.23, 0.33, 0),
    ]
    # Symbols: 1=paved(501.1), 2=open(401.0), 3=building(521.0), 4=olive(520.0), 5=veg(411.0), 6=water(301.4), 7=canopy(522.0), 8=wall(515.0), 9=tree(417.0), 10=stair(532.0), 11=underpass(512.311)
    objs_xml = []

    def add_obj(sym_id: int, pts_m: list[tuple[float, float]], closed: bool = True):
        if len(pts_m) == 1:
            cstr = f"{int(round(pts_m[0][0]*m_to_um))} {int(round(pts_m[0][1]*m_to_um))};"
        elif closed:
            cstr = ring_um(pts_m)
        else:
            cstr = ";".join(f"{int(round(x*m_to_um))} {int(round(y*m_to_um))}" for x, y in pts_m) + ";"
        objs_xml.append(f'      <object type="1" symbol="{sym_id}"><coords count="{len(pts_m)}">{cstr}</coords></object>')

    # Base paved campus (priority 42) & open track/gardens (39)
    add_obj(12, rect_m(20, 20, 860, 540))
    add_obj(2, rect_m(690, 120, 830, 440))  # East Stadium field
    add_obj(2, rect_m(60, 90, 230, 230))    # NW Park lawn
    add_obj(2, rect_m(340, 220, 580, 340))  # Central sunken plaza

    # Lake / water pond (301.4) + upper bridge deck (priority 29)
    add_obj(6, rect_m(235, 70, 305, 250))
    add_obj(6, rect_m(235, 290, 305, 480))
    add_obj(1, rect_m(230, 250, 310, 290))  # Central bridge road (draws above lake)

    # Buildings (521.0)
    buildings = [
        rect_m(70, 260, 150, 340),
        rect_m(70, 380, 180, 470),
        rect_m(340, 70, 450, 160),
        rect_m(485, 70, 620, 160),
        rect_m(340, 380, 470, 480),
        rect_m(500, 370, 640, 475),
        rect_m(575, 200, 650, 330),
        rect_m(165, 260, 215, 340),
    ]
    for b in buildings:
        add_obj(3, b)

    # Olive green flowerbeds (520.0)
    olives = [
        rect_m(375, 245, 435, 315),
        rect_m(490, 240, 545, 310),
        rect_m(110, 120, 185, 195),
    ]
    for ov in olives:
        add_obj(4, ov)

    # Impassable hedges (411.0)
    vegs = [
        rect_m(175, 360, 220, 380),
        rect_m(450, 160, 485, 185),
        rect_m(650, 170, 680, 230),
    ]
    for vg in vegs:
        add_obj(5, vg)

    # Underpass / canopies (512.311 & 522.0) & walls (515.0) & stairs (532.0) & trees (417.0)
    add_obj(11, rect_m(340, 160, 450, 185))
    add_obj(14, [(340, 160), (450, 160)], closed=False)
    add_obj(14, [(340, 185), (450, 185)], closed=False)
    add_obj(13, [(340, 166), (340, 179)], closed=False)
    add_obj(13, [(450, 166), (450, 179)], closed=False)
    add_obj(7, rect_m(500, 345, 575, 370))
    add_obj(8, [(150, 300), (165, 300)], closed=False)
    add_obj(8, [(470, 420), (500, 420)], closed=False)
    add_obj(15, [(650, 120), (682, 120)], closed=False)
    add_obj(10, [(320, 270), (340, 270)], closed=False)
    add_obj(10, [(650, 355), (675, 355)], closed=False)
    add_obj(16, rect_m(70, 125, 100, 195))
    for tx, ty in [(95, 105), (410, 205), (560, 190), (205, 420), (670, 460)]:
        add_obj(9, [(tx, ty)], closed=False)
    objs_xml.append('      <object type="4" symbol="17"><coords count="1">180000 70000;</coords><text>STADIUM</text></object>')

    col_xml = "\n".join(
        f'    <color priority="{p}" name="{nm}" c="{c}" m="{m}" y="{y}" k="{k}" opacity="1" />'
        for p, nm, c, m, y, k in colors_xml
    )
    omap_text = f"""<?xml version="1.0" encoding="UTF-8"?>
<map xmlns="http://openorienteering.org/apps/mapper/xml/v2" version="9">
  <notes></notes>
  <georeferencing scale="{scale}" />
  <colors count="{len(colors_xml)}">
{col_xml}
  </colors>
  <barrier version="6" required="0.6.0">
    <symbols count="17">
      <symbol type="4" id="1" code="501.1" name="Paved"><area_symbol inner_color="29" min_area="0" patterns="0" /></symbol>
      <symbol type="4" id="2" code="401.0" name="Open"><area_symbol inner_color="39" min_area="0" patterns="0" /></symbol>
      <symbol type="16" id="3" code="521.0" name="Building"><combined_symbol parts="2"><part private="true"><symbol type="4" code="521.0"><area_symbol inner_color="22" min_area="0" patterns="0" /></symbol></part><part private="true"><symbol type="2" code="521.1"><line_symbol color="11" line_width="180" /></symbol></part></combined_symbol></symbol>
      <symbol type="16" id="4" code="520.0" name="Olive"><combined_symbol parts="2"><part private="true"><symbol type="4" code="520.0"><area_symbol inner_color="30" min_area="0" patterns="0" /></symbol></part><part private="true"><symbol type="2" code="520.2"><line_symbol color="11" line_width="150" /></symbol></part></combined_symbol></symbol>
      <symbol type="4" id="5" code="411.0" name="Veg"><area_symbol inner_color="31" min_area="0" patterns="0" /></symbol>
      <symbol type="16" id="6" code="301.4" name="Water"><combined_symbol parts="2"><part private="true"><symbol type="4" code="301.4"><area_symbol inner_color="25" min_area="0" patterns="0" /></symbol></part><part private="true"><symbol type="2" code="301.5"><line_symbol color="5" line_width="150" /></symbol></part></combined_symbol></symbol>
      <symbol type="4" id="7" code="522.0" name="Canopy"><area_symbol inner_color="23" min_area="0" patterns="0" /></symbol>
      <symbol type="2" id="8" code="515.0" name="Wall"><line_symbol color="11" line_width="400" segment_length="0" mid_symbols_per_spot="0" /></symbol>
      <symbol type="1" id="9" code="417.0" name="Tree"><point_symbol inner_radius="450" inner_color="12" outer_width="120" outer_color="11" /></symbol>
      <symbol type="2" id="10" code="532.0" name="Stair"><line_symbol color="16" line_width="400" segment_length="600" end_length="0" mid_symbols_per_spot="1" show_at_least_one_symbol="true"><mid_symbol><symbol type="1" code=""><point_symbol rotatable="true"><element><symbol type="2" code=""><line_symbol color="11" line_width="150" /></symbol><object type="1"><coords count="2">0 -280;0 280;</coords></object></element></point_symbol></symbol></mid_symbol></line_symbol></symbol>
      <symbol type="4" id="11" code="512.311" name="Lower"><area_symbol inner_color="29" min_area="0" patterns="1"><pattern type="1" angle="0.785398" line_spacing="650" color="18" line_width="280" /></area_symbol></symbol>
      <symbol type="4" id="12" code="501.2" name="PavedBase"><area_symbol inner_color="42" min_area="0" patterns="0" /></symbol>
      <symbol type="2" id="13" code="512.100" name="UnderpassEntrance"><line_symbol color="11" line_width="0" segment_length="1000" end_length="500" mid_symbols_per_spot="1" show_at_least_one_symbol="true"><mid_symbol><symbol type="1" code=""><point_symbol rotatable="true"><element><symbol type="4" code=""><area_symbol inner_color="11" /></symbol><object type="1"><coords count="3">-220 -220;220 0;-220 220 2;</coords></object></element></point_symbol></symbol></mid_symbol></line_symbol></symbol>
      <symbol type="2" id="14" code="512.200" name="UnderpassDash"><line_symbol color="11" line_width="180" dashed="true" dash_length="250" break_length="200" /></symbol>
      <symbol type="2" id="15" code="518.0" name="Fence"><line_symbol color="11" line_width="240" segment_length="2200" end_length="400" mid_symbols_per_spot="2" mid_symbol_distance="380" show_at_least_one_symbol="true"><mid_symbol><symbol type="1" code=""><point_symbol rotatable="true"><element><symbol type="2" code=""><line_symbol color="11" line_width="160" /></symbol><object type="1"><coords count="2">-140 -260;140 260;</coords></object></element></point_symbol></symbol></mid_symbol></line_symbol></symbol>
      <symbol type="4" id="16" code="402.0" name="OpenScattered"><area_symbol inner_color="39" min_area="0" patterns="1"><pattern type="2" angle="0.785398" line_spacing="1200" point_distance="1200"><symbol type="1" code=""><point_symbol inner_radius="210" inner_color="18" /></symbol></pattern></area_symbol></symbol>
      <symbol type="8" id="17" code="1.0" name="MapText"><text_symbol><font size="3600" /><text color="11" /></text_symbol></symbol>
    </symbols>
    <parts count="1" current="0">
      <part name="default">
        <objects count="{len(objs_xml)}">
{chr(10).join(objs_xml)}
        </objects>
      </part>
    </parts>
  </barrier>
</map>
"""
    omap_path = DEMO_DIR / "campus_synthetic_4000.omap"
    omap_path.write_text(omap_text, encoding="utf-8")

    # Also render matching PNG fixture for raster Channel C testing
    import parse_map
    tmp_parsed = DEMO_DIR / "_tmp_campus"
    tmp_parsed.mkdir(exist_ok=True)
    meta = parse_map.parse_omap(omap_path, tmp_parsed, 4000, 100.0)
    (DEMO_DIR / "campus_synthetic_4000.png").write_bytes((tmp_parsed / "base_clean.png").read_bytes())
    w_real, h_real = meta["width_m"], meta["height_m"]
    # parse_omap pads 10 m around objects ([20,860]x[20,540] -> 860x540 m with +10m pad = 860x540)
    ox_pad = 10.0  # local (x_m, y_m_nw) = orig - 20 + 10 = orig - 10
    import shutil
    shutil.rmtree(tmp_parsed, ignore_errors=True)

    # Paired Campus Sprint course (coords offset by -10 to match parse_omap local frame!)
    shift = -10.0
    mask = [[10 + shift, 30 + shift], [680 + shift, 30 + shift], [855 + shift, 85 + shift], [855 + shift, 485 + shift], [670 + shift, 520 + shift], [35 + shift, 520 + shift], [15 + shift, 240 + shift]]
    sprint_pts_raw = [
        ("S", "S", 680, 145, "701", "体育场西门北角", "5.23", "11.5NW"),
        ("1", "31", 650, 170, "703", "东楼绿篱北角", "4.6", "11.5N"),
        ("2", "32", 620, 160, "703", "东教研楼东南角", "5.11", "11.5SE"),
        ("3", "33", 485, 70, "703", "北楼西北外角", "5.11", "11.5NW"),
        ("4", "34", 410, 205, "703", "中北大道孤树", "4.9", ""),
        ("5", "35", 340, 160, "703", "北穿廊西南口", "5.23", "11.10"),
        ("6", "36", 185, 195, "703", "西北花园东南角", "5.25", "11.5SE"),
        ("7", "37", 95, 105, "703", "西北草坪大树", "4.9", ""),
        ("8", "38", 70, 260, "703", "西教楼西北外角", "5.11", "11.5NW"),
        ("9", "39", 150, 300, "703", "西院挡墙西端", "5.8", "11.8W"),
        ("10", "40", 205, 420, "703", "西南楼东院大树", "4.9", ""),
        ("11", "41", 340, 380, "703", "中南楼西北外角", "5.11", "11.5NW"),
        ("12", "42", 560, 190, "703", "中东花坛北孤树", "4.9", ""),
        ("13", "43", 670, 460, "703", "东南广场孤树", "4.9", ""),
        ("14", "44", 470, 420, "703", "南院挡墙西端", "5.8", "11.8W"),
        ("15", "45", 575, 345, "703", "东雨棚北东角", "5.11", "11.5NE"),
        ("16", "46", 650, 355, "703", "东广场阶梯西端", "5.24", "11.14W"),
        ("F", "F", 755, 385, "706", "田径场终点", "", ""),
    ]
    sprint_json = {
        "schema_version": "1.0",
        "event_name": "Synthetic Campus Sprint M21E",
        "short_title": "Campus Sprint",
        "standard": "ISSprOM 2019-2",
        "iof_standard": "2018",
        "discipline": "sprint",
        "class_name": "M21E",
        "scale": scale,
        "climb_m": 25,
        "contour_interval_m": 2,
        "map_width_m": w_real,
        "map_height_m": h_real,
        "taped_finish": False,
        "start_taped_route": {"nw": [[755 + shift, 220 + shift], [755 + shift, 145 + shift], [680 + shift, 145 + shift]]},
        "white_mask_polygon_nw": mask,
        "forbidden_709_polygons_nw": [
            {"id": "709-A", "name_cn": "中区大道临时封锁（劈开 11→12 / 4→5）", "poly_nw": [[445 + shift, 255 + shift], [485 + shift, 255 + shift], [485 + shift, 310 + shift], [445 + shift, 310 + shift]]},
            {"id": "709-B", "name_cn": "中南广场西口临时封锁", "poly_nw": [[308 + shift, 305 + shift], [355 + shift, 305 + shift], [355 + shift, 345 + shift], [308 + shift, 345 + shift]]},
        ],
        "points": [
            {
                "id": pid, "code": code, "x_m": float(x + shift), "y_m": float(h_real - (y + shift)), "y_m_from_north": float(y + shift),
                "isom_code": ic, "feature_cn": fcn, "iof_cols": {"A": pid, "B": "" if pid in ("S", "F") else code, "C": "", "D": dcol, "E": "", "F": "", "G": gcol, "H": ""},
            }
            for pid, code, x, y, ic, fcn, dcol, gcol in sprint_pts_raw
        ],
        "route_choices": [
            {
                "leg_id": "5->6",
                "title": "Leg 5→6 (159m) · 跨湖桥 vs 北绕",
                "options": [
                    {"name": "A案-中桥西渡北穿", "color": "#16a34a", "pts_nw": [[340 + shift, 160 + shift], [325 + shift, 270 + shift], [215 + shift, 270 + shift], [185 + shift, 195 + shift]]},
                    {"name": "B案-北绕草坪顶", "color": "#2563eb", "pts_nw": [[340 + shift, 160 + shift], [320 + shift, 50 + shift], [200 + shift, 55 + shift], [185 + shift, 195 + shift]]},
                ],
            }
        ],
    }
    (DEMO_DIR / "course_campus_sprint.json").write_text(json.dumps(sprint_json, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> None:
    write_tactical_svgs()
    build_forest_synthetic()
    build_campus_synthetic()
    print("Generated tactical SVGs + synthetic forest & campus demo maps + 3 reference courses.")


if __name__ == "__main__":
    main()
