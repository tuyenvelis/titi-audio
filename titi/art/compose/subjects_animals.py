"""Chủ thể: con vật (dễ thương, khối to, vùng kín ≥ 7 đơn vị thiết kế). Toạ độ thiết kế ~100 đơn vị, y hướng xuống."""
from __future__ import annotations

import math

import numpy as np

from .. import geom as G
from . import kit as K
from .catalog import subject

FUR, CREAM, PINK, GREEN, BLUE, WOOD = 30, 40, 350, 110, 205, 28


def _face(P, x, y, w, *, sleepy=False, mouth=True, whiskers=True, nose=True):
    """Mắt/mũi/miệng/râu bằng nét (không tạo vùng nhỏ). w = nửa khoảng cách hai mắt."""
    for sx in (-1, 1):
        ex = x + sx * w
        if sleepy:
            P.arc(ex, y - 1.5, 4.2, 0.35, math.pi - 0.35, 1.25)
        else:
            P.dot(ex, y, 2.6)
    if nose:
        P.dot(x, y + w * 0.55, 1.5)
    if mouth:
        my = y + w * 0.55 + 2.2
        P.arc(x - 2.4, my, 2.4, 0.2, math.pi - 0.2, 1.0)
        P.arc(x + 2.4, my, 2.4, 0.2, math.pi - 0.2, 1.0)
    if whiskers:
        for sx in (-1, 1):
            for dy in (-1.5, 2.0):
                P.line([(x + sx * (w * 2.15), y + w * 0.55 + dy), (x + sx * (w * 3.2), y + w * 0.45 + dy * 2.2)], 0.85)


def _ear(P, x0, y0, tip, x1, y1, g, hint=None):
    P.blob([(x0, y0), ((x0 + tip[0]) / 2 - 1, (y0 + tip[1]) / 2), tip, ((x1 + tip[0]) / 2 + 1, (y1 + tip[1]) / 2), (x1, y1)], g, hint, n=6)


# ------------------------------------------------------------------ mèo ngồi
@subject("cat", variants=4, group="cat", tags=("cozy", "animal"), prefer={"bg": ["shelf", "table", "rings", "polka"], "scatter": ["hearts", "stars"]})
def cat(P, rng, v):
    # đuôi (sau thân)
    if v == 2:
        path = G.bezier((24, 92), (52, 100), (38, 70), 30)
        P.add(G.thick(path, 10, 8), "tail", FUR)
    else:
        path = G.bezier((26, 88), (60, 86), (50, 50), 30)
        P.add(G.thick(path, 10, 9), "tail", FUR)
        P.circle(50, 50, 5, "tail", FUR)
    body = [(-15, 34), (15, 34), (27, 56), (33, 80), (29, 96), (0, 100), (-29, 96), (-33, 80), (-27, 56)]
    P.blob(body, "body", FUR)
    P.ellipse(0, 66, 12, 19, "chest", CREAM)
    for sx in (-1, 1):
        P.ellipse(sx * 11, 96, 9.5, 6.5, "paw", CREAM)
    if v == 2:   # đuôi quấn trước chân
        path = G.bezier((30, 100), (8, 114), (-24, 104), 30)
        P.add(G.thick(path, 9, 7.5), "tail2", FUR)
    # tai rồi đầu
    _ear(P, -25, 14, (-24, -14), -5, 2, "ear", FUR)
    _ear(P, 25, 14, (24, -14), 5, 2, "ear", FUR)
    P.blob([(-28, 18), (-22, 2), (0, -3), (22, 2), (28, 18), (22, 34), (0, 39), (-22, 34)], "head", FUR)
    for sx in (-1, 1):
        P.ellipse(sx * 15, 27, 6.2, 5.0, "cheek", PINK)
    _face(P, 0, 18, 10, sleepy=(v == 3))
    if v == 1:   # vòng cổ + chuông
        P.add(G.thick(G.bezier((-17, 38), (0, 46), (17, 38), 20), 7.5), "collar", 0)
        P.circle(0, 48, 6.2, "bell", 50)
        P.line([(-3.2, 47), (3.2, 47)], 0.9)
    if v == 2 or v == 3:   # vằn trán
        for dx in (-5, 0, 5):
            P.line([(dx, 4), (dx * 0.8, 10)], 1.1)
    return {"pose": "sit"}


# ------------------------------------------------------------------ mèo ngủ cuộn tròn
@subject("sleeping_cat", variants=3, group="cat", tags=("cozy", "night", "animal"),
         prefer={"bg": ["night", "rings", "polka", "clouds"], "scatter": ["stars", "moons"]})
def sleeping_cat(P, rng, v):
    if v == 2:   # nằm trên gối
        P.blob([(-56, 42), (-30, 34), (30, 34), (56, 42), (60, 62), (30, 72), (-30, 72), (-60, 62)], "pillow", 210)
    P.blob([(-48, 30), (-40, 6), (-12, -6), (22, -4), (46, 10), (52, 34), (36, 52), (0, 56), (-34, 52)], "body", FUR)
    # đuôi vòng trước thân
    path = G.bezier((44, 40), (20, 66), (-30, 54), 36)
    P.add(G.thick(path, 10, 8), "tail", FUR)
    P.circle(-30, 54, 4.6, "tail", FUR)
    # đầu tựa bên trái
    hx, hy = -26, 22
    _ear(P, hx - 18, hy - 6, (hx - 24, hy - 26), hx - 5, hy - 14, "ear", FUR)
    _ear(P, hx + 6, hy - 15, (hx + 14, hy - 30), hx + 18, hy - 8, "ear", FUR)
    P.blob([(hx - 22, hy), (hx - 16, hy - 14), (hx, hy - 17), (hx + 16, hy - 12), (hx + 22, hy + 2), (hx + 14, hy + 15), (hx - 2, hy + 18), (hx - 17, hy + 13)],
           "head", FUR)
    for sx in (-1, 1):
        P.ellipse(hx + sx * 12, hy + 7, 6.2, 5.0, "cheek", PINK)
    _face(P, hx, hy, 8, sleepy=True, whiskers=(v != 1))
    P.ellipse(hx + 4, hy + 22, 9, 6, "paw", CREAM)
    if v == 1:   # vằn lưng
        for k, (x, y) in enumerate([(4, -4), (18, -2), (32, 6)]):
            P.line([(x, y), (x - 3, y + 9)], 1.2)
    # "z z"
    for k, (x, y, s) in enumerate([(8, -26, 5), (18, -38, 6.5)]):
        P.line([(x, y), (x + s, y), (x, y + s), (x + s, y + s)], 1.1)
    return {"pose": "curl", "pillow": v == 2}


