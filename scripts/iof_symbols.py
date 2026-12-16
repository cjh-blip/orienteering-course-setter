"""
Pure-Python geometric IOF 2018 Control Description vector symbol library (MIT).

Defines crisp vector pictograms on a standard [-100, 100] x [-100, 100] unit box
(and [-800, 800] x [-100, 100] for instructional finish/route lines 14.1/14.3).
Optionally delegates to a user-supplied Purple Pen `symbols.xml` if passed explicitly.
"""
from __future__ import annotations

import math
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Iterable

import fitz


def _pt(cx: float, cy: float, scale: float, x: float, y_up: float) -> fitz.Point:
    return fitz.Point(cx + x * scale, cy - y_up * scale)


class IOFSymbolRenderer:
    """Render IOF 2018 graphical control description symbols into PyMuPDF shapes."""

    ALIASES = {
        "10.1single": "10.1",
        "10.2single": "10.2",
        "11.15single": "11.15",
    }

    def __init__(self, symbols_xml: Path | None = None) -> None:
        self.xml_symbols: dict[str, ET.Element] = {}
        if symbols_xml is not None and symbols_xml.exists():
            tree = ET.parse(symbols_xml)
            for sym in tree.getroot().findall("symbol"):
                sid = sym.attrib.get("id", "")
                std = sym.attrib.get("standard", "")
                if std == "2004":
                    continue
                if sid not in self.xml_symbols or std == "2018":
                    self.xml_symbols[sid] = sym

    def draw_symbol(
        self,
        shape: fitz.Shape,
        sid: str,
        cx_pt: float,
        cy_pt: float,
        cell_pt: float,
        color: tuple[float, float, float] = (0.08, 0.08, 0.10),
        opacity: float = 1.0,
    ) -> None:
        if not sid:
            return
        real_id = self.ALIASES.get(sid, sid)
        if real_id in self.xml_symbols:
            self._draw_from_xml(shape, self.xml_symbols[real_id], cx_pt, cy_pt, cell_pt, color, opacity)
            return
        self._draw_builtin(shape, real_id, cx_pt, cy_pt, cell_pt, color, opacity)

    def _draw_from_xml(
        self,
        shape: fitz.Shape,
        sym: ET.Element,
        cx_pt: float,
        cy_pt: float,
        cell_pt: float,
        color: tuple[float, float, float],
        opacity: float,
    ) -> None:
        scale = cell_pt / 200.0
        for elem in sym:
            tag = elem.tag.lower()
            lw = max(0.45, float(elem.attrib.get("thickness", "10")) * scale * 0.95)
            if tag in ("lines", "polygon", "filled-polygon"):
                pts = [
                    _pt(cx_pt, cy_pt, scale, float(p.attrib["x"]), float(p.attrib["y"]))
                    for p in elem.findall("point")
                ]
                if len(pts) < 2:
                    continue
                cap = 0 if elem.attrib.get("ends") == "flat" else 1
                join = 0 if elem.attrib.get("corners") == "sharp" else 1
                if tag == "lines":
                    shape.draw_polyline(pts)
                    shape.finish(color=color, width=lw, stroke_opacity=opacity, lineCap=cap, lineJoin=join, closePath=False)
                elif tag == "polygon":
                    shape.draw_polyline(pts)
                    shape.finish(color=color, width=lw, stroke_opacity=opacity, lineJoin=join, closePath=True)
                else:
                    shape.draw_polyline(pts)
                    shape.finish(color=None, fill=color, fill_opacity=opacity, closePath=True)
            elif tag in ("beziers", "filled-beziers"):
                pts = [
                    _pt(cx_pt, cy_pt, scale, float(p.attrib["x"]), float(p.attrib["y"]))
                    for p in elem.findall("point")
                ]
                if len(pts) < 4:
                    continue
                cap = 0 if elem.attrib.get("ends") == "flat" else 1
                for i in range(0, len(pts) - 3, 3):
                    shape.draw_bezier(pts[i], pts[i + 1], pts[i + 2], pts[i + 3])
                if tag == "beziers":
                    shape.finish(color=color, width=lw, stroke_opacity=opacity, lineCap=cap, closePath=False)
                else:
                    shape.finish(color=None, fill=color, fill_opacity=opacity, closePath=True)
            elif tag in ("circle", "filled-circle"):
                c = elem.find("point")
                if c is None:
                    continue
                pt_c = _pt(cx_pt, cy_pt, scale, float(c.attrib["x"]), float(c.attrib["y"]))
                rad = float(elem.attrib.get("radius", "15")) * scale
                shape.draw_circle(pt_c, rad)
                if tag == "circle":
                    shape.finish(color=color, width=lw, stroke_opacity=opacity)
                else:
                    shape.finish(color=None, fill=color, fill_opacity=opacity)
            elif tag == "arc":
                c = elem.find("point")
                if c is None:
                    continue
                acx, acy = float(c.attrib["x"]), float(c.attrib["y"])
                rad = float(elem.attrib.get("radius", "20"))
                a1 = float(elem.attrib.get("start-angle", "0"))
                a2 = float(elem.attrib.get("end-angle", "180"))
                while a2 < a1:
                    a2 += 360.0
                steps = max(8, int((a2 - a1) / 12.0))
                pts = [
                    _pt(
                        cx_pt,
                        cy_pt,
                        scale,
                        acx + rad * math.cos(math.radians(a1 + (a2 - a1) * k / steps)),
                        acy + rad * math.sin(math.radians(a1 + (a2 - a1) * k / steps)),
                    )
                    for k in range(steps + 1)
                ]
                shape.draw_polyline(pts)
                shape.finish(color=color, width=lw, stroke_opacity=opacity, lineCap=1, closePath=False)

    def _draw_builtin(
        self,
        shape: fitz.Shape,
        sid: str,
        cx: float,
        cy: float,
        cell_pt: float,
        color: tuple[float, float, float],
        opacity: float,
    ) -> None:
        s = cell_pt / 200.0
        lw = max(0.55, 11.0 * s)

        def p(x: float, y: float) -> fitz.Point:
            return _pt(cx, cy, s, x, y)

        def poly(pts_xy: Iterable[tuple[float, float]], closed: bool = False, fill: bool = False, w_mul: float = 1.0) -> None:
            pts = [p(x, y) for x, y in pts_xy]
            shape.draw_polyline(pts)
            if fill:
                shape.finish(color=None, fill=color, fill_opacity=opacity, closePath=True)
            else:
                shape.finish(color=color, width=lw * w_mul, stroke_opacity=opacity, lineCap=1, lineJoin=1, closePath=closed)

        def circ(x: float, y: float, r: float, fill: bool = False, w_mul: float = 1.0) -> None:
            shape.draw_circle(p(x, y), r * s)
            if fill:
                shape.finish(color=None, fill=color, fill_opacity=opacity)
            else:
                shape.finish(color=color, width=lw * w_mul, stroke_opacity=opacity)

        # Directional arrows / positions (G column 11.x)
        dir_angles = {"N": 90, "NE": 45, "E": 0, "SE": -45, "S": -90, "SW": -135, "W": 180, "NW": 135}
        if sid.startswith("11.1") and sid[4:] in dir_angles:  # 11.1N..NW Side (dot + circle edge)
            ang = math.radians(dir_angles[sid[4:]])
            circ(0, 0, 52)
            circ(52 * math.cos(ang), 52 * math.sin(ang), 14, fill=True)
            return
        if sid.startswith("11.4") and sid[4:] in dir_angles:  # Inside corner
            ang = math.radians(dir_angles[sid[4:]])
            a1, a2 = ang - math.radians(40), ang + math.radians(40)
            poly([(80 * math.cos(a1), 80 * math.sin(a1)), (0, 0), (80 * math.cos(a2), 80 * math.sin(a2))])
            circ(38 * math.cos(ang), 38 * math.sin(ang), 12, fill=True)
            return
        if sid.startswith("11.5") and sid[4:] in dir_angles:  # Outside corner
            ang = math.radians(dir_angles[sid[4:]])
            a1, a2 = ang + math.pi - math.radians(40), ang + math.pi + math.radians(40)
            poly([(70 * math.cos(a1), 70 * math.sin(a1)), (0, 0), (70 * math.cos(a2), 70 * math.sin(a2))])
            circ(40 * math.cos(ang), 40 * math.sin(ang), 12, fill=True)
            return
        if sid.startswith("11.6") and sid[4:] in dir_angles:  # Tip
            ang = math.radians(dir_angles[sid[4:]])
            a1, a2 = ang + math.pi - math.radians(24), ang + math.pi + math.radians(24)
            poly([(78 * math.cos(a1), 78 * math.sin(a1)), (0, 0), (78 * math.cos(a2), 78 * math.sin(a2))])
            circ(35 * math.cos(ang), 35 * math.sin(ang), 12, fill=True)
            return
        if sid.startswith("11.8") and sid[4:] in dir_angles:  # End of linear feature
            ang = math.radians(dir_angles[sid[4:]])
            poly([(0, 0), (-75 * math.cos(ang), -75 * math.sin(ang))])
            poly([(-18 * math.sin(ang), 18 * math.cos(ang)), (18 * math.sin(ang), -18 * math.cos(ang))])
            circ(38 * math.cos(ang), 38 * math.sin(ang), 12, fill=True)
            return
        if sid.startswith("11.14") and sid[5:] in dir_angles:  # Foot (direction)
            ang = math.radians(dir_angles[sid[5:]])
            poly([(-55, -35), (0, 45), (55, -35), (-55, -35)])
            circ(62 * math.cos(ang), 62 * math.sin(ang), 12, fill=True)
            return

        if sid == "start":
            poly([(0, 72), (-62, -48), (62, -48)], closed=True)
        elif sid == "1.4":  # Spur / ridge
            poly([(-65, -55), (-15, 50), (15, 50), (65, -55)])
        elif sid == "1.6":  # Reentrant
            poly([(-65, 55), (-15, -45), (15, -45), (65, 55)])
        elif sid == "1.10":  # Knoll
            circ(0, 0, 48)
        elif sid == "1.11":  # Saddle
            poly([(-65, 45), (-18, 0), (-65, -45)])
            poly([(65, 45), (18, 0), (65, -45)])
        elif sid == "1.13":  # Depression
            poly([(-65, 30), (-45, -30), (45, -30), (65, 30)])
        elif sid == "1.14":  # Pit
            poly([(-48, 38), (0, -52), (48, 38)])
        elif sid == "2.1":  # Cliff
            poly([(-70, 30), (70, 30)])
            for x in (-42, 0, 42):
                poly([(x, 30), (x, -25)])
        elif sid == "2.4":  # Boulder
            poly([(-58, -42), (0, 62), (58, -42)], closed=True, fill=True)
        elif sid == "2.5":  # Boulder field (5 symmetrical equilateral triangles)
            r_tri = 25.0
            dx_tri = r_tri * math.sqrt(3.0) / 2.0
            for ox, oy in ((-45.0, -45.0), (45.0, -45.0), (-45.0, 45.0), (45.0, 45.0), (0.0, 0.0)):
                poly([(ox - dx_tri, oy - r_tri * 0.5), (ox, oy + r_tri), (ox + dx_tri, oy - r_tri * 0.5)], closed=True, fill=True)
        elif sid == "2.6":  # Boulder cluster (2 overlapping equilateral triangles)
            r_tri = 44.0
            dx_tri = r_tri * math.sqrt(3.0) / 2.0
            for ox, oy in ((-22.0, 14.0), (22.0, -14.0)):
                poly([(ox - dx_tri, oy - r_tri * 0.5), (ox, oy + r_tri), (ox + dx_tri, oy - r_tri * 0.5)], closed=True, fill=True)
        elif sid == "3.5":  # Marsh
            for y in (-32, 0, 32):
                poly([(-68, y), (68, y)])
        elif sid == "3.11":  # Waterhole / pond
            poly([(-62, 42), (-32, -45), (32, -45), (62, 42)])
            poly([(-38, 12), (38, 12)])
        elif sid == "4.1":  # Open land
            poly([(-62, -62), (62, -62), (62, 62), (-62, 62)], closed=True)
        elif sid == "4.3":  # Forest corner
            poly([(-62, 62), (62, 62), (-62, -62)], closed=True, fill=True)
        elif sid == "4.5":  # Thicket (crosshatch)
            for d in (-45, 0, 45):
                poly([(-65, d - 25), (65, d + 25)], w_mul=0.8)
                poly([(-65, d + 25), (65, d - 25)], w_mul=0.8)
        elif sid == "4.6":  # Hedge
            poly([(-70, -70), (70, 70)])
            for x in (-35, 0, 35):
                circ(x, x, 16, fill=True)
        elif sid == "4.8":  # Copse
            poly([(-48, -50), (0, 58), (48, -50)], closed=True)
            poly([(0, 58), (0, -75)])
        elif sid == "4.9":  # Distinctive tree
            poly([(0, -72), (0, 58)])
            poly([(-42, -15), (0, 62), (42, -15)], closed=True)
        elif sid == "5.1":  # Road
            poly([(-70, -70), (70, 70)], w_mul=1.5)
        elif sid == "5.2":  # Footpath / track (dashed)
            poly([(-68, -68), (-32, -32)])
            poly([(-12, -12), (24, 24)])
            poly([(44, 44), (70, 70)])
        elif sid == "5.4":  # Bridge
            poly([(-68, 28), (68, 28)])
            poly([(-68, -28), (68, -28)])
            poly([(-78, 42), (-68, 28)])
            poly([(78, 42), (68, 28)])
            poly([(-78, -42), (-68, -28)])
            poly([(78, -42), (68, -28)])
        elif sid == "5.8":  # Stone wall
            poly([(-70, 0), (70, 0)])
            circ(-32, 0, 12, fill=True)
            circ(32, 0, 12, fill=True)
        elif sid == "5.9":  # Fence
            poly([(-70, 0), (70, 0)])
            poly([(-35, 22), (-35, -22)])
            poly([(35, 22), (35, -22)])
        elif sid == "5.10":  # Crossing point
            poly([(-68, -22), (-25, 0), (-68, 22)])
            poly([(68, -22), (25, 0), (68, 22)])
        elif sid == "5.11":  # Building
            poly([(-55, -55), (55, -55), (55, 55), (-55, 55)], closed=True, fill=True)
        elif sid == "5.12":  # Paved area
            poly([(-60, -60), (60, -60), (60, 60), (-60, 60)], closed=True)
            poly([(-60, -60), (60, 60)], w_mul=0.7)
            poly([(-60, 60), (60, -60)], w_mul=0.7)
        elif sid == "5.20":  # Monument / statue
            poly([(-50, -62), (50, -62)])
            poly([(0, -62), (0, 58)])
            circ(0, 48, 22, fill=True)
        elif sid == "5.23":  # Building pass-through
            poly([(-60, 58), (60, 58)])
            poly([(-42, 58), (-42, -58)])
            poly([(42, 58), (42, -58)])
        elif sid == "5.24":  # Stairway
            poly([(-65, -65), (-25, -65), (-25, -20), (20, -20), (20, 25), (65, 25), (65, 65)])
        elif sid == "5.25":  # Flowerbed / OOB
            poly([(-62, -62), (62, -62), (62, 62), (-62, 62)], closed=True)
            for d in (-40, 0, 40):
                poly([(-60, d), (d, 60)], w_mul=0.7)
        elif sid == "6.1":  # Special item X
            poly([(-52, -52), (52, 52)])
            poly([(-52, 52), (52, -52)])
        elif sid == "10.1":  # Crossing
            poly([(-65, -65), (65, 65)])
            poly([(-65, 65), (65, -65)])
        elif sid == "10.2":  # Junction
            poly([(-65, -65), (65, 65)])
            poly([(0, 0), (65, -65)])
        elif sid == "11.7":  # Bend
            poly([(-65, -45), (0, 40), (65, -45)])
        elif sid == "11.9":  # Upper part
            poly([(-65, 15), (65, 15)])
            circ(0, 48, 13, fill=True)
        elif sid == "11.10":  # Lower part
            poly([(-65, -15), (65, -15)])
            circ(0, -48, 13, fill=True)
        elif sid == "11.11":  # Top
            poly([(-55, -25), (0, 35), (55, -25)])
            circ(0, 62, 13, fill=True)
        elif sid == "11.12":  # Beneath
            poly([(-65, 45), (65, 45)])
            circ(0, -15, 13, fill=True)
        elif sid == "11.13":  # Foot
            poly([(-55, 35), (0, -35), (55, 35)])
            circ(0, -64, 13, fill=True)
        elif sid == "11.15":  # Between
            poly([(-48, -62), (-48, 62)])
            poly([(48, -62), (48, 62)])
            circ(0, 0, 14, fill=True)
        elif sid == "12.1":  # First aid
            poly([(-18, -58), (18, -58), (18, -18), (58, -18), (58, 18), (18, 18), (18, 58), (-18, 58), (-18, 18), (-58, 18), (-58, -18), (-18, -18)], closed=True)
        elif sid == "12.2":  # Refreshment cup (clean-room analytical 3D oval-rim cup)
            kappa = 4.0 * (math.sqrt(2.0) - 1.0) / 3.0
            rx, ry, y_top = 58.0, 15.0, 52.0
            bot_rx, bot_ry, y_bot = 38.0, 12.0, -56.0
            kx, ky = rx * kappa, ry * kappa
            bkx, bky = bot_rx * kappa, bot_ry * kappa
            shape.draw_bezier(p(rx, y_top), p(rx, y_top + ky), p(kx, y_top + ry), p(0.0, y_top + ry))
            shape.draw_bezier(p(0.0, y_top + ry), p(-kx, y_top + ry), p(-rx, y_top + ky), p(-rx, y_top))
            shape.draw_bezier(p(-rx, y_top), p(-rx, y_top - ky), p(-kx, y_top - ry), p(0.0, y_top - ry))
            shape.draw_bezier(p(0.0, y_top - ry), p(kx, y_top - ry), p(rx, y_top - ky), p(rx, y_top))
            shape.finish(color=color, width=lw, stroke_opacity=opacity, lineJoin=1, closePath=True)
            shape.draw_bezier(p(bot_rx, y_bot), p(bot_rx, y_bot - bky), p(bkx, y_bot - bot_ry), p(0.0, y_bot - bot_ry))
            shape.draw_bezier(p(0.0, y_bot - bot_ry), p(-bkx, y_bot - bot_ry), p(-bot_rx, y_bot - bky), p(-bot_rx, y_bot))
            shape.finish(color=color, width=lw, stroke_opacity=opacity, lineCap=1, closePath=False)
            poly([(rx, y_top), (bot_rx, y_bot)])
            poly([(-rx, y_top), (-bot_rx, y_bot)])
        elif sid == "13.6":  # Map issue point to Start (full 8-col width [-800, 800] with center text gap)
            poly([(-760, -50), (-760, 50)], w_mul=1.15)
            for x0d, x1d in [(-760, -660), (-630, -510), (-480, -360), (-330, -215), (215, 330), (360, 480), (510, 620)]:
                poly([(x0d, 0), (x1d, 0)], w_mul=1.15)
            poly([(555, 70), (625, 0), (555, -70)], w_mul=1.15)
            poly([(700, 70), (760.6, -35), (639.4, -35)], closed=True)
        elif sid == "14.1":  # Taped route to finish (full 8-col width [-800, 800] with center text gap)
            circ(-700, 0, 70)
            for x0d, x1d in [(-625, -510), (-480, -360), (-330, -215), (215, 330), (360, 480), (510, 620)]:
                poly([(x0d, 0), (x1d, 0)], w_mul=1.15)
            poly([(555, 70), (625, 0), (555, -70)], w_mul=1.15)
            circ(700, 0, 70)
            circ(700, 0, 50)
        elif sid == "14.3":  # Navigate to finish, no tapes (full 8-col width [-800, 800] with center text gap)
            circ(-700, 0, 70)
            poly([(-555, 70), (-625, 0), (-555, -70)], w_mul=1.15)
            poly([(555, 70), (625, 0), (555, -70)], w_mul=1.15)
            circ(700, 0, 70)
            circ(700, 0, 50)
        else:
            # Generic fallback circle so unknown codes never crash rendering
            circ(0, 0, 38)
