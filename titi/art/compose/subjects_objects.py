"""Chủ thể: đồ vật ấm cúng (trà, mưa, đêm, cửa sổ…). Toạ độ thiết kế ~100 đơn vị, y hướng xuống.
Vùng kín dày ≥ 7 đơn vị thiết kế; chi tiết mảnh → line()/dot(). Không vẽ người/tay.
"""
from __future__ import annotations

import math

import numpy as np

from .. import geom as G
from . import kit as K
from .catalog import subject

RED, ORANGE, YELLOW, GREEN, TEAL, BLUE, PURPLE, PINK, WOOD, CREAM = 5, 28, 50, 110, 170, 205, 270, 345, 30, 42


def _steam(P, x, y, h=22, n=3, gap=9):
    for k in range(n):
        x0 = x + (k - (n - 1) / 2) * gap
        pts = np.c_[x0 + 2.6 * np.sin(np.linspace(0, 2 * math.pi, 24) + k), np.linspace(y, y - h, 24)]
        P.line(pts, 1.0)


def _band(P, pts, w, g, hint=None, w1=None, **kw):
    path = G.bezier(*pts, 30) if len(pts) == 3 else np.asarray(pts, float)
    return P.add(G.thick(path, w, w1), g, hint, **kw)


def _flame(P, x, y, r=6.5, g="flame"):
    P.add(K.drop(x, y, r), g, 45)


# ------------------------------------------------------------------ ấm trà
@subject("teapot", variants=4, tags=("tea", "cozy"), prefer={"bg": ["table", "shelf", "polka", "checker"], "scatter": ["hearts", "petals", "flowers"]})
def teapot(P, rng, v):
    tall = v == 1
    by, ry, rx = (56, 28, 36) if not tall else (52, 34, 31)
    # quai (sau thân)
    _band(P, [(-rx + 4, by - ry * 0.55), (-rx - 36, by - 4), (-rx + 4, by + ry * 0.5)], 8.5, "handle", WOOD)
    # vòi
    _band(P, [(rx - 6, by + 6), (rx + 18, by + 4), (rx + 26, by - ry - 6)], 13, "spout", None, w1=8)
    body = K.ell(0, by, rx, ry)
    dets = []
    if v == 2:   # hai sọc ngang
        for yy in (by - ry * 0.25, by + ry * 0.3):
            w = rx * math.sqrt(max(0.0, 1 - ((yy - by) / ry) ** 2))
            dets.append(np.array([[-w - 1, yy], [w + 1, yy]]))
    P.add(body, "body", None, details=dets)
    P.rect(-rx * 0.62, by + ry - 6, rx * 0.62, by + ry + 4, "base", None, r=3)
    if v == 0 or v == 3:   # hoa trên thân
        out, divs, cen = K.flower_shape(0, by + 2, ry * 0.55, 5, rng.uniform(0, 1))
        P.add(out, "flower", PINK)
        P.add(cen, "fc", YELLOW)
    # nắp
    top = by - ry + 2
    P.blob([(-rx * 0.62, top + 2), (-rx * 0.45, top - 10), (0, top - 14), (rx * 0.45, top - 10), (rx * 0.62, top + 2)], "lid", None)
    P.rect(-rx * 0.7, top - 2, rx * 0.7, top + 6, "rim", None, r=3)
    P.circle(0, top - 18, 6, "knob", None)
    if v == 3:
        _steam(P, rx + 27, by - ry - 12, 20, 2)
    return {"tall": tall}


# ------------------------------------------------------------------ tách trà + đĩa / cốc ca cao
@subject("teacup", variants=4, group="cup", tags=("tea", "cozy"), prefer={"bg": ["table", "checker", "polka", "rays"], "scatter": ["hearts", "petals"]})
def teacup(P, rng, v):
    P.ellipse(0, 86, 52, 11, "saucer", None)
    # quai bên phải (sau thân)
    _band(P, [(28, 40), (64, 46), (26, 64)], 8.5, "handle", None)
    cup = K.spline([(-36, 40), (36, 40), (30, 62), (16, 80), (-16, 80), (-30, 62)], True, 10)
    dets = []
    if v == 2:
        dets.append(np.array([[-34, 52], [34, 52]]))
    P.add(cup, "cup", None, details=dets)
    P.ellipse(0, 40, 36, 7.5, "tea", WOOD)
    if v == 0:
        P.add(K.heart(0, 62, 15), "heart", PINK)
    elif v == 3:
        # túi trà: dây + nhãn
        P.line([(8, 38), (14, 24), (30, 22), (44, 30)], 0.9)
        P.rect(40, 30, 54, 44, "tag", YELLOW, r=2)
    if v != 3:
        _steam(P, 0, 28, 20, 3, 10)
    return {}


