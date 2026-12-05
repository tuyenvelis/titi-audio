"""5 họ trang tô màu, mọi tham số theo seed: mandala, florals, stained_glass, landscape, pattern.

Mỗi hàm: gen(rng, W, H, detail) → Sketch (đơn vị trang; W = 1000). detail 0..2 tăng độ dày chi tiết khi số vùng thiếu.
Thứ tự add() = thứ tự hoạ sĩ (hình sau đè hình trước). params ghi đủ để vân tay (fingerprint) phân biệt trang.
"""
from __future__ import annotations

import math
import random

import numpy as np
from scipy.spatial import Voronoi

from . import geom as G
from .page import Sketch
from .registry import get, register

TAU = G.TAU


def _r(x: float, nd: int = 1) -> float:
    return round(float(x), nd)


def clip_add(S: Sketch, poly, F, **kw):
    q = G.clip_convex(np.asarray(poly, float), F)
    if len(q) >= 3 and abs(G.area(q)) > 25:
        return S.add(q, **kw)
    return None


def border(S: Sketch, kind: str, rect, bw: float, k: int, lw: float = 1.0, group: str = "border", hint=None):
    """Viền khung kép, chia k đoạn; trả đa giác trong."""
    x0, y0, x1, y1 = rect
    F = G.frame(kind, x0, y0, x1, y1)
    inner = G.frame(kind, x0 + bw, y0 + bw, x1 - bw, y1 - bw)
    c = G.centroid(inner)
    divs = []
    a0 = random.Random(int(x0 * 7 + k)).uniform(0, TAU)
    for j in range(k):
        a = a0 + TAU * j / k
        p = G.ray_hit(F, c, a)
        q = G.ray_hit(inner, c, a)
        d = (q - c) / max(1e-6, np.hypot(*(q - c)))
        divs.append(np.array([p - d * 0.5, q - d * 6]))
    S.add(F, group=group, lw=lw, details=divs, hint=hint)
    return inner


# ------------------------------------------------------------------ hoa (dùng chung)
def flower(S: Sketch, kind: str, cx, cy, size, ang, rng, gid: str, lw=1.0):
    if kind == "five":
        k = rng.choice([5, 5, 6])
        for j in range(k):
            a = ang + TAU * j / k
            S.add(G.ellipse(cx + size * 0.5 * math.cos(a), cy + size * 0.5 * math.sin(a), size * 0.52, size * 0.38, a), f"{gid}p", lw=lw)
        S.add(G.circle(cx, cy, size * 0.27), f"{gid}c", hint=45, lw=lw)
    elif kind == "daisy":
        k = rng.randint(11, 15)
        for j in range(k):
            S.add(G.petal(cx, cy, ang + TAU * j / k, size * 0.2, size, size * 0.17, 0.9), f"{gid}p", lw=lw)
        S.add(G.circle(cx, cy, size * 0.3), f"{gid}c", hint=45, lw=lw)
        for j in range(3):
            a = ang + TAU * j / 3
            S.add(G.circle(cx + size * 0.14 * math.cos(a), cy + size * 0.14 * math.sin(a), size * 0.08), f"{gid}d", lw=lw)
    elif kind == "bloom":
        k = rng.choice([7, 8])
        for j in range(k):
            S.add(G.petal(cx, cy, ang + TAU * j / k, 0, size, size * 0.36, 0.6), f"{gid}p", lw=lw)
        for j in range(k):
            S.add(G.petal(cx, cy, ang + TAU * (j + 0.5) / k, 0, size * 0.62, size * 0.24, 0.6), f"{gid}q", lw=lw)
        S.add(G.circle(cx, cy, size * 0.2), f"{gid}c", hint=45, lw=lw)
    else:  # tulip (hướng lên theo ang)
        up = ang
        base = (cx - size * 0.45 * math.cos(up), cy - size * 0.45 * math.sin(up))
        for d in (-0.42, 0.42):
            S.add(G.petal(base[0], base[1], up + d, 0, size * 1.05, size * 0.34, 0.75), f"{gid}s", lw=lw)
        S.add(G.petal(base[0], base[1], up, 0, size * 1.15, size * 0.36, 0.7), f"{gid}m", lw=lw)


# ------------------------------------------------------------------ a. mandala
RING_COST = {"petal": 2, "petal2": 3, "dots": 1, "band": 1, "scallop": 2, "leaves": 3, "diamond": 2, "teeth": 2}


