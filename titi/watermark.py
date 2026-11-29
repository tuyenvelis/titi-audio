"""Chữ "Ti Ti Audio" trôi chậm chống reup: quỹ đạo tính sẵn ở đây (xác định theo id truyện), template chỉ tween giữa các mốc.

- Đường đi: chuỗi điểm trong vùng an toàn, mỗi đoạn 4–8 s, tốc độ 20–40 px/s, nối bằng tween "sine.inOut" (đường thẳng, nhịp mềm).
- "Thở": opacity 0,14–0,24, xoay ±3°, scale 0,95–1,05 theo chu kỳ dài (sin, chu kỳ 37/53/41 s) — tính tại từng mốc.
- Né nội dung: khi thẻ nhân vật / thẻ mốc thời gian đang hiện, đoạn đường đi không cắt vùng của thẻ (nới thêm margin + nửa cỡ chữ).
- Video ngang: không xuống dưới y 980 (thanh tua YouTube); Shorts 9:16: chỉ trong x 60–940, y 250–1440.
- 2–3 lần mỗi video hiện kèm "Số N" vài giây.
Mốc là giây TUYỆT ĐỐI trên video; `for_window` cắt ra đoạn của từng cảnh (đổi sang giây tương đối, nội suy điểm biên đúng easing).
"""
from __future__ import annotations

import math
import random

from .config import Config

DEFAULT = {
    "enabled": True, "text": "Ti Ti Audio", "speed": [20, 40], "seg_s": [4.0, 8.0], "opacity": [0.14, 0.24], "rot_deg": 3.0,
    "scale": [0.95, 1.05], "blend": "soft-light", "font_px": 46, "num_times": [2, 3], "num_hold_s": 4.0, "margin": 28,
    "size": {"ngang": [330, 120], "doc": [300, 115]},          # khung bao chữ (kể cả dòng "Số N") — để né
    "safe": {"ngang": [70, 1850, 70, 980], "doc": [60, 940, 250, 1440]},   # x0, x1, y0, y1 cho TÂM chữ được nới theo size
    # vùng thẻ (x0, x1, y0, y1) theo layout render/templates/scene.html, đo bằng render/qa/frames.cjs (kể cả đoạn trượt vào):
    #   ngang: .card x 96–~730 (tên dài tới ~1000) y 812–970; .tcard span y 120–241 (+18 lúc trượt), giữa x 960;
    #   dọc:   .card x 30–~700 y 300–458; .tcard span y 420–541, giữa x 540.
    "avoid": {
        "ngang": {"card": [90, 1040, 795, 985], "tcard": [560, 1360, 100, 265]},
        "doc": {"card": [20, 820, 285, 470], "tcard": [80, 1000, 405, 565]},
    },
    "tcard_char_px": 38,   # bề ngang ước lượng mỗi ký tự của thẻ mốc thời gian (Playfair 64px) — nới vùng né cho chữ dài
}


def settings(cfg: Config) -> dict:
    d = {**DEFAULT, **((cfg.pipeline.get("visual") or {}).get("watermark") or {})}
    for k in ("size", "safe", "avoid"):
        d[k] = {**DEFAULT[k], **(d.get(k) or {})}
    return d


def ease(u: float) -> float:
    """GSAP sine.inOut."""
    return -(math.cos(math.pi * u) - 1) / 2


def breath(t: float, W: dict) -> dict:
    o0, o1 = W["opacity"]
    s0, s1 = W["scale"]
    return {"op": round((o0 + o1) / 2 + (o1 - o0) / 2 * math.sin(2 * math.pi * t / 37.0), 3),
            "rot": round(W["rot_deg"] * math.sin(2 * math.pi * t / 53.0 + 1.3), 2),
            "sc": round((s0 + s1) / 2 + (s1 - s0) / 2 * math.sin(2 * math.pi * t / 41.0 + 0.7), 3)}


def _boxes_at(busy: list[dict], t0: float, t1: float) -> list[tuple]:
    return [b["box"] for b in busy if b["start"] < t1 and b["end"] > t0]


def _seg_hits(p: tuple, q: tuple, boxes: list[tuple], pad: tuple) -> bool:
    hx, hy = pad
    for k in range(11):
        u = k / 10
        x, y = p[0] + (q[0] - p[0]) * u, p[1] + (q[1] - p[1]) * u
        for x0, x1, y0, y1 in boxes:
            if x0 - hx < x < x1 + hx and y0 - hy < y < y1 + hy:
                return True
    return False


