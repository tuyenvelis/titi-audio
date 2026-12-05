"""Ghép một trang: [khung + viền] × [chủ thể] × [nền] × [hoạ tiết rắc] → Sketch (nét + vùng qua page.py).

Thứ tự hoạ sĩ: dải viền → trang trí viền → ô trong (panel) → nền → mặt đất → chủ thể → hoạ tiết rắc.
Sau khi ghép: raster nhanh 1 px/đơn vị (kit.check) — vùng mảnh hơn u (1.5 × bút) do hình phụ gây ra thì bỏ hình phụ đó;
còn mảnh hoặc số vùng lệch khoảng nhắm → thử lại (rng tiếp tục → vẫn xác định theo seed), giữ bản tốt nhất.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

import numpy as np

from . import kit as K
from .catalog import BGS, BORDERS, SCATTERS, SUBJECTS, Subj
from .defaults import knob

LINE_ALLOW = 4.0    # nét (≈ 2.8–3.5 đơn vị) ăn vào bề rộng vùng → kích thước hoạ tiết tính theo u + phần này
BUSY_BG = ("bricks", "scales", "checker", "lattice")   # nền rối: không dùng sau cảnh (nhà, phố, tàu…) cho dễ đọc
DENS = {0: 1.35, 1: 1.0, 2: 0.82, 3: 0.7}     # hệ số khoảng cách hoạ tiết theo mật độ


@dataclass
class Ctx:
    c: K.Comp
    rng: random.Random
    W: int
    H: int
    u: float
    dens: int
    kind: str = ""
    F: np.ndarray | None = None          # khung ngoài
    inner: np.ndarray | None = None      # ô trong (lồi)
    bp: K.BandPath | None = None
    bw: float = 0.0
    sb: tuple | None = None              # hộp chủ thể trên trang
    ground_y: float | None = None        # mặt đất (y) nếu nền là "ground"
    room: K.Room | None = None
    subj: Subj | None = None
    extra: dict = field(default_factory=dict)

    @property
    def box(self):
        lo, hi = self.inner.min(0), self.inner.max(0)
        return float(lo[0]), float(lo[1]), float(hi[0]), float(hi[1])

    def sp(self, base: float) -> float:
        return base * DENS.get(self.dens, 1.0)


_A = None


def cfg() -> dict:
    global _A
    if _A is None:
        from ..conf import settings
        _A = settings()
    return _A


def marker_w(H: int, A: dict, W: int = 1000) -> float:
    from ..plan import marker_units
    try:
        return float(marker_units(H, A, W))
    except TypeError:          # chữ ký cũ marker_units(H, A)
        return float(marker_units(H, A))


def min_width(H: int, A: dict | None = None, W: int = 1000) -> float:
    """u: bề rộng tối thiểu của vùng (đơn vị trang) = min_width_markers × bề ngang bút (marker_px_1080 quy về trang)."""
    A = A or cfg()
    return float(knob("min_width_markers", A)) * marker_w(H, A, W)


def merge_area(H: int, A: dict, W: int = 1000) -> float:
    """Ngưỡng diện tích page.py gộp vùng nhỏ (giữ đồng bộ với page.Page._finalize)."""
    P = A["pages"]
    thr = float(P["min_region_units2"])
    if "min_region_marker" in P:
        thr = max(thr, (float(P["min_region_marker"]) * marker_w(H, A, W)) ** 2)
    return thr


def _wchoice(rng, items: dict, pref=(), avoid=(), filt=None):
    names = [n for n in items if n not in set(avoid) and (filt is None or filt(items[n]))]
    ws = [items[n].weight * (3.0 if n in set(pref) else 1.0) for n in names]
    return rng.choices(names, weights=ws)[0]


def _r(x, nd=1):
    return round(float(x), nd)


def attempt(subj: Subj, rng: random.Random, W: int, H: int, u: float, thr: float, dens: int, A: dict, big: bool = False):
    """big=True: chủ thể có vùng mảnh ở lần trước → viền hẹp, chủ thể to hết hộp (tăng tỉ lệ vẽ)."""
    c = K.Comp(W, H, u, thr)
    ctx = Ctx(c, rng, W, H, u + LINE_ALLOW, dens, subj=subj)     # kích thước vẽ: u + bề dày nét
    m = float(knob("margin", A))
    fr = dict(knob("frames", A))
    if H <= W * 1.05:
        fr.pop("arch", None)
    kind = rng.choices(list(fr), weights=list(fr.values()))[0]
    bname = _wchoice(rng, BORDERS, subj.prefer.get("border", ()), subj.avoid.get("border", ()),
                     filt=(lambda st: st.bw[0] <= 2.4) if big else None)
    bst = BORDERS[bname]
    bw = (bst.bw[0] if big else rng.uniform(*bst.bw)) * (u + LINE_ALLOW)
    rect = (m, m, W - m, H - m)
    r_out = {"round": 1.45 * bw, "soft": 1.0 * bw, "arch": 1.2 * bw, "oval": 0.0,
             "octagon": 0.17 * min(rect[2] - rect[0], rect[3] - rect[1])}[kind]
    F = K.frame_poly(kind, *rect, r_out)
    inner = K.inset_frame(kind, rect, r_out, bw)
    mid = K.inset_frame(kind, rect, r_out, bw / 2)
    lo, hi = mid.min(0), mid.max(0)
    if kind == "arch":
        cyc = lo[1] + (hi[0] - lo[0]) / 2
        anchors = [(lo[0], hi[1]), (hi[0], hi[1]), (hi[0], cyc), ((lo[0] + hi[0]) / 2, lo[1]), (lo[0], cyc)]
    elif kind == "oval":       # 4 đỉnh trục
        cx, cy = (lo + hi) / 2
        anchors = [(cx, lo[1]), (hi[0], cy), (cx, hi[1]), (lo[0], cy)]
    elif kind == "octagon":    # 8 đỉnh
        anchors = [tuple(p) for p in mid]
    else:
        anchors = [(lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]), (lo[0], hi[1])]
    ctx.kind, ctx.F, ctx.inner, ctx.bw = kind, F, inner, bw
    ctx.bp = K.BandPath(mid, anchors)
    bpar = bst.fn(ctx) or {}
    c.add(inner, "panel", layer="panel", lw=1.1)
    panel_item = c.items[-1]

    # nền (chọn trước để biết có mặt đất không)
    avoid_bg = tuple(subj.avoid.get("bg", ())) + (BUSY_BG if subj.fn.__module__.endswith("subjects_places") else ())
    gname = _wchoice(rng, BGS, subj.prefer.get("bg", ()), avoid_bg,
                     filt=lambda st: subj.stand or st.kind != "ground")
    gst = BGS[gname]
    px0, py0, px1, py1 = ctx.box
    pad = 1.4 * u
    if kind == "arch":
        py0 += (px1 - px0) * 0.12
    elif kind in ("oval", "octagon"):   # hộp đặt chủ thể lùi vào phần trong khung (elip: chữ nhật nội tiếp ≈ 0,71 trục)
        k = 0.12 if kind == "oval" else 0.05
        dx, dy = (px1 - px0) * k, (py1 - py0) * k
        px0, py0, px1, py1 = px0 + dx, py0 + dy, px1 - dx, py1 - dy
    v = rng.randrange(subj.variants)
    flip = rng.random() < 0.5
    fill = 1.0 if big else rng.uniform(*knob("subject_fill", A))
    if gst.kind == "ground":
        gh = (py1 - py0) * rng.uniform(0.17, 0.25)
        box = (px0 + pad, py0 + pad, px1 - pad, py1 - gh * 0.45)
        anchor = "bottom"
        ctx.ground_y = py1 - gh
    else:
        box = (px0 + pad, py0 + pad, px1 - pad, py1 - pad)
        anchor = "center"
    P = K.Pen("s")
    spar = subj.fn(P, rng, v) or {}
    s, sb, polys, _gy = P.place(c, box, flip=flip, anchor=anchor, fill=fill)
    ctx.sb = sb
    ctx.room = K.Room(W, H, inner, polys)
    # hoạ tiết rắc trước (chiếm chỗ), nền "field" tránh chúng
    sname = _wchoice(rng, SCATTERS, subj.prefer.get("scatter", ()), subj.avoid.get("scatter", ()))
    scpar = SCATTERS[sname].fn(ctx) or {}
    gpar = gst.fn(ctx) or {}
    if "panel_hint" in ctx.extra:
        panel_item.hint = ctx.extra["panel_hint"]
    params = {"subject": subj.name, "v": v, "flip": flip, "frame": kind, "border": bname, "bg": gname, "scatter": sname,
              "bw": _r(bw), "fill": _r(fill, 3), "s": _r(s, 3), "sb": [_r(x) for x in sb], "dens": dens,
              "sp": spar, "bp": bpar, "gp": gpar, "cp": scpar}
    return c, params


def build(name: str, rng: random.Random, W: int, H: int, detail: int = 0):
    A = cfg()
    subj = SUBJECTS[name]
    u = min_width(H, A)
    P = A["pages"]
    thr = merge_area(H, A, W)
    lo_t, hi_t = knob("target_regions", A)
    lo_t = max(lo_t, int(P["min_regions"]) + 10)
    hi_t = min(hi_t, int(P["max_regions"]) - 15)
    dens = min(3, 1 + int(detail))
    best = None
    big = False
    for att in range(int(knob("attempts", A))):
        c, params = attempt(subj, rng, W, H, u, thr, dens, A, big)
        res = K.fix(c)
        big = big or any(c.items[o].layer == "subject" for o, _ in res.thin)
        miss = max(0, lo_t - res.count) + max(0, res.count - hi_t)
        score = (len(res.thin), miss)
        if not res.thin and knob("verify_page", A):
            # kiểm lại bằng chính page.py (rung tay, nét 2×, gộp vùng) — raster nhanh đôi khi lọt mảnh sát ngưỡng
            score = (_page_thin(c.sketch(params), name, W, H, u, A), miss)
        if best is None or score < best[0]:
            best = (score, c, params)
        if score == (0, 0):
            break
        if res.count < lo_t:
            dens = min(3, dens + 1)
        elif res.count > hi_t:
            dens = max(0, dens - 1)
    _, c, params = best
    return c.sketch(params)


def _page_thin(S, name: str, W: int, H: int, u: float, A: dict) -> int:
    from ..page import Page
    from .quality import thin_regions
    pg = Page(S, name, 0, "4:5" if H > W else ("5:4" if H < W else "square"), A)
    return len(thin_regions(pg, u + 1.5))


def builder_for(name: str):
    def b(rng, W, H, detail=0):
        return build(name, rng, W, H, detail)
    b.__name__ = f"compose_{name}"
    return b