# ------------------------------------------------------------------ tiện ích chung
def _mirror(pts):
    return [(-x, y) for x, y in pts]


def _branch(P, x0, y0, x1, y1, bend=-6, w=10, leaves=2, g="branch"):
    path = G.bezier((x0, y0), ((x0 + x1) / 2, (y0 + y1) / 2 + bend), (x1, y1), 30)
    P.add(G.thick(path, w, w * 0.8), g, WOOD)
    for k in range(leaves):
        t = 0.82 if k == 0 else 0.12
        i = int(t * 29)
        px, py = path[i]
        sgn = -1 if k == 0 else 1
        tip = (px + sgn * 8 + (14 if k == 0 else -14), py - 18)
        poly, vein = G.leaf((px, py - 2), tip, 7)
        P.add(poly, "leaf", GREEN)
    return path


def _small_flower(P, x, y, R, g="bloom", rot=0.3, hint=PINK):
    out, _divs, cen = K.flower_shape(x, y, R, 5, rot)
    P.add(out, g, hint)
    P.add(cen, g + "c", 48)


# ------------------------------------------------------------------ cú mèo
@subject("owl", variants=4, group="owl", tags=("night", "animal", "forest"),
         prefer={"bg": ["night", "rings", "clouds", "polka"], "scatter": ["stars", "moons", "leaves"]})
def owl(P, rng, v):
    if v == 2:
        P.add(K.crescent(34, -6, 26, 0.6, -2.4), "moon", 50)
    _branch(P, -58, 94, 58, 90, leaves=2)
    # tai lông (sau thân)
    P.blob([(-28, 0), (-34, -30), (-8, -14)], "tuft", FUR, n=6)
    P.blob([(28, 0), (34, -30), (8, -14)], "tuft", FUR, n=6)
    P.blob([(-30, 10), (-20, -12), (0, -18), (20, -12), (30, 10), (32, 45), (24, 74), (0, 86), (-24, 74), (-32, 45)], "body", FUR)
    P.ellipse(0, 54, 18, 25, "belly", CREAM)
    for row, (yy, n) in enumerate([(42, 3), (54, 4), (66, 3)]):
        for j in range(n):
            xx = (j - (n - 1) / 2) * 8.5
            P.arc(xx, yy - 3, 3.6, 0.5, math.pi - 0.5, 1.0)
    for sx in (-1, 1):
        P.ellipse(sx * 30, 46, 9, 22, "wing", FUR, rot=-sx * 0.22)
    for sx in (-1, 1):
        P.circle(sx * 12, 8, 11, "eye", 50)
        if v == 1:
            P.arc(sx * 12, 6, 6, 0.4, math.pi - 0.4, 1.3)
        else:
            P.dot(sx * 12 + 1.5, 9, 4.2)
    P.blob([(-7.5, 15), (7.5, 15), (0, 29)], "beak", 35, n=5)
    for sx in (-1, 1):
        P.ellipse(sx * 11, 89, 7.5, 5.4, "foot", 35)
    if v == 3:   # khăn quàng
        P.add(G.thick(G.bezier((-26, 30), (0, 38), (26, 30), 20), 10), "scarf", 0)
        P.blob([(10, 32), (20, 31), (22, 52), (12, 52)], "scarf", 0, n=4)
    return {"moon": v == 2, "sleepy": v == 1}


# ------------------------------------------------------------------ cáo
def _fox_head(P, hx, hy, sleepy=False):
    _ear(P, hx - 28, hy + 4, (hx - 26, hy - 30), hx - 6, hy - 6, "ear", 25)
    _ear(P, hx + 28, hy + 4, (hx + 26, hy - 30), hx + 6, hy - 6, "ear", 25)
    P.blob([(hx - 32, hy + 6), (hx - 20, hy - 6), (hx, hy - 8), (hx + 20, hy - 6), (hx + 32, hy + 6), (hx + 18, hy + 24), (hx, hy + 34),
            (hx - 18, hy + 24)], "head", 25)
    P.blob([(hx - 18, hy + 14), (hx, hy + 9), (hx + 18, hy + 14), (hx + 9, hy + 27), (hx, hy + 34), (hx - 9, hy + 27)], "muzzle", CREAM)
    for sx in (-1, 1):
        if sleepy:
            P.arc(hx + sx * 11, hy + 4, 4.4, 0.35, math.pi - 0.35, 1.25)
        else:
            P.dot(hx + sx * 11, hy + 5, 2.8)
    P.dot(hx, hy + 31, 2.8)


@subject("fox", variants=3, group="fox", tags=("forest", "animal", "cozy"),
         prefer={"bg": ["hills", "rings", "polka", "night"], "scatter": ["leaves", "stars", "flowers"]})