@subject("mug", variants=4, group="cup", tags=("tea", "cozy", "night"), prefer={"bg": ["table", "shelf", "polka", "stripes"], "scatter": ["stars", "hearts"]})
def mug(P, rng, v):
    _band(P, [(26, 40), (64, 52), (26, 80)], 9, "handle", None)
    P.rect(-30, 34, 30, 92, "mug", None, r=8)
    P.ellipse(0, 34, 30, 7.5, "cocoa", WOOD)
    if v == 0:   # kẹo dẻo
        for x, y, a in ((-14, 30, 0.2), (2, 27, -0.3), (16, 31, 0.1)):
            P.add(G.rotate(K.rrect(-6, -5.5, 6, 5.5, 2.5), a) + (x, y), "marsh", PINK)
    elif v == 1:   # kem tươi
        P.add(K.cloud(0, 36, 58, 18, 4, 1.0), "cream", CREAM)
        P.circle(0, 16, 6, "cherry", RED)
    if v == 2:
        P.add(K.star(0, 64, 14, 7.5), "star", YELLOW)
    elif v == 3:
        P.add(K.heart(0, 64, 18), "heart", PINK)
    else:
        P.rect(-30, 56, 30, 68, "stripe", None)
    _steam(P, 0, 20 if v != 1 else 6, 18, 3, 11)
    return {}


# ------------------------------------------------------------------ đèn bàn
@subject("desk_lamp", variants=3, tags=("night", "cozy"), prefer={"bg": ["shelf", "table", "rays", "night"], "scatter": ["stars", "moons"]})
def desk_lamp(P, rng, v):
    if v == 0:   # đèn tay gấp
        P.rect(-46, 88, -2, 98, "base", None, r=4)
        _band(P, [(-24, 90), (-30, 70), (-36, 46)], 8, "arm", None)
        _band(P, [(-36, 46), (-10, 18), (18, 6)], 8, "arm", None)
        P.circle(-24, 88, 7, "joint", None)
        P.circle(-36, 46, 7, "joint", None)
        P.circle(30, 46, 10, "bulb", YELLOW)
        P.blob([(12, 2), (34, -2), (40, 12), (54, 44), (6, 46), (12, 14)], "shade", ORANGE, n=6)
        P.circle(22, 2, 7, "joint", None)
        for a in (1.2, 1.57, 1.95):
            d = np.array([math.cos(a), math.sin(a)])
            P.line([np.array([30, 46]) + d * 16, np.array([30, 46]) + d * 28], 1.0)
    elif v == 1:  # đèn chụp vải
        P.rect(-26, 90, 26, 98, "base", None, r=3)
        P.blob([(-10, 90), (-22, 74), (-18, 56), (0, 50), (18, 56), (22, 74), (10, 90)], "vase", TEAL)
        P.rect(-4, 30, 4, 52, "stem", None)
        shade = np.array([[-22, -6], [22, -6], [38, 32], [-38, 32]], float)
        dets = [np.array([[x * 22 / 38 * 1.0, -6], [x, 32]]) for x in (-19, 0, 19)]
        P.add(shade, "shade", ORANGE, details=dets)
        P.rect(-40, 30, 40, 38, "trim", None, r=3)
    else:        # đèn nấm
        P.rect(-22, 90, 22, 98, "base", None, r=4)
        P.rect(-8, 40, 8, 92, "stem", CREAM, r=3)
        P.blob([(-46, 44), (-40, 16), (-18, -2), (18, -2), (40, 16), (46, 44)], "cap", RED)
        for x, y, r in ((-22, 22, 7), (6, 10, 6.5), (24, 28, 7)):
            P.circle(x, y, r, "spot", CREAM)
    return {"kind": ["arm", "shade", "mushroom"][v]}


# ------------------------------------------------------------------ ô
@subject("umbrella", variants=4, tags=("rain", "cozy"), prefer={"bg": ["rain", "clouds", "stripes", "plain"], "scatter": ["drops", "clouds"]})
def umbrella(P, rng, v):
    n = [6, 8, 6, 8][v]
    R = 50
    cy = 40
    xs = np.linspace(-R, R, n + 1)
    tt = np.linspace(math.pi, 2 * math.pi, 60)
    top = np.c_[R * np.cos(tt), cy + R * 0.9 * np.sin(tt)]
    # mép dưới vỏ sò (lõm lên)
    bot = []
    for i in range(n - 1, -1, -1):
        a, b = xs[i], xs[i + 1]
        t = np.linspace(0, math.pi, 12)
        bot.append(np.c_[(a + b) / 2 + (b - a) / 2 * np.cos(t), cy - 7 * np.sin(t)])
    canopy = np.r_[top, np.concatenate(bot)]
    apex = (0, cy - R * 0.9)
    dets = [np.array([apex, (x, cy - 1)]) for x in xs[1:-1]]
    # cán + móc
    P.rect(-3.5, cy - 6, 3.5, 92, "shaft", WOOD)
    hook = G.bezier((0, 90), (2, 108), (-16, 100), 20)
    P.add(G.thick(hook, 7), "hook", WOOD)
    P.add(canopy, "canopy", None, details=dets)
    P.circle(0, apex[1] - 4, 4.5, "tip", None)
    if v in (1, 3):
        for x, y in ((-48, 70), (44, 66), (-30, 96), (34, 98)):
            P.add(K.drop(x, y, 6.5), "drop", BLUE)
    if v == 2:
        P.ellipse(0, 108, 40, 7, "puddle", BLUE)
    return {"n": n}


