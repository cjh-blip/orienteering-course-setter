"""
Compose a high-resolution side-by-side comparison PNG (Left = reference/expert map,
Right = candidate/new event sheet) with bilingual title and per-column sub-headers.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def load_font(size: int) -> ImageFont.ImageFont:
    candidates = [
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
        "/System/Library/Fonts/PingFang.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for fp in candidates:
        if Path(fp).exists():
            try:
                return ImageFont.truetype(fp, size=size)
            except OSError:
                pass
    return ImageFont.load_default()


def compose_comparison(
    left_path: Path,
    right_path: Path,
    out_path: Path,
    title: str,
    left_label: str,
    right_label: str,
    target_h: int = 1480,
) -> tuple[int, int]:
    font_title = load_font(34)
    font_sub = load_font(22)
    pad = 24
    header_h = 112
    col_header_h = 46

    im_l = Image.open(left_path).convert("RGB")
    im_r = Image.open(right_path).convert("RGB")
    lw = max(1, int(round(im_l.width * (target_h / im_l.height))))
    rw = max(1, int(round(im_r.width * (target_h / im_r.height))))
    im_l = im_l.resize((lw, target_h), Image.Resampling.LANCZOS)
    im_r = im_r.resize((rw, target_h), Image.Resampling.LANCZOS)

    total_w = pad * 3 + lw + rw
    total_h = header_h + col_header_h + target_h + pad
    canvas = Image.new("RGB", (total_w, total_h), (245, 246, 248))
    draw = ImageDraw.Draw(canvas)

    draw.rectangle([0, 0, total_w, 72], fill=(24, 28, 42))
    draw.text((pad, 16), title, font=font_title, fill=(255, 255, 255))

    y_sub = 80
    draw.rectangle([pad, y_sub, pad + lw, y_sub + col_header_h], fill=(55, 65, 81))
    draw.text((pad + 14, y_sub + 9), left_label, font=font_sub, fill=(255, 255, 255))

    rx0 = pad * 2 + lw
    draw.rectangle([rx0, y_sub, rx0 + rw, y_sub + col_header_h], fill=(91, 33, 182))
    draw.text((rx0 + 14, y_sub + 9), right_label, font=font_sub, fill=(255, 255, 255))

    y_img = y_sub + col_header_h + 16
    canvas.paste(im_l, (pad, y_img))
    canvas.paste(im_r, (rx0, y_img))

    draw.rectangle([pad - 1, y_img - 1, pad + lw, y_img + target_h], outline=(180, 185, 195), width=2)
    draw.rectangle([rx0 - 1, y_img - 1, rx0 + rw, y_img + target_h], outline=(180, 185, 195), width=2)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, optimize=True)
    return total_w, total_h


def main() -> None:
    ap = argparse.ArgumentParser(description="Create side-by-side comparison PNG between reference and generated course sheets")
    ap.add_argument("--left", required=True, type=Path, help="Left reference/expert map image")
    ap.add_argument("--right", required=True, type=Path, help="Right candidate/generated map image")
    ap.add_argument("--out", required=True, type=Path, help="Output comparison PNG")
    ap.add_argument("--title", default="Orienteering Course Comparison", help="Top banner title")
    ap.add_argument("--left-label", default="Reference / Expert Original", help="Left column sub-header")
    ap.add_argument("--right-label", default="Generated Course Sheet", help="Right column sub-header")
    ap.add_argument("--target-h", type=int, default=1480, help="Normalized image height in pixels (default 1480)")
    args = ap.parse_args()

    w, h = compose_comparison(args.left, args.right, args.out, args.title, args.left_label, args.right_label, args.target_h)
    print(f"Saved comparison ({w}x{h}) -> {args.out}")


if __name__ == "__main__":
    main()