def fox(P, rng, v):
    if v == 2:   # cáo ngủ cuộn tròn
        P.blob([(-50, 30), (-42, 6), (-12, -4), (24, -2), (48, 12), (54, 34), (38, 52), (0, 56), (-36, 52)], "body", 25)
        path = G.bezier((48, 40), (20, 64), (-36, 62), 36)
        P.add(G.thick(path, 18, 15), "tail", 25)
        P.circle(-38, 58, 10, "tailtip", CREAM)
        _fox_head(P, -18, 8, sleepy=True)
        for k, (x, y, s) in enumerate([(14, -22, 5), (24, -34, 6.5)]):
            P.line([(x, y), (x + s, y), (x, y + s), (x + s, y + s)], 1.1)
        return {"pose": "curl"}
    P.blob([(16, 98), (44, 100), (64, 86), (70, 60), (62, 38), (50, 34), (46, 48), (52, 68), (40, 84), (20, 86)], "tail", 25)
    P.blob([(70, 60), (62, 38), (50, 34), (46, 48), (58, 52)], "tailtip", CREAM, n=6)
    P.blob([(-15, 30), (15, 30), (27, 56), (31, 80), (27, 96), (0, 100), (-27, 96), (-31, 80), (-27, 56)], "body", 25)
    P.blob([(-12, 40), (12, 40), (14, 64), (0, 80), (-14, 64)], "chest", CREAM)
    for sx in (-1, 1):
        P.ellipse(sx * 11, 96, 9.5, 6.5, "paw", 20)
    _fox_head(P, 0, 6, sleepy=(v == 1))
    if v == 1:
        P.add(G.thick(G.bezier((-20, 36), (0, 46), (20, 36), 20), 10), "scarf", 0)
    return {"pose": "sit"}


# ------------------------------------------------------------------ thỏ
@subject("rabbit", variants=4, group="rabbit", tags=("garden", "animal", "cozy"),
         prefer={"bg": ["hills", "polka", "rings", "clouds"], "scatter": ["flowers", "hearts", "petals"]})
def rabbit(P, rng, v):
    if v == 1:   # củ cà rốt bên cạnh
        P.blob([(30, 54), (48, 54), (42, 98), (38, 100)], "carrot", 28, n=6)
        for dx in (-7, 7):
            poly, _ = G.leaf((39, 55), (39 + dx * 1.6, 32), 6.5)
            P.add(poly, "carrotleaf", GREEN)
        for yy in (66, 78):
            P.line([(33, yy), (39, yy + 2)], 1.0)
    if v == 2:
        P.ellipse(-12, -22, 7.5, 24, "ear", FUR, rot=-0.15)
        P.ellipse(24, 0, 7.5, 22, "ear", FUR, rot=1.05)
    else:
        P.ellipse(-11, -22, 7.5, 24, "ear", FUR, rot=-0.15)
        P.ellipse(11, -22, 7.5, 24, "ear", FUR, rot=0.15)
    P.blob([(-20, 40), (20, 40), (30, 70), (28, 95), (0, 100), (-28, 95), (-30, 70)], "body", FUR)
    P.ellipse(0, 76, 13, 17, "belly", CREAM)
    for sx in (-1, 1):
        P.ellipse(sx * 17, 97, 11, 6, "foot", CREAM)
        P.ellipse(sx * 9, 56, 6, 8.5, "arm", FUR)
    P.ellipse(0, 22, 25, 20, "head", FUR)
    for sx in (-1, 1):
        P.ellipse(sx * 15, 30, 6.2, 5.0, "cheek", PINK)
    _face(P, 0, 21, 9, sleepy=(v == 3), whiskers=False)
    return {"pose": "sit", "carrot": v == 1}


# ------------------------------------------------------------------ chim trên cành
def _bird(P, x, y, sc=1.0, d=1, g="bird", sing=False):
    def T(pts):
        return [(x + d * px * sc, y + py * sc) for px, py in pts]
    P.blob(T([(18, -4), (42, -16), (44, -4), (22, 6)]), g + "tail", BLUE, n=6)
    bl = np.array(T([(-23.4, 10.6), (-6, 8), (10, 11.5), (13.6, 18.4)]))
    P.add(K.ell(x, y, 27 * sc, 21.5 * sc), g + "body", BLUE, details=[K.spline(bl, False, 8)])
    P.blob(T([(2, -4), (20, -6), (25, 3), (8, 7)]), g + "wing", BLUE, n=6)
    P.add(K.circ(x - d * 17 * sc, y - 16 * sc, 14 * sc), g + "head", BLUE)
    P.poly(T([(-27, -24), (-43, -16), (-27, -8)]), g + "beak", 35)
    P.dot(x - d * 20 * sc, y - 19 * sc, 2.4 * sc)
    if sc >= 0.95:
        P.add(K.ell(x - d * 12 * sc, y - 9 * sc, 6.2 * sc, 5.0 * sc), g + "cheek", PINK)
    for k in (-1, 1):
        P.line(T([(k * 6 - 2, 17), (k * 6 - 3, 24)]), 1.2)
    if sing:
        nx, ny = x - d * 46 * sc, y - 36 * sc
        P.dot(nx, ny + 8, 2.6)
        P.line([(nx + 2.3, ny + 8), (nx + 2.3, ny - 4), (nx + d * 7, ny - 2)], 1.1)


@subject("bird", variants=3, group="bird", tags=("garden", "animal", "spring"),
         prefer={"bg": ["clouds", "rays", "polka", "diagonal"], "scatter": ["petals", "flowers", "leaves", "hearts"]})