# ------------------------------------------------------------------ xe đạp
@subject("bicycle", variants=3, tags=("garden",), prefer={"bg": ["hills", "stripes", "plain"], "scatter": ["flowers", "leaves", "petals"]})
def bicycle(P, rng, v):
    rw = 26
    bx, fx, wy = -40, 40, 74
    for x in (bx, fx):
        P.circle(x, wy, rw, "tire", None)
        spokes = []
        for k in range(2):
            a = k * math.pi / 2 + 0.6
            spokes.append(np.array([[x - 15.5 * math.cos(a), wy - 15.5 * math.sin(a)], [x + 15.5 * math.cos(a), wy + 15.5 * math.sin(a)]]) * 1.0)
        P.add(K.circ(x, wy, rw - 9), "rim", None, details=spokes)
        P.circle(x, wy, 4.5, "hub", None)
    pedal = (-4, 76)
    seat_post = (-14, 40)
    head = (28, 36)
    for a, b in ((pedal, seat_post), (seat_post, head), (head, pedal), (pedal, (bx, wy))):
        P.add(G.thick(np.array([a, b], float), 8.5), "frame", None)
    P.add(G.thick(np.array([head, (fx, wy)], float), 8.5), "fork", None)
    P.circle(*pedal, 8.5, "crank", None)
    _band(P, [(10, 26), (26, 22), (40, 32)], 8.5, "bar", None)
    P.blob([(-34, 36), (-24, 26), (-4, 28), (-2, 38), (-22, 42)], "seat", WOOD)
    if v >= 1:  # giỏ phía trước
        P.add(np.array([[28, 28], [64, 28], [59, 56], [33, 56]], float), "basket", WOOD,
              details=[np.array([[30, 42], [62, 42]])])
        if v == 2:
            for x, k in ((38, 0), (48, 1), (56, 2)):
                out, _, cen = K.flower_shape(x, 22 - k % 2 * 4, 8.5, 5, k)
                P.add(out, "fl", [PINK, YELLOW, RED][k])
                P.add(cen, "flc", YELLOW)
        else:
            P.blob([(32, 31), (36, 16), (50, 12), (58, 22), (58, 31)], "bread", WOOD)
    return {"basket": v >= 1}


# ------------------------------------------------------------------ khinh khí cầu
@subject("hot_air_balloon", variants=4, group="balloon", tags=("sky",), stand=False,
         prefer={"bg": ["clouds", "rays", "plain", "rings"], "scatter": ["clouds", "stars"]})
def hot_air_balloon(P, rng, v):
    t = np.linspace(0, 2 * math.pi, 120, endpoint=False)
    rx = 44
    # giọt ngược: tròn trên, thu nhỏ dưới
    x = rx * np.sin(t) * (0.62 + 0.38 * (1 + np.cos(t)) / 2) ** 0.9
    y = -46 * np.cos(t) * np.where(np.cos(t) < 0, 1.05, 1.0)
    env = np.c_[x, y + 2]
    g = [5, 4, 6, 3][v]
    dets = []
    for k in range(1, g):
        f = -1 + 2 * k / g
        yy = np.linspace(-44, 44, 40)
        w = np.interp(yy, np.sort(env[:, 1]), np.abs(env[np.argsort(env[:, 1]), 0]))
        dets.append(np.c_[f * w * 0.98, yy])
    if v == 1:
        w = float(np.interp(4, np.sort(env[:, 1]), np.abs(env[np.argsort(env[:, 1]), 0])))
        dets.append(np.array([[-w - 1, 4], [w + 1, 4]]))
    P.add(env, "env", None, details=dets)
    P.rect(-15, 44, 15, 52, "skirt", None, r=2)
    for sx in (-1, 1):
        P.line([(sx * 13, 52), (sx * 11, 70)], 1.0)
    P.rect(-15, 70, 15, 90, "basket", WOOD, r=3, details=[np.array([[-15, 80], [15, 80]])])
    if v == 3:
        P.add(K.heart(0, -6, 22), "heart", RED)
    return {"gores": g}


