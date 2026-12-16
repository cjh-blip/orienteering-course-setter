"""
Render zoomed overlapping fine-grid inspection tiles from `base_clean.pdf` so
course setters can verify exact ground features at sub-5m precision before picking
control coordinates.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

import fitz

MM_TO_PT = 72.0 / 25.4


def default_grid_step_m(scale: int) -> float:
    if scale <= 5000:
        return 20.0
    if scale <= 12000:
        return 50.0
    return 100.0


def render_tiles(
    base_pdf: Path,
    width_m: float,
    height_m: float,
    out_dir: Path,
    scale: int = 10000,
    cols: int = 3,
    rows: int = 2,
    grid_step_m: float | None = None,
    overlap_m: float | None = None,
    dpi: int = 200,
) -> list[dict[str, Any]]:
    out_dir.mkdir(parents=True, exist_ok=True)
    step = float(grid_step_m or default_grid_step_m(scale))
    overlap = float(overlap_m if overlap_m is not None else max(step * 2.0, 40.0))

    doc = fitz.open(base_pdf)
    page = doc[0]
    w_pt, h_pt = page.rect.width, page.rect.height
    m_to_pt_x = w_pt / width_m
    m_to_pt_y = h_pt / height_m

    cw = width_m / max(1, cols)
    ch = height_m / max(1, rows)
    index: list[dict[str, Any]] = []

    for r in range(rows):
        for c in range(cols):
            x0 = max(0.0, math.floor((c * cw - overlap * 0.5) / step) * step)
            x1 = min(width_m, math.ceil(((c + 1) * cw + overlap * 0.5) / step) * step)
            y0 = max(0.0, math.floor((r * ch - overlap * 0.5) / step) * step)
            y1 = min(height_m, math.ceil(((r + 1) * ch + overlap * 0.5) / step) * step)

            clip = fitz.Rect(x0 * m_to_pt_x, y0 * m_to_pt_y, x1 * m_to_pt_x, y1 * m_to_pt_y)
            if clip.width <= 1.0 or clip.height <= 1.0:
                continue

            tile_w_m = x1 - x0
            tile_h_m = y1 - y0
            # Render onto a crisp letterbox-free PDF page scaled up for legible coordinate labels
            out_w_pt = max(900.0, tile_w_m * 1.2)
            out_h_pt = out_w_pt * (tile_h_m / tile_w_m)
            t_doc = fitz.open()
            t_page = t_doc.new_page(width=out_w_pt, height=out_h_pt)
            t_page.show_pdf_page(t_page.rect, doc, 0, clip=clip)

            sx = out_w_pt / tile_w_m
            sy = out_h_pt / tile_h_m
            shape = t_page.new_shape()
            major = step * 5.0

            gx = math.ceil(x0 / step) * step
            while gx <= x1 + 1e-6:
                xp = (gx - x0) * sx
                is_maj = abs((gx / major) - round(gx / major)) < 1e-4
                shape.draw_line(fitz.Point(xp, 0), fitz.Point(xp, out_h_pt))
                shape.finish(
                    color=(0.0, 0.30, 0.78) if is_maj else (0.15, 0.55, 0.88),
                    width=0.95 if is_maj else 0.40,
                    stroke_opacity=0.65 if is_maj else 0.45,
                    closePath=False,
                )
                lbl = f"{int(round(gx))}"
                t_page.insert_text(fitz.Point(xp + 2.5, 11.5), lbl, fontname="hebo" if is_maj else "helv", fontsize=8.5 if is_maj else 7.5, color=(0.0, 0.22, 0.62))
                gx += step

            gy = math.ceil(y0 / step) * step
            while gy <= y1 + 1e-6:
                yp = (gy - y0) * sy
                is_maj = abs((gy / major) - round(gy / major)) < 1e-4
                shape.draw_line(fitz.Point(0, yp), fitz.Point(out_w_pt, yp))
                shape.finish(
                    color=(0.0, 0.30, 0.78) if is_maj else (0.15, 0.55, 0.88),
                    width=0.95 if is_maj else 0.40,
                    stroke_opacity=0.65 if is_maj else 0.45,
                    closePath=False,
                )
                lbl = f"{int(round(gy))}"
                t_page.insert_text(fitz.Point(3.0, yp + 9.5), lbl, fontname="hebo" if is_maj else "helv", fontsize=8.5 if is_maj else 7.5, color=(0.0, 0.22, 0.62))
                gy += step

            shape.commit(overlay=True)
            fname = f"tile_r{r}_c{c}_x{int(round(x0))}-{int(round(x1))}_y{int(round(y0))}-{int(round(y1))}.png"
            out_png = out_dir / fname
            scale_dpi = max(72, int(round(dpi * 72.0 / 72.0)))
            t_page.get_pixmap(matrix=fitz.Matrix(scale_dpi / 144.0, scale_dpi / 144.0), alpha=False).save(out_png)
            t_doc.close()

            index.append({
                "row": r,
                "col": c,
                "file": fname,
                "x0_m": round(x0, 1),
                "x1_m": round(x1, 1),
                "y0_nw_m": round(y0, 1),
                "y1_nw_m": round(y1, 1),
                "grid_step_m": step,
            })

    doc.close()
    (out_dir / "tiles_index.json").write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    return index


def main() -> None:
    ap = argparse.ArgumentParser(description="Slice base_clean.pdf into zoomed fine-grid tiles for high-precision control picking")
    ap.add_argument("--base-pdf", required=True, type=Path, help="Input clean base PDF")
    ap.add_argument("--width-m", type=float, default=None, help="Map ground width in meters (or read via --features)")
    ap.add_argument("--height-m", type=float, default=None, help="Map ground height in meters (or read via --features)")
    ap.add_argument("--features", type=Path, default=None, help="Optional features.json to read width_m, height_m, scale")
    ap.add_argument("--scale", type=int, default=None, help="Map scale denominator (e.g. 4000, 10000, 15000)")
    ap.add_argument("--cols", type=int, default=3)
    ap.add_argument("--rows", type=int, default=2)
    ap.add_argument("--grid-step", type=float, default=None, help="Grid line spacing in meters (default: 20/50/100 by scale)")
    ap.add_argument("--overlap-m", type=float, default=None, help="Tile overlap padding in meters")
    ap.add_argument("--dpi", type=int, default=200)
    ap.add_argument("--out-dir", required=True, type=Path)
    args = ap.parse_args()

    w_m, h_m, scale = args.width_m, args.height_m, args.scale
    if args.features and args.features.exists():
        meta = json.loads(args.features.read_text(encoding="utf-8"))
        w_m = w_m or float(meta["width_m"])
        h_m = h_m or float(meta["height_m"])
        scale = scale or int(meta.get("scale", 10000))
    if not w_m or not h_m:
        raise SystemExit("Must pass --width-m and --height-m, or --features <features.json>")
    scale = scale or 10000

    tiles = render_tiles(
        args.base_pdf, w_m, h_m, args.out_dir, scale=scale, cols=args.cols, rows=args.rows,
        grid_step_m=args.grid_step, overlap_m=args.overlap_m, dpi=args.dpi,
    )
    print(f"Rendered {len(tiles)} zoomed grid tiles (step={args.grid_step or default_grid_step_m(scale):.0f}m) -> {args.out_dir}")


if __name__ == "__main__":
    main()