def bird(P, rng, v):
    path = _branch(P, -56, 30, 56, 22, bend=8, w=10, leaves=0 if v == 1 else 2)
    if v == 1:
        _bird(P, -26, -2, 0.95, 1, "b1")
        _bird(P, 28, -4, 0.95, -1, "b2")
        P.add(K.heart(0, -44, 20), "heart", PINK)
    else:
        _bird(P, 0, -6, 1.2, 1, "b1", sing=(v == 2))
    if v != 1:
        for k, t in enumerate((0.2, 0.75)):
            px, py = path[int(t * 29)]
            _small_flower(P, px, py + 14, 15, rot=0.4 * k)
    return {"birds": 2 if v == 1 else 1}


# ------------------------------------------------------------------ cá
def _fish(P, x, y, sc, kind, g):
    def T(pts):
        return [(x + px * sc, y + py * sc) for px, py in pts]
    if kind == "angel":
        P.blob(T([(-4, -18), (6, -46), (22, -16)]), g + "fin", BLUE, n=6)
        P.blob(T([(-4, 18), (6, 46), (22, 16)]), g + "fin", BLUE, n=6)
        P.blob(T([(24, 0), (42, -16), (38, 0), (42, 16)]), g + "tail", BLUE, n=6)
        body = K.ell(x, y, 28 * sc, 24 * sc)
        dets = [np.array(T([(xx, -24 * math.sqrt(max(0, 1 - (xx / 28) ** 2)) - 1), (xx + 2, 0), (xx, 24 * math.sqrt(max(0, 1 - (xx / 28) ** 2)) + 1)]))
                for xx in (-4, 10)]
        P.add(body, g + "body", 30, details=dets)
    else:
        P.blob(T([(-10, -16), (0, -32), (18, -28), (20, -16)]), g + "fin", 20, n=6)
        P.blob(T([(2, 17), (10, 30), (16, 17)]), g + "fin", 20, n=5)
        P.blob(T([(28, 0), (50, -22), (44, 0), (50, 22)]), g + "tail", 20, n=6)
        dets = []
        if kind == "stripe":
            for xx in (-4, 12):
                yy = 22 * math.sqrt(max(0, 1 - (xx / 34) ** 2)) + 1
                dets.append(np.array(T([(xx, -yy), (xx + 4, 0), (xx, yy)])))
        P.add(K.ell(x, y, 34 * sc, 22 * sc), g + "body", 30, details=[G.bezier(*d, 16) if len(d) == 3 else d for d in dets])
        if kind == "spots":
            for px, py, r in ((2, -8, 5.6), (17, 5, 5.2), (-3, 10, 5.0)):
                P.add(K.circ(x + px * sc, y + py * sc, r * sc), g + "spot", 50)
        P.add(G.rotate(K.ell(0, 0, 9 * sc, 5.5 * sc), 0.5) + (x + 2 * sc, y + 4 * sc), g + "sfin", 20)
    P.dot(x - 20 * sc, y - 5 * sc, 3.0 * sc)
    P.arc(x - 27 * sc, y + 4 * sc, 3.5 * sc, -0.4, 1.3, 1.0)


@subject("fish", variants=4, group="fish", tags=("water", "animal"), stand=False,
         prefer={"bg": ["waves", "scales", "rings", "plain"], "scatter": ["bubbles", "drops"]})
def fish(P, rng, v):
    if v == 0:
        _fish(P, 0, 0, 1.0, "stripe", "f")
    elif v == 1:
        _fish(P, 0, 0, 1.0, "spots", "f")
    elif v == 2:
        _fish(P, 0, 0, 1.0, "angel", "f")
    else:
        _fish(P, 4, -12, 0.92, "stripe", "f")
        _fish(P, -34, 40, 0.74, "spots", "g")
    return {"kind": ["stripe", "spots", "angel", "pair"][v]}


# ------------------------------------------------------------------ bướm
@subject("butterfly", variants=4, group="butterfly", tags=("garden", "animal", "spring"), stand=False,
         prefer={"bg": ["rays", "rings", "clouds", "polka"], "scatter": ["flowers", "petals", "sparkles", "hearts"]})
def butterfly(P, rng, v):
    if v == 3:   # đậu trên bông hoa
        P.add(G.thick(G.bezier((0, 50), (5, 76), (2, 98), 20), 11), "stem", GREEN)
        out, _d, cen = K.flower_shape(0, 52, 22, 5, 0.3)
        P.add(out, "flower", PINK)
        P.add(cen, "flowerc", 48)
    up = [(3, -4), (18, -32), (44, -42), (56, -26), (44, -2), (6, 4)]
    lo = [(4, 4), (34, 6), (44, 26), (28, 42), (8, 28)]
    for sx in (-1, 1):
        dets = []
        if v == 2:
            dets = [np.array([(sx * 8, -2), (sx * 30, -24)]), np.array([(sx * 8, 0), (sx * 40, -6)])]
        P.blob([(sx * x, y) for x, y in up], "wingu", 280, details=dets)
        P.blob([(sx * x, y) for x, y in lo], "wingl", 330)
        if v == 1:
            P.add(K.heart(sx * 35, -20, 17), "spot", PINK)
            P.add(K.heart(sx * 25, 21, 14), "spot2", PINK)
        elif v != 2:
            P.circle(sx * 36, -22, 7.5, "spot", 50)
            P.circle(sx * 24, 22, 6, "spot2", 50)
    P.ellipse(0, 6, 5.5, 26, "body", 30)
    P.circle(0, -22, 7.5, "head", 30)
    for sx in (-1, 1):
        P.curve((sx * 2, -28), (sx * 6, -42), (sx * 16, -46), 1.2)
        P.dot(sx * 16, -46, 2.4)
    return {"pattern": ["dots", "hearts", "veins", "flower"][v]}


