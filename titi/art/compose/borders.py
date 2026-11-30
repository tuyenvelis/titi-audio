"""Viền trang (≥ 12 kiểu). Mỗi kiểu fn(ctx): vẽ dải khung ctx.F (lớp "band", có thể kèm vạch chia) + trang trí (lớp "deco",
cắt theo khung ngoài). Ô trong (panel) do composer vẽ sau nên phần trang trí lấn vào trong bị che gọn.
Kích thước theo u (bề rộng vùng tối thiểu); ctx.bw = bề rộng dải; ctx.bp = đường giữa dải (at(s, off): off > 0 hướng vào trong).
"""
from __future__ import annotations

import math

import numpy as np

from .. import geom as G
from . import kit as K
from .catalog import border


def _band(ctx, details=(), hint=None):
    ctx.c.add(ctx.F, "bd_band", hint=hint, lw=1.25, details=list(details), layer="band")


def _deco(ctx, poly, g, hint=None, details=None):
    return ctx.c.clip_add(poly, ctx.F, f"bd_{g}", hint=hint, details=details, layer="deco", removable=True)


def _cross(ctx, s, a=None, b=None):
    """Vạch ngang dải tại s (từ mép ngoài tới quá mép trong)."""
    hb = ctx.bw / 2
    return np.array([ctx.bp.at(s, -hb - 0.6 if a is None else a), ctx.bp.at(s, hb + 4 if b is None else b)])


def _slots(ctx, base, minsp=0.0):
    sp = max(ctx.sp(base), minsp)
    return ctx.bp.slots(sp), sp


@border("divided", bw=(2.0, 2.6), weight=0.8)
def b_divided(ctx):
    S, sp = _slots(ctx, ctx.bw * ctx.rng.uniform(1.7, 2.5))
    _band(ctx, [_cross(ctx, s) for s in S])
    return {"n": len(S)}


@border("checker", bw=(2.3, 2.8))
def b_checker(ctx):
    S, sp = _slots(ctx, ctx.bw * ctx.rng.uniform(1.0, 1.4))
    hb = ctx.bw / 2
    mid = ctx.bp.at(np.linspace(0, ctx.bp.L, int(ctx.bp.L / 3)), 0)
    dets = [np.r_[mid, mid[:1]]]
    for i, s in enumerate(S):
        s2 = s + (S[(i + 1) % len(S)] - s) % ctx.bp.L / 2
        dets.append(np.array([ctx.bp.at(s, -hb - 0.6), ctx.bp.at(s, 0)]))
        dets.append(np.array([ctx.bp.at(s2, 0), ctx.bp.at(s2, hb + 4)]))
    _band(ctx, dets)
    return {"n": len(S)}


@border("dots", bw=(2.2, 2.7), weight=1.1)
def b_dots(ctx):
    r = max(0.6 * ctx.u, ctx.bw * ctx.rng.uniform(0.28, 0.34))
    S, sp = _slots(ctx, ctx.bw * ctx.rng.uniform(1.15, 1.6), 2 * r + 1.3 * ctx.u)
    alt = ctx.rng.random() < 0.5
    _band(ctx)
    for i, s in enumerate(S):
        x, y = ctx.bp.at(s)
        rr = r if not (alt and i % 2) else max(0.56 * ctx.u, r * 0.8)
        _deco(ctx, K.circ(x, y, rr), "dot" if not (alt and i % 2) else "dot2")
    return {"n": len(S), "r": round(r, 1), "alt": alt}


@border("beads", bw=(2.3, 2.8))
def b_beads(ctx):
    S, sp = _slots(ctx, ctx.bw * ctx.rng.uniform(1.0, 1.3), ctx.bw * 0.56 + 1.3 * ctx.u)
    _band(ctx)
    for i, s in enumerate(S):
        x, y = ctx.bp.at(s)
        if i % 2 == 0:
            _deco(ctx, K.circ(x, y, ctx.bw * 0.31), "bead")
        else:
            _deco(ctx, K.ell(x, y, max(0.6 * ctx.u, min(sp - 0.31 * ctx.bw - 1.3 * ctx.u, ctx.bw * 0.5)), max(0.55 * ctx.u, ctx.bw * 0.22), ctx.bp.angle(s)), "oval")
    return {"n": len(S)}


@border("stars", bw=(2.4, 2.9), weight=1.1)
def b_stars(ctx):
    r1 = ctx.bw * 0.42
    S, sp = _slots(ctx, ctx.bw * ctx.rng.uniform(1.2, 1.6), 1.9 * r1 + 1.2 * ctx.u)
    _band(ctx)
    for i, s in enumerate(S):
        x, y = ctx.bp.at(s)
        _deco(ctx, K.star(x, y, r1, r1 * 0.56, 5, ctx.bp.inward(s) + math.pi), "star", hint=50)
    return {"n": len(S)}


