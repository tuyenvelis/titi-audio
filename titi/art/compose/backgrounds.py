"""Nền trong ô (≥ 10 kiểu). fn(ctx) vẽ vào lớp "bg"/"ground" (removable: vùng vụn do chủ thể đè lên thì bỏ hình nền đó).
kind: "partition" (chia kín ô, chủ thể đè lên), "field" (hoạ tiết rời đặt ở chỗ trống, tránh chủ thể), "ground" (mặt đất/bàn
dưới chủ thể đứng), "plain".
"""
from __future__ import annotations

import math

import numpy as np

from .. import geom as G
from . import kit as K
from .catalog import background


def _bg(ctx, poly, g, hint=None, layer="bg", details=None):
    return ctx.c.clip_add(poly, ctx.inner, f"bg_{g}", hint=hint, layer=layer, removable=True, details=details)


def _center(ctx):
    x0, y0, x1, y1 = ctx.sb
    return (x0 + x1) / 2, (y0 + y1) / 2


@background("plain", kind="plain", weight=0.5)
def g_plain(ctx):
    return {}


@background("stripes", weight=1.0)
def g_stripes(ctx):
    x0, y0, x1, y1 = ctx.box
    vert = ctx.rng.random() < 0.35
    h = ctx.u * ctx.rng.uniform(2.3, 3.4) / max(0.75, ctx.sp(1.0)) ** 0.5
    span = (x1 - x0) if vert else (y1 - y0)
    n = max(3, int(round(span / h)))
    h = span / n
    for k in range(1, n, 2):
        if vert:
            q = K.rrect(x0 + k * h, y0 - 20, x0 + (k + 1) * h, y1 + 20)
        else:
            q = K.rrect(x0 - 20, y0 + k * h, x1 + 20, y0 + (k + 1) * h)
        _bg(ctx, q, "stripe")
    return {"vert": vert, "n": n}


@background("diagonal", weight=0.9)
def g_diag(ctx):
    x0, y0, x1, y1 = ctx.box
    ang = ctx.rng.choice([-1, 1]) * ctx.rng.uniform(0.55, 0.85)
    w = ctx.u * ctx.rng.uniform(2.4, 3.4)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    R = math.hypot(x1 - x0, y1 - y0)
    n = int(R / w) + 2
    for k in range(-n, n, 2):
        q = K.rrect(-R, k * w, R, (k + 1) * w)
        _bg(ctx, G.rotate(q, ang) + (cx, cy), "diag")
    return {"ang": round(ang, 2), "w": round(w, 1)}


@background("waves", weight=1.0)
def g_waves(ctx):
    x0, y0, x1, y1 = ctx.box
    h = ctx.u * ctx.rng.uniform(2.6, 3.6)
    lam = ctx.rng.uniform(150, 260)
    amp = h * ctx.rng.uniform(0.18, 0.3)
    ph = ctx.rng.uniform(0, 3)
    n = max(3, int(round((y1 - y0) / h)))
    h = (y1 - y0) / n
    for k in range(0, n + 1, 2):
        a = K.wave(x0 - 30, x1 + 30, y0 + k * h, amp, lam, ph + k * 0.6)
        b = K.wave(x0 - 30, x1 + 30, y0 + (k + 1) * h, amp, lam, ph + (k + 1) * 0.6)
        _bg(ctx, K.band_between(a, b), "wave", hint=200)
    return {"n": n, "lam": round(lam), "amp": round(amp, 1)}


@background("rays", weight=1.0)
def g_rays(ctx):
    cx, cy = _center(ctx)
    n = ctx.rng.choice([14, 16, 18, 20, 24])
    a0 = ctx.rng.uniform(0, G.TAU)
    R = 2000
    for j in range(0, n, 2):
        a, b = a0 + G.TAU * j / n, a0 + G.TAU * (j + 1) / n
        q = np.array([[cx, cy], [cx + R * math.cos(a), cy + R * math.sin(a)], [cx + R * math.cos((a + b) / 2), cy + R * math.sin((a + b) / 2)],
                      [cx + R * math.cos(b), cy + R * math.sin(b)]])
        _bg(ctx, q, "ray", hint=48)
    return {"n": n, "a0": round(a0, 2)}


@background("rings", weight=0.9)
def g_rings(ctx):
    cx, cy = _center(ctx)
    x0, y0, x1, y1 = ctx.box
    d = ctx.u * ctx.rng.uniform(2.6, 3.4)
    Rm = max(math.hypot(cx - x, cy - y) for x in (x0, x1) for y in (y0, y1))
    sx0, sy0, sx1, sy1 = ctx.sb
    r0 = max(sx1 - sx0, sy1 - sy0) * 0.3
    k = int((Rm - r0) / d) + 1
    for i in range(k, -1, -1):
        r = r0 + i * d
        _bg(ctx, K.circ(cx, cy, r), f"ring{i % 2}", hint=None)
    return {"d": round(d, 1), "k": k}