# ------------------------------------------------------------------ ếch
@subject("frog", variants=3, group="frog", tags=("water", "garden", "animal", "rain"),
         prefer={"bg": ["waves", "rain", "polka", "hills"], "scatter": ["drops", "bubbles", "leaves"]})
def frog(P, rng, v):
    if v >= 1:   # lá sen
        pad = K.ell(0, 72, 52, 15)
        P.add(pad, "pad", GREEN, details=[np.array([(0, 72), (-34, 62)]), np.array([(0, 72), (30, 84)])])
        if v == 2:
            _small_flower(P, 40, 60, 15, "lotus", 0.2)
    for sx in (-1, 1):
        P.ellipse(sx * 30, 58, 15, 9.5, "leg", GREEN, rot=sx * 0.3)
    P.blob([(-34, 40), (-30, 10), (0, 2), (30, 10), (34, 40), (28, 62), (0, 68), (-28, 62)], "body", GREEN)
    P.ellipse(0, 48, 19, 15, "belly", CREAM)
    for sx in (-1, 1):
        P.circle(sx * 16, 2, 11, "eye", GREEN)
        P.dot(sx * 16, 3, 4.3)
        P.ellipse(sx * 21, 26, 6.2, 5.0, "cheek", PINK)
        P.ellipse(sx * 13, 68, 9, 5.6, "foot", GREEN)
    P.arc(0, 15, 13, 0.45, math.pi - 0.45, 1.2)
    if v == 2:   # vương miện
        crown = [(-12, -8), (-12, -22), (-6, -15), (0, -26), (6, -15), (12, -22), (12, -8)]
        P.poly(crown, "crown", 50)
    return {"pad": v >= 1, "crown": v == 2}


# ------------------------------------------------------------------ rùa
def _turtle(P, x, y, sc, g, deco=None, baby=False):
    def T(pts):
        return [(x + px * sc, y + py * sc) for px, py in pts]
    for lx in (-24, 22):
        P.add(K.ell(x + lx * sc, y + 38 * sc, 10 * sc, 11 * sc), g + "leg", GREEN)
    P.add(K.circ(x + 46 * sc, y + 14 * sc, 14 * sc), g + "head", GREEN)
    P.dot(x + 53 * sc, y + 7 * sc, 2.4 * sc)
    P.arc(x + 53 * sc, y + 12 * sc, 3.5 * sc, 0.3, 1.8, 1.0)
    a = np.linspace(math.pi, 2 * math.pi, 60)
    dome = np.r_[np.c_[x + 38 * sc * np.cos(a), y + 30 * sc + 40 * sc * np.sin(a)]]
    ai = np.linspace(math.pi + 0.18, 2 * math.pi - 0.18, 50)
    inner = np.c_[x + 27 * sc * np.cos(ai), y + 30 * sc + 29 * sc * np.sin(ai)]
    dets = [np.r_[[[x - 38 * sc * 0.995, y + 30 * sc]], inner, [[x + 38 * sc * 0.995, y + 30 * sc]]]]
    for aa in (math.pi * 1.25, math.pi * 1.5, math.pi * 1.75):
        p0 = (x + 27 * sc * math.cos(aa), y + 30 * sc + 29 * sc * math.sin(aa))
        p1 = (x + 39 * sc * math.cos(aa), y + 30 * sc + 41 * sc * math.sin(aa))
        dets.append(np.array([p0, p1]))
    if baby:
        dets = []
    P.add(dome, g + "shell", 100, details=dets)
    if deco == "heart":
        P.add(K.heart(x, y + 8 * sc, 22 * sc), g + "plate", PINK)
    elif not baby:
        P.add(G.regular(x, y + 10 * sc, 12 * sc, 6, math.pi / 6), g + "plate", 60)
    P.add(K.rrect(x - 42 * sc, y + 27 * sc, x + 42 * sc, y + 37 * sc, 5 * sc), g + "rim", 60)
    if deco == "flower":
        _small_flower(P, x, y - 16 * sc, 15 * sc, g + "fl")


@subject("turtle", variants=3, group="turtle", tags=("garden", "water", "animal"),
         prefer={"bg": ["hills", "waves", "polka"], "scatter": ["flowers", "leaves", "bubbles"]})
def turtle(P, rng, v):
    _turtle(P, 0, 0, 1.0, "t", deco=[None, "flower", "heart"][v])
    return {"deco": ["plain", "flower", "heart"][v]}


# ------------------------------------------------------------------ nhím
@subject("hedgehog", variants=3, group="hedgehog", tags=("forest", "garden", "animal", "cozy"),
         prefer={"bg": ["hills", "polka", "rings"], "scatter": ["leaves", "flowers", "hearts"]})
def hedgehog(P, rng, v):
    a = np.linspace(math.pi * 0.95, 2.02 * math.pi, 23)
    rr = np.where(np.arange(len(a)) % 2 == 0, 44, 36)
    back = np.c_[8 + rr * np.cos(a), 44 + rr * 0.95 * np.sin(a)]
    back = np.r_[back, [[46, 50], [-26, 52]]]
    P.poly(back, "spines", 25)
    for k, (xx, yy) in enumerate([(2, 18), (20, 14), (34, 26), (12, 32), (28, 40)]):
        P.line([(xx - 3, yy - 3), (xx, yy), (xx - 3, yy + 3)], 1.0)
    P.blob([(-12, 12), (-2, 30), (-4, 52), (-28, 54), (-46, 44), (-52, 36), (-36, 22)], "face", CREAM)
    P.dot(-53, 38, 3.0)
    P.dot(-28, 30, 2.6)
    P.ellipse(-24, 42, 6.2, 5.0, "cheek", PINK)
    P.arc(-38, 42, 4, 0.2, 1.6, 1.0)
    for fx in (-16, 26):
        P.ellipse(fx, 57, 8.5, 6, "foot", CREAM)
    if v == 1:   # táo trên lưng
        P.circle(16, -2, 12, "apple", 0)
        P.line([(16, -14), (18, -22)], 1.3)
        poly, _ = G.leaf((18, -18), (32, -24), 5)
        P.add(poly, "leaf", GREEN)
    elif v == 2:   # nấm
        P.add(K.rrect(10, -6, 20, 10, 3), "stalk", CREAM)
        P.blob([(0, -4), (4, -18), (15, -24), (26, -18), (30, -4)], "cap", 0, n=6)
        P.circle(15, -13, 4.6, "capdot", CREAM)
    else:
        poly, vein = G.leaf((0, 0), (30, -16), 8)
        P.add(poly, "leaf", 30, details=[vein[:12]])
    return {"deco": ["leaf", "apple", "mushroom"][v]}


