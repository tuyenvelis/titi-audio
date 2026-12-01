"""Đo thumbnail của các video thắng trong benchmark (data/style/benchmark.json → "videos") — ảnh tải CHỈ ĐỂ ĐO, không dùng lại.

`python -m titi.thumb_bench` → data/style/thumbs/<id>.jpg (git ignore) + data/style/thumb_bench.json:
  từng ảnh: khối chữ (x0,y0,x1,y1 theo % khung), phía chữ, số dòng, chiều cao chữ hoa dòng lớn nhất (% chiều cao khung),
  số cụm tô màu, có huy hiệu FULL / nhãn kênh, loại hình (linh vật, minh họa, ảnh người…);
  phân phối (trung vị, p25, p75) → khóa `derived` mà titi.thumb.settings dùng thay số cứng: bề ngang tờ giấy, số dòng, cỡ chữ tối thiểu.
Đo bằng claude -p đọc ảnh (titi.llm.see, không công cụ).
"""
from __future__ import annotations

import statistics
import urllib.request
from pathlib import Path

from .util import ROOT, log, read_json, write_json

OUT = ROOT / "data" / "style" / "thumb_bench.json"
PROMPT = """Đây là thumbnail YouTube 16:9 của một kênh truyện audio tiếng Việt. Đo bố cục, trả JSON, không giải thích:
{"text_side": "left|right|center", "text_box": [x0, y0, x1, y1], "lines": <số dòng chữ của khối chữ chính (câu móc), không tính nhãn kênh/FULL>,
 "cap_height_pct": <chiều cao chữ HOA của dòng chữ to nhất, % chiều cao ảnh>, "highlight_count": <số cụm chữ có màu khác màu chữ chính>,
 "highlight_words_pct": <% số chữ được tô màu khác>, "has_full_badge": true|false, "has_channel_label": true|false,
 "image_kind": "mascot|cartoon|illustration|photo_person|object|none", "image_box": [x0, y0, x1, y1]}
Tọa độ là % (0–100) theo bề ngang (x) và chiều cao (y) của ảnh. text_box bao trọn khối chữ chính."""


def _pct(xs: list[float], q: float) -> float:
    xs = sorted(xs)
    if not xs:
        return 0.0
    k = (len(xs) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(xs) - 1)
    return round(xs[lo] + (xs[hi] - xs[lo]) * (k - lo), 2)


def dist(xs: list[float]) -> dict:
    xs = [float(x) for x in xs if x is not None]
    return {"n": len(xs), "p25": _pct(xs, 0.25), "median": round(statistics.median(xs), 2) if xs else 0.0, "p75": _pct(xs, 0.75)}


def fetch(vid: str, d: Path) -> Path | None:
    p = d / f"{vid}.jpg"
    if p.exists():
        return p
    for q in ("maxresdefault", "hqdefault"):
        try:
            urllib.request.urlretrieve(f"https://i.ytimg.com/vi/{vid}/{q}.jpg", p)
            return p
        except Exception:  # noqa: BLE001
            continue
    return None


def derive(rows: list[dict]) -> dict:
    """Số đo → thông số dàn trang (không số cứng trong code thumb)."""
    tw = [r["text_box"][2] - r["text_box"][0] for r in rows if r.get("text_box")]
    lines = [r["lines"] for r in rows if r.get("lines")]
    cap = [r["cap_height_pct"] for r in rows if r.get("cap_height_pct")]
    hl = [r["highlight_count"] for r in rows if r.get("highlight_count") is not None]
    return {"text_width_pct": dist(tw), "lines": dist(lines), "cap_height_pct": dist(cap), "highlight_count": dist(hl),
            "full_badge_share": round(sum(bool(r.get("has_full_badge")) for r in rows) / max(1, len(rows)), 2),
            "image_kinds": {k: sum(r.get("image_kind") == k for r in rows) for k in {r.get("image_kind") for r in rows}}}


def run(cfg) -> dict:
    from .llm import extract_json, see
    bench = read_json(ROOT / "data" / "style" / "benchmark.json", default={}) or {}
    vids = bench.get("videos") or []
    d = ROOT / "data" / "style" / "thumbs"
    d.mkdir(parents=True, exist_ok=True)
    old = {r["id"]: r for r in (read_json(OUT, default={}) or {}).get("rows", [])}
    rows = []
    for v in vids:
        if v["id"] in old:
            rows.append(old[v["id"]])
            continue
        p = fetch(v["id"], d)
        if not p:
            log(f"  ⚠ không tải được thumbnail {v['id']}")
            continue
        try:
            j = extract_json(see(cfg, PROMPT, [p], model="sonnet")) or {}
        except Exception as e:  # noqa: BLE001
            log(f"  ⚠ không đo được {v['id']}: {str(e)[:100]}")
            continue
        rows.append({"id": v["id"], "channel": v.get("channel"), "genre": v.get("genre"), **j})
        log(f"  {v.get('channel')}: {j.get('lines')} dòng, chữ cao {j.get('cap_height_pct')}%, khối chữ {j.get('text_box')}")
    out = {"source": "data/style/benchmark.json", "method": "claude -p đọc ảnh thumbnail (sonnet), tọa độ % khung", "rows": rows,
           "derived": derive(rows)}
    write_json(OUT, out)
    return out


if __name__ == "__main__":
    from .config import load
    r = run(load())
    print(r["derived"])