@background("checker", weight=0.8)
def g_checker(ctx):
    x0, y0, x1, y1 = ctx.box
    a = ctx.u * ctx.rng.uniform(3.4, 4.6) / max(0.75, ctx.sp(1.0)) ** 0.5
    nx = max(3, int(round((x1 - x0) / a)))
    a = (x1 - x0) / nx
    ny = int(math.ceil((y1 - y0) / a))
    oy = y0 + ((y1 - y0) - ny * a) / 2
    for i in range(ny):
        for j in range(nx):
            if (i + j) % 2 == 0:
                continue
            _bg(ctx, K.rrect(x0 + j * a, oy + i * a, x0 + (j + 1) * a, oy + (i + 1) * a), "check")
    return {"a": round(a, 1)}


@background("bricks", weight=0.8)
def g_bricks(ctx):
    x0, y0, x1, y1 = ctx.box
    hb = ctx.u * ctx.rng.uniform(2.3, 2.9) / max(0.75, ctx.sp(1.0)) ** 0.5
    ny = max(3, int(round((y1 - y0) / hb)))
    hb = (y1 - y0) / ny
    L = hb * ctx.rng.uniform(2.1, 2.6)
    nx = max(2, int(round((x1 - x0) / L)))
    L = (x1 - x0) / nx
    for i in range(ny):
        off = L / 2 if i % 2 else 0
        joints = [x0 + off + L * j for j in range(-1, nx + 2)]
        xs = [x0 - 20] + [x for x in joints if x0 + 0.3 * L < x < x1 - 0.3 * L] + [x1 + 20]
        for a, b in zip(xs[:-1], xs[1:]):
            _bg(ctx, K.rrect(a, y0 + i * hb, b, y0 + (i + 1) * hb), f"brick{(i + int(a)) % 2}", hint=15)
    return {"hb": round(hb, 1), "L": round(L, 1)}


@background("lattice", weight=0.8)
def g_lattice(ctx):
    x0, y0, x1, y1 = ctx.box
    a = ctx.u * ctx.rng.uniform(2.6, 3.4) / max(0.75, ctx.sp(1.0)) ** 0.5
    b = a * ctx.rng.uniform(1.3, 1.6)
    y = y0 - b
    while y < y1 + b:
        x = x0 - a
        while x < x1 + 2 * a:
            _bg(ctx, np.array([[x, y - b], [x + a, y], [x, y + b], [x - a, y]]), "lat")
            x += 2 * a
        y += 2 * b
    return {"a": round(a, 1), "b": round(b, 1)}


@background("scales", weight=0.4)
def g_scales(ctx):
    x0, y0, x1, y1 = ctx.box
    r = ctx.u * ctx.rng.uniform(2.3, 2.8)
    rows = int((y1 - y0) / r) + 3
    for i in range(rows):
        y = y0 - r * 0.5 + i * r
        off = r if i % 2 else 0
        x = x0 - r * 2 + off
        while x < x1 + r * 2:
            _bg(ctx, K.circ(x, y, r), f"scale{i % 2}", hint=190)
            x += 2 * r
    return {"r": round(r, 1)}


# ---------------------------------------------------------------- field
@background("polka", kind="field", weight=1.0)
def g_polka(ctx):
    x0, y0, x1, y1 = ctx.box
    g = ctx.u * ctx.rng.uniform(3.4, 4.4) * ctx.sp(1.0) ** 0.5
    r = ctx.u * ctx.rng.uniform(0.6, 0.78)
    n = 0
    i = 0
    y = y0 + g * 0.5
    while y < y1:
        x = x0 + g * (0.5 if i % 2 == 0 else 1.0)
        while x < x1:
            if ctx.room.room(x, y) >= r + 0.5 * ctx.u:
                _bg(ctx, K.circ(x, y, r), "dot")
                ctx.room.take(x, y, r)
                n += 1
            x += g
        y += g * 0.87
        i += 1
    return {"g": round(g, 1), "r": round(r, 1), "n": n}


@background("clouds", kind="field", weight=0.9)
def g_clouds(ctx):
    ctx.extra["panel_hint"] = 205
    n = {0: 3, 1: 4, 2: 6, 3: 7}[ctx.dens]
    out = ctx.room.place(ctx.rng, n, 2.2 * ctx.u, 4.0 * ctx.u, 0.4 * ctx.u, ctx.box)
    for x, y, r in out:
        w = 2 * r * 0.98
        h = max(1.25 * ctx.u, w * ctx.rng.uniform(0.42, 0.55))
        _bg(ctx, K.cloud(x, y + h / 2, w, h, ctx.rng.choice([3, 4]), x), "cloud", hint=210)
    return {"n": len(out)}


