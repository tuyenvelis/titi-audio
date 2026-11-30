"""Kế hoạch tô (plan.json, xác định theo seed) + lịch thời gian + chia khung trang theo timeline.

- Thứ tự: theo MÀU BÚT (cầm một bút, tô hết các vùng màu đó rồi mới đổi), nhóm diện tích lớn trước; trong nhóm vùng lớn
  trước, chi tiết nhỏ sau, mỗi tầng đi theo láng giềng gần nhất.
- Mỗi vùng tô bằng các đường zigzag song song (góc ngẫu nhiên), khoảng cách hàng < bề ngang nét → chỗ chồng đậm hơn.
- Lịch (schedule): tô xong ở ~90% khung; 10% cuối là chấm sáng + đồ lại nét, rồi cất bút về chỗ nghỉ. Luôn có chuyển động.
"""
from __future__ import annotations

import math
import random
from pathlib import Path

import cv2
import numpy as np

from ..util import read_json, write_json

PLAN_VERSION = 1
# vùng tranh trên khổ giấy cố định ở khung 1080p ngang (scene.layout): tranh vuông / 4:5 vừa khít trong PIC_W × PIC_H
PIC_W, PIC_H = 732, 788


def ref_scale(W: int, H: int) -> float:
    """px (1080p ngang) / đơn vị trang."""
    return min(PIC_W / W, PIC_H / H)


def marker_units(H: int, A: dict, W: int = 1000) -> float:
    return float(A["color"]["marker_px_1080"]) / ref_scale(W, H)


# ---------------------------------------------------------------- số trang, chia khung
def pages_for_duration(seconds: float, A: dict) -> int:
    mins = seconds / 60
    for lim, n in A["pages"]["by_minutes"]:
        if mins < lim:
            return int(n)
    return int(A["pages"]["by_minutes"][-1][1])


def split_windows(duration: float, n: int, ad_breaks=(), scene_bounds=(), tol: float = 0.2, min_len: float = 30.0) -> list[tuple[float, float]]:
    """Chia [0, duration] thành n khung gần bằng nhau. Ranh giới ưu tiên mốc AD_BREAK (trong ±tol × độ dài khung),
    không có thì ranh giới SCENE gần nhất, không có nữa thì đúng điểm chia đều."""
    if n <= 1:
        return [(0.0, float(duration))]
    L = duration / n
    b = [0.0]
    for i in range(1, n):
        ideal = i * L
        pick = None
        for cands in (ad_breaks, scene_bounds):
            near = [float(x) for x in cands if abs(float(x) - ideal) <= tol * L and float(x) > b[-1] + min_len and float(x) < duration - min_len]
            if near:
                pick = min(near, key=lambda x: abs(x - ideal))
                break
        b.append(pick if pick is not None else ideal)
    b.append(float(duration))
    return list(zip(b[:-1], b[1:]))


# ---------------------------------------------------------------- kế hoạch tô
def _zigzag(mask: np.ndarray, ox: int, oy: int, ang: float, sp: float, rin: float) -> np.ndarray:
    ys, xs = np.nonzero(mask)
    x = xs + ox + 0.5
    y = ys + oy + 0.5
    c, s = math.cos(ang), math.sin(ang)
    u = x * c + y * s
    v = -x * s + y * c
    v0, v1 = v.min(), v.max()
    nb = max(1, int(math.ceil((v1 - v0) / sp)))
    b = np.minimum(((v - v0) / (v1 - v0 + 1e-9) * nb).astype(int), nb - 1)
    umin = np.full(nb, np.inf)
    umax = np.full(nb, -np.inf)
    np.minimum.at(umin, b, u)
    np.maximum.at(umax, b, u)
    pts = []
    k = 0
    for i in range(nb):
        if not np.isfinite(umin[i]):
            continue
        vc = v0 + (i + 0.5) * (v1 - v0) / nb
        a, z = umin[i] + rin, umax[i] - rin
        if z < a:
            a = z = (umin[i] + umax[i]) / 2
        seq = (a, z) if k % 2 == 0 else (z, a)
        for uu in seq:
            pts.append((uu * c - vc * s, uu * s + vc * c))
        k += 1
    return np.array(pts, float)


def _nn(items: list[dict], start: np.ndarray) -> list[dict]:
    out, pos, rest = [], start, list(items)
    while rest:
        j = min(range(len(rest)), key=lambda i: min(np.hypot(*(rest[i]["pts"][0] - pos)), np.hypot(*(rest[i]["pts"][-1] - pos))))
        it = rest.pop(j)
        if np.hypot(*(it["pts"][-1] - pos)) < np.hypot(*(it["pts"][0] - pos)):
            it["pts"] = it["pts"][::-1]
        out.append(it)
        pos = it["pts"][-1]
    return out


