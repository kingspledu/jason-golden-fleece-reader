import json
import os
import sys
from pathlib import Path
from PIL import Image


def is_white_row(px, y, x0, x1, thresh=240):
    step = max(1, (x1 - x0) // 120)
    white = sum(1 for x in range(x0, x1, step) if all(c >= thresh for c in px[x, y][:3]))
    total = len(range(x0, x1, step))
    return (white / max(1, total)) > 0.90


def is_white_col(px, x, y0, y1, thresh=240):
    step = max(1, (y1 - y0) // 120)
    white = sum(1 for y in range(y0, y1, step) if all(c >= thresh for c in px[x, y][:3]))
    total = len(range(y0, y1, step))
    return (white / max(1, total)) > 0.90


def trim_white_edges(im, inset=3):
    w, h = im.size
    px = im.load()
    x0, y0, x1, y1 = 0, 0, w, h
    while x0 < x1 - 10 and is_white_col(px, x0, y0, y1):
        x0 += 1
    while x1 > x0 + 10 and is_white_col(px, x1 - 1, y0, y1):
        x1 -= 1
    while y0 < y1 - 10 and is_white_row(px, y0, x0, x1):
        y0 += 1
    while y1 > y0 + 10 and is_white_row(px, y1 - 1, x0, x1):
        y1 -= 1
    return im.crop((min(x0 + inset, x1 - 1), min(y0 + inset, y1 - 1), max(x1 - inset, x0 + 1), max(y1 - inset, y0 + 1)))


def split_2x2_right_margin(im):
    w, h = im.size
    px = im.load()
    # Auto-scan and remove right ~14% pure white watermark margin strip
    gx1 = int(w * 0.91)
    while gx1 > int(w * 0.65) and is_white_col(px, gx1 - 1, int(h * 0.08), int(h * 0.92)):
        gx1 -= 1
    gx0 = 0
    while gx0 < int(w * 0.15) and is_white_col(px, gx0, int(h * 0.08), int(h * 0.92)):
        gx0 += 1
    gy0 = 0
    while gy0 < int(h * 0.15) and is_white_row(px, gy0, gx0, gx1):
        gy0 += 1
    gy1 = h
    while gy1 > int(h * 0.85) and is_white_row(px, gy1 - 1, gx0, gx1):
        gy1 -= 1

    grid = im.crop((gx0, gy0, gx1, gy1))
    gw, gh = grid.size
    gpx = grid.load()
    vx = [x for x in range(int(gw * 0.43), int(gw * 0.57)) if is_white_col(gpx, x, 5, gh - 5)]
    hy = [y for y in range(int(gh * 0.43), int(gh * 0.57)) if is_white_row(gpx, y, 5, gw - 5)]
    sx = (vx[0] + vx[-1]) // 2 if vx else gw // 2
    sy = (hy[0] + hy[-1]) // 2 if hy else gh // 2

    boxes = [(0, 0, sx, sy), (sx, 0, gw, sy), (0, sy, sx, gh), (sx, sy, gw, gh)]
    return [trim_white_edges(grid.crop(b), inset=3) for b in boxes]


def main():
    root = Path(__file__).resolve().parent.parent
    raw_dir = root / "raw_sheets"
    out_dir = root / "illustrations"
    manifest_path = root / "data" / "illustrations_manifest.js"
    out_dir.mkdir(parents=True, exist_ok=True)

    generated = {}
    if raw_dir.exists():
        for sheet_file in sorted(raw_dir.glob("sheet_*.png")):
            # sheet_01.png -> s001..s004
            stem = sheet_file.stem  # sheet_01
            num = int(stem.split("_")[1])
            base_idx = (num - 1) * 4 + 1
            im = Image.open(sheet_file).convert("RGB")
            panels = split_2x2_right_margin(im)
            for i, panel in enumerate(panels):
                sid = f"s{base_idx + i:03d}"
                out_file = out_dir / f"{sid}.png"
                panel.save(out_file, "PNG", optimize=True)
                generated[sid] = True
            print(f"[CROPPED] {sheet_file.name} -> s{base_idx:03d}..s{base_idx+3:03d} ({panels[0].size})")

    # Also include any existing sNNN.png in illustrations/
    for f in sorted(out_dir.glob("s*.png")):
        generated[f.stem] = True

    manifest_js = "window.GENERATED_SCENES = " + json.dumps(dict(sorted(generated.items())), indent=2) + ";\n"
    manifest_path.write_text(manifest_js, encoding="utf-8")
    print(f"[MANIFEST] Updated {manifest_path} with {len(generated)} scenes.")


if __name__ == "__main__":
    main()
