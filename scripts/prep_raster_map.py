"""
Prepare scanned or published competition raster orienteering maps for Stage 1:
  - Apply exterior white masks (rects + polygons) outside terrain boundaries
  - Crop map canvas to active play area
  - Strip existing IOF 700-series magenta/purple overprint via conservative Telea
    inpainting (optional --strip-overprint, requires opencv-python + numpy)
  - Calibrate true meters from measured north-line / grid pixels (--px-per-mm or
    --north-line-px + --north-line-mm) instead of guessing embedded image DPI
  - Emit `inpainted_patches.json` for large erased patches (e.g. old 709 OOBs)
  - Optionally chain `parse_map.py` directly (--run-parse)
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw


def strip_purple_overprint(rgb, conservative_orange: bool = True):
    """Detect and Telea-inpaint CMYK IOF 700-series magenta/purple overprint."""
    try:
        import cv2
        import numpy as np
    except ImportError as exc:
        raise SystemExit(
            "--strip-overprint requires opencv-python and numpy (`pip install opencv-python numpy`)."
        ) from exc

    r = rgb[:, :, 0].astype(np.int16)
    g = rgb[:, :, 1].astype(np.int16)
    b = rgb[:, :, 2].astype(np.int16)

    min_rb = np.minimum(r, b)
    # 1. Over white / pale-yellow / light-green
    m_white = (r > 95) & (b > 95) & ((min_rb - g) > 26) & (np.abs(r - b) < 95)

    # 2. Saturated magenta over yellow / orange roads (501) / brown contours (101)
    if conservative_orange:
        m_yellow = (r > 130) & ((r - g) > 52) & (b >= 78) & ((g - b) < 18) & ((r - b) < 125)
    else:
        m_yellow = (r > 135) & ((r - g) > 58) & ((g - b) < 22) & (b > 55) & (b < 165)

    # 3. Over cyan water (301)
    m_cyan = (b > 125) & ((b - g) > 48) & (g < 125) & (r < 90) & (r > 25)

    # 4. Over dark green forest (410)
    m_dark_violet = (b > 88) & (r > 82) & ((min_rb - g) > 28) & (np.abs(r - b) < 48) & (g < 75)

    yc_raw = (m_yellow | m_cyan | m_dark_violet).astype(np.uint8)
    n_yc, lbl_yc, st_yc, _ = cv2.connectedComponentsWithStats(yc_raw, connectivity=8)
    yc_clean = np.zeros_like(m_white, dtype=bool)
    for lbl in range(1, n_yc):
        if int(st_yc[lbl, cv2.CC_STAT_AREA]) >= 4:
            yc_clean |= lbl_yc == lbl

    core = m_white | yc_clean

    fringe_cand = (
        ((min_rb - g) > 16)
        | (((r - g) > 45) & (b >= 72) & ((g - b) < 22) & ((r - b) < 130))
        | ((b > 125) & ((b - g) > 42) & (g < 135) & (r < 90))
    )
    k3 = np.ones((3, 3), np.uint8)
    nbr = cv2.dilate(core.astype(np.uint8), k3, iterations=1) > 0
    grown = (core | (nbr & fringe_cand)).astype(np.uint8) * 255

    k3_ell = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    purple_mask = cv2.dilate(grown, k3_ell, iterations=1)

    k5_ell = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    halo_zone = cv2.dilate(core.astype(np.uint8) * 255, k5_ell, iterations=1) > 0

    min_rgb = np.minimum(np.minimum(r, g), b)
    is_halo_color = (min_rgb > 218) | ((b > 195) & (g > 185) & (r > 145) & ((b - r) < 100))
    num_lbls, labels, stats, _ = cv2.connectedComponentsWithStats(is_halo_color.astype(np.uint8), connectivity=8)
    bounded_halo = np.zeros_like(is_halo_color, dtype=bool)
    for lbl in range(1, num_lbls):
        area = int(stats[lbl, cv2.CC_STAT_AREA])
        if 4 <= area < 450:
            bounded_halo |= labels == lbl

    halo_mask_raw = (bounded_halo & halo_zone).astype(np.uint8) * 255
    halo_mask = cv2.dilate(halo_mask_raw, k3_ell, iterations=1)

    inpaint_mask = cv2.bitwise_or(purple_mask, halo_mask)
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    cleaned_bgr = cv2.inpaint(bgr, inpaint_mask, inpaintRadius=2, flags=cv2.INPAINT_TELEA)
    cleaned_rgb = cv2.cvtColor(cleaned_bgr, cv2.COLOR_BGR2RGB)
    pct = 100.0 * float((inpaint_mask > 0).sum()) / float(inpaint_mask.size)
    return cleaned_rgb, inpaint_mask, pct


def extract_inpainted_patches(inpaint_mask, px_per_m: float, min_area_px: int = 2500) -> list[dict[str, Any]]:
    import cv2
    import numpy as np

    # Close sparse hatch lines (like stripped 709 diagonal hatching) into coherent blind-spot zones
    k_close = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17))
    closed = cv2.morphologyEx(inpaint_mask, cv2.MORPH_CLOSE, k_close)
    num_lbls, labels, stats, _ = cv2.connectedComponentsWithStats(closed, connectivity=8)
    patches: list[dict[str, Any]] = []
    for lbl in range(1, num_lbls):
        area_px = int(stats[lbl, cv2.CC_STAT_AREA])
        if area_px < min_area_px:
            continue
        x = int(stats[lbl, cv2.CC_STAT_LEFT])
        y = int(stats[lbl, cv2.CC_STAT_TOP])
        w = int(stats[lbl, cv2.CC_STAT_WIDTH])
        h = int(stats[lbl, cv2.CC_STAT_HEIGHT])
        comp = ((labels == lbl).astype(np.uint8)) * 255
        contours, _ = cv2.findContours(comp, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        poly_nw: list[list[float]] = []
        if contours:
            largest = max(contours, key=cv2.contourArea)
            hull = cv2.convexHull(largest)
            poly_nw = [
                [round(float(pt[0][0]) / px_per_m, 1), round(float(pt[0][1]) / px_per_m, 1)]
                for pt in hull
            ]
        patches.append({
            "id": f"patch_{len(patches) + 1}",
            "area_px": area_px,
            "area_m2": round(area_px / (px_per_m * px_per_m), 1),
            "bbox_nw": [
                round(x / px_per_m, 1),
                round(y / px_per_m, 1),
                round((x + w) / px_per_m, 1),
                round((y + h) / px_per_m, 1),
            ],
            "poly_nw": poly_nw,
        })
    return patches


def parse_crop_box(spec: str) -> tuple[int, int, int, int]:
    parts = [int(float(p.strip())) for p in spec.split(",")]
    if len(parts) != 4:
        raise SystemExit(f"Invalid --crop {spec!r}; expected x0,y0,x1,y1")
    return parts[0], parts[1], parts[2], parts[3]


def main() -> None:
    ap = argparse.ArgumentParser(description="Calibrate, mask, and optionally strip overprint from raster orienteering maps")
    ap.add_argument("--input", required=True, type=Path, help="Input raster image (.png, .jpg)")
    ap.add_argument("--out-dir", required=True, type=Path, help="Output directory")
    ap.add_argument("--scale", required=True, type=int, help="Map scale denominator (e.g. 4000, 10000, 15000)")
    ap.add_argument("--px-per-mm", type=float, default=None, help="Measured image pixels per map millimeter")
    ap.add_argument("--north-line-px", type=float, default=None, help="Measured distance between north lines in pixels")
    ap.add_argument("--north-line-mm", type=float, default=None, help="Ground-paper spacing of north lines in map mm (e.g. 30.0)")
    ap.add_argument("--crop", type=str, default=None, help="Optional crop box x0,y0,x1,y1 in original image pixels")
    ap.add_argument("--mask-json", type=Path, default=None, help="Optional JSON with white_rects_orig / white_polys_orig")
    ap.add_argument("--strip-overprint", action="store_true", help="Strip purple 700-series overprint via Telea inpainting (requires cv2+numpy)")
    ap.add_argument("--no-conservative-orange", action="store_true", help="Allow stronger magenta stripping over orange/yellow")
    ap.add_argument("--run-parse", action="store_true", help="Run sibling parse_map.py on prepared map")
    ap.add_argument("--emit-tiles", action="store_true", help="When used with --run-parse, also emit zoomed tiles")
    args = ap.parse_args()

    if args.px_per_mm:
        px_per_mm = float(args.px_per_mm)
    elif args.north_line_px and args.north_line_mm:
        px_per_mm = float(args.north_line_px) / float(args.north_line_mm)
    else:
        raise SystemExit("Must provide either --px-per-mm or both --north-line-px and --north-line-mm")

    args.out_dir.mkdir(parents=True, exist_ok=True)
    im = Image.open(args.input).convert("RGB")
    if args.mask_json and args.mask_json.exists():
        masks = json.loads(args.mask_json.read_text(encoding="utf-8"))
        draw = ImageDraw.Draw(im)
        for rx0, ry0, rx1, ry1 in masks.get("white_rects_orig", []):
            draw.rectangle([rx0, ry0, rx1, ry1], fill=(255, 255, 255))
        for poly in masks.get("white_polys_orig", []):
            draw.polygon([(int(p[0]), int(p[1])) for p in poly], fill=(255, 255, 255))

    if args.crop:
        x0, y0, x1, y1 = parse_crop_box(args.crop)
        im = im.crop((x0, y0, x1, y1))

    cropped_path = args.out_dir / "base_orig_cropped.png"
    im.save(cropped_path)

    w_px, h_px = im.size
    px_per_m = px_per_mm * (1000.0 / float(args.scale))
    width_m = round(w_px / px_per_m, 1)
    height_m = round(h_px / px_per_m, 1)

    target_for_parse = cropped_path
    stripped_pct = 0.0
    patches: list[dict[str, Any]] = []
    patches_path = args.out_dir / "inpainted_patches.json"

    if args.strip_overprint:
        import numpy as np

        arr = np.array(im)
        stripped_rgb, mask_arr, stripped_pct = strip_purple_overprint(
            arr, conservative_orange=not args.no_conservative_orange
        )
        stripped_path = args.out_dir / "base_stripped.png"
        Image.fromarray(stripped_rgb).save(stripped_path)
        target_for_parse = stripped_path

        # Visual red overlay QA preview
        preview = arr.copy()
        red_hit = mask_arr > 0
        preview[red_hit, 0] = 255
        preview[red_hit, 1] = (preview[red_hit, 1] * 0.25).astype(np.uint8)
        preview[red_hit, 2] = (preview[red_hit, 2] * 0.25).astype(np.uint8)
        Image.fromarray(preview).save(args.out_dir / "inpaint_mask_preview.png")

        patches = extract_inpainted_patches(mask_arr, px_per_m)
        patches_path.write_text(json.dumps(patches, ensure_ascii=False, indent=2), encoding="utf-8")

    meta = {
        "source": str(args.input),
        "scale": args.scale,
        "px_per_mm": round(px_per_mm, 4),
        "px_per_m": round(px_per_m, 4),
        "width_px": w_px,
        "height_px": h_px,
        "width_m": width_m,
        "height_m": height_m,
        "purple_stripped_pct": round(stripped_pct, 3),
        "inpainted_patch_count": len(patches),
        "prepared_image": str(target_for_parse),
    }
    (args.out_dir / "prep_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    if args.run_parse:
        parse_py = Path(__file__).resolve().parent / "parse_map.py"
        parsed_dir = args.out_dir / "parsed"
        cmd = [
            sys.executable,
            str(parse_py),
            "--input", str(target_for_parse),
            "--out-dir", str(parsed_dir),
            "--scale", str(args.scale),
            "--width-m", str(width_m),
            "--height-m", str(height_m),
        ]
        if patches_path.exists():
            cmd.extend(["--inpainted-patches", str(patches_path)])
        if args.emit_tiles:
            cmd.append("--emit-tiles")
        res = subprocess.run(cmd, check=False)
        if res.returncode != 0:
            raise SystemExit(res.returncode)

    print(f"Prepared raster map {w_px}x{h_px} px => {width_m}x{height_m} m (stripped {stripped_pct:.2f}%, patches={len(patches)}) -> {args.out_dir}")


if __name__ == "__main__":
    main()