# ------------------------------------------------------------------ ốc sên
@subject("snail", variants=3, group="snail", tags=("garden", "rain", "animal"),
         prefer={"bg": ["rain", "hills", "polka"], "scatter": ["drops", "leaves", "flowers"]})
def snail(P, rng, v):
    P.blob([(-48, 86), (-52, 62), (-46, 44), (-34, 44), (-30, 70), (40, 72), (60, 84), (50, 90)], "body", 45)
    for sx in (-1, 1):
        P.curve((-42 + sx * 4, 46), (-42 + sx * 8, 34), (-42 + sx * 11, 26), 1.2)
        P.dot(-42 + sx * 11, 26, 3.0)
    P.dot(-44, 56, 2.6)
    P.arc(-44, 62, 4, 0.3, 2.0, 1.0)
    P.ellipse(-36, 62, 6.2, 5.0, "cheek", PINK)
    R = 32
    cx, cy = 8, 40
    turns = 2.0 if v != 1 else 2.4
    t = np.linspace(0.6, turns * 2 * math.pi, 140)
    rad = R * 0.97 * t / t[-1]
    spiral = np.c_[cx + rad * np.cos(t + 1.2), cy + rad * np.sin(t + 1.2)]
    P.add(K.circ(cx, cy, R), "shell", 20 + 10 * v, details=[spiral])
    if v == 2:
        _small_flower(P, 22, 2, 14, "fl", 0.1)
    return {"turns": turns}


# ------------------------------------------------------------------ cá voi
@subject("whale", variants=3, group="whale", tags=("water", "animal", "night"), stand=False,
         prefer={"bg": ["waves", "scales", "night", "rings"], "scatter": ["bubbles", "stars", "drops"]})
def whale(P, rng, v):
    def one(x, y, sc, g, spout=True):
        def T(pts):
            return [(x + px * sc, y + py * sc) for px, py in pts]
        P.add(G.thick(np.array(T([(40, 2), (56, -14)])), 14 * sc), g + "tail", BLUE)
        for tip in ((44, -36), (78, -26)):
            poly, _ = G.leaf(T([(56, -16)])[0], T([tip])[0], 9.5 * sc)
            P.add(poly, g + "fluke", BLUE)
        belly = np.array(T([(-50, 8), (-20, 16), (20, 14), (42, 4)]))
        P.blob(T([(-50, 8), (-42, -16), (-14, -26), (18, -20), (42, -4), (50, 6), (38, 18), (8, 26), (-30, 24)]), g + "body", BLUE,
               details=[K.spline(belly, False, 8)])
        for k in range(3):
            xx = -24 + k * 12
            P.line(T([(xx, 18), (xx + 2, 23)]), 1.0)
        P.dot(x - 30 * sc, y - 2 * sc, 2.8 * sc)
        P.arc(x - 40 * sc, y + 2 * sc, 5 * sc, 0.4, 1.9, 1.0)
        if sc >= 0.9:
            P.add(K.ell(x - 23 * sc, y + 6 * sc, 6.2 * sc, 5.0 * sc), g + "cheek", PINK)
            P.add(G.rotate(K.ell(0, 0, 11 * sc, 6 * sc), 0.6) + (x - 6 * sc, y + 11 * sc), g + "fin", BLUE)
        if spout:
            for k, ang in enumerate((-0.6, 0, 0.6)):
                P.add(K.drop(x - 20 * sc + 18 * sc * math.sin(ang), y - 46 * sc + 5 * sc * abs(ang), 8.5 * sc, ang), g + "spout", 200)
    if v == 2:
        one(0, 0, 1.0, "w", spout=False)
        P.add(K.star(-26, -40, 14, 7.8), "star", 50)
        P.add(K.star(8, -58, 11, 6.2, rot=-1.3), "star", 50)
    else:
        one(0, 0, 1.0, "w", spout=True)
        if v == 1:
            P.add(K.heart(-20, -66, 20), "heart", PINK)
    return {"kind": ["spout", "heart", "pair"][v]}


# ------------------------------------------------------------------ vịt
def _duck(P, x, y, sc, g):
    def T(pts):
        return [(x + px * sc, y + py * sc) for px, py in pts]
    for fx in (-10, 10):
        P.add(K.ell(x + fx * sc, y + 75 * sc, max(10 * sc, 8.5), max(6.5 * sc, 5.6)), g + "foot", 30)
    P.blob(T([(-30, 50), (-20, 30), (10, 32), (36, 26), (46, 16), (42, 46), (22, 66), (-14, 70), (-32, 62)]), g + "body", 52)
    P.blob(T([(0, 40), (24, 36), (32, 48), (10, 56)]), g + "wing", 52, n=6)
    P.add(K.circ(x - 16 * sc, y + 14 * sc, 18 * sc), g + "head", 52)
    P.add(K.rrect(x - 50 * sc, y + 11 * sc, x - 30 * sc, y + 24 * sc, 6 * sc), g + "beak", 30)
    P.dot(x - 20 * sc, y + 8 * sc, 2.6 * sc)
    if sc >= 0.9:
        P.add(K.ell(x - 9 * sc, y + 22 * sc, 6.2 * sc, 5.0 * sc), g + "cheek", PINK)