@background("rain", kind="field", weight=0.7)
def g_rain(ctx):
    ctx.extra["panel_hint"] = 215
    x0, y0, x1, y1 = ctx.box
    L = ctx.u * ctx.rng.uniform(1.6, 2.4)
    ang = math.pi / 2 + ctx.rng.uniform(0.15, 0.35)
    dx, dy = L * math.cos(ang), L * math.sin(ang)
    gx, gy = ctx.u * 2.6, ctx.u * 3.2
    n = 0
    j = 0
    y = y0 + gy * 0.5
    while y < y1:
        x = x0 + gx * (0.3 + 0.5 * (j % 2))
        while x < x1:
            jx, jy = x + ctx.rng.uniform(-6, 6), y + ctx.rng.uniform(-6, 6)
            ok = all(ctx.room.room(jx + dx * t, jy + dy * t) > 0.45 * ctx.u for t in (0, 0.5, 1))
            if ok:
                ctx.c.stroke(np.array([[jx, jy], [jx + dx, jy + dy]]), 1.1, layer="top")
                n += 1
            x += gx
        y += gy
        j += 1
    # vài giọt to
    drops = ctx.room.place(ctx.rng, 3 + ctx.dens, 0.9 * ctx.u, 1.2 * ctx.u, 0.4 * ctx.u, ctx.box)
    for x, y, r in drops:
        _bg(ctx, K.drop(x, y, r * 0.85), "drop", hint=200)
    return {"n": n, "ang": round(ang, 2), "drops": len(drops)}


@background("night", kind="field", weight=0.8)
def g_night(ctx):
    ctx.extra["panel_hint"] = 232
    n = {0: 6, 1: 9, 2: 12, 3: 15}[ctx.dens]
    out = ctx.room.place(ctx.rng, n, 1.0 * ctx.u, 1.5 * ctx.u, 0.6 * ctx.u, ctx.box)
    for i, (x, y, r) in enumerate(out):
        if i % 3 == 2:
            _bg(ctx, K.circ(x, y, max(0.6 * ctx.u, r * 0.55)), "nstar", hint=50)
        else:
            _bg(ctx, K.star(x, y, r, r * 0.56, 5, -math.pi / 2 + ctx.rng.uniform(-0.3, 0.3)), "nstar", hint=50)
    return {"n": len(out)}


# ---------------------------------------------------------------- ground (chủ thể đứng)
@background("hills", kind="ground", weight=1.0)
def g_hills(ctx):
    x0, y0, x1, y1 = ctx.box
    gy = ctx.ground_y
    xs = np.linspace(x0 - 30, x1 + 30, 140)
    k = ctx.rng.choice([2, 3])
    out = []
    for i in range(k):
        base = gy - (k - 1 - i) * ctx.u * 1.8 - ctx.u * 0.3
        amp = ctx.u * ctx.rng.uniform(0.7, 1.4) * (1 if i < k - 1 else 0.5)
        lam = ctx.rng.uniform(380, 700)
        ph = ctx.rng.uniform(0, 6)
        top = np.c_[xs, base + amp * np.sin(G.TAU * xs / lam + ph)]
        poly = np.r_[top, [[x1 + 30, y1 + 30], [x0 - 30, y1 + 30]]]
        _bg(ctx, poly, f"hill{i}", hint=[95, 120, 105][i], layer="ground")
        out.append(round(lam))
    return {"k": k, "lam": out}


@background("table", kind="ground", weight=1.0)
def g_table(ctx):
    x0, y0, x1, y1 = ctx.box
    gy = ctx.ground_y
    t = ctx.u * ctx.rng.uniform(1.6, 2.2)
    _bg(ctx, K.rrect(x0 - 20, gy, x1 + 20, y1 + 20), "tabletop", hint=30, layer="ground")
    cloth = ctx.rng.random() < 0.6
    if cloth:
        # khăn trải bàn: mép rủ lượn sóng
        xs = np.linspace(x0 - 20, x1 + 20, 160)
        n = max(4, int((x1 - x0) / (ctx.u * 4)))
        hem = gy + t + ctx.u * 0.7 * np.abs(np.sin(math.pi * (xs - x0) * n / (x1 - x0)))
        poly = np.r_[np.c_[xs, hem], [[x1 + 20, y1 + 20], [x0 - 20, y1 + 20]]]
        _bg(ctx, poly, "cloth", layer="ground")
    else:
        _bg(ctx, K.rrect(x0 - 20, gy + t, x1 + 20, y1 + 20), "tablefront", hint=25, layer="ground")
    return {"t": round(t, 1), "cloth": cloth}


@background("shelf", kind="ground", weight=0.6)
def g_shelf(ctx):
    """Bậu cửa sổ / kệ gỗ + tường sọc dọc mờ."""
    x0, y0, x1, y1 = ctx.box
    gy = ctx.ground_y
    w = ctx.u * ctx.rng.uniform(2.8, 3.6)
    n = max(3, int(round((x1 - x0) / w)))
    w = (x1 - x0) / n
    for k in range(1, n, 2):
        _bg(ctx, K.rrect(x0 + k * w, y0 - 20, x0 + (k + 1) * w, gy), "wall")
    t = ctx.u * 1.5
    _bg(ctx, K.rrect(x0 - 20, gy, x1 + 20, gy + t), "sill", hint=30, layer="ground")
    planks = [np.array([[x, gy + t], [x, y1 + 20]]) for x in np.linspace(x0, x1, 5)[1:-1]]
    _bg(ctx, K.rrect(x0 - 20, gy + t, x1 + 20, y1 + 20), "shelf", hint=28, layer="ground", details=planks)
    return {"n": n}