def build_plan(page, A: dict) -> dict:
    rng = random.Random(page.seed * 13 + 5)
    mw = marker_units(page.H, A, page.W)
    sp = mw * float(A["color"]["row_overlap"])
    f = page.filled
    by_col: dict[int, list[dict]] = {}
    base_ang = rng.uniform(0, math.pi)
    for r in range(1, page.N + 1):
        sl = page.bbox[r]
        if sl is None:
            continue
        m = f[sl] == r
        ang = base_ang + rng.uniform(-0.5, 0.5) + (math.pi / 2 if rng.random() < 0.25 else 0)
        pts = _zigzag(m, sl[1].start, sl[0].start, ang, sp, mw * 0.3)
        if len(pts) == 0:
            continue
        by_col.setdefault(int(page.color[r]), []).append({"r": r, "c": int(page.color[r]), "pts": pts, "area": float(page.area[r])})
    gorder = sorted(by_col, key=lambda c: -sum(x["area"] for x in by_col[c]))
    order, pos = [], np.array([page.W * 0.9, page.H * 0.1])
    for c in gorder:
        items = by_col[c]
        big_thr = max(2500.0, float(np.percentile([x["area"] for x in items], 60)))
        for tier in ([x for x in items if x["area"] >= big_thr], [x for x in items if x["area"] < big_thr]):
            seq = _nn(tier, pos)
            if seq:
                pos = seq[-1]["pts"][-1]
            order += seq
    out_order = []
    for it in order:
        p = it["pts"]
        L = float(np.hypot(*np.diff(p, axis=0).T).sum()) if len(p) > 1 else 0.0
        out_order.append({"r": it["r"], "c": it["c"], "rgb": [int(x) for x in page.rgb[it["r"]]], "len": round(L, 1),
                          "pts": [[round(float(x), 1), round(float(y), 1)] for x, y in p]})
    # hoàn thiện: chấm sáng ở điểm "sâu" nhất của vùng vừa; đồ lại viền vài vùng lớn
    cand = [r for r in range(1, page.N + 1) if page.area[r] > 900 and page.bbox[r] is not None]
    rng.shuffle(cand)
    dots, traces = [], []
    for r in cand:
        sl = page.bbox[r]
        m = (f[sl] == r).astype(np.uint8)
        dt = cv2.distanceTransform(np.pad(m, 1), cv2.DIST_L2, 3)[1:-1, 1:-1]
        y, x = np.unravel_index(int(dt.argmax()), dt.shape)
        if dt[y, x] < 9:
            continue
        p = (float(x + sl[1].start), float(y + sl[0].start))
        if all(math.hypot(p[0] - d["x"], p[1] - d["y"]) > 90 for d in dots) and len(dots) < int(A["color"]["highlight_dots"]):
            dots.append({"x": round(p[0], 1), "y": round(p[1], 1), "rad": round(float(min(5.5, dt[y, x] * 0.35)), 1), "r": r})
    for r in sorted(range(1, page.N + 1), key=lambda r: -page.area[r])[:40]:
        sl = page.bbox[r]
        if sl is None:
            continue
        m = (f[sl] == r).astype(np.uint8)
        cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not cs:
            continue
        c = max(cs, key=len)
        c = cv2.approxPolyDP(c, 1.5, True).reshape(-1, 2).astype(float) + (sl[1].start, sl[0].start)
        if len(c) >= 3:
            traces.append([[round(x, 1), round(y, 1)] for x, y in np.r_[c, c[:1]]])
    rng.shuffle(traces)
    return {"version": PLAN_VERSION, "page": page.spec(), "W": page.W, "H": page.H, "marker_w": round(mw, 2),
            "markers": [list(x) for x in page.markers], "pen": list(A["color"]["pen_rgb"]), "order": out_order, "dots": dots,
            "traces": traces[:24], "total_len": round(sum(x["len"] for x in out_order), 1)}


def load_or_build(page, A: dict, path: Path | None) -> dict:
    """plan.json có sẵn và cùng trang (vân tay) → đọc lại; khác → dựng và ghi."""
    if path and Path(path).exists():
        p = read_json(Path(path))
        if p.get("version") == PLAN_VERSION and p.get("page", {}).get("fingerprint") == page.fingerprint() and p["page"].get("palette") == getattr(page, "palette_name", ""):
            return p
    p = build_plan(page, A)
    if path:
        write_json(Path(path), p)
    return p


