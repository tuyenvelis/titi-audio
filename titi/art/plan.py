"""Kế hoạch tô (plan.json, xác định theo seed) + lịch thời gian + chia khung trang theo timeline.

- Thứ tự: theo MÀU BÚT (cầm một bút, tô hết các mảng màu đó rồi mới đổi), màu diện tích lớn trước; trong một màu đi mảng gần
  bút nhất (láng giềng gần nhất).
- TÔ THEO TỪNG MẢNG LIỀN (chủ kênh 02/12/2026): mặt nạ mỗi màu tách thành các mảng liền (components); mỗi mảng là lượt tô riêng,
  đường bút KHÔNG BAO GIỜ đi qua điểm ngoài mảng (mỗi hàng chỉ tô trong đoạn nằm trong mảng; nối hàng chỉ khi đoạn nối nằm trong
  mảng, không thì nhấc bút). Hướng nét = trục dài của mảng (PCA) ± lệch nhỏ theo seed; nét chạy zigzag qua lại. Mảng lớn chia ô
  theo lưới khớp hướng nét, tô hết ô này sang ô kế; mảng nhỏ / hẹp tô 1–2 nét. Khoảng cách hàng < bề ngang nét → chồng đậm hơn.
- Lịch (schedule) — NHỊP NHƯ NGƯỜI (chủ kênh 02/12/2026): tốc độ bút trong khoảng tự nhiên (art.yaml → color.speed_units_s);
  độ dài giọng quyết định SỐ TRANG (theo độ dài nét thật từng trang: plan_seconds, add_page), không kéo giãn tốc độ. Biến thiên theo seed: vùng to nhanh, chi tiết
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

PLAN_VERSION = 3          # 3: tô theo mảng liền (component), nét trong mảng
# vùng tranh trên khổ giấy cố định ở khung 1080p ngang (scene.layout): tranh vuông / 4:5 vừa khít trong PIC_W × PIC_H
PIC_W, PIC_H = 732, 788


def ref_scale(W: int, H: int) -> float:
    """px (1080p ngang) / đơn vị trang."""
    return min(PIC_W / W, PIC_H / H)


def marker_units(H: int, A: dict, W: int = 1000) -> float:
    return float(A["color"]["marker_px_1080"]) / ref_scale(W, H)


# ---------------------------------------------------------------- số trang, chia khung
def plan_seconds(plan: dict, A: dict) -> float:
    """Thời gian tô TRANG NÀY ở tốc độ tự nhiên (giữa khoảng color.speed_units_s) theo độ dài nét THẬT của nó, cộng đổi bút /
    nhấc bút / nghỉ ngắn / phần hoàn thiện cuối trang. Không dùng độ dài trang "điển hình" cố định (chủ kênh 02/12/2026)."""
    C = A["color"]
    lo, hi = C["speed_units_s"]
    over = 1 + float(C["switch_budget"]) + float(C["move_budget"]) + float(C.get("pause_share", 0.08)) \
        + float(C.get("finish_share", 0.03))
    return float(plan["total_len"]) / ((float(lo) + float(hi)) / 2) * over


def add_page(duration: float, secs: list[float], max_pages: int) -> bool:
    """Chọn trang lần lượt: đã có các trang `secs` (giây tô tự nhiên của từng trang) — thêm một trang nữa không? Thêm khi tổng
    sau khi thêm (ước bằng trung bình các trang đã chọn) gần thời lượng giọng hơn (so theo tỉ lệ) và chưa chạm trần."""
    if not secs:
        return True
    if len(secs) >= max_pages:
        return False
    acc, m = sum(secs), sum(secs) / len(secs)
    return abs(math.log(duration / (acc + m))) < abs(math.log(duration / acc))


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
def components(page) -> tuple[np.ndarray, list[dict]]:
    """Mảng liền của mặt nạ từng màu bút (4-liên thông, trên bản đồ vùng 1 px/đơn vị). → (nhãn mảng H×W, info[k] = {k, c, r, area})
    với r = vùng chiếm nhiều nhất trong mảng (lấy màu jitter). Tất định theo trang; nhớ trên đối tượng trang."""
    got = getattr(page, "_components", None)
    if got is not None:
        return got
    from scipy import ndimage
    f = page.filled
    lab = np.zeros(f.shape, np.int32)
    info: list[dict] = [{}]
    by_c: dict[int, list[int]] = {}
    for r in range(1, page.N + 1):
        by_c.setdefault(int(page.color[r]), []).append(r)
    for c in sorted(by_c):
        n, cc = cv2.connectedComponents(np.isin(f, by_c[c]).astype(np.uint8), connectivity=4, ltype=cv2.CV_32S)
        for j, sl in enumerate(ndimage.find_objects(cc), start=1):
            if sl is None:
                continue
            sel = cc[sl] == j
            k = len(info)
            lab[sl][sel] = k
            rs, cnt = np.unique(f[sl][sel], return_counts=True)
            info.append({"k": k, "c": c, "r": int(rs[cnt.argmax()]), "area": float(sel.sum()), "bbox": sl})
    page._components = (lab, info)
    return page._components


def _inside(m: np.ndarray, x, y) -> np.ndarray:
    xi, yi = np.floor(np.asarray(x)).astype(int), np.floor(np.asarray(y)).astype(int)
    ok = (xi >= 0) & (yi >= 0) & (xi < m.shape[1]) & (yi < m.shape[0])
    out = np.zeros(xi.shape, bool)
    out[ok] = m[yi[ok], xi[ok]]
    return out


def seg_inside(m: np.ndarray, p, q, step: float = 0.5) -> bool:
    """Đoạn thẳng p→q (toạ độ cục bộ của mặt nạ) nằm trọn trong mặt nạ (lấy mẫu mỗi `step` đơn vị)."""
    p, q = np.asarray(p, float), np.asarray(q, float)
    n = max(2, int(math.ceil(float(np.hypot(*(q - p))) / step)) + 1)
    t = np.linspace(0, 1, n)
    return bool(_inside(m, p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t).all())


def _runs(flags: np.ndarray) -> list[tuple[int, int]]:
    d = np.diff(np.r_[0, flags.astype(np.int8), 0])
    return list(zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1) - 1))


def comp_paths(m: np.ndarray, mw: float, sp: float, rng: random.Random, C: dict) -> list[np.ndarray]:
    """Đường tô của MỘT mảng (mặt nạ cục bộ m, toạ độ cục bộ): nét dọc trục dài (PCA) ± lệch, zigzag qua lại; mỗi hàng chỉ gồm
    các đoạn nằm trong mảng; mảng lớn chia ô theo lưới khớp hướng nét; mảng hẹp 1–2 nét. Mọi đoạn (kể cả đoạn nối hàng) nằm
    trong mảng — đoạn nối ra ngoài thì cắt thành đường mới (nhấc bút)."""
    if not m.any():
        return []
    # lập đường trên mặt nạ CO 1 px: mọi điểm cách mẫu ≤ 0,5 đơn vị vẫn nằm trong mảng gốc → cả đường (không chỉ điểm mẫu) ở trong
    full = m
    m = cv2.erode(np.pad(full.astype(np.uint8), 1), np.ones((3, 3), np.uint8))[1:-1, 1:-1].astype(bool)   # mép khung cũng co
    if not m.any():                                # mảng quá mảnh: chấm một nét tại điểm sâu nhất
        dt = cv2.distanceTransform(np.pad(full.astype(np.uint8), 1), cv2.DIST_L2, 3)[1:-1, 1:-1]
        y, x = np.unravel_index(int(dt.argmax()), dt.shape)
        return [np.array([[x + 0.5, y + 0.5]], float)]
    ys, xs = np.nonzero(m)
    X, Y = xs + 0.5, ys + 0.5
    if len(xs) > 2 and np.ptp(X) + np.ptp(Y) > 0:
        w, V = np.linalg.eigh(np.cov(np.vstack([X - X.mean(), Y - Y.mean()])))
        ax = V[:, int(np.argmax(w))]
        ang = math.atan2(ax[1], ax[0])
    else:
        ang = 0.0
    ang += math.radians(rng.uniform(-1, 1) * float(C.get("stroke_jitter_deg", 12)))
    c, s = math.cos(ang), math.sin(ang)
    u, v = X * c + Y * s, -X * s + Y * c
    u0, u1, v0, v1 = float(u.min()), float(u.max()), float(v.min()), float(v.max())
    width, area = v1 - v0, float(len(xs))
    rin = mw * 0.3

    def to_xy(uu, vv):
        return np.array([uu * c - vv * s, uu * s + vv * c])
    narrow = width <= float(C.get("narrow_marker", 2.2)) * mw or area <= (float(C.get("small_marker", 3.0)) * mw) ** 2
    if narrow:                                   # chi tiết nhỏ / hẹp: ít nét (hàng cách nhau gần đủ một bề ngang bút), không quét dài
        nb = max(1, int(math.ceil((width + 2) / (0.95 * mw))))
    else:
        nb = max(1, int(math.ceil(width / sp)))
    vcs = [v0 + (i + 0.5) * width / nb for i in range(nb)]
    cu, cv = (float(x) * mw for x in (C.get("cell_marker") or [10, 6]))
    big = not narrow and area > float(C.get("cell_area_factor", 1.5)) * cu * cv
    n_u = max(1, int(math.ceil((u1 - u0) / cu))) if big else 1
    n_v = max(1, int(math.ceil(width / cv))) if big else 1
    uu = np.arange(u0 - 1.0, u1 + 1.0, 0.5)
    rows = []                                     # (chỉ số ô v, v, [(a, b, chỉ số ô u)])
    for vc in vcs:
        xy = to_xy(uu, np.full_like(uu, vc))
        segs = []
        for i0, i1 in _runs(_inside(m, xy[0], xy[1])):
            a_, b_ = float(uu[i0]), float(uu[i1])
            if b_ - a_ > 2 * rin:
                a_, b_ = a_ + rin, b_ - rin
            else:
                a_ = b_ = (a_ + b_) / 2
            cuts = [u0 + j * cu for j in range(1, n_u)] if big else []
            edges = [a_] + [x for x in cuts if a_ < x < b_] + [b_]
            for e0, e1 in zip(edges, edges[1:]):
                ju = min(n_u - 1, int((((e0 + e1) / 2) - u0) // cu)) if big else 0
                segs.append((e0, e1, ju))
        iv = min(n_v - 1, int((vc - v0) // cv)) if big else 0
        rows.append((iv, vc, segs))
    paths: list[np.ndarray] = []
    pen = None
    for iv in range(n_v):
        for jj in (range(n_u) if iv % 2 == 0 else range(n_u - 1, -1, -1)):
            cell = [(vc, [(a_, b_) for a_, b_, ju in segs if ju == jj]) for iv_, vc, segs in rows if iv_ == iv]
            cell = [(vc, sg) for vc, sg in cell if sg]
            if not cell:
                continue
            if (iv * n_u + jj) % 2 == 1:
                cell = cell[::-1]                 # ô kế bên đi ngược chiều hàng → bút đi liền từ ô này sang ô kia
            left = [list(sg) for _, sg in cell]
            vlist = [vc for vc, _ in cell]
            while any(left):
                ri = next(i for i, sg in enumerate(left) if sg)
                ref = pen if pen is not None else (left[ri][0][0], vlist[ri])
                k = min(range(len(left[ri])), key=lambda q: min(abs(left[ri][q][0] - ref[0]), abs(left[ri][q][1] - ref[0])))
                a_, b_ = left[ri].pop(k)
                if abs(b_ - ref[0]) < abs(a_ - ref[0]):
                    a_, b_ = b_, a_
                pts = [(a_, vlist[ri]), (b_, vlist[ri])]
                end = b_
                while ri + 1 < len(left) and left[ri + 1]:
                    nxt = left[ri + 1]
                    q = min(range(len(nxt)), key=lambda q: min(abs(nxt[q][0] - end), abs(nxt[q][1] - end)))
                    na, nb_ = nxt[q]
                    if abs(nb_ - end) < abs(na - end):
                        na, nb_ = nb_, na
                    if abs(na - end) > 2.5 * sp or not seg_inside(m, to_xy(end, vlist[ri]), to_xy(na, vlist[ri + 1])):
                        break
                    nxt.pop(q)
                    ri += 1
                    pts += [(na, vlist[ri]), (nb_, vlist[ri])]
                    end = nb_
                pen = (end, vlist[ri])
                P = np.array([to_xy(a__, b__) for a__, b__ in pts], float)
                keep = [0] + [i for i in range(1, len(P)) if np.hypot(*(P[i] - P[i - 1])) > 1e-6]
                paths += _clip(m, P[keep])
    return paths


def _clip(m: np.ndarray, P: np.ndarray, step: float = 0.5) -> list[np.ndarray]:
    """Lưới an toàn: cắt đường ở chỗ (dù chỉ chạm góc) ra ngoài mặt nạ lập đường — phần ngoài bỏ, hai bên thành hai đường."""
    if len(P) == 1:
        return [P] if _inside(m, P[:, 0], P[:, 1]).all() else []
    out, cur = [], []
    for a, b in zip(P[:-1], P[1:]):
        n = max(2, int(math.ceil(float(np.hypot(*(b - a))) / step)) + 1)
        t = np.linspace(0, 1, n)[:, None]
        q = a + (b - a) * t
        fl = _inside(m, q[:, 0], q[:, 1])
        for i0, i1 in _runs(fl):
            if i0 == 0 and cur and np.allclose(cur[-1], q[0]):
                cur.append(q[i1])
            else:
                if cur:
                    out.append(np.array(cur))
                cur = [q[i0], q[i1]]
            if i1 != n - 1:
                out.append(np.array(cur))
                cur = []
    if cur:
        out.append(np.array(cur))
    res = []
    for c in out:
        keep = [0] + [i for i in range(1, len(c)) if np.hypot(*(c[i] - c[i - 1])) > 1e-6]
        res.append(c[keep])
    return res


def _nn_blocks(blocks: list[tuple], start: np.ndarray) -> list[tuple]:
    """Láng giềng gần nhất giữa các MẢNG (mỗi mảng: (info, dãy đường cố định); được đi ngược cả dãy)."""
    out, pos, rest = [], start, list(blocks)
    while rest:
        def d(b):
            return min(np.hypot(*(b[1][0][0] - pos)), np.hypot(*(b[1][-1][-1] - pos)))
        it, ps = rest.pop(min(range(len(rest)), key=lambda i: d(rest[i])))
        if np.hypot(*(ps[-1][-1] - pos)) < np.hypot(*(ps[0][0] - pos)):
            ps = [q[::-1] for q in ps[::-1]]
        out.append((it, ps))
        pos = ps[-1][-1]
    return out


def build_plan(page, A: dict) -> dict:
    C = A["color"]
    rng = random.Random(page.seed * 13 + 5)
    mw = marker_units(page.H, A, page.W)
    sp = mw * float(C["row_overlap"])
    lab, info = components(page)
    by_col: dict[int, list] = {}
    for it in info[1:]:
        sl = it["bbox"]
        m = lab[sl] == it["k"]
        ps = comp_paths(m, mw, sp, rng, C)
        ps = [p + np.array([sl[1].start, sl[0].start], float) for p in ps if len(p)]
        if ps:
            by_col.setdefault(it["c"], []).append((it, ps))
    gorder = sorted(by_col, key=lambda c: -sum(it["area"] for it, _ in by_col[c]))   # giữa các màu: thứ tự như cũ
    out_order, pos = [], np.array([page.W * 0.9, page.H * 0.1])
    for c in gorder:
        for it, ps in _nn_blocks(by_col[c], pos):
            for p in ps:
                L = float(np.hypot(*np.diff(p, axis=0).T).sum()) if len(p) > 1 else 0.0
                out_order.append({"r": it["r"], "k": it["k"], "c": int(c), "rgb": [int(x) for x in page.rgb[it["r"]]],
                                  "len": round(L, 1), "pts": [[round(float(x), 1), round(float(y), 1)] for x, y in p]})
            pos = ps[-1][-1]
    f = page.filled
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
    Tốc độ nền = vừa khung; số trang đã chọn theo tốc độ tự nhiên (plan_seconds, add_page) nên tốc độ nằm trong color.speed_units_s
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
    hold = min(0.5, 0.05 * T)                             # bút nằm yên ở chỗ nghỉ trước khi hết khung → lật trang nối liền
    t_fin = T - rest_mv - sw_end - hold - float(C.get("finish_share", 0.03)) * T      # phần còn lại: vài chấm sáng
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
    avail = T - st["t"] - rest_mv - hold - 0.1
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