@subject("duck", variants=3, group="duck", tags=("water", "rain", "animal", "garden"),
         prefer={"bg": ["waves", "rain", "hills", "polka"], "scatter": ["drops", "bubbles", "hearts"]})
def duck(P, rng, v):
    if v >= 1:
        P.ellipse(0, 72, 62, 11, "puddle", 200)
    if v == 2:
        _duck(P, 40, 20, 0.76, "d2")
        _duck(P, -16, 0, 1.0, "d1")
    else:
        _duck(P, 0, 0, 1.0, "d1")
    return {"puddle": v >= 1, "pair": v == 2}


# ------------------------------------------------------------------ chim cánh cụt
@subject("penguin", variants=3, group="penguin", tags=("winter", "animal", "cozy"),
         prefer={"bg": ["polka", "rings", "night", "clouds"], "scatter": ["stars", "sparkles", "bubbles"]})
def penguin(P, rng, v):
    for sx in (-1, 1):
        P.ellipse(sx * 13, 103, 11, 6.5, "foot", 30)
        P.ellipse(sx * 30, 56, 8, 22, "flipper", 230, rot=-sx * 0.35)
    P.blob([(-30, 30), (-24, 0), (0, -8), (24, 0), (30, 30), (32, 70), (22, 96), (0, 100), (-22, 96), (-32, 70)], "body", 230)
    P.blob([(-20, 40), (-14, 16), (0, 22), (14, 16), (20, 40), (22, 70), (12, 92), (0, 94), (-12, 92), (-22, 70)], "belly", CREAM)
    P.blob([(-20, 16), (-14, 4), (0, 10), (14, 4), (20, 16), (14, 28), (0, 32), (-14, 28)], "face", CREAM)
    for sx in (-1, 1):
        P.dot(sx * 8, 12, 2.6)
        P.ellipse(sx * 13, 21, 6.2, 5.0, "cheek", PINK)
    P.blob([(-7.5, 15), (7.5, 15), (0, 28)], "beak", 35, n=5)
    if v == 1:   # khăn
        P.add(G.thick(G.bezier((-28, 28), (0, 36), (28, 28), 20), 11), "scarf", 0)
        P.blob([(8, 32), (21, 31), (24, 60), (11, 60)], "scarf", 0, n=4)
    elif v == 2:  # mũ len
        P.blob([(-24, -6), (-18, -24), (0, -30), (18, -24), (24, -6)], "hat", 0, n=6)
        P.add(K.rrect(-27, -9, 27, 2, 4), "hatband", 200)
        P.circle(0, -34, 7.5, "pompom", 50)
    return {"wear": ["none", "scarf", "hat"][v]}


# ------------------------------------------------------------------ gấu
@subject("bear", variants=3, group="bear", tags=("cozy", "forest", "animal"),
         prefer={"bg": ["rings", "polka", "table", "hills"], "scatter": ["hearts", "stars", "leaves"]})
def bear(P, rng, v):
    if v == 2:   # bóng bay
        P.line([(28, 50), (36, 20), (38, -8)], 1.0)
        P.circle(38, -24, 15, "balloon", 0)
    for sx in (-1, 1):
        P.circle(sx * 21, -6, 10, "ear", FUR)
        P.arc(sx * 21, -4, 5, math.pi + 0.5, 2 * math.pi - 0.5, 1.0)
    P.blob([(-24, 40), (24, 40), (34, 70), (30, 94), (0, 100), (-30, 94), (-34, 70)], "body", FUR)
    P.ellipse(0, 72, 16, 18, "belly", CREAM)
    for sx in (-1, 1):
        P.ellipse(sx * 21, 96, 12, 8, "foot", FUR)
        P.ellipse(sx * 27, 60, 7.5, 13, "arm", FUR, rot=sx * 0.35)
    P.ellipse(0, 16, 27, 23, "head", FUR)
    P.ellipse(0, 26, 11, 8.5, "muzzle", CREAM)
    P.dot(0, 22, 3.4)
    P.line([(0, 24), (0, 29)], 1.0)
    P.arc(-2.5, 29, 2.5, 0.3, math.pi - 0.3, 1.0)
    P.arc(2.5, 29, 2.5, 0.3, math.pi - 0.3, 1.0)
    for sx in (-1, 1):
        P.dot(sx * 11, 12, 2.7)
        P.ellipse(sx * 18, 24, 6.2, 5.0, "cheek", PINK)
    if v == 1:   # hũ mật
        P.add(K.rrect(-14, 62, 14, 88, 6), "pot", 40)
        P.add(K.rrect(-16, 56, 16, 64, 3), "lid", 30)
        P.line([(-8, 74), (8, 74)], 1.0)
    elif v == 0:
        P.add(K.heart(0, 74, 15), "heart", PINK)
    return {"prop": ["heart", "honey", "balloon"][v]}


