"""Kế hoạch tô (plan.json, xác định theo seed) + lịch thời gian + chia khung trang theo timeline.

- Thứ tự: theo MÀU BÚT (cầm một bút, tô hết các vùng màu đó rồi mới đổi), nhóm diện tích lớn trước; trong nhóm vùng lớn
  trước, chi tiết nhỏ sau, mỗi tầng đi theo láng giềng gần nhất.
- Mỗi vùng tô bằng các đường zigzag song song (góc ngẫu nhiên), khoảng cách hàng < bề ngang nét → chỗ chồng đậm hơn.
- Lịch (schedule) — NHỊP NHƯ NGƯỜI (chủ kênh 02/12/2026): tốc độ bút trong khoảng tự nhiên (art.yaml → color.speed_units_s);
  độ dài giọng quyết định SỐ TRANG (pages_for_duration), không kéo giãn tốc độ. Biến thiên theo seed: vùng to nhanh, chi tiết
  chậm, đoạn dồn nhanh / đoạn chậm (độ dài đoạn ngẫu nhiên), nghỉ ngắn ngẫu nhiên khác độ dài — không chu kỳ lặp đều. Không
  đồ lại viền ở cuối; còn vài chấm sáng rồi cất bút. Luôn có chuyển động (qa freezedetect).
"""
from __future__ import annotations

import math
import random
from pathlib import Path

import cv2
import numpy as np

from ..util import read_json, write_json

PLAN_VERSION = 2
# vùng tranh trên khổ giấy cố định ở khung 1080p ngang (scene.layout): tranh vuông / 4:5 vừa khít trong PIC_W × PIC_H
PIC_W, PIC_H = 732, 788


def ref_scale(W: int, H: int) -> float:
    """px (1080p ngang) / đơn vị trang."""
    return min(PIC_W / W, PIC_H / H)


def marker_units(H: int, A: dict, W: int = 1000) -> float:
    return float(A["color"]["marker_px_1080"]) / ref_scale(W, H)


# ---------------------------------------------------------------- số trang, chia khung
def page_seconds(A: dict) -> float:
    """Thời gian tô một trang ở tốc độ tự nhiên (giữa khoảng color.speed_units_s), cộng đổi bút / nhấc bút / nghỉ ngắn."""
    C = A["color"]
    lo, hi = C["speed_units_s"]
    over = 1 + float(C["switch_budget"]) + float(C["move_budget"]) + float(C.get("pause_share", 0.08))
    return float(A["pages"]["typical_len_units"]) / ((float(lo) + float(hi)) / 2) * over


def pages_for_duration(seconds: float, A: dict) -> int:
    """Số trang = độ dài giọng ÷ thời gian tô một trang ở tốc độ tự nhiên (không giới hạn dưới cứng; chỉ trần pages.max_pages)."""
    return max(1, min(int(A["pages"]["max_pages"]), int(round(float(seconds) / page_seconds(A)))))


def split_windows(duration: float, n: int, ad_breaks=(), scene_bounds=(), tol: float = 0.2, min_len: float = 30.0,
                  weights=None) -> list[tuple[float, float]]:
    """Chia [0, duration] thành n khung — tỉ lệ theo `weights` (độ dài nét từng trang → mọi trang tô cùng tốc độ), không có thì
    đều nhau. Ranh giới ưu tiên mốc AD_BREAK (trong ±tol × độ dài khung trung bình), không có thì ranh giới SCENE gần nhất,
    không có nữa thì đúng điểm chia."""
    if n <= 1:
        return [(0.0, float(duration))]
    L = duration / n
    w = [float(x) for x in (weights or [1.0] * n)][:n]
    cum = np.cumsum(w) / sum(w)
    b = [0.0]
    for i in range(1, n):
        ideal = float(cum[i - 1]) * duration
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
    # hoàn thiện: chấm sáng ở điểm "sâu" nhất của vùng vừa (không đồ lại viền — chủ kênh 02/12/2026)
    cand = [r for r in range(1, page.N + 1) if page.area[r] > 900 and page.bbox[r] is not None]
    rng.shuffle(cand)
    dots = []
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
    return {"version": PLAN_VERSION, "page": page.spec(), "W": page.W, "H": page.H, "marker_w": round(mw, 2),
            "markers": [list(x) for x in page.markers], "pen": list(A["color"]["pen_rgb"]), "order": out_order, "dots": dots,
            "total_len": round(sum(x["len"] for x in out_order), 1)}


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