# ------------------------------------------------------------------ chồng sách
@subject("books", variants=4, tags=("cozy", "night"), prefer={"bg": ["shelf", "table", "stripes", "polka"], "scatter": ["stars", "leaves", "hearts"]})
def books(P, rng, v):
    y = 100
    n = 4 + (v % 2)
    tops = []
    for i in range(n):
        h = rng.uniform(12, 16)
        w = rng.uniform(70, 92) - i * 4
        dx = rng.uniform(-6, 6)
        a = rng.uniform(-0.04, 0.04)
        x0, x1 = dx - w / 2, dx + w / 2
        rect = K.rrect(x0, y - h, x1, y, 2.5)
        bands = [np.array([[x0 + 10, y - h], [x0 + 10, y]]), np.array([[x1 - 10, y - h], [x1 - 10, y]])]
        P.add(G.rotate(rect, a, dx, y - h / 2), f"book{i % 3}", None, details=[G.rotate(b, a, dx, y - h / 2) for b in bands])
        y -= h - 0.5
        tops.append((dx, y))
    tx, ty = tops[-1]
    if v == 0:   # tách trà trên cùng
        _band(P, [(tx + 12, ty - 20), (tx + 26, ty - 14), (tx + 11, ty - 6)], 6.5, "cuph", None)
        P.add(K.spline([(tx - 15, ty - 24), (tx + 15, ty - 24), (tx + 11, ty - 4), (tx - 11, ty - 4)], True, 8), "cup", None)
        P.ellipse(tx, ty - 24, 15, 4.5, "tea", WOOD)
        _steam(P, tx, ty - 32, 16, 2, 9)
    elif v == 1:  # nến
        P.rect(tx - 8, ty - 30, tx + 8, ty, "candle", CREAM, r=2)
        _flame(P, tx, ty - 40, 6.5)
    elif v == 2:  # chậu cây
        P.add(np.array([[tx - 14, ty - 22], [tx + 14, ty - 22], [tx + 10, ty], [tx - 10, ty]], float), "pot", ORANGE)
        for a in (-0.7, 0.0, 0.7):
            p0 = (tx, ty - 22)
            p1 = (tx + 30 * math.sin(a), ty - 22 - 30 * math.cos(a))
            poly, _ = G.leaf(p0, p1, 7.5)
            P.add(poly, "leaf", GREEN)
    else:         # sách mở
        P.blob([(tx - 36, ty - 2), (tx - 34, ty - 16), (tx - 18, ty - 20), (tx, ty - 14), (tx + 18, ty - 20), (tx + 34, ty - 16), (tx + 36, ty - 2), (tx, ty + 1)],
               "open", CREAM, details=[np.array([[tx, ty - 14], [tx, ty]])])
        for k in range(2):
            P.line([(tx - 28, ty - 12 + k * 4), (tx - 8, ty - 9 + k * 4)], 0.8)
            P.line([(tx + 8, ty - 9 + k * 4), (tx + 28, ty - 12 + k * 4)], 0.8)
    return {"n": n}


# ------------------------------------------------------------------ cửa sổ mưa
@subject("rainy_window", variants=4, group="window", tags=("rain", "cozy", "night"),
         prefer={"bg": ["bricks", "stripes", "plain", "polka"], "scatter": ["hearts", "stars", "leaves"]}, avoid={"bg": ["rain", "table", "hills"]})