def mandala(rng: random.Random, W: int, H: int, detail: int = 0) -> Sketch:
    S = Sketch(W, H)
    m = 42
    fk = rng.choice(["rect", "rounded", "octagon"])
    S.add(G.frame(fk, m, m, W - m, H - m), "bg", lw=1.2)
    cx, cy = W / 2, H / 2
    R = min(W, H) / 2 - m - rng.uniform(18, 40)
    n = rng.choice([8, 10, 12, 14, 16])
    corners = rng.random() < 0.75
    if corners:
        cr = rng.uniform(48, 70)
        ck = rng.choice([5, 6, 8])
        pts = [(m + cr * 0.9, m + cr * 0.9), (W - m - cr * 0.9, m + cr * 0.9), (m + cr * 0.9, H - m - cr * 0.9), (W - m - cr * 0.9, H - m - cr * 0.9)]
        if H > W * 1.1:
            pts += [(cx, m + cr * 1.1), (cx, H - m - cr * 1.1)]
        for (x, y) in pts:
            S.add(G.circle(x, y, cr), "co_bg")
            for j in range(ck):
                S.add(G.petal(x, y, TAU * j / ck, cr * 0.25, cr * 0.95, cr * 0.28), "co_p")
            S.add(G.circle(x, y, cr * 0.25), "co_c", hint=45)
    k = rng.randint(5, 7) + detail
    w = [rng.uniform(0.6, 1.5) for _ in range(k)]
    r0 = R * rng.uniform(0.08, 0.13)
    edges = [r0]
    for x in w:
        edges.append(edges[-1] + (R - r0) * x / sum(w))
    budget = rng.uniform(110, 190) + 25 * detail
    rings, prev, est = [], None, 0
    for i in range(k):
        ra, rb = edges[i], edges[i + 1]
        rm = (ra + rb) / 2
        t = rng.choice([x for x in RING_COST if x != prev])
        mm = n * 2 if (TAU * rm / (2 * n) > 0.55 * (rb - ra) and rng.random() < 0.6) else n
        while TAU * rm / mm < 16 and mm % 2 == 0 and mm > 4:
            mm //= 2
        rings.append([t, ra, rb, mm])
        prev = t
    # chỉnh ngân sách vùng: vòng đắt → rẻ
    def total():
        return sum(RING_COST[t] * mm for t, _, _, mm in rings)
    for r in sorted(rings, key=lambda r: -RING_COST[r[0]] * r[3]):
        if total() <= budget:
            break
        if r[3] > n:
            r[3] = n
        elif RING_COST[r[0]] > 1:
            r[0] = rng.choice(["band", "dots"])
    sharp = rng.uniform(0.65, 1.1)
    off = rng.choice([0.0, 0.5])
    for i in reversed(range(len(rings))):
        t, ra, rb, mm = rings[i]
        rm, h = (ra + rb) / 2, rb - ra
        sp = TAU * rm / mm
        a0 = (off * (i % 2)) * TAU / mm
        dets = []
        if t == "band":
            for j in range(mm):
                a = a0 + TAU * j / mm
                dets.append(np.array([[cx + (ra - 4) * math.cos(a), cy + (ra - 4) * math.sin(a)], [cx + rb * math.cos(a), cy + rb * math.sin(a)]]))
        S.add(G.circle(cx, cy, rb), f"r{i}bg", details=dets)
        for j in range(mm):
            a = a0 + TAU * j / mm
            if t == "petal":
                S.add(G.petal(cx, cy, a, ra, rb, min(0.48 * sp, 0.6 * h), sharp), f"r{i}p")
            elif t == "petal2":
                S.add(G.petal(cx, cy, a, ra, rb, min(0.48 * sp, 0.6 * h), sharp), f"r{i}p")
                S.add(G.petal(cx, cy, a, ra + h * 0.15, rb - h * 0.3, min(0.22 * sp, 0.3 * h), sharp), f"r{i}q")
            elif t == "dots":
                rd = min(0.34 * h, 0.3 * sp)
                S.add(G.circle(cx + rm * math.cos(a), cy + rm * math.sin(a), rd), f"r{i}d")
            elif t == "scallop":
                rs = min(0.48 * h, 0.62 * sp)
                S.add(G.circle(cx + rm * math.cos(a), cy + rm * math.sin(a), rs), f"r{i}s")
            elif t == "leaves":
                p0 = (cx + (ra + h * 0.08) * math.cos(a), cy + (ra + h * 0.08) * math.sin(a))
                a2 = a + 0.35 * sp / rm
                p1 = (cx + (rb - h * 0.08) * math.cos(a2), cy + (rb - h * 0.08) * math.sin(a2))
                poly, vein = G.leaf(p0, p1, min(0.3 * sp, 0.3 * h), bend=h * 0.08)
                S.add(poly, f"r{i}l", details=[vein])
            elif t == "diamond":
                da = 0.42 * sp / rm
                S.add(np.array([[cx + ra * math.cos(a), cy + ra * math.sin(a)], [cx + rm * math.cos(a + da), cy + rm * math.sin(a + da)],
                                [cx + rb * math.cos(a), cy + rb * math.sin(a)], [cx + rm * math.cos(a - da), cy + rm * math.sin(a - da)]]), f"r{i}m")
            elif t == "teeth":
                da = TAU / mm / 2
                S.add(np.array([[cx + ra * math.cos(a - da), cy + ra * math.sin(a - da)], [cx + rb * math.cos(a), cy + rb * math.sin(a)],
                                [cx + ra * math.cos(a + da), cy + ra * math.sin(a + da)]]), f"r{i}t")
    S.add(G.circle(cx, cy, r0), "center", hint=45)
    ck = rng.choice([5, 6, 8])
    for j in range(ck):
        S.add(G.petal(cx, cy, TAU * j / ck, r0 * 0.3, r0 * 0.92, r0 * 0.3), "center_p")
    S.add(G.circle(cx, cy, r0 * 0.3), "center_c")
    S.params = {"frame": fk, "n": n, "corners": corners, "rings": [[t, _r(a), _r(b), mm] for t, a, b, mm in rings], "sharp": _r(sharp, 2), "off": off}
    return S