def trajectory(W: dict, fmt: str, duration: float, busy: list[dict], seed: str) -> dict:
    """Quỹ đạo cả video: {points: [{at,x,y,op,rot,sc}], nums: [{at,hold}]}. busy = [{start,end,box}] vùng thẻ theo thời gian."""
    rng = random.Random(seed)
    sw, sh = W["size"][fmt]
    m = W["margin"]
    x0, x1, y0, y1 = W["safe"][fmt]
    lo = (x0 + sw / 2, x1 - sw / 2, y0 + sh / 2, y1 - sh / 2)       # vùng cho TÂM chữ
    pad = (sw / 2 + m, sh / 2 + m)

    def free_point(boxes):
        for _ in range(200):
            q = (rng.uniform(lo[0], lo[1]), rng.uniform(lo[2], lo[3]))
            if not _seg_hits(q, q, boxes, pad):
                return q
        return ((lo[0] + lo[1]) / 2, lo[2])

    t = 0.0
    p = free_point(_boxes_at(busy, 0, 2 * W["seg_s"][1]))
    pts = [{"at": 0.0, "x": round(p[0], 1), "y": round(p[1], 1), **breath(0.0, W)}]
    while t < duration:
        dt = rng.uniform(*W["seg_s"])
        t1 = min(duration, t + dt)
        boxes = _boxes_at(busy, t, t1 + W["seg_s"][1])   # nhìn trước: điểm cuối không nằm trong thẻ sắp hiện
        q = None
        for _ in range(120):
            ang = rng.uniform(0, 2 * math.pi)
            dist = rng.uniform(*W["speed"]) * (t1 - t)
            c = (p[0] + dist * math.cos(ang), p[1] + dist * math.sin(ang))
            if lo[0] <= c[0] <= lo[1] and lo[2] <= c[1] <= lo[3] and not _seg_hits(p, c, boxes, pad):
                q = c
                break
        if q is None:   # bị kẹt (thẻ chắn): nhảy chậm tới điểm trống gần nhất có thể, chấp nhận nhanh hơn một chút
            q = free_point(boxes)
            if _seg_hits(p, q, boxes, pad):
                q = p if not _seg_hits(p, p, boxes, pad) else q
        pts.append({"at": round(t1, 3), "x": round(q[0], 1), "y": round(q[1], 1), **breath(t1, W)})
        p, t = q, t1
    k = rng.randint(*W["num_times"])
    hold = W["num_hold_s"]
    nums = [{"at": round(duration * (i + 0.5) / k + rng.uniform(-0.08, 0.08) * duration / k, 2), "hold": hold} for i in range(k)] if duration > 3 * hold else []
    nums = [n for n in nums if 1 < n["at"] < duration - hold - 0.5]
    return {"points": pts, "nums": nums}


def position(points: list[dict], t: float) -> dict:
    """Vị trí/hơi thở tại giây t, đúng như template tween (sine.inOut cho x/y, op/rot/sc)."""
    if t <= points[0]["at"]:
        return dict(points[0])
    for a, b in zip(points, points[1:]):
        if a["at"] <= t <= b["at"]:
            u = 0 if b["at"] == a["at"] else ease((t - a["at"]) / (b["at"] - a["at"]))
            return {"at": t, **{k: round(a[k] + (b[k] - a[k]) * u, 3) for k in ("x", "y", "op", "rot", "sc")}}
    return dict(points[-1])


def fit_nums(nums: list[dict], bounds: list[tuple], lead: float = 1.0, tail: float = 1.3) -> list[dict]:
    """Dời mỗi lần hiện "Số N" vào gọn MỘT cảnh (cảnh render riêng, đổi cảnh là dip-to-black → không bị cắt ngang giữa chừng):
    [at, at + hold] nằm trong [đầu cảnh + lead, cuối cảnh − tail]. bounds = [(đầu, cuối)] cùng hệ giây với nums."""
    out: list[dict] = []
    for n in nums:
        t, h, best = n["at"], n["hold"], None
        for a, b in bounds:
            lo, hi = a + lead, b - h - tail
            if hi < lo:
                continue
            c = min(max(t, lo), hi)
            if best is None or abs(c - t) < abs(best - t):
                best = c
        if best is not None and all(abs(best - o["at"]) > h + 2 for o in out):
            out.append({"at": round(best, 2), "hold": h})
    return out


def for_window(traj: dict, a: float, b: float) -> dict:
    """Cắt quỹ đạo cho đoạn [a, b) (giây tuyệt đối) → mốc tương đối 0..(b-a); điểm biên nội suy đúng easing."""
    pts = traj["points"]
    inner = [p for p in pts if a < p["at"] < b]
    seq = [position(pts, a)] + inner + [position(pts, b)]
    out = [{**p, "at": round(p["at"] - a, 3)} for p in seq]
    out[0]["at"] = 0.0
    nums = [{"at": round(n["at"] - a, 3), "hold": n["hold"]} for n in traj["nums"] if a <= n["at"] < b - 0.5]
    return {"points": out, "nums": nums}


def busy_from_cards(cards: list[dict], texts: list[dict], W: dict, fmt: str, offset: float = 0.0) -> list[dict]:
    """Thẻ của một cảnh (giây tương đối) → vùng bận (giây tuyệt đối)."""
    av = W["avoid"][fmt]
    out = [{"start": offset + c["at"] - 0.3, "end": offset + c["at"] + c.get("hold", 3.5) + 0.6, "box": tuple(av["card"])} for c in cards]
    out += [{"start": offset + x["at"] - 0.3, "end": offset + x["at"] + x.get("hold", 2.8) + 0.7, "box": tcard_box(x.get("text", ""), W, fmt)}
            for x in texts]
    return out


def tcard_box(text: str, W: dict, fmt: str) -> tuple:
    """Vùng thẻ mốc thời gian: mặc định theo config, nới ngang theo độ dài chữ (thẻ căn giữa khung)."""
    x0, x1, y0, y1 = W["avoid"][fmt]["tcard"]
    cx = (x0 + x1) / 2
    half = max((x1 - x0) / 2, len(text) * W.get("tcard_char_px", 38) / 2 + 60)
    return (max(0.0, cx - half), cx + half, y0, y1)