def rainy_window(P, rng, v):
    W2, top, bot = 44, -2, 90
    arch = v in (1, 3)
    # rèm hai bên (sau khung)
    for sx in (-1, 1):
        x0 = sx * (W2 - 4)
        pts = [(x0, top - 6), (x0 + sx * 21, top - 6), (x0 + sx * 18, 40), (x0 + sx * 24, bot + 2), (x0 + sx * 6, bot + 2), (x0 + sx * 2, 40)]
        P.blob(pts, "curtain", PINK if v % 2 else PURPLE, n=8, details=[G.bezier((x0 + sx * 13, top - 4), (x0 + sx * 12, 40), (x0 + sx * 15, bot), 20)])
    P.rect(-W2 - 24, top - 14, W2 + 24, top + 2, "rod", WOOD, r=4)
    frame = K.frame_poly("arch" if arch else "round", -W2, top, W2, bot, 4)
    P.add(frame, "frame", WOOD)
    m = 9.5
    inner = K.frame_poly("arch" if arch else "round", -W2 + m, top + m, W2 - m, bot - m, 2)
    P.add(inner, "glass", BLUE if v < 2 else 230)
    if v >= 2:  # đêm: trăng ngoài kính
        yq = (top + 9.5 + (42 if arch else 34) - 4.5) / 2 + (3 if arch else 0)
        P.circle(-17, yq, 8.5, "moon", YELLOW)
        P.add(K.star(17, yq, 9, 5.2), "star", YELLOW)
    # song cửa
    ym = 42 if arch else 34
    gy0, gy1 = top + m, bot - m
    P.rect(-4.5, gy0 - 1, 4.5, gy1 + 1, "bar", WOOD)
    P.rect(-W2 + m - 1, ym - 4.5, W2 - m + 1, ym + 4.5, "bar", WOOD)
    px = (18 if v % 2 == 0 else -18) if v != 3 else 0
    # giọt mưa trên kính (ô trên: cả hai; ô dưới: phía không có cây) + vệt mưa
    ytop = (max(gy0, ym - 30) + ym - 4.5) / 2 + (4 if arch else 0)
    drops = [(-17, ytop), (17, ytop + 1)] if v < 2 else []
    if v != 3:
        drops.append((-px, ym + 18))
    for x, y in drops:
        P.add(K.drop(x, y, 6.2), "drop", 195)
    for x, y in ((-27, ym - 22), (8, ym - 20), (-px * 0.45, ym + 34), (px * 1.3, ym + 8)):
        P.line([(x, y), (x + 2.5, y + 7)], 0.9)
    # bậu + chậu cây
    P.rect(-W2 - 12, gy1, W2 + 12, bot + 10, "sill", WOOD, r=2)
    if v != 3:
        P.add(np.array([[px - 9, gy1 - 12], [px + 9, gy1 - 12], [px + 6.5, gy1], [px - 6.5, gy1]], float), "pot", ORANGE)
        for a in (-0.55, 0.55):
            poly, _ = G.leaf((px, gy1 - 10), (px + 17 * math.sin(a), gy1 - 10 - 17 * math.cos(a)), 7.5)
            P.add(poly, "leaf", GREEN)
    else:
        P.add(K.spline([(-11, gy1 - 15), (11, gy1 - 15), (8.5, gy1), (-8.5, gy1)], True, 6), "cup", None)
        _steam(P, 0, gy1 - 19, 9, 2, 7)
    return {"arch": arch, "night": v >= 2}


# ------------------------------------------------------------------ lồng đèn ông sao
@subject("star_lantern", variants=4, group="lantern", tags=("night", "festival"), stand=False,
         prefer={"bg": ["night", "rays", "rings", "polka"], "scatter": ["stars", "moons", "sparkles"]})
def star_lantern(P, rng, v):
    # cán tre (sau)
    P.add(G.thick(np.array([[6, 30], [44, 104]], float), 8), "stick", WOOD)
    R = 46
    star = K.star(0, 0, R, R * 0.5, 5)
    P.add(star, "star", RED if v != 1 else YELLOW)
    P.add(K.star(0, 0, R * 0.62, R * 0.31, 5), "inner", YELLOW if v != 1 else RED)
    if v == 2:
        P.circle(0, 0, 8, "glow", ORANGE)
    elif v == 0:
        P.circle(0, 0, 7.5, "glow", ORANGE)
    # tua rua ở hai cánh dưới
    for k in (1, 4):
        a = -math.pi / 2 + k * 2 * math.pi / 5
        x, y = R * math.cos(a), R * math.sin(a)
        P.line([(x, y), (x, y + 10)], 1.0)
        P.add(K.drop(x, y + 19, 7.5), "tassel", YELLOW)
    return {}


# ------------------------------------------------------------------ đèn lồng treo
@subject("hanging_lantern", variants=4, group="lantern", tags=("night", "festival"), stand=False,
         prefer={"bg": ["night", "stripes", "rings", "plain"], "scatter": ["stars", "sparkles", "moons"]})
def hanging_lantern(P, rng, v):
    P.line([(0, -40), (0, -24)], 1.2)
    rx, ry = [(38, 34), (34, 38), (30, 40), (42, 30)][v]
    if v == 2:
        body = K.rrect(-rx, -ry + 6, rx, ry - 6, 22)
    else:
        body = K.ell(0, 0, rx, ry)
    ribs = []
    for f in (-0.55, 0.0, 0.55):
        yy = np.linspace(-ry, ry, 40)
        if v == 2:
            ribs.append(np.c_[np.full_like(yy, f * rx), yy])
        else:
            ribs.append(np.c_[f * rx * np.sqrt(np.clip(1 - (yy / ry) ** 2, 0, 1)), yy])
    P.add(body, "body", RED if v != 3 else ORANGE, details=ribs)
    if v == 1:
        out, _, cen = K.flower_shape(0, 0, 14, 5, 0.3)
        P.add(out, "fl", YELLOW)
        P.add(cen, "flc", ORANGE)
    P.rect(-rx * 0.5, -ry - 8, rx * 0.5, -ry + 4, "cap", YELLOW, r=2)
    P.rect(-rx * 0.5, ry - 4, rx * 0.5, ry + 8, "cap", YELLOW, r=2)
    P.rect(-5, ry + 7, 5, ry + 16, "knot", RED)
    fr = np.array([[-8, ry + 14], [8, ry + 14], [10, ry + 40], [-10, ry + 40]], float)
    P.add(fr, "tassel", RED if v != 3 else YELLOW, details=[np.array([[x, ry + 22], [x * 1.1, ry + 40]]) for x in (-3.5, 3.5)])
    return {}