# ------------------------------------------------------------------ b. florals
def florals(rng: random.Random, W: int, H: int, detail: int = 0) -> Sketch:
    S = Sketch(W, H)
    m = 42
    mode = rng.choice(["wreath", "vase"])
    fk = rng.choice(["rect", "rounded", "arch"]) if mode == "vase" else rng.choice(["rect", "rounded", "octagon"])
    kinds = ["five", "daisy", "bloom", "tulip"]
    if mode == "wreath":
        inner = border(S, fk, (m, m, W - m, H - m), rng.uniform(22, 34), rng.randint(14, 26), group="border")
        S.add(inner, "bg")
        cx, cy = W / 2, H / 2 + (H - W) * 0.05
        R = min(W, H) * rng.uniform(0.28, 0.33)
        S.add(G.circle(cx, cy, R + 6), "stem", hint=110)
        S.add(G.circle(cx, cy, R - 6), "inner", hint=None)
        nl = rng.randint(22, 32) + 4 * detail
        for j in range(nl):
            a = TAU * j / nl + rng.uniform(-0.05, 0.05)
            side = 1 if j % 2 else -1
            p0 = (cx + R * math.cos(a), cy + R * math.sin(a))
            d = a + side * 0.9 + math.pi / 2 * (1 if side > 0 else -1) * 0.0
            L = rng.uniform(72, 100)
            dirv = a + (0.75 if side > 0 else -0.75)
            out = 1 if j % 4 < 2 else -1
            tip = (p0[0] + L * math.cos(dirv) * out, p0[1] + L * math.sin(dirv) * out)
            poly, vein = G.leaf(p0, tip, rng.uniform(18, 24), bend=rng.uniform(-6, 6))
            S.add(poly, "leaf", hint=110, details=[vein])
        nf = rng.randint(5, 9)
        fk_list = [rng.choice(kinds[:3]) for _ in range(2)]
        a0 = rng.uniform(0, TAU)
        for j in range(nf):
            a = a0 + TAU * j / nf + rng.uniform(-0.08, 0.08)
            kd = fk_list[j % 2]
            flower(S, kd, cx + R * math.cos(a), cy + R * math.sin(a), rng.uniform(62, 88), rng.uniform(0, TAU), rng, f"f{j % 2}")
        bow = rng.random() < 0.5
        if bow:
            bx, by = cx, cy + R + 10
            S.add(np.array([[bx - 8, by], [bx - 50, by + 95], [bx - 28, by + 90], [bx - 20, by + 105]]), "ribbon")
            S.add(np.array([[bx + 8, by], [bx + 50, by + 95], [bx + 28, by + 90], [bx + 20, by + 105]]), "ribbon")
            S.add(G.ellipse(bx - 38, by - 4, 40, 22, -0.25), "bowl")
            S.add(G.ellipse(bx + 38, by - 4, 40, 22, 0.25), "bowl")
            S.add(G.circle(bx, by, 15), "knot")
        ns = rng.randint(3, 6) + detail * 2
        for j in range(ns):
            for _ in range(30):
                rr = math.sqrt(rng.random()) * (R - 95)
                aa = rng.uniform(0, TAU)
                x, y = cx + rr * math.cos(aa), cy + rr * math.sin(aa)
                if all(math.hypot(x - px, y - py) > 100 for px, py in S.params.get("_pts", [])):
                    S.params.setdefault("_pts", []).append((x, y))
                    flower(S, "five", x, y, rng.uniform(36, 46), rng.uniform(0, TAU), rng, "small")
                    break
        pts = S.params.pop("_pts", [])
        S.params = {"mode": mode, "frame": fk, "R": _r(R), "nl": nl, "nf": nf, "kinds": fk_list, "bow": bow, "small": len(pts), "a0": _r(a0, 2)}
        return S
    # vase
    x0, y0, x1, y1 = m, m, W - m, H - m
    F = G.frame(fk, x0, y0, x1, y1)
    yt = H * rng.uniform(0.76, 0.82)
    stripes = []                         # nền tường trơn (sọc cũ làm chìm hoa) → một vùng lớn, được tô màu sáng
    S.add(F, "wall")
    clip_add(S, G.rounded_rect(x0 - 10, yt, x1 + 10, y1 + 10, 0), F, group="table", hint=30)
    cx = W / 2 + rng.uniform(-60, 60)
    yb = yt + (y1 - yt) * 0.45
    hv = H * rng.uniform(0.24, 0.3)
    base, belly, neck, lip = rng.uniform(45, 70), rng.uniform(85, 125), rng.uniform(30, 45), rng.uniform(45, 65)
    t = np.linspace(0, 1, 60)
    r = base + (belly - base) * np.sin(np.pi * np.clip(t / 0.75, 0, 1)) ** 1.2
    r = np.where(t > 0.62, neck + (r - neck) * np.clip((0.82 - t) / 0.2, 0, 1), r)
    r = np.where(t > 0.86, neck + (lip - neck) * (np.clip(t - 0.86, 0, None) / 0.14) ** 1.5, r)
    right = np.c_[cx + r, yb - t * hv]
    vase = np.r_[right, np.c_[cx - r[::-1], yb - t[::-1] * hv]]
    ytop = yb - hv
    nst = rng.randint(6, 9) + detail
    heads = []
    kd = [rng.choice(kinds) for _ in range(3)]
    for j in range(nst):
        a = -math.pi / 2 + (j / (nst - 1) - 0.5) * rng.uniform(1.7, 2.3)
        dist = rng.uniform(0.27, 0.42) * H
        hx, hy = cx + dist * math.cos(a), ytop + dist * math.sin(a) * 0.95
        hx = min(max(hx, x0 + 80), x1 - 80)
        hy = max(hy, y0 + 80)
        heads.append((hx, hy, a))
        mx = cx + (j / (nst - 1) - 0.5) * lip * 1.0
        path = G.bezier((mx, ytop + 20), ((mx + hx) / 2, (ytop + hy) / 2 + 30), (hx, hy), 40)
        S.add(G.thick(path, 9, 6), "stem", hint=110)
        for side in (-1, 1):
            if rng.random() < 0.7:
                k = rng.randint(14, 26)
                p0 = path[k]
                d = path[k + 1] - path[k - 1]
                ang = math.atan2(d[1], d[0]) + side * 0.9
                L = rng.uniform(62, 88)
                poly, vein = G.leaf(p0, (p0[0] + L * math.cos(ang), p0[1] + L * math.sin(ang)), rng.uniform(17, 23))
                S.add(poly, "leaf", hint=110, details=[vein])
    for j, (hx, hy, a) in enumerate(heads):
        k = kd[j % 3]
        flower(S, k, hx, hy, rng.uniform(58, 80), a if k == "tulip" else rng.uniform(0, TAU), rng, f"f{j % 3}")
    nb = rng.randint(2, 4)
    tb = sorted(rng.uniform(0.12, 0.8) for _ in range(nb))
    bands = []
    for u in tb:
        i = int(u * 59)
        bands.append(np.array([[cx - r[i] - 1, yb - t[i] * hv], [cx + r[i] + 1, yb - t[i] * hv]]))
    S.add(vase, "vase", details=bands)
    i = int((tb[0] if tb else 0.4) * 59 * 0.5) + 2
    yd = yb - t[i] * hv
    nd = int(2 * r[i] / 46)
    for j in range(nd):
        x = cx - r[i] + (j + 0.5) * 2 * r[i] / nd
        S.add(G.circle(x, yd - 2, 14), "vdots")
    S.params = {"mode": mode, "frame": fk, "stripes": len(stripes), "vase": [_r(base), _r(belly), _r(neck), _r(lip)], "nst": nst, "kinds": kd,
                "bands": [_r(x, 2) for x in tb], "cx": _r(cx)}
    return S


