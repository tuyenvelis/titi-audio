"""Ảnh so sánh thumbnail ở cỡ 320×180 (như lưới đề xuất YouTube): thumbnail của truyện (A/B/C) + thumbnail đối thủ đã khảo sát.

    python tools/thumb_compare.py <thư mục truyện> <thư mục ảnh đối thủ> <ảnh ra>
Ảnh đối thủ (.jpg) chỉ để so sánh nội bộ, không dùng lại trong sản phẩm. rivals.json (nếu có) cho tên kênh.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FONT = ROOT / "titi/art/fonts/BeVietnamPro-SemiBold.ttf"


def main(story: Path, rivals: Path, out: Path) -> Path:
    tw, th, pad, cap = 320, 180, 16, 26
    ours = [(f"Ti Ti · {r['variant']} {r['kind']}", story / "upload" / r["file"])
            for r in json.loads((story / "upload" / "thumbnails.json").read_text(encoding="utf-8"))]
    meta = json.loads((rivals / "rivals.json").read_text(encoding="utf-8")) if (rivals / "rivals.json").exists() else []
    theirs = [(m["channel"], rivals / m["file"]) for m in meta] or [(p.stem, p) for p in sorted(rivals.glob("*.jpg")) if not p.stem.startswith("_")]
    rows = [ours, theirs[:3], theirs[3:6]]
    cols = max(len(r) for r in rows)
    W = pad + cols * (tw + pad)
    H = 56 + len(rows) * (th + cap + pad) + pad
    S = Image.new("RGB", (W, H), (238, 238, 238))
    d = ImageDraw.Draw(S)
    f = ImageFont.truetype(str(FONT), 15)
    d.text((pad, 16), "Hàng 1: Ti Ti Audio (3 phương án A/B/C) · Hàng 2–3: đối thủ đã khảo sát — tất cả ở cỡ 320×180", font=ImageFont.truetype(str(FONT), 18), fill=(30, 30, 30))
    y = 56
    for row in rows:
        for i, (name, p) in enumerate(row):
            x = pad + i * (tw + pad)
            S.paste(Image.open(p).convert("RGB").resize((tw, th), Image.LANCZOS), (x, y))
            d.text((x, y + th + 4), name, font=f, fill=(40, 40, 40))
        y += th + cap + pad
    S.save(out)
    return out


if __name__ == "__main__":
    print(main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])))