# ------------------------------------------------------------------ nến
@subject("candle", variants=4, tags=("night", "cozy"), prefer={"bg": ["night", "rays", "rings", "table"], "scatter": ["stars", "sparkles"]})
def candle(P, rng, v):
    def one(x, base, h, w, g="wax", hint=CREAM):
        P.rect(x - w, base - h, x + w, base, g, hint, r=3)
        P.blob([(x - w, base - h + 2), (x - w, base - h - 2), (x + w, base - h - 2), (x + w, base - h + 2), (x + w * 0.4, base - h + 12),
                (x + w * 0.1, base - h + 4), (x - w * 0.5, base - h + 9)], "drip", None, n=6)
        P.line([(x, base - h - 2), (x, base - h - 8)], 1.2)
        _flame(P, x, base - h - 18, 7)
    if v == 0:
        P.ellipse(0, 92, 36, 8, "dish", None)
        _band(P, [(32, 86), (52, 84), (40, 96)], 7, "dishh", None)
        one(0, 90, 50, 12)
    elif v == 1:
        P.ellipse(0, 94, 52, 8, "tray", None)
        one(-24, 92, 34, 10)
        one(0, 92, 56, 11)
        one(24, 92, 26, 10)
    elif v == 2:   # nến trong hũ
        P.rect(-30, 30, 30, 96, "jar", 190, r=10)
        P.rect(-22, 64, 22, 92, "wax", CREAM, r=4)
        P.line([(0, 64), (0, 58)], 1.2)
        _flame(P, 0, 48, 7)
        P.line([(-22, 38), (-22, 52)], 1.0)
    else:          # chân đèn
        P.ellipse(0, 94, 30, 7, "foot", YELLOW)
        P.rect(-5, 62, 5, 92, "stand", YELLOW)
        P.ellipse(0, 62, 22, 6, "cup", YELLOW)
        one(0, 58, 40, 10)
    return {}


# ------------------------------------------------------------------ diều
@subject("kite", variants=3, tags=("sky",), stand=False, prefer={"bg": ["clouds", "rays", "plain", "stripes"], "scatter": ["clouds", "leaves"]})
def kite(P, rng, v):
    if v == 2:
        poly = G.regular(0, 0, 42, 6, math.pi / 6)
        dets = [np.array([poly[i], poly[i + 3]]) for i in range(3)]
        top, bot = (0, -42), (0, 42)
    else:
        top, l, bot, r = (0, -52), (-36, -8), (0, 58), (36, -8)
        poly = np.array([top, r, bot, l], float)
        dets = [np.array([top, bot]), np.array([l, r])]
    P.add(poly, "kite", None, details=dets)
    if v == 1:
        P.circle(0, -8, 10, "eye", YELLOW)
    # đuôi
    tail = G.bezier(bot, (bot[0] + 30, bot[1] + 30), (bot[0] - 10, bot[1] + 62), 30)
    P.line(tail, 1.2)
    for t in (0.35, 0.7):
        x, y = tail[int(t * 29)]
        for sx in (-1, 1):
            P.add(np.array([[x, y], [x + sx * 15, y - 9], [x + sx * 15, y + 9]], float), "bow", [RED, YELLOW][int(t > 0.5)])
    lp = poly[int(np.argmin(poly[:, 0]))]
    P.line([lp, (lp[0] - 22, lp[1] + 48)], 0.8)
    return {}


# ------------------------------------------------------------------ thuyền giấy
@subject("paper_boat", variants=3, tags=("rain", "water"), stand=False, prefer={"bg": ["waves", "rain", "plain"], "scatter": ["drops", "bubbles", "clouds"]})
def paper_boat(P, rng, v):
    P.add(np.array([[-52, 50], [52, 50], [36, 72], [-36, 72]], float), "hull", None)
    P.add(np.array([[-36, 50], [0, -4], [36, 50]], float), "sail", None, details=[np.array([[0, -4], [0, 50]])])
    if v == 1:
        P.line([(0, -4), (0, -26)], 1.2)
        P.add(np.array([[0, -26], [20, -20], [0, -14]], float), "flag", RED)
    # nước
    xs = np.linspace(-70, 70, 80)
    wave = np.c_[xs, 70 + 4 * np.sin(xs / 9)]
    P.add(np.r_[wave, [[70, 90], [-70, 90]]], "water", BLUE)
    if v == 2:
        for x, y in ((-40, -10), (30, -24), (48, 10)):
            P.add(K.drop(x, y, 6), "drop", BLUE)
    for x in (-50, 46):
        P.line([(x, 80), (x + 12, 80)], 1.0)
    return {}