@border("hearts", bw=(2.9, 3.3))
def b_hearts(ctx):
    S, sp = _slots(ctx, ctx.bw * ctx.rng.uniform(1.2, 1.6), ctx.bw * 0.8 + 1.2 * ctx.u)
    _band(ctx)
    for s in S:
        x, y = ctx.bp.at(s)
        _deco(ctx, K.heart(x, y, ctx.bw * 0.8, ctx.bp.inward(s) - math.pi / 2), "heart", hint=350)
    return {"n": len(S)}


def _flower(ctx, x, y, R, rot, g="fl"):
    out, divs, cen = K.flower_shape(x, y, R, 5, rot)
    _deco(ctx, out, g + "p")
    _deco(ctx, cen, g + "c", hint=48)


@border("flowers", bw=(3.4, 3.7), weight=0.9)
def b_flowers(ctx):
    S, sp = _slots(ctx, ctx.bw * ctx.rng.uniform(1.15, 1.45), ctx.bw * 1.0 + 1.0 * ctx.u)
    _band(ctx)
    for i, s in enumerate(S):
        x, y = ctx.bp.at(s)
        _flower(ctx, x, y, ctx.bw * 0.5, ctx.rng.uniform(0, G.TAU), "fl" if i % 2 == 0 else "fm")
    return {"n": len(S)}


def _leaf_along(ctx, s, off, L, hw, ang, g, side=1):
    """Lá gốc tại (s, off) trên dải, hướng = tiếp tuyến + ang."""
    p0 = ctx.bp.at(s, off)
    a = ctx.bp.angle(s) + ang
    p1 = (p0[0] + L * math.cos(a), p0[1] + L * math.sin(a))
    poly, _ = G.leaf(p0, p1, hw, bend=side * hw * 0.25)
    return _deco(ctx, poly, g, hint=110)


@border("vines", bw=(2.7, 3.1))
def b_vines(ctx):
    hw = 0.62 * ctx.u
    L = max(2.3 * ctx.u, ctx.bw * 0.85)
    S, sp = _slots(ctx, L * ctx.rng.uniform(0.75, 0.9), L * 0.7)
    _band(ctx)
    amp = ctx.bw * 0.1
    Lp = ctx.bp.L
    ss = np.linspace(0, Lp, int(Lp / 3))
    lam = sp * 2
    pts = ctx.bp.at(ss, amp * np.sin(G.TAU * ss / lam))
    ctx.c.stroke(np.r_[pts, pts[:1]], 1.35, layer="top")
    for i, s in enumerate(S):
        side = 1 if i % 2 else -1          # +1: vào trong, -1: ra ngoài
        o = amp * math.sin(G.TAU * s / lam) + side * 3
        # góc lệch khỏi tiếp tuyến về phía pháp tuyến tương ứng
        nrm = ctx.bp.inward(s) - ctx.bp.angle(s)
        dev = 0.3 * (1 if math.sin(nrm) > 0 else -1) * side
        _leaf_along(ctx, s, o, L, hw, dev, "leaf" if side > 0 else "leaf2", side)
    return {"n": len(S)}


@border("laurel", bw=(2.7, 3.1), weight=0.9)
def b_laurel(ctx):
    """Cành nguyệt quế: lá so le hai bên đường giữa, cùng chiều chạy quanh khung."""
    hw = 0.6 * ctx.u
    L = max(2.3 * ctx.u, ctx.bw * 0.85)
    S, sp = _slots(ctx, L * ctx.rng.uniform(0.62, 0.72), L * 0.6)
    _band(ctx)
    for i, s in enumerate(S):
        side = 1 if i % 2 else -1
        nrm = ctx.bp.inward(s) - ctx.bp.angle(s)
        dev = 0.3 * (1 if math.sin(nrm) > 0 else -1) * side
        _leaf_along(ctx, s, side * ctx.bw * 0.06, L, hw, dev, "leaf" if side > 0 else "leaf2", side)
    return {"n": len(S)}


@border("scallops", bw=(2.4, 2.8), weight=1.0)
def b_scallops(ctx):
    rs = ctx.bw * 0.54
    S, sp = _slots(ctx, rs * 1.75)
    _band(ctx)
    for s in S:
        x, y = ctx.bp.at(s, ctx.bw / 2)
        _deco(ctx, K.circ(x, y, rs), "scal")
    return {"n": len(S)}


@border("zigzag", bw=(2.2, 2.7))
def b_zigzag(ctx):
    S, sp = _slots(ctx, ctx.bw * ctx.rng.uniform(1.1, 1.5))
    hb = ctx.bw / 2
    pts = []
    for i, s in enumerate(S):
        s2 = s + ((S[(i + 1) % len(S)] - s) % ctx.bp.L) / 2
        pts.append(ctx.bp.at(s, hb + 3))
        pts.append(ctx.bp.at(s2, -hb - 0.6))
    pts.append(pts[0])
    _band(ctx, [np.array(pts)])
    return {"n": len(S)}