# ------------------------------------------------------------------ c. stained glass
def stained_glass(rng: random.Random, W: int, H: int, detail: int = 0) -> Sketch:
    S = Sketch(W, H)
    m = 46
    fk = rng.choice(["circle", "rounded", "octagon"] + (["arch", "arch"] if H > W else []))
    bw = rng.uniform(26, 40)
    if fk == "circle":
        d = min(W, H) - 2 * m
        rect = ((W - d) / 2, (H - d) / 2, (W + d) / 2, (H + d) / 2)
    else:
        rect = (m, m, W - m, H - m)
    inner = border(S, fk, rect, bw, rng.randint(12, 28), lw=2.2)
    n = rng.randint(70, 140) + 20 * detail
    mode = rng.choice(["uniform", "radial", "dense"])
    c = G.centroid(inner)
    x0, y0 = inner.min(0)
    x1, y1 = inner.max(0)
    pts = []
    if mode == "radial":
        rings = rng.randint(4, 6)
        pts.append(c)
        Rm = max(x1 - x0, y1 - y0) / 2
        per = max(6, n // rings)
        for i in range(1, rings + 1):
            k = int(per * (0.5 + i / rings))
            for j in range(k):
                a = TAU * j / k + i * 0.3
                rr = Rm * i / (rings + 0.3)
                pts.append(c + rr * np.array([math.cos(a), math.sin(a)]) + np.array([rng.gauss(0, 6), rng.gauss(0, 6)]))
    while len(pts) < n:
        if mode == "dense":
            rr = (rng.random() ** 0.8) * max(x1 - x0, y1 - y0) * 0.6
            a = rng.uniform(0, TAU)
            p = c + rr * np.array([math.cos(a), math.sin(a)])
        else:
            p = np.array([rng.uniform(x0, x1), rng.uniform(y0, y1)])
        pts.append(p)
    P = np.array(pts)
    P = P[G.inside(inner, P)]
    far = 10 * max(W, H)
    ext = np.array([[-far, -far], [far, -far], [-far, far], [far, far], [0, -far], [0, far], [-far, 0], [far, 0]], float) + c
    cells = []
    for it in range(3):
        vor = Voronoi(np.r_[P, ext])
        cells = []
        newP = []
        for i in range(len(P)):
            reg = vor.regions[vor.point_region[i]]
            if not reg or -1 in reg:
                continue
            poly = G.clip_convex(vor.vertices[reg], inner)
            if len(poly) >= 3:
                cells.append(poly)
                newP.append(G.centroid(poly))
        if it < 2:  # 2 vòng Lloyd
            P = np.array(newP)
    for i, poly in enumerate(cells):
        S.add(poly, f"c{i}", lw=2.2)
    med = rng.random() < 0.35
    if med:
        rr = min(x1 - x0, y1 - y0) * rng.uniform(0.13, 0.18)
        S.add(G.circle(c[0], c[1], rr), "med", lw=2.2)
        k = rng.choice([6, 8])
        for j in range(k):
            S.add(G.petal(c[0], c[1], TAU * j / k, rr * 0.25, rr * 0.92, rr * 0.3), "med_p", lw=2.0)
        S.add(G.circle(c[0], c[1], rr * 0.25), "med_c", lw=2.0)
    S.params = {"frame": fk, "bw": _r(bw), "n": n, "mode": mode, "med": med, "cells": len(cells), "seedpts": [_r(v) for v in P[:6].ravel()]}
    return S


# ------------------------------------------------------------------ d. landscape
def _cloud(x, y, w, rng):
    nb = rng.randint(3, 5)
    xs = np.linspace(x - w / 2, x + w / 2, 80)
    top = np.full_like(xs, y)
    for j in range(nb):
        bx = x - w / 2 + w * (j + 0.5) / nb + rng.uniform(-8, 8)
        br = w / nb * rng.uniform(0.55, 0.85) * (1.25 if 0 < j < nb - 1 else 1)
        d = br ** 2 - (xs - bx) ** 2
        top = np.where(d > 0, np.minimum(top, y - np.sqrt(np.maximum(d, 0)) * 0.9), top)
    top = np.minimum(top, y - 1)
    return np.r_[np.c_[xs, top], [[x + w / 2, y + 4], [x - w / 2, y + 4]]]


def _crescent(sx, sy, rs):
    moon = G.circle(sx, sy, rs, 90)
    cut = G.circle(sx + rs * 0.45, sy - rs * 0.25, rs * 0.85, 90)
    a = G.inside(cut, moon)
    b = G.inside(moon, cut)
    if a.all() or not a.any() or not b.any():
        return moon
    i = int(np.flatnonzero(a & ~np.roll(a, -1))[0]) + 1   # đầu đoạn ngoài vết cắt
    keep = np.roll(moon, -i, 0)[~np.roll(a, -i)]
    j = int(np.flatnonzero(~b & np.roll(b, -1))[0]) + 1   # đầu đoạn vết cắt nằm trong trăng
    arc = np.roll(cut, -j, 0)[np.roll(b, -j)]
    return np.r_[keep, arc[::-1]]


def landscape(rng: random.Random, W: int, H: int, detail: int = 0) -> Sketch:
    S = Sketch(W, H)
    m = 44
    fk = rng.choice(["rect", "rounded"] + (["arch"] if H > W else ["circle"]))
    if fk == "circle":
        d = min(W, H) - 2 * m
        F = G.frame("circle", (W - d) / 2, (H - d) / 2, (W + d) / 2, (H + d) / 2)
    else:
        F = G.frame(fk, m, m, W - m, H - m)
    x0, y0 = F.min(0)
    x1, y1 = F.max(0)
    night = rng.random() < 0.3
    S.add(F, "sky", hint=225 if night else 200, lw=1.2)
    sx, sy = rng.uniform(x0 + 0.2 * (x1 - x0), x1 - 0.2 * (x1 - x0)), y0 + (y1 - y0) * rng.uniform(0.15, 0.24)
    rs = rng.uniform(45, 70)
    if night:
        for j in range(rng.randint(5, 9)):
            px, py = rng.uniform(x0 + 40, x1 - 40), rng.uniform(y0 + 30, y0 + (y1 - y0) * 0.4)
            if math.hypot(px - sx, py - sy) > rs * 1.8:
                clip_add(S, G.star(px, py, 10, 24, 5), F, group="star", hint=50)
        S.add(_crescent(sx, sy, rs), "moon", hint=50)
        sun_kind = "moon"
    else:
        sun_kind = rng.choice(["rays", "ring"])
        if sun_kind == "rays":
            k = rng.randint(10, 16)
            for j in range(k):
                a = TAU * j / k
                da = TAU / k * 0.28
                clip_add(S, np.array([[sx + rs * 1.2 * math.cos(a - da), sy + rs * 1.2 * math.sin(a - da)], [sx + rs * 1.85 * math.cos(a), sy + rs * 1.85 * math.sin(a)],
                                      [sx + rs * 1.2 * math.cos(a + da), sy + rs * 1.2 * math.sin(a + da)]]), F, group="ray", hint=40)
        else:
            clip_add(S, G.circle(sx, sy, rs * 1.4), F, group="halo", hint=40)
        S.add(G.circle(sx, sy, rs), "sun", hint=48)
    nc = rng.randint(2, 4)
    for j in range(nc):
        for _ in range(20):
            cxx, cyy, cw = rng.uniform(x0 + 90, x1 - 90), y0 + (y1 - y0) * rng.uniform(0.12, 0.36), rng.uniform(120, 210)
            if abs(cxx - sx) > cw / 2 + rs + 10 or abs(cyy - sy) > rs + 40:
                clip_add(S, _cloud(cxx, cyy, cw, rng), F, group="cloud", hint=210)
                break
    for j in range(rng.randint(2, 5)):
        bx, by, bs = rng.uniform(x0 + 60, x1 - 60), y0 + (y1 - y0) * rng.uniform(0.1, 0.35), rng.uniform(10, 18)
        S.strokes.append((G.bezier((bx - bs, by - bs * 0.4), (bx - bs * 0.5, by - bs * 0.9), (bx, by), 12), 0.9))
        S.strokes.append((G.bezier((bx, by), (bx + bs * 0.5, by - bs * 0.9), (bx + bs, by - bs * 0.4), 12), 0.9))
    nh = rng.randint(3, 4)
    xs = np.linspace(x0 - 20, x1 + 20, 120)
    profiles = []
    house_on = nh - 1
    for li in range(nh):
        base = y0 + (y1 - y0) * (0.45 + 0.12 * li + rng.uniform(-0.02, 0.02))
        a1, f1, p1 = rng.uniform(15, 45), rng.uniform(0.004, 0.009), rng.uniform(0, TAU)
        a2, f2, p2 = rng.uniform(5, 15), rng.uniform(0.012, 0.02), rng.uniform(0, TAU)
        prof = base + a1 * np.sin(f1 * xs + p1) + a2 * np.sin(f2 * xs + p2)
        if li == house_on:
            prof = base + 0.3 * (prof - base)
        profiles.append(prof)
        hill = np.r_[np.c_[xs, prof], [[x1 + 20, y1 + 20], [x0 - 20, y1 + 20]]]
        dets = []
        if li == nh - 2 and rng.random() < 0.7:
            for k in range(1, 4):
                ln = np.c_[xs, prof + 42 * k + 6 * np.sin(0.01 * xs + k)]
                ln = ln[G.inside(G.shrink(F, 1.5), ln)]     # khung lồi → phần trong khung liền một đoạn
                if len(ln) > 2:
                    a_ = math.atan2(*(ln[0] - ln[1])[::-1])
                    b_ = math.atan2(*(ln[-1] - ln[-2])[::-1])
                    dets.append(np.r_[[G.ray_hit(F, ln[0], a_)], ln, [G.ray_hit(F, ln[-1], b_)]])
        clip_add(S, hill, F, group=f"hill{li}", hint=[100, 125, 80, 140][li % 4], details=dets)
        # cây trên đồi này
        nt = rng.randint(2, 4) + (detail if li < house_on else 0)
        for _ in range(nt if li < house_on else rng.randint(0, 2)):
            tx = rng.uniform(x0 + 60, x1 - 60)
            ty = float(np.interp(tx, xs, prof)) + 6
            if ty > y1 - 30:
                continue
            sc = rng.uniform(0.9, 1.35) * (0.85 + 0.15 * li)
            if rng.random() < 0.5:
                clip_add(S, G.rounded_rect(tx - 6 * sc, ty - 55 * sc, tx + 6 * sc, ty, 2), F, group="trunk", hint=25)
                rr = 34 * sc
                tt = np.linspace(0, TAU, 60, endpoint=False)
                rad = rr * (1 + 0.07 * np.sin(7 * tt + tx))
                clip_add(S, np.c_[tx + rad * np.cos(tt), ty - 55 * sc - rr * 0.7 + rad * np.sin(tt)], F, group="canopy", hint=110)
            else:
                clip_add(S, G.rounded_rect(tx - 5 * sc, ty - 25 * sc, tx + 5 * sc, ty, 1), F, group="trunk", hint=25)
                for k, (w_, h_) in enumerate(((44, 50), (36, 44), (26, 38))):
                    yb = ty - 20 * sc - k * 26 * sc
                    clip_add(S, np.array([[tx - w_ * sc, yb], [tx, yb - h_ * sc], [tx + w_ * sc, yb]]), F, group="pine", hint=130)
    # nhà trên đồi trước
    prof = profiles[house_on]
    hw_, hh = rng.uniform(200, 250), rng.uniform(125, 160)
    hx = rng.uniform(x0 + 120 + hw_ / 2, x1 - 120 - hw_ / 2)
    hy = float(np.interp(hx, xs, prof)) + 25
    S.add(G.rounded_rect(hx + hw_ * 0.18, hy - hh - 75, hx + hw_ * 0.32, hy - hh, 0), "chimney", hint=10)
    S.add(G.rounded_rect(hx - hw_ / 2, hy - hh, hx + hw_ / 2, hy, 0), "house", hint=35)
    roof = rng.choice(["tri", "trap"])
    if roof == "tri":
        S.add(np.array([[hx - hw_ / 2 - 18, hy - hh], [hx, hy - hh - 80], [hx + hw_ / 2 + 18, hy - hh]]), "roof", hint=5)
    else:
        S.add(np.array([[hx - hw_ / 2 - 18, hy - hh], [hx - hw_ / 2 + 25, hy - hh - 65], [hx + hw_ / 2 - 25, hy - hh - 65], [hx + hw_ / 2 + 18, hy - hh]]), "roof", hint=5)
    dw, dh = 46, 74
    dxp = hx + rng.choice([-1, 1]) * hw_ * 0.22
    S.add(G.rounded_rect(dxp - dw / 2, hy - dh, dxp + dw / 2, hy, 3), "door", hint=20)
    S.add(G.circle(dxp + dw * 0.28, hy - dh * 0.45, 3.5), "knob", fill=False)
    wx = hx - (dxp - hx) * 1.0
    ws = 64
    cyw = hy - hh * 0.6
    S.add(G.rounded_rect(wx - ws / 2, cyw - ws / 2, wx + ws / 2, cyw + ws / 2, 2), "window", hint=200,
          details=[np.array([[wx, cyw - ws / 2], [wx, cyw + ws / 2]]), np.array([[wx - ws / 2, cyw], [wx + ws / 2, cyw]])])
    if roof == "tri":
        S.add(G.circle(hx, hy - hh - 32, 19), "attic", hint=200)
    # bụi cây trên đồi trước (thêm theo detail)
    for _ in range(rng.randint(2, 4) + 2 * detail):
        bx = rng.uniform(x0 + 50, x1 - 50)
        if abs(bx - hx) < hw_ / 2 + 40:
            continue
        by = float(np.interp(bx, xs, prof)) + rng.uniform(20, 70)
        rr = rng.uniform(24, 34)
        tt = np.linspace(0, TAU, 48, endpoint=False)
        rad = rr * (1 + 0.1 * np.sin(5 * tt + bx))
        clip_add(S, np.c_[bx + rad * np.cos(tt) * 1.3, by + rad * np.sin(tt)], F, group="bush", hint=115)
    # lối đi
    pl = G.bezier((dxp - 14, hy), (dxp - 60, (hy + y1) / 2), (dxp - 120, y1 + 20), 30)
    pr = G.bezier((dxp + 14, hy), (dxp + 30, (hy + y1) / 2), (dxp + 60, y1 + 20), 30)
    clip_add(S, np.r_[pl, pr[::-1]], F, group="path", hint=38)
    fence = rng.random() < 0.65
    if fence:
        yf = y1 - rng.uniform(70, 110)
        clip_add(S, G.rounded_rect(x0 - 10, yf - 46, x1 + 10, yf - 28, 0), F, group="rail", hint=28)
        clip_add(S, G.rounded_rect(x0 - 10, yf - 18, x1 + 10, yf, 0), F, group="rail", hint=28)
        npst = rng.randint(8, 11)
        for k in range(npst):
            px = x0 + (x1 - x0) * (k + 0.5) / npst
            clip_add(S, np.array([[px - 13, yf + 22], [px - 13, yf - 60], [px, yf - 76], [px + 13, yf - 60], [px + 13, yf + 22]]), F, group="post", hint=30)
    else:
        for k in range(rng.randint(5, 9)):
            fx = x0 + (x1 - x0) * (k + 0.5) / 8 + rng.uniform(-20, 20)
            fy = y1 - rng.uniform(40, 80)
            flower(S, "five", fx, fy, rng.uniform(30, 38), rng.uniform(0, TAU), rng, "wild")
    S.params = {"frame": fk, "night": night, "sun": [sun_kind, _r(sx), _r(sy), _r(rs)], "clouds": nc, "hills": nh, "house": [_r(hx), _r(hw_), _r(hh), roof],
                "fence": fence}
    return S


# ------------------------------------------------------------------ e. pattern
def pattern(rng: random.Random, W: int, H: int, detail: int = 0) -> Sketch:
    S = Sketch(W, H)
    m = 44
    fk = rng.choice(["circle", "rounded", "octagon"] + (["arch"] if H > W else ["rect"]))
    if fk == "circle":
        d = min(W, H) - 2 * m
        rect = ((W - d) / 2, (H - d) / 2, (W + d) / 2, (H + d) / 2)
    else:
        rect = (m, m, W - m, H - m)
    inner = border(S, fk, rect, rng.uniform(24, 36), rng.randint(12, 26))
    S.add(inner, "bg")
    F = inner
    x0, y0 = F.min(0)
    x1, y1 = F.max(0)
    kind = rng.choice(["scales", "waves", "hex", "diamonds"])      # "leaves" bỏ (lá dày, khó nhìn)
    s = 1 - 0.12 * detail
    info: dict = {}
    if kind == "scales":
        r = rng.uniform(38, 52) * s
        inner_k = rng.choice(["circle", "petal", "none"])
        rows = int((y1 - y0) / r) + 3
        for i in range(rows):
            y = y0 - r * 0.5 + i * r
            off = r if i % 2 else 0
            x = x0 - r * 2 + off
            while x < x1 + r * 2:
                clip_add(S, G.circle(x, y, r), F, group="scale")
                if inner_k == "circle":
                    clip_add(S, G.circle(x, y + r * 0.3, r * 0.5), F, group="scale_in")
                elif inner_k == "petal":
                    clip_add(S, G.petal(x, y + r * 0.85, -math.pi / 2, 0, r * 1.2, r * 0.3), F, group="scale_in")
                x += 2 * r
        info = {"r": _r(r), "inner": inner_k}
    elif kind == "waves":
        h = rng.uniform(55, 75) * s
        lam = rng.uniform(130, 210)
        amp = h * rng.uniform(0.25, 0.42)
        ph = rng.uniform(0.3, 1.2)
        xs = np.linspace(x0 - 20, x1 + 20, 160)
        nb = int((y1 - y0) / h) + 3
        dots = rng.choice([2, 3])          # chấm trong dải: mỗi λ/2 hoặc λ/3
        for k in range(nb):
            ya = y0 - h + k * h + amp * np.sin(TAU * xs / lam + k * ph)
            yb = y0 - h + (k + 1) * h + amp * np.sin(TAU * xs / lam + (k + 1) * ph)
            clip_add(S, np.r_[np.c_[xs, ya], np.c_[xs, yb][::-1]], F, group=f"wave{k % 3}")
            if dots:
                for xd in np.arange(x0 + lam / 4, x1, lam / dots):
                    yd = (np.interp(xd, xs, ya) + np.interp(xd, xs, yb)) / 2
                    clip_add(S, G.circle(xd, yd, min(11, h * 0.18)), F, group="wdot")
        info = {"h": _r(h), "lam": _r(lam), "amp": _r(amp), "ph": _r(ph, 2), "dots": dots}
    elif kind == "hex":
        r = rng.uniform(40, 58) * s
        w = math.sqrt(3) * r
        ins = rng.choice(["hex", "dot", "flower"])
        i = 0
        y = y0 - r
        while y < y1 + r:
            x = x0 - w + (w / 2 if i % 2 else 0)
            j = 0
            while x < x1 + w:
                clip_add(S, G.regular(x, y, r, 6, math.pi / 6), F, group=f"hex{(i + 2 * j) % 3}")
                if (i + j) % 2 == 0:
                    if ins == "hex":
                        clip_add(S, G.regular(x, y, r * 0.5, 6, math.pi / 6), F, group="hin")
                    elif ins == "dot":
                        clip_add(S, G.circle(x, y, r * 0.3), F, group="hin")
                    else:
                        for q in range(6):
                            clip_add(S, G.petal(x, y, TAU * q / 6, r * 0.15, r * 0.7, r * 0.17), F, group="hin")
                x += w
                j += 1
            y += 1.5 * r
            i += 1
        info = {"r": _r(r), "ins": ins}
    elif kind == "leaves":
        sp = rng.uniform(80, 105) * s
        a0 = rng.uniform(0, math.pi)
        alt = rng.random() < 0.5
        i = 0
        y = y0
        while y < y1 + sp:
            x = x0 + (sp / 2 if i % 2 else 0)
            while x < x1 + sp:
                a = a0 + (math.pi / 2 if alt and i % 2 else 0)
                L = sp * 0.85
                p0 = (x - L / 2 * math.cos(a), y - L / 2 * math.sin(a))
                p1 = (x + L / 2 * math.cos(a), y + L / 2 * math.sin(a))
                poly, vein = G.leaf(p0, p1, sp * 0.2, bend=sp * 0.05)
                q = G.clip_convex(poly, F)
                if len(q) >= 3 and abs(G.area(q)) > 0.9 * abs(G.area(poly)):
                    S.add(poly, f"leaf{i % 2}", hint=110, details=[vein])
                cdx, cdy = x + sp / 2, y + sp / 4
                clip_add(S, G.circle(cdx, cdy, sp * 0.1), F, group="ldot")
                x += sp
            y += sp * 0.75
            i += 1
        info = {"sp": _r(sp), "a0": _r(a0, 2), "alt": alt}
    else:  # diamonds
        a = rng.uniform(42, 60) * s
        b = a * rng.uniform(1.2, 1.6)
        dots = rng.random() < 0.7
        i = 0
        y = y0 - b
        while y < y1 + b:
            x = x0 - a + (a if i % 2 else 0)
            j = 0
            while x < x1 + 2 * a:
                clip_add(S, np.array([[x, y - b], [x + a, y], [x, y + b], [x - a, y]]), F, group=f"dia{(i + j) % 2 + 2 * (i % 2)}")
                x += 2 * a
                j += 1
            y += b
            i += 1
        if dots:
            i = 0
            y = y0 - b
            while y < y1 + b:
                x = x0 - a + (0 if i % 2 else a)
                while x < x1 + 2 * a:
                    clip_add(S, G.circle(x, y, a * 0.2), F, group="ddot")
                    x += 2 * a
                y += b
                i += 1
        info = {"a": _r(a), "b": _r(b), "dots": dots}
    S.params = {"frame": fk, "kind": kind, **info}
    return S


FAMILIES = {"mandala": mandala, "florals": florals, "stained_glass": stained_glass, "landscape": landscape, "pattern": pattern}
for _n, _b in FAMILIES.items():
    register(_n, _b, kind="family")


ASPECT_H = {"square": 1000, "4:5": 1250, "3:4": 1333, "5:4": 800}   # tỉ lệ trang → chiều cao (rộng 1000 đơn vị)


def build_sketch(family: str, seed: int, aspect: str, detail: int = 0) -> Sketch:
    W, H = 1000, ASPECT_H.get(aspect, 1000)
    rng = random.Random(seed * 1_000_003 + detail * 7919 + sum(map(ord, family)))
    S = get(family).builder(rng, W, H, detail)
    S.params = {"aspect": aspect, "detail": detail, **S.params}
    return S


def build_page(family: str, seed: int, aspect: str, A: dict, palette: str | None = None):
    """Trang hoàn chỉnh (xác định theo seed). Thiếu vùng → tăng độ chi tiết (tối đa 2 lần)."""
    from .conf import palette_rgb
    from .page import Page
    lo = int(A["pages"]["min_regions"])
    pg = None
    best = None
    for att in range(6):   # thiếu vùng → tăng chi tiết; vẫn thiếu → biến thể seed (vẫn xác định theo seed)
        sub = seed if att < 3 else seed + 104729 * (att - 2)
        pg = Page(build_sketch(family, sub, aspect, min(att, 2)), family, seed, aspect, A)
        if best is None or pg.N > best.N:
            best = pg
        if pg.N >= lo:
            break
    pg = best
    if palette:
        pg.colorize(palette_rgb(A, palette), A, palette)
    return pg