# ------------------------------------------------------------------ bánh
@subject("cake", variants=4, tags=("cozy",), prefer={"bg": ["table", "polka", "checker", "rays"], "scatter": ["hearts", "confetti", "stars"]})
def cake(P, rng, v):
    if v == 3:   # cupcake
        P.add(np.array([[-28, 50], [28, 50], [20, 94], [-20, 94]], float), "wrap", None,
              details=[np.array([[x, 50], [x * 0.72, 94]]) for x in (-14, 0, 14)])
        P.blob([(-32, 52), (-34, 38), (-24, 26), (-8, 22), (-12, 10), (4, 2), (14, 12), (24, 24), (34, 38), (32, 52)], "frost", PINK)
        P.line(G.bezier((-24, 40), (0, 30), (24, 42), 20), 1.0)
        P.circle(4, -6, 7, "cherry", RED)
        P.curve((4, -12), (8, -20), (14, -22), 1.1)
        return {"kind": "cupcake"}
    if v == 2:   # miếng bánh
        P.add(np.array([[-40, 90], [40, 90], [40, 60], [-40, 60]], float), "side", CREAM,
              details=[np.array([[-40, 75], [40, 75]])])
        P.add(np.array([[-40, 60], [40, 60], [14, 34], [-58, 46]], float), "top", None)
        P.add(np.array([[-40, 90], [-58, 76], [-58, 46], [-40, 60]], float), "back", None)
        P.circle(-12, 40, 8, "berry", RED)
        P.ellipse(0, 96, 60, 8, "plate", None)
        return {"kind": "slice"}
    P.ellipse(0, 96, 58, 9, "plate", None)
    tiers = [(-44, 44, 58, 92), (-30, 30, 26, 58)] if v == 0 else [(-46, 46, 40, 92)]
    for i, (x0, x1, y0, y1) in enumerate(tiers):
        P.rect(x0, y0, x1, y1, f"tier{i}", None, r=4, details=[np.array([[x0, (y0 + y1) / 2 + 4], [x1, (y0 + y1) / 2 + 4]])])
        # kem chảy
        xs = np.linspace(x0, x1, 9)
        pts = [(x0 - 2, y0 - 2), (x1 + 2, y0 - 2)]
        drip = [(x1 + 2, y0 + 6)]
        for k in range(len(xs) - 1, 0, -1):
            drip.append((xs[k] - (xs[1] - xs[0]) / 2, y0 + (12 if k % 2 else 7)))
        drip.append((x0 - 2, y0 + 6))
        P.blob(pts + drip, f"icing{i}", PINK, n=6)
    tx0, tx1, ty0, _ = tiers[-1]
    if v == 0:
        for x in (-14, 0, 14):
            P.circle(x, ty0 - 5, 6, "berry", RED)
    else:
        for x in (-22, 0, 22):
            P.rect(x - 4, ty0 - 24, x + 4, ty0, "candle", None, r=1.5)
            _flame(P, x, ty0 - 32, 6)
    return {"kind": "tiers" if v == 0 else "birthday"}


# ------------------------------------------------------------------ đồng hồ báo thức
@subject("alarm_clock", variants=3, tags=("night", "cozy"), prefer={"bg": ["shelf", "table", "night", "rays"], "scatter": ["stars", "moons"]})
def alarm_clock(P, rng, v):
    for sx in (-1, 1):
        P.add(G.thick(np.array([[sx * 20, 80], [sx * 30, 96]], float), 7), "leg", None)
    for sx in (-1, 1):
        P.add(G.rotate(K.ell(0, 0, 17, 13), sx * 0.6) + (sx * 30, 8), "bell", YELLOW)
    P.rect(-4, -2, 4, 14, "hammer", None)
    P.circle(0, -4, 5, "knob", None)
    P.circle(0, 48, 40, "body", RED if v != 1 else TEAL)
    P.circle(0, 48, 31, "face", CREAM)
    for k in range(12):
        a = k * math.pi / 6
        r0, r1 = (24, 29) if k % 3 else (21, 29)
        P.line([(r0 * math.cos(a), 48 + r0 * math.sin(a)), (r1 * math.cos(a), 48 + r1 * math.sin(a))], 1.1 if k % 3 else 1.6)
    h = rng.uniform(0, 2 * math.pi)
    P.line([(0, 48), (13 * math.cos(h), 48 + 13 * math.sin(h))], 2.0)
    P.line([(0, 48), (20 * math.cos(h * 12 + 1), 48 + 20 * math.sin(h * 12 + 1))], 1.5)
    P.dot(0, 48, 2.6)
    if v == 2:   # mặt cười ngủ
        for sx in (-1, 1):
            P.arc(sx * 11, 40, 4, 0.4, math.pi - 0.4, 1.1)
    return {}