# ---------------------------------------------------------------- lịch thời gian
def _plen(p) -> float:
    p = np.asarray(p, float)
    return float(np.hypot(*np.diff(p, axis=0).T).sum()) if len(p) > 1 else 0.0


def schedule(plan: dict, T: float, A: dict, *, intro: float = 0.0, rest=(1250.0, 700.0), seed: int = 0) -> list[dict]:
    """Sự kiện theo thời gian (giây tương đối trong khung, đơn vị trang). Loại: idle | switch | move | draw | dot | trace.
    Bút bắt đầu và kết thúc ở chỗ nghỉ `rest`, nhấc, màu bút kẻ (c = -1) — nên hai khung nối nhau liền mạch."""
    C = A["color"]
    rng = random.Random(seed)
    ev: list[dict] = []
    st = {"t": 0.0}
    rest = (float(rest[0]), float(rest[1]))

    def add(k, dur, **kw):
        dur = max(0.0, float(dur))
        ev.append({"k": k, "t0": round(st["t"], 4), "t1": round(st["t"] + dur, 4), **kw})
        st["t"] += dur

    t_fin = float(C["finish_at"]) * T
    add("idle", intro if intro > 0 else min(0.4, 0.02 * T), p=rest, c=-1, lift=1.0)
    order = plan["order"]
    Tc = max(0.5, t_fin - st["t"])
    cols = [o["c"] for o in order]
    n_sw = sum(1 for i, c in enumerate(cols) if i == 0 or c != cols[i - 1])
    sw = [rng.uniform(*C["switch_s"]) for _ in range(n_sw)]
    if sum(sw) > C["switch_budget"] * Tc:
        k = C["switch_budget"] * Tc / sum(sw)
        sw = [x * k for x in sw]
    pos = np.array(rest)
    mv = []
    for o in order:
        q = np.array(o["pts"][0])
        mv.append(min(1.2, max(0.25, float(np.hypot(*(q - pos))) / 900.0)))
        pos = np.array(o["pts"][-1])
    if sum(mv) > C["move_budget"] * Tc:
        k = C["move_budget"] * Tc / sum(mv)
        mv = [x * k for x in mv]
    Ld = sum(max(o["len"], 1.0) for o in order)
    v = Ld / max(0.1, Tc - sum(sw) - sum(mv))
    pos, col, si = rest, -1, 0
    for i, o in enumerate(order):
        lift = 0.6
        if o["c"] != col:
            add("switch", sw[si], p=list(pos), a=col, b=o["c"])
            si += 1
            col = o["c"]
            lift = 1.0
        add("move", mv[i], a=list(pos), b=o["pts"][0], c=col, lift=lift)
        add("draw", max(o["len"], 1.0) / v, i=i, c=col)
        pos = o["pts"][-1]
    # ---- hoàn thiện
    Tf = max(0.0, T - st["t"])
    rest_mv = min(1.0, 0.25 * Tf)
    add("switch", min(0.6, 0.15 * Tf), p=list(pos), a=col, b=-1)
    avail = T - st["t"] - rest_mv - 0.1
    dots = plan.get("dots", [])
    if dots and avail > 0.3:
        c = min(0.7, max(0.2, avail * 0.45 / len(dots)))
        nd = min(len(dots), int(avail * 0.45 / c))
        for j in range(nd):
            d = dots[j]
            add("move", c * 0.6, a=list(pos), b=[d["x"], d["y"]], c=-1, lift=0.5)
            add("dot", c * 0.4, p=[d["x"], d["y"]], j=j)
            pos = [d["x"], d["y"]]
    trs = plan.get("traces", [])
    j = 0
    v_tr = 70.0
    while trs and T - st["t"] - rest_mv - 0.05 > 0.5:
        rem = T - st["t"] - rest_mv - 0.05
        tr = trs[j % len(trs)]
        j += 1
        m_ = min(0.5, rem * 0.3)
        add("move", m_, a=list(pos), b=tr[0], c=-1, lift=0.5)
        L = _plen(tr)
        dur = L / v_tr
        left = rem - m_
        if dur > left:
            # cắt bớt đường đồ cho vừa thời gian còn lại
            p = np.asarray(tr, float)
            seg = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
            keep = left * v_tr
            n = int(np.searchsorted(seg, keep))
            tr = [list(x) for x in p[:max(2, n)]]
            dur = left
        add("trace", dur, pts=tr)
        pos = tr[-1]
    add("move", rest_mv, a=list(pos), b=list(rest), c=-1, lift=1.0)
    add("idle", max(0.0, T - st["t"]), p=list(rest), c=-1, lift=1.0)
    return ev
