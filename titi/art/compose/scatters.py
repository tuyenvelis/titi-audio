"""Hoạ tiết rắc ở chỗ trống quanh chủ thể (≥ 8 kiểu). fn(ctx): đặt bằng ctx.room.place (không chạm chủ thể, mép ô, nhau),
lớp "scatter", removable. Kích thước theo u để mọi vùng tô được.
"""
from __future__ import annotations

import math

import numpy as np

from .. import geom as G
from . import kit as K
from .catalog import scatter

COUNT = {0: 5, 1: 8, 2: 11, 3: 14}


def _sc(ctx, poly, g, hint=None, details=None):
    return ctx.c.clip_add(poly, ctx.inner, f"sc_{g}", hint=hint, layer="scatter", removable=True, details=details)


def _place(ctx, r_lo, r_hi, k=1.0):
    n = max(2, int(round(COUNT[ctx.dens] * k)))
    return ctx.room.place(ctx.rng, n, r_lo * ctx.u, r_hi * ctx.u, 0.45 * ctx.u, ctx.box)


@scatter("stars")
def s_stars(ctx):
    pts = _place(ctx, 1.05, 1.6)
    for x, y, r in pts:
        _sc(ctx, K.star(x, y, r, r * 0.56, 5, -math.pi / 2 + ctx.rng.uniform(-0.35, 0.35)), "star", hint=50)
    return {"n": len(pts)}


@scatter("hearts")
def s_hearts(ctx):
    pts = _place(ctx, 1.0, 1.5)
    for x, y, r in pts:
        _sc(ctx, K.heart(x, y, r * 1.75, ctx.rng.uniform(-0.35, 0.35)), "heart", hint=350)
    return {"n": len(pts)}


@scatter("flowers")
def s_flowers(ctx):
    pts = _place(ctx, 1.45, 1.85, 0.8)
    for i, (x, y, r) in enumerate(pts):
        a0 = ctx.rng.uniform(0, G.TAU)
        k = 5
        for j in range(k):
            a = a0 + G.TAU * j / k
            _sc(ctx, K.ell(x + r * 0.55 * math.cos(a), y + r * 0.55 * math.sin(a), r * 0.45, r * 0.36, a), f"fp{i % 2}")
        _sc(ctx, K.circ(x, y, r * 0.34), "fc", hint=48)
    return {"n": len(pts)}


@scatter("leaves")
def s_leaves(ctx):
    pts = _place(ctx, 1.2, 1.7)
    for i, (x, y, r) in enumerate(pts):
        a = ctx.rng.uniform(0, G.TAU)
        p0 = (x - r * 0.95 * math.cos(a), y - r * 0.95 * math.sin(a))
        p1 = (x + r * 0.95 * math.cos(a), y + r * 0.95 * math.sin(a))
        poly, vein = G.leaf(p0, p1, max(0.62 * ctx.u, r * 0.38), bend=r * 0.12)
        _sc(ctx, poly, f"leaf{i % 2}", hint=110, details=[vein[: max(2, len(vein) // 3)]])
    return {"n": len(pts)}


@scatter("drops")
def s_drops(ctx):
    pts = _place(ctx, 1.0, 1.35)
    for x, y, r in pts:
        _sc(ctx, K.drop(x, y, r * 0.78, ctx.rng.uniform(-0.25, 0.25)), "drop", hint=200)
    return {"n": len(pts)}


@scatter("bubbles")
def s_bubbles(ctx):
    pts = _place(ctx, 0.9, 1.7)
    for x, y, r in pts:
        _sc(ctx, K.circ(x, y, r), "bubble", hint=195)
        a = np.linspace(-2.6, -1.7, 10)
        ctx.c.stroke(np.c_[x + r * 0.66 * np.cos(a), y + r * 0.66 * np.sin(a)], 1.0, layer="top")
    return {"n": len(pts)}


@scatter("sparkles")
def s_sparkles(ctx):
    pts = _place(ctx, 1.1, 1.6)
    for x, y, r in pts:
        _sc(ctx, K.star(x, y, r, r * 0.5, 4, -math.pi / 2), "spark", hint=50)
    return {"n": len(pts)}


@scatter("petals")
def s_petals(ctx):
    """Cánh hoa mai/đào rơi: hình giọt tròn có khía ở đầu."""
    pts = _place(ctx, 1.0, 1.4)
    for x, y, r in pts:
        a = ctx.rng.uniform(0, G.TAU)
        t = np.linspace(0, G.TAU, 60, endpoint=False)
        rad = r * (0.62 + 0.38 * np.cos(t / 2) ** 2) * (1 - 0.18 * np.exp(-((t - math.pi) / 0.25) ** 2))
        p = np.c_[rad * np.cos(t) * 0.85, rad * np.sin(t) * 0.75]
        _sc(ctx, G.rotate(p, a) + (x, y), "petal", hint=345)
    return {"n": len(pts)}


@scatter("clouds")
def s_clouds(ctx):
    pts = _place(ctx, 1.9, 2.6, 0.5)
    for x, y, r in pts:
        h = max(1.2 * ctx.u, r * 0.7)
        _sc(ctx, K.cloud(x, y + h / 2, 2 * r * 0.98, h, 3, x), "cloud", hint=210)
    return {"n": len(pts)}


@scatter("moons")
def s_moons(ctx):
    big = _place(ctx, 1.9, 2.3, 0.25)
    for x, y, r in big:
        _sc(ctx, K.crescent(x, y, r, 0.55, ctx.rng.uniform(-1.0, -0.2)), "moon", hint=50)
    small = _place(ctx, 1.0, 1.3, 0.7)
    for x, y, r in small:
        _sc(ctx, K.star(x, y, r, r * 0.56, 5), "star", hint=50)
    return {"n": len(big) + len(small)}


@scatter("confetti")
def s_confetti(ctx):
    pts = _place(ctx, 0.8, 1.2, 1.2)
    for i, (x, y, r) in enumerate(pts):
        k = i % 3
        if k == 0:
            _sc(ctx, K.circ(x, y, r * 0.9), "cf0")
        elif k == 1:
            _sc(ctx, G.rotate(K.rrect(-r * 0.75, -r * 0.75, r * 0.75, r * 0.75, r * 0.2), ctx.rng.uniform(0, 1.5)) + (x, y), "cf1")
        else:
            _sc(ctx, G.regular(x, y, r * 1.2, 3, ctx.rng.uniform(0, G.TAU)), "cf2")
    return {"n": len(pts)}


@scatter("none", weight=0.35)
def s_none(ctx):
    return {}