def rhythm(order: list[dict], C: dict, rng: random.Random) -> tuple[list[float], list[float]]:
    """Nhịp như người, theo seed: hệ số tốc độ từng nét (vùng to nhanh, chi tiết chậm × đoạn dồn nhanh / chậm với độ dài
    đoạn ngẫu nhiên) và khoảng nghỉ ngắn sau từng nét (xác suất + độ dài ngẫu nhiên). Không chu kỳ lặp đều."""
    lens = np.array([max(o["len"], 1.0) for o in order], float)
    med = float(np.median(lens)) if len(lens) else 1.0
    a_lo, a_hi = C.get("area_factor", [0.75, 1.35])
    size_f = np.clip((lens / med) ** 0.22, a_lo, a_hi)
    runs = []
    r_lo, r_hi = C.get("run_len", [3, 14])
    m_lo, m_hi = C.get("run_factor", [0.8, 1.25])
    while len(runs) < len(order):
        n = rng.randint(int(r_lo), int(r_hi))
        runs += [rng.uniform(float(m_lo), float(m_hi))] * n
    f = [float(size_f[i] * runs[i] * rng.uniform(0.93, 1.07)) for i in range(len(order))]
    p_lo, p_hi = C.get("pause_s", [0.25, 1.6])
    pauses = [rng.uniform(float(p_lo), float(p_hi)) if rng.random() < float(C.get("pause_prob", 0.14)) else 0.0 for _ in order]
    return f, pauses


def schedule(plan: dict, T: float, A: dict, *, intro: float = 0.0, rest=(1250.0, 700.0), seed: int = 0) -> list[dict]:
    """Sự kiện theo thời gian (giây tương đối trong khung, đơn vị trang). Loại: idle | switch | move | draw | dot.
    Bút bắt đầu và kết thúc ở chỗ nghỉ `rest`, nhấc, màu bút kẻ (c = -1) — nên hai khung nối nhau liền mạch.
    Tốc độ nền = vừa khung; số trang đã chọn theo tốc độ tự nhiên (pages_for_duration) nên tốc độ nằm trong color.speed_units_s
    (lệch ngoài khoảng chỉ khi trang dài/ngắn bất thường)."""
    C = A["color"]
    rng = random.Random(seed)
    ev: list[dict] = []
    st = {"t": 0.0}
    rest = (float(rest[0]), float(rest[1]))

    def add(k, dur, **kw):
        dur = max(0.0, float(dur))
        ev.append({"k": k, "t0": round(st["t"], 4), "t1": round(st["t"] + dur, 4), **kw})
        st["t"] += dur

    add("idle", intro if intro > 0 else min(0.4, 0.02 * T), p=rest, c=-1, lift=1.0)
    order = plan["order"]
    dots = plan.get("dots", [])
    rest_mv = min(1.0, 0.05 * T)                          # cất bút về chỗ nghỉ
    sw_end = min(0.6, 0.02 * T)                           # đổi về bút kẻ
    t_fin = T - rest_mv - sw_end - float(C.get("finish_share", 0.03)) * T      # phần còn lại: vài chấm sáng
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
        mv.append(min(1.2, max(0.25, float(np.hypot(*(q - pos))) / 900.0)) * rng.uniform(0.8, 1.2))
        pos = np.array(o["pts"][-1])
    if sum(mv) > C["move_budget"] * Tc:
        k = C["move_budget"] * Tc / sum(mv)
        mv = [x * k for x in mv]
    f, pauses = rhythm(order, C, rng)
    cap = float(C.get("pause_share", 0.08)) * Tc
    if sum(pauses) > cap:
        k = cap / sum(pauses)
        pauses = [x * k for x in pauses]
    w = sum(max(o["len"], 1.0) / f[i] for i, o in enumerate(order))
    v = w / max(0.1, Tc - sum(sw) - sum(mv) - sum(pauses))            # tốc độ nền: nét i đi với tốc độ v × f[i]
    pos, col, si = rest, -1, 0
    for i, o in enumerate(order):
        lift = 0.6
        if o["c"] != col:
            add("switch", sw[si], p=list(pos), a=col, b=o["c"])
            si += 1
            col = o["c"]
            lift = 1.0
        add("move", mv[i], a=list(pos), b=o["pts"][0], c=col, lift=lift)
        add("draw", max(o["len"], 1.0) / (v * f[i]), i=i, c=col, v=round(v * f[i], 2))
        pos = o["pts"][-1]
        if pauses[i] > 0:
            add("idle", pauses[i], p=list(pos), c=col, lift=0.35, pause=True)
    # ---- hoàn thiện: vài chấm sáng (KHÔNG đồ lại viền), cất bút
    add("switch", sw_end, p=list(pos), a=col, b=-1)
    avail = T - st["t"] - rest_mv - 0.1
    if dots and avail > 0.3:
        c = min(0.7, max(0.2, avail / len(dots)))
        nd = min(len(dots), int(avail / c))
        for j in range(nd):
            d = dots[j]
            add("move", c * 0.6, a=list(pos), b=[d["x"], d["y"]], c=-1, lift=0.5)
            add("dot", c * 0.4, p=[d["x"], d["y"]], j=j)
            pos = [d["x"], d["y"]]
    add("move", rest_mv, a=list(pos), b=list(rest), c=-1, lift=1.0)
    add("idle", max(0.0, T - st["t"]), p=list(rest), c=-1, lift=1.0)
    return ev