# ------------------------------------------------------------------ bọ rùa & ong
def _ladybug(P, x, y, sc, rot, g):
    def R(p):
        return G.rotate(np.asarray(p, float), rot) + (x, y)
    for k in (-1, 1):
        P.line(R([(-12 * sc, k * 10 * sc), (-26 * sc, k * 22 * sc)]), 1.2)
        P.dot(*R([(-26 * sc, k * 22 * sc)])[0], 2.4 * sc)
    P.add(R(K.circ(-22 * sc, 0, 12 * sc)), g + "head", 230)
    split = R([(-14 * sc, 0), (26 * sc, 0)])
    P.add(R(K.ell(4 * sc, 0, 24 * sc, 20 * sc)), g + "shell", 0, details=[split])
    for px, py in ((-2, -10), (12, -9), (-2, 10), (12, 9), (20, 0)):
        if px == 20:
            continue
        P.add(R(K.circ(px * sc, py * sc, 5.6 * sc)), g + "spot", 230)


@subject("ladybug", variants=3, group="bug", tags=("garden", "animal", "spring"),
         prefer={"bg": ["hills", "polka", "rays"], "scatter": ["flowers", "leaves", "petals"]})
def ladybug(P, rng, v):
    if v == 2:
        out, _d, cen = K.flower_shape(0, 10, 50, 5, 0.3)
        P.add(out, "flower", PINK)
        _ladybug(P, 0, 8, 0.8, -0.4, "l1")
    else:
        poly, vein = G.leaf((-64, 46), (64, -6), 34, bend=-6)
        side = []
        for t in (0.3, 0.5, 0.7):
            i = int(t * (len(vein) - 1))
            px, py = vein[i]
            side.append(np.array([(px, py), (px + 10, py - 20)]))
            side.append(np.array([(px, py), (px + 16, py + 16)]))
        P.add(poly, "leaf", GREEN, details=[vein] + side)
        if v == 1:
            _ladybug(P, -24, 16, 0.8, -0.3, "l1")
            _ladybug(P, 30, -4, 0.78, 0.4, "l2")
        else:
            _ladybug(P, 4, 6, 0.95, -0.35, "l1")
    return {"kind": ["leaf", "pair", "flower"][v]}


@subject("bee", variants=3, group="bug", tags=("garden", "animal", "spring"), stand=False,
         prefer={"bg": ["rays", "polka", "clouds", "checker"], "scatter": ["flowers", "hearts", "sparkles"]})
def bee(P, rng, v):
    if v == 1:
        out, _d, cen = K.flower_shape(30, 52, 22, 5, 0.2)
        P.add(out, "flower", PINK)
        P.add(cen, "flowerc", 48)
    for k, (wx, rot) in enumerate(((-2, -0.5), (12, -0.15))):
        P.ellipse(wx, -24, 11, 18, "wing", 195, rot=rot)
    dets = []
    for xx in (-6, 10):
        yy = 20 * math.sqrt(max(0, 1 - ((xx - 4) / 30) ** 2)) + 1
        dets.append(G.bezier((xx, -yy), (xx + 4, 0), (xx, yy), 16))
    P.poly([(26, -8), (48, 0), (26, 8)], "sting", 30)
    P.add(K.ell(4, 0, 30, 20), "body", 50, details=dets)
    P.circle(-30, -4, 14, "head", 50)
    P.dot(-35, -7, 2.6)
    P.arc(-36, 0, 4, 0.3, 2.0, 1.0)
    P.ellipse(-28, 3, 6.2, 5.0, "cheek", PINK)
    for sx in (-1, 1):
        P.curve((-30, -16), (-30 + sx * 4, -28), (-26 + sx * 10, -34), 1.1)
        P.dot(-26 + sx * 10, -34, 2.3)
    if v == 2:
        for k in range(4):
            P.dot(54 + k * 9, 6 - k * 4 + (k % 2) * 6, 1.8)
    return {"kind": ["plain", "flower", "trail"][v]}


# ------------------------------------------------------------------ sóc
@subject("squirrel", variants=3, group="squirrel", tags=("forest", "animal", "autumn"),
         prefer={"bg": ["hills", "polka", "rings"], "scatter": ["leaves", "flowers", "hearts"]})
def squirrel(P, rng, v):
    path = G.bezier((14, 92), (66, 80), (40, 14), 40)
    P.add(G.thick(path, 24, 22), "tail", 25)
    P.circle(32, 12, 12, "tail", 25)
    P.curve((20, 76), (44, 62), (44, 30), 1.0)
    P.blob([(-16, 40), (12, 38), (24, 64), (22, 92), (0, 98), (-22, 92), (-24, 64)], "body", 25)
    P.ellipse(-4, 70, 11, 16, "belly", CREAM)
    P.ellipse(-2, 97, 13, 6.2, "foot", 25)
    _ear(P, -10, 10, (-2, -14), 6, 12, "ear", 25)
    P.blob([(-30, 26), (-24, 10), (-8, 6), (6, 14), (8, 28), (-2, 38), (-20, 38)], "head", 25)
    P.dot(-12, 20, 2.9)
    P.dot(-30, 27, 2.8)
    P.arc(-25, 30, 3.5, 0.3, 1.9, 1.0)
    P.ellipse(-6, 29, 6.2, 5.0, "cheek", PINK)
    if v == 0:   # hạt dẻ
        P.ellipse(-20, 58, 9, 11, "acorn", 30)
        P.blob([(-31, 52), (-26, 42), (-14, 42), (-9, 52)], "cap", 25, n=5)
        P.line([(-20, 42), (-20, 37)], 1.3)
    elif v == 1:   # nấm
        P.add(K.rrect(-50, 76, -38, 98, 3), "stalk", CREAM)
        P.blob([(-62, 78), (-58, 60), (-44, 54), (-30, 60), (-26, 78)], "mcap", 0, n=6)
        P.circle(-44, 66, 5.2, "mdot", CREAM)
    else:
        P.add(K.heart(-22, 56, 15), "heart", PINK)
    return {"prop": ["acorn", "mushroom", "heart"][v]}