@border("waves", bw=(2.2, 2.6))
def b_waves(ctx):
    S, sp = _slots(ctx, ctx.bw * ctx.rng.uniform(1.4, 1.9))
    hb = ctx.bw / 2
    L = ctx.bp.L
    ss = np.linspace(0, L, int(L / 2.5))
    # mỗi đoạn giữa hai mốc: nửa chu kỳ sin chạm mép ngoài/trong
    S2 = np.array(S + [S[0] + L])
    k = np.searchsorted(S2, ss, side="right") - 1
    k = np.clip(k, 0, len(S) - 1)
    t = (ss - S2[k]) / np.maximum(1e-6, S2[k + 1] - S2[k])
    sign = np.where(k % 2 == 0, 1.0, -1.0)
    off = sign * (hb + 0.4) * np.sin(math.pi * t)
    pts = ctx.bp.at(ss, off)
    dets = [np.r_[pts, pts[:1]]]
    if len(S) % 2:
        dets.append(_cross(ctx, S[0]))
    _band(ctx, dets)
    return {"n": len(S)}


@border("ribbon", bw=(2.4, 2.8), weight=0.9)
def b_ribbon(ctx):
    S, sp = _slots(ctx, ctx.bw * ctx.rng.uniform(1.6, 2.1))
    hb = ctx.bw / 2
    L = ctx.bp.L
    n = len(S)
    ss = np.linspace(0, L, int(L / 2.5))
    S2 = np.array(S + [S[0] + L])
    k = np.clip(np.searchsorted(S2, ss, side="right") - 1, 0, n - 1)
    t = (ss - S2[k]) / np.maximum(1e-6, S2[k + 1] - S2[k])
    ph = math.pi * (k + t)
    dets = []
    for sg in (1, -1):
        off = sg * (hb * 0.62) * np.sin(ph)
        pts = ctx.bp.at(ss, off)
        dets.append(np.r_[pts, pts[:1]])
    _band(ctx, dets)
    return {"n": n}


@border("shells", bw=(2.6, 3.0), weight=0.8)
def b_shells(ctx):
    S, sp = _slots(ctx, ctx.bw * ctx.rng.uniform(1.25, 1.55))
    _band(ctx)
    for s in S:
        ang = ctx.bp.inward(s) + math.pi       # hướng ra ngoài
        ax, ay = ctx.bp.at(s, ctx.bw * 0.36)
        R = ctx.bw * 0.72
        a = np.linspace(-1.15, 1.15, 90)
        bump = 1 + 0.07 * np.abs(np.sin(a * 5 / 2.3 * math.pi))
        rim = np.c_[R * bump * np.cos(a + ang), R * bump * np.sin(a + ang)] + (ax, ay)
        base = np.array([[ax + 0.16 * R * math.cos(ang - 2.2), ay + 0.16 * R * math.sin(ang - 2.2)],
                         [ax + 0.16 * R * math.cos(ang + 2.2), ay + 0.16 * R * math.sin(ang + 2.2)]])
        poly = np.r_[rim, base]
        ticks = []
        for aa in np.linspace(-0.8, 0.8, 4):
            p0 = (ax + 0.66 * R * math.cos(aa + ang), ay + 0.66 * R * math.sin(aa + ang))
            p1 = (ax + 1.0 * R * math.cos(aa + ang), ay + 1.0 * R * math.sin(aa + ang))
            ticks.append(np.array([p0, p1]))
        _deco(ctx, poly, "shell", hint=20, details=ticks)
    return {"n": len(S)}


@border("diamonds", bw=(2.2, 2.6))
def b_diamonds(ctx):
    S, sp = _slots(ctx, ctx.bw * ctx.rng.uniform(1.4, 1.8))
    hb = ctx.bw / 2
    _band(ctx)
    for s in S:
        a = sp * 0.36
        poly = np.array([ctx.bp.at(s - a, 0), ctx.bp.at(s, -hb - 0.5), ctx.bp.at(s + a, 0), ctx.bp.at(s, hb + 2)])
        _deco(ctx, poly, "dia")
    return {"n": len(S)}


@border("tiles", bw=(2.1, 2.5), weight=0.8)
def b_tiles(ctx):
    S, sp = _slots(ctx, ctx.bw * ctx.rng.uniform(1.3, 1.7), ctx.bw * 0.9 + 1.4 * ctx.u)
    _band(ctx)
    for s in S:
        x, y = ctx.bp.at(s)
        a = ctx.bp.angle(s)
        w, h = (sp - 1.4 * ctx.u) / 2, ctx.bw * 0.27
        q = K.rrect(-w, -h, w, h, h * 0.6)
        _deco(ctx, G.rotate(q, a) + (x, y), "tile")
    return {"n": len(S)}


@border("rope", bw=(2.0, 2.4), weight=0.8)
def b_rope(ctx):
    """Dây thừng: các múi chéo song song (vạch xiên từ mép này sang mép kia)."""
    S, sp = _slots(ctx, ctx.bw * ctx.rng.uniform(0.9, 1.2))
    hb = ctx.bw / 2
    dets = []
    for s in S:
        d = sp * 0.55
        dets.append(np.array([ctx.bp.at(s - d / 2, -hb - 0.6), ctx.bp.at(s + d / 2, hb + 3)]))
    _band(ctx, dets)
    return {"n": len(S)}