# ------------------------------------------------------------------ hộp quà
@subject("gift_box", variants=3, tags=("cozy", "festival"), prefer={"bg": ["polka", "rays", "checker", "table"], "scatter": ["confetti", "stars", "hearts"]})
def gift_box(P, rng, v):
    def box(cx, base, w, h, k):
        P.rect(cx - w, base - h, cx + w, base, f"box{k}", None, r=2)
        P.rect(cx - w - 4, base - h - 12, cx + w + 4, base - h + 2, f"lid{k}", None, r=2)
        P.rect(cx - 5.5, base - h - 12, cx + 5.5, base, f"rib{k}", RED)
        top = base - h - 12
        for sx in (-1, 1):
            P.blob([(cx, top), (cx + sx * 10, top - 16), (cx + sx * 24, top - 14), (cx + sx * 20, top - 2)], f"bow{k}", RED, n=8)
        P.circle(cx, top - 2, 5.5, f"knot{k}", RED)
    if v == 0:
        box(0, 96, 40, 50, 0)
    elif v == 1:
        box(-14, 96, 34, 40, 0)
        box(30, 96, 20, 28, 1)
    else:
        box(0, 96, 42, 32, 0)
        box(0, 52, 26, 24, 1)
    return {}


# ------------------------------------------------------------------ hũ kẹo / bánh quy
@subject("candy_jar", variants=3, tags=("cozy",), prefer={"bg": ["shelf", "table", "polka", "stripes"], "scatter": ["hearts", "confetti"]})
def candy_jar(P, rng, v):
    P.rect(-36, 18, 36, 96, "jar", 190, r=14)
    P.rect(-26, 4, 26, 18, "lid", RED if v != 1 else TEAL, r=3)
    P.rect(-30, 0, 30, 8, "lidtop", None, r=3)
    pts = [(-20, 82), (0, 84), (20, 82), (-12, 64), (10, 64), (-22, 46), (22, 46), (0, 44), (-8, 28) if v == 2 else (14, 30)]
    for i, (x, y) in enumerate(pts):
        if v == 1:   # bánh quy
            P.circle(x, y, 9.5, "cookie", WOOD)
            P.dot(x - 3, y - 2, 1.4)
            P.dot(x + 3, y + 2, 1.4)
        else:
            P.circle(x, y, 8.5, f"candy{i % 3}", None)
            if v == 2:
                P.line([(x - 6, y - 3), (x + 6, y + 3)], 0.9)
    return {}


# ------------------------------------------------------------------ radio cũ
@subject("radio", variants=3, tags=("cozy", "night"), prefer={"bg": ["shelf", "table", "stripes", "bricks"], "scatter": ["stars", "hearts"]})
def radio(P, rng, v):
    P.line([(20, 20), (46, -24)], 1.2)
    P.dot(46, -24, 3)
    if v == 2:
        P.blob([(-52, 92), (-52, 50), (-40, 22), (0, 14), (40, 22), (52, 50), (52, 92)], "body", WOOD)
    else:
        P.rect(-54, 24, 54, 92, "body", WOOD if v == 0 else TEAL, r=10)
    for sx in (-1, 1):
        P.rect(sx * 40 - 6, 90, sx * 40 + 6, 100, "foot", None, r=2)
    # loa: lưới bằng vạch dọc
    cx, cy, r = -20, 60, 22
    grill = [np.array([[cx + x, cy - math.sqrt(r * r - x * x) * 0.98], [cx + x, cy + math.sqrt(r * r - x * x) * 0.98]]) for x in (-9, 0, 9)]
    P.add(K.circ(cx, cy, r), "speaker", CREAM, details=grill)
    P.rect(10, 36, 44, 54, "dial", CREAM, r=3)
    for k in range(5):
        P.line([(15 + k * 6.5, 40), (15 + k * 6.5, 46)], 0.9)
    P.circle(18, 72, 7, "knob", None)
    P.circle(36, 72, 7, "knob", None)
    if v == 1:
        for k, (x, y) in enumerate([(-50, -6), (-36, -16)]):
            P.line([(x, y), (x, y - 12), (x + 8, y - 14), (x + 8, y - 2)], 1.2)
            P.dot(x - 2, y + 1, 3)
            P.dot(x + 6, y - 1, 3)
    return {}
