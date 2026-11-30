"""Chủ thể: nơi chốn (cảnh nhỏ tự có đất/nước): nhà vườn, phố nhỏ, hải đăng, núi, thuyền buồm, tàu hoả, rừng, cối xay gió,
lều cắm trại, cầu, lâu đài, nhà trên cây, nhà sàn, cổng tam quan, nhà gỗ trong tuyết.

Toạ độ thiết kế: rộng ~100 (x ∈ [-52, 52]), y hướng xuống, mặt đất ~ y 80–100. Vùng kín (và mọi phần còn thấy sau khi bị
đè) dày ≥ 9 đơn vị; chi tiết mảnh = nét (P.line/curve/arc/dot). Không vẽ người/tay.
"""
from __future__ import annotations

import math

import numpy as np

from .. import geom as G
from . import kit as K
from .catalog import subject

GRASS, SKY, WATER, WOOD, ROOF, STONE, SUN, SNOW, LEAF = 105, 205, 195, 28, 8, 30, 48, 210, 120
XL, XR = -52.0, 52.0


# ------------------------------------------------------------------ helpers
def _ground(P, x0, x1, y, h, g="ground", hint=GRASS, amp=2.0, lam=70.0, ph=0.0):
    top = K.wave(x0, x1, y, amp, lam, ph, n=60)
    return P.poly(np.r_[top, [[x1, y + h], [x0, y + h]]], g, hint)


def _water(P, x0, x1, y, h, k=2, g="water", ph=0.0):
    """k dải sóng chồng nhau (mỗi dải ≥ 10 dày)."""
    step = h / k
    for i in range(k):
        top = K.wave(x0, x1, y + i * step, 2.2, 26.0, ph + i * 1.7, n=80)
        P.poly(np.r_[top, [[x1, y + h], [x0, y + h]]], f"{g}{i % 2}", WATER)


def _pine(P, x, yb, h, w, g="pine", snow=False):
    """Thông một nét viền 3 tầng (một vùng) + thân. snow: tông lạnh + vệt tuyết bằng nét."""
    base = yb - max(12.0, 0.2 * h)
    tw = max(11.0, 0.3 * w)
    P.rect(x - tw / 2, base - 4, x + tw / 2, yb, "trunk", WOOD)
    top = yb - h
    H = base - top
    y1, y2 = base - 0.38 * H, base - 0.68 * H
    L = [(x - w / 2, base), (x - 0.2 * w, y1), (x - 0.37 * w, y1), (x - 0.13 * w, y2), (x - 0.26 * w, y2), (x, top)]
    R = [(2 * x - px, py) for px, py in L[::-1]][1:]
    P.poly(L + R, "snowpine" if snow else g, SNOW if snow else LEAF)


def _tree(P, x, yb, h, r, g="canopy", fruit=False):
    tw = max(9.0, r * 0.36)
    P.add(G.thick(G.bezier((x, yb), (x + 1, yb - h * 0.4), (x, yb - h + r * 0.6), 20), tw + 1.5, tw), "trunk", WOOD)
    cy = yb - h + r * 0.2
    t = np.linspace(0, G.TAU, 90, endpoint=False)
    rad = r * (1 + 0.07 * np.sin(7 * t + x))
    P.add(np.c_[x + rad * np.cos(t), cy + rad * np.sin(t) * 0.92], g, LEAF)
    if fruit:
        for a in (0.6, 2.4, 4.2):
            P.circle(x + r * 0.5 * math.cos(a), cy + r * 0.45 * math.sin(a), 4.6, "fruit", 5)


def _bush(P, x, yb, w, h, g="bush", seed=0.0):
    P.add(K.cloud(x, yb, w, h, 3, seed), g, LEAF)


def _flower(P, x, y, R, rot=0.0, g="flower", stem=0.0):
    if stem > 0:
        P.line([(x, y + R * 0.6), (x + 1, y + stem)], 1.0)
    out, _divs, _cen = K.flower_shape(x, y, R, 5, rot)
    P.add(out, g, 340)
    P.dot(x, y, R * 0.18)


def _window(P, cx, cy, w, h, g="window", cross=False, arch=False, hint=SUN):
    if arch:
        P.add(G.arch(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2, 30), g, hint)
    else:
        P.rect(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2, g, hint, r=1.0)
    if cross and w >= 20 and h >= 20:
        P.line([(cx, cy - h / 2), (cx, cy + h / 2)], 1.0)
        P.line([(cx - w / 2, cy), (cx + w / 2, cy)], 1.0)


def _dome(P, x, y, r, g, hint, ry=None):
    """Nửa vòm trên đáy phẳng (đáy ở y)."""
    ry = r if ry is None else ry
    a = np.linspace(math.pi, G.TAU, 30)
    return P.add(np.r_[[[x - r, y]], np.c_[x + r * np.cos(a), y + ry * np.sin(a)], [[x + r, y]]], g, hint)


def _sun(P, x, y, r, rays=True):
    P.circle(x, y, r, "sun", SUN)
    if rays:
        for k in range(10):
            a = G.TAU * k / 10
            P.line([(x + (r + 3) * math.cos(a), y + (r + 3) * math.sin(a)), (x + (r + 8) * math.cos(a), y + (r + 8) * math.sin(a))], 1.1)


def _moon(P, x, y, r=13.0):
    P.add(K.crescent(x, y, r, 0.5, -0.7), "moon", SUN)


def _cloud(P, x, y, w, h, seed=0.0):
    P.add(K.cloud(x, y, w, max(h, 10.0), 3, seed), "cloud", SKY)


def _bird(P, x, y, s=5.0):
    P.curve((x - s, y - s * 0.3), (x - s * 0.5, y - s * 0.9), (x, y), 0.9)
    P.curve((x, y), (x + s * 0.5, y - s * 0.9), (x + s, y - s * 0.3), 0.9)


def _curved_roof(P, x0, x1, y, h, g="roof", hint=ROOF, lift=7.0):
    """Mái cong kiểu Việt: hai đầu đao vểnh lên; đáy mái ở ~y."""
    bot = G.bezier((x0 - 8, y - lift), ((x0 + x1) / 2, y + lift * 0.55), (x1 + 8, y - lift), 30)
    return P.poly(np.r_[bot, [(x1 - 6, y - h), (x0 + 6, y - h)]], g, hint)


def _fence(P, x0, x1, yb, h=21.0, g="fence", step=21.0):
    """Hàng rào: thanh ngang sát đất (dày 9), cọc nhọn đầu (rộng 9) — khe giữa cọc mở lên trời."""
    P.rect(x0, yb - 9, x1, yb, "rail", WOOD)
    n = int((x1 - x0) // step)
    xs = [(x0 + x1) / 2] if n == 0 else [x0 + (x1 - x0) * i / n for i in range(n + 1)]
    for x in xs:
        P.poly([(x - 4.5, yb), (x - 4.5, yb - h + 5), (x, yb - h), (x + 4.5, yb - h + 5), (x + 4.5, yb)], g, WOOD)


# ------------------------------------------------------------------ 1. nhà vườn
@subject("garden_house", variants=4, group="garden_house", tags=("place", "cozy", "garden"), stand=False,
         prefer={"bg": ["clouds", "rays", "plain"], "scatter": ["flowers", "petals", "hearts"]})
def garden_house(P, rng, v):
    _ground(P, XL, XR, 82, 20, ph=rng.uniform(0, 6))
    if v == 3:
        _tree(P, -45, 84, 58, 11)
    two = v == 2
    top = 12 if two else 34
    x0, x1 = (-24, 24) if v == 3 else ((-22, 22) if v in (0, 2) else (-28, 28))
    if two:
        P.rect(11, top - 38, 21, top - 20, "chimney", 10)
    else:
        P.rect(11, top - 30, 21, top - 8, "chimney", 10)
    P.line([(16, top - 41 if two else top - 33), (13, top - 48 if two else top - 40)], 0.9)
    P.rect(x0, top, x1, 84, "wall", 35)
    if two:
        P.poly([(x0 - 7, top + 2), (x0 + 7, top - 26), (x1 - 7, top - 26), (x1 + 7, top + 2)], "roof", ROOF)
        _window(P, -13, top + 16, 15, 15)
        _window(P, 13, top + 16, 15, 15)
        P.line([(x0, top + 34), (x1, top + 34)], 1.0)
    else:
        P.poly([(x0 - 9, top + 2), (0, top - 34), (x1 + 9, top + 2)], "roof", ROOF)
        P.circle(0, top - 13, 6.5, "attic", SUN)
    dx = -12 if v % 2 == 0 else 11
    P.add(G.arch(dx - 8, 60, dx + 8, 84, 30) if v != 0 else K.rrect(dx - 8, 60, dx + 8, 84, 1.5), "door", 20)
    P.dot(dx + 4, 73, 1.4)
    _window(P, -dx * 0.95, 67, 15, 14, "window")
    P.poly([(dx - 7, 84), (dx + 7, 84), (dx + 18, 102), (dx - 16, 102)], "path", 38)
    if v in (0, 2):   # hàng rào chỉ phía không có lối đi (cửa luôn bên trái ở v0/v2)
        _fence(P, 34, XR + 6, 102, h=24.0)
        _bush(P, -42, 96, 22, 13, seed=v)
    else:
        for k, x in enumerate((-38, 40)):
            _bush(P, x, 96, 24, 14, seed=k + 1)
            _flower(P, x, 84, 9.0, rng.uniform(0, 1.2))
    return {"v": v}


# ------------------------------------------------------------------ 2. phố nhỏ (nhà ống)
@subject("small_street", variants=4, group="small_street", tags=("place", "city", "cozy"), stand=False,
         prefer={"bg": ["clouds", "night", "plain"], "scatter": ["stars", "moons", "clouds"]})
def small_street(P, rng, v):
    n = 3
    W = 102.0
    w = W / n
    xs = [-W / 2 + w * i for i in range(n + 1)]
    P.rect(XL, 92, XR, 104, "sidewalk", 35)
    hs = [rng.uniform(54, 82) for _ in range(n)]
    for i in range(n):
        a, b = xs[i], xs[i + 1]
        top = 92 - hs[i]
        P.rect(a, top, b, 92, f"house{i % 2}", [35, 15, 50, 190][(i + v) % 4])
        if (i + v) % 2 == 0:
            P.rect(a - 1.5, top - 9, b + 1.5, top, "parapet", 25)
        else:
            P.poly([(a - 2, top + 1), ((a + b) / 2, top - 14), (b + 2, top + 1)], "roof", ROOF)
        cx = (a + b) / 2
        # tầng trên: cửa sổ
        y = top + 12
        while y + 16 < 58:
            _window(P, cx, y + 7, 13, 14, arch=(i + v) % 3 == 0)
            y += 24
        # mái hiên sọc (3 sọc rộng ~11)
        ay = 62
        P.poly([(a + 1, ay), (b - 1, ay), (b + 2, ay + 10), (a - 2, ay + 10)], f"awning{i % 2}", [5, 200, 100, 45][(i + v) % 4],
               details=[np.array([[a + 1 + (b - a - 2) * k / 3, ay], [a - 2 + (b - a + 4) * k / 3, ay + 10]]) for k in (1, 2)])
        P.rect(cx - 7, 77, cx + 7, 92, "door", 20, r=1.0)
    if v >= 2:   # đèn lồng treo dưới hiên, ở ranh hai nhà
        for x in xs[1:-1]:
            P.line([(x, 72), (x, 75)], 0.9)
            P.ellipse(x, 81, 5.0, 6.0, "lantern", 5)
            P.line([(x, 87), (x, 90)], 0.9)
    if v in (1, 3):
        _moon(P, 38, -14, 12)
    elif v == 0:
        _sun(P, 36, -16, 8, rays=True)
    return {"n": n, "h": [round(h) for h in hs]}


# ------------------------------------------------------------------ 3. hải đăng
@subject("lighthouse", variants=4, group="lighthouse", tags=("place", "sea", "night"), stand=False,
         prefer={"bg": ["night", "clouds", "rays", "plain"], "scatter": ["stars", "clouds", "moons"]},
         avoid={"bg": ["rain"]})
def lighthouse(P, rng, v):
    night = v in (1, 3)
    yt = 22
    if night:
        for sg in (-1, 1):
            P.poly([(sg * 9, yt - 14), (sg * 50, yt - 30), (sg * 50, yt + 2)], "beam", SUN)
    else:
        _cloud(P, -34, 6, 26, 11, 1.0)
        _bird(P, 30, 4)
        _bird(P, 40, 10, 4)
    P.blob([(-40, 92), (-34, 74), (-18, 66), (2, 68), (22, 64), (36, 74), (42, 92)], "rock", STONE)
    if v >= 2:   # nhà người gác
        P.rect(16, 56, 40, 76, "hut", 35)
        P.poly([(12, 57), (28, 44), (44, 57)], "hutroof", ROOF)
        _window(P, 28, 66, 10, 10)
    yb = 76

    def half(y):
        return 15 - (yb - y) * 0.1

    k = 4
    for i in range(k):
        ya = yb - (yb - yt) * i / k
        yz = yb - (yb - yt) * (i + 1) / k
        P.poly([(-half(ya), ya), (half(ya), ya), (half(yz), yz), (-half(yz), yz)], f"stripe{i % 2}", 0 if i % 2 else 210)
    P.add(G.arch(-6, 58, 6, 76, 30), "door", WOOD)
    _window(P, 0, 39, 9, 11)
    # buồng đèn, lan can, sàn
    P.rect(-9, yt - 28, 9, yt - 8, "lamp", SUN)
    P.rect(-16, yt - 17, 16, yt - 8, "railing", 25,
           details=[np.array([[x, yt - 17], [x, yt - 8]]) for x in (-5.5, 5.5)])
    P.rect(-16, yt - 8, 16, yt, "gallery", 25)
    _dome(P, 0, yt - 28, 11, "dome", 5)
    P.line([(0, yt - 39), (0, yt - 45)], 1.2)
    _water(P, XL, XR, 84, 18, 2, ph=rng.uniform(0, 6))
    return {"night": night, "hut": v >= 2}


# ------------------------------------------------------------------ 4. núi
@subject("mountains", variants=4, group="mountains", tags=("place", "calm"), stand=False,
         prefer={"bg": ["clouds", "rays", "night", "plain"], "scatter": ["clouds", "stars"]})
def mountains(P, rng, v):
    peaks = [(-30, 6, 36), (16, -6, 42)] if v != 2 else [(-34, 14, 30), (2, -8, 44), (36, 12, 28)]
    sx = -30 if v == 2 else 36
    if v in (1, 3):
        _moon(P, sx, -18, 14)
    else:
        _sun(P, sx, -18, 10, rays=v == 0)
    for i, (px, py, hw) in enumerate(peaks):
        base = 80
        tri = np.array([(px - hw * 1.25, base), (px, py), (px + hw * 1.25, base)])
        P.poly(G.clip_convex(tri, K.rrect(XL, -60, XR, 110)), f"mount{i % 2}", 230 if i % 2 else 260)
        d = (base - py) * 0.34
        sw = hw * 1.25 * d / (base - py)
        P.poly([(px - sw, py + d), (px, py), (px + sw, py + d), (px + sw * 0.4, py + d - 5), (px, py + d + 1), (px - sw * 0.45, py + d - 5)],
               "snow", SNOW)
    if v == 3:   # hồ
        P.poly(np.r_[K.wave(XL, XR, 78, 1.2, 40, 0, 40), [[XR, 102], [XL, 102]]], "lake", WATER)
        P.line([(-20, 87), (4, 87)], 0.9)
        P.line([(10, 94), (30, 94)], 0.9)
        for x in (-30, 30):
            _pine(P, x, 102, 44, 26)
    else:
        _ground(P, XL, XR, 76, 26, amp=3.0, lam=60, ph=rng.uniform(0, 6))
        for k, x in enumerate((-38, -14, 16, 40) if v != 2 else (-38, 40)):
            _pine(P, x, 102 - (k % 2) * 4, 46 - (k % 2) * 4, 25, snow=v == 1)
    _bird(P, 4, 22)
    return {"peaks": len(peaks)}


# ------------------------------------------------------------------ 5. thuyền buồm
@subject("sailboat", variants=4, group="sailboat", tags=("place", "sea", "calm"), stand=False,
         prefer={"bg": ["clouds", "rays", "plain", "night"], "scatter": ["clouds", "bubbles", "stars"]},
         avoid={"bg": ["rain"]})
def sailboat(P, rng, v):
    if v == 3:
        _moon(P, -34, 2, 13)
    else:
        _sun(P, 36, 0, 9, rays=v != 1)
    mx = 0
    P.line([(mx, 68), (mx, 4)], 2.0)
    if v == 1:
        P.poly([(mx + 3, 10), (mx + 3, 62), (mx + 36, 62)], "sail", 45)
        P.poly([(mx - 3, 16), (mx - 3, 62), (mx - 28, 62)], "sail2", 200)
    else:
        big = np.r_[[[mx + 3, 8]], G.bezier((mx + 3, 8), (mx + 30, 30), (mx + 38, 62), 20)[1:], [[mx + 3, 62]]]
        stripes = [np.array([[mx + 3, y], [mx + 3 + 35 * (y - 8) / 54 + 2, y]]) for y in (30, 46)] if v == 2 else []
        P.poly(big, "sail", 45, details=stripes)
        P.poly([(mx - 3, 18), (mx - 3, 62), (mx - 26, 62)], "sail2", 200)
    P.poly([(mx + 2, 6), (mx + 16, 0), (mx + 2, -7)], "flag", 5)
    hull = np.r_[[[-40, 64]], [[40, 64]], G.bezier((40, 64), (30, 84), (18, 84), 12)[1:], G.bezier((-18, 84), (-30, 84), (-40, 64), 12)]
    P.poly(hull, "hull", WOOD)
    for x in (-18, 0, 18):
        P.circle(x, 71.5, 4.6, "porthole", SKY)
    _water(P, XL, XR, 82, 20, 2, ph=rng.uniform(0, 6))
    if v != 3:
        _cloud(P, -32, 16, 24, 10, 2.0)
    _bird(P, -14, 2)
    return {"sails": 2, "striped": v == 2}


# ------------------------------------------------------------------ 6. tàu hoả
@subject("train", variants=4, group="train", tags=("place", "travel"), stand=False,
         prefer={"bg": ["clouds", "stripes", "plain"], "scatter": ["clouds", "stars", "confetti"]})
def train(P, rng, v):
    yr = 84
    P.rect(XL, yr, XR, yr + 9, "rail", 25)
    for x in np.arange(XL + 4, XR, 10):
        P.line([(x, yr + 9), (x - 2, yr + 15)], 1.0)
    puffs = [(33, 13, 8), (41, 2, 10), (51, -9, 11)] if v != 2 else [(33, 13, 8), (43, 3, 10)]
    for x, y, r in puffs:
        P.circle(x, y, r, "smoke", SKY)
    # đầu máy (hướng phải): cabin + nồi hơi chạm thẳng xuống ray
    P.poly([(28, 50), (26, 30), (40, 30), (38, 50)], "chimney", 25)
    P.rect(23, 21, 43, 31, "chimtop", 25)
    P.rect(14, 50, 46, yr, "boiler", 200, r=4.0)
    P.rect(-4, 40, 16, yr, "cab", 5)
    P.rect(-8, 32, 20, 41, "cabroof", 25)
    _window(P, 6, 53, 12, 12)
    P.circle(46, 59, 5.0, "lamp", SUN)
    P.poly([(46, 66), (58, yr), (46, yr)], "catcher", 5)
    P.circle(5, 76, 8.5, "wheel", 25)
    P.circle(31, 77, 7.5, "wheel", 25)
    P.dot(5, 76, 1.8)

    nc = 1 if v in (0, 3) else 2
    cw = 42 if nc == 1 else 22
    x1 = -4
    for k in range(nc):
        a, b = x1 - cw, x1
        P.rect(a, 46, b, yr, f"car{k}", [100, 45, 300][(k + v) % 3], r=2.0)
        P.rect(a - 2, 38, b + 2, 47, "carroof", 25)
        nw = 2 if cw >= 36 else 1
        for j in range(nw):
            _window(P, a + cw * (j + 0.5) / nw, 58, 11, 11)
        for x in (a + 8, b - 8):
            P.circle(x, 80, 6.8, "wheel", 25)
        x1 = a - 8
    if v == 3:
        for x, y in ((-44, 8), (-20, -2)):
            _cloud(P, x, y, 24, 10, x)
    return {"cars": nc}


# ------------------------------------------------------------------ 7. rừng
@subject("forest", variants=4, group="forest", tags=("place", "calm", "garden"), stand=False,
         prefer={"bg": ["clouds", "night", "rays", "plain"], "scatter": ["leaves", "stars", "moons"]})
def forest(P, rng, v):
    if v == 1:
        _moon(P, 0, 0, 12)
    elif v == 2:
        _sun(P, 0, 0, 9, rays=True)
    _ground(P, XL, XR, 70, 32, amp=2.5, lam=80, ph=rng.uniform(0, 6))
    path = np.r_[G.bezier((-6, 70), (14, 86), (-5, 102), 20), G.bezier((15, 102), (32, 86), (6, 70), 20)]
    P.poly(path, "path", 38)
    for x, yb in [(-40, 72), (-15, 68), (19, 68), (42, 72)]:
        _pine(P, x, yb, 52, 25, snow=v == 3)
    for i, x in enumerate((-37, 39)):
        _bush(P, x, 102, 28, 14, "snowbush" if v == 3 else "bush", seed=i + v)
    if v != 3:   # nấm
        for x, y in ((-12, 101),):
            P.rect(x - 4.5, y - 9, x + 4.5, y, "mstem", 40)
            _dome(P, x, y - 8, 10, "mcap", 5, ry=9)
    return {"v": v}


# ------------------------------------------------------------------ 8. cối xay gió
@subject("windmill", variants=3, group="windmill", tags=("place", "garden", "calm"), stand=False,
         prefer={"bg": ["clouds", "rays", "plain"], "scatter": ["clouds", "flowers", "petals"]})
def windmill(P, rng, v):
    _ground(P, XL, XR, 78, 24, amp=4, lam=110, ph=rng.uniform(0, 6))
    hub = (0, 22)
    a0 = rng.uniform(0, 0.7)
    for k in range(4):   # cánh sau tháp
        a = a0 + k * math.pi / 2
        c, s = math.cos(a), math.sin(a)
        q = np.array([[8, -6.5], [44, -7.5], [44, 7.5], [8, 6.5]]) if v != 1 else np.array([[8, -2], [44, -2], [44, 12], [8, 10]])
        P.poly(q @ np.array([[c, s], [-s, c]]) + hub, f"blade{k % 2}", 25 if v != 2 else 45)
    P.poly([(-17, 82), (-11, 26), (11, 26), (17, 82)], "tower", 35)
    _dome(P, 0, 27, 14, "cap", ROOF, ry=13)
    P.add(G.arch(-6, 64, 6, 82, 30), "door", WOOD)
    _window(P, 0, 46, 10, 11)
    P.circle(*hub, 5.0, "hub", 25)
    if v == 2:
        for k, x in enumerate((-44, -24, 24, 44)):
            _flower(P, x, 90 + (k % 2) * 3, 9.0, x * 0.3, g="tulip")
    else:
        _fence(P, XL + 3, -26, 98)
        _fence(P, 26, XR - 3, 98)
    _cloud(P, 38, -6, 22, 10, 3.0)
    return {"a0": round(a0, 2)}


# ------------------------------------------------------------------ 9. lều cắm trại
@subject("camping_tent", variants=4, group="camping_tent", tags=("place", "night", "cozy"), stand=False,
         prefer={"bg": ["night", "plain", "clouds"], "scatter": ["stars", "moons", "sparkles"]})
def camping_tent(P, rng, v):
    if v != 2:
        _moon(P, 34, -8, 13)
    else:
        _sun(P, -36, -6, 8, rays=True)
    _ground(P, XL, XR, 64, 38, amp=1.5, lam=90)
    for x, yb, h in ((-42, 64, 48), (42, 64, 44)):
        _pine(P, x, yb, h, 25)
    tx = -14 if v % 2 == 0 else 12
    P.poly([(tx - 32, 90), (tx, 28), (tx + 32, 90)], "tent", [10, 200, 100, 45][v])
    P.poly([(tx - 13, 90), (tx, 54), (tx + 13, 90)], "door", 25)
    P.line([(tx, 28), (tx - 3, 20)], 1.2)
    P.line([(tx, 28), (tx + 4, 20)], 1.2)
    fx = 36 if tx < 0 else -36
    P.add(K.rrect(fx - 13, 92, fx + 13, 101, 4.5), "log", WOOD)
    P.add(K.drop(fx, 80, 10, 0.0), "flame", 20)
    for k in range(3):
        P.dot(fx - 10 + k * 10, 62 - k * 3, 1.0)
    return {"tent": tx}


# ------------------------------------------------------------------ 10. cầu
@subject("bridge", variants=3, group="bridge", tags=("place", "calm", "garden"), stand=False,
         prefer={"bg": ["clouds", "rays", "plain"], "scatter": ["leaves", "petals", "clouds"]})
def bridge(P, rng, v):
    _water(P, -40, 40, 74, 30, 2, ph=rng.uniform(0, 6))
    P.poly([(XL, 60), (-34, 60), (-24, 104), (XL, 104)], "bankL", GRASS)
    P.poly([(XR, 60), (34, 60), (24, 104), (XR, 104)], "bankR", GRASS)
    if v == 0:   # cầu đá vòm
        top = G.bezier((-50, 46), (0, 34), (50, 46), 30)
        arch = np.c_[24 * np.cos(np.linspace(0, math.pi, 30)), 82 - 30 * np.sin(np.linspace(0, math.pi, 30))]
        poly = np.r_[top, [[50, 60]], [[34, 60]], [[29.5, 80]], [[24, 82]], arch[1:-1], [[-24, 82]], [[-29.5, 80]], [[-34, 60]], [[-50, 60]]]
        P.poly(poly, "stone", STONE)
        for k in range(5):
            a = math.pi * (k + 0.5) / 5
            P.line([(24 * math.cos(a), 82 - 30 * math.sin(a)), (32 * math.cos(a), 82 - 38 * math.sin(a))], 1.0)
    else:        # cầu gỗ cong có lan can
        hump = 14 if v == 1 else 6
        deck_t = G.bezier((-52, 52), (0, 52 - hump * 2), (52, 52), 30)
        P.poly(np.r_[deck_t, (deck_t + (0, 10))[::-1]], "deck", WOOD if v == 2 else 5)
        rail_t = deck_t - (0, 16)
        P.line(rail_t, 1.5)
        for i in np.linspace(0, 29, 8).round().astype(int):
            P.line([deck_t[i], rail_t[i]], 1.3)

        for x in (-14, 14):
            y = float(np.interp(x, deck_t[:, 0], deck_t[:, 1]))
            P.rect(x - 5, y + 10, x + 5, 96, "pillar", WOOD)
    for x in (-46, -35.5, 35.5, 46):   # cỏ lau
        P.curve((x - 2, 100), (x - 3, 96), (x, 90), 1.1)
        P.ellipse(x, 82, 4.8, 8.0, "reed", 30)
    _cloud(P, -26, 14, 26, 10, 1.0)
    _bird(P, 26, 14)
    return {"kind": ["stone", "arched", "wood"][v]}


# ------------------------------------------------------------------ 11. lâu đài
@subject("castle", variants=3, group="castle", tags=("place", "dream"), stand=False,
         prefer={"bg": ["clouds", "rays", "night", "plain"], "scatter": ["stars", "hearts", "sparkles"]})
def castle(P, rng, v):
    _ground(P, XL, XR, 82, 20, amp=3, lam=100)

    def merlons(x0, x1, y, g):
        n = max(2, int(round((x1 - x0 + 9) / 19)))
        w = (x1 - x0) / (2 * n - 1)
        for i in range(n):
            P.rect(x0 + 2 * i * w, y - 9, x0 + (2 * i + 1) * w, y + 0.5, g, STONE)

    merlons(-24, 24, 40, "merlon")
    P.rect(-24, 40, 24, 86, "wall", STONE)
    P.add(G.arch(-10, 60, 10, 86, 30), "gate", WOOD, details=[np.array([[0, 70], [0, 86]])])
    _window(P, -14, 51, 9, 12, arch=True)
    _window(P, 14, 51, 9, 12, arch=True)
    for sx in (-1, 1):
        x0, x1 = sx * 23, sx * 44
        a, b = min(x0, x1), max(x0, x1)
        ty = 28 if v != 1 else 22
        P.rect(a, ty, b, 86, "tower", STONE)
        if v == 2:
            merlons(a, b, ty, "tmerlon")
        else:
            m = (a + b) / 2
            P.poly([(a - 4, ty), (m, ty - 30), (b + 4, ty)], "cone", [300, 5, 210][v])
            P.line([(m, ty - 30), (m, ty - 46)], 1.1)
            P.poly([(m, ty - 45), (m + 16 * sx, ty - 38), (m, ty - 30)], "flag", 45)
        _window(P, (a + b) / 2, ty + 17, 10, 14, arch=True)
    if v != 2:
        P.rect(-10, 14, 10, 40, "keep", STONE)
        P.poly([(-14, 14), (0, -12), (14, 14)], "cone", [300, 5, 210][v])
        P.circle(0, 27, 5.0, "rose", 340)
    return {"v": v}


# ------------------------------------------------------------------ 12. nhà trên cây
@subject("treehouse", variants=3, group="treehouse", tags=("place", "garden", "cozy"), stand=False,
         prefer={"bg": ["clouds", "rays", "plain"], "scatter": ["leaves", "flowers", "clouds"]})
def treehouse(P, rng, v):
    _ground(P, XL, XR, 88, 14, amp=2, lam=70)
    P.add(G.thick(G.bezier((0, 92), (-4, 60), (2, 20), 30), 22, 14), "trunk", WOOD)
    t = np.linspace(0, G.TAU, 160, endpoint=False)
    rad = 1 + 0.06 * np.sin(8 * t + 0.4)
    P.add(np.c_[48 * rad * np.cos(t), 10 + 34 * rad * np.sin(t)], "canopy", LEAF)
    P.rect(-30, 52, 34, 61, "deck", 30)
    hx = 4 if v != 1 else -2
    P.rect(hx - 20, 30, hx + 20, 52, "house", 20)
    P.poly([(hx - 26, 31), (hx, 12), (hx + 26, 31)], "roof", ROOF)
    _window(P, hx - 9, 41, 11, 11)
    P.add(K.rrect(hx + 4, 36, hx + 14, 52, 2.0), "door", 25)
    lx = 20
    P.line([(lx, 61), (lx, 92)], 1.2)
    P.line([(lx + 12, 61), (lx + 12, 92)], 1.2)
    for y in (71, 81):
        P.line([(lx, y), (lx + 12, y)], 1.1)
    if v >= 1:   # xích đu
        P.line([(-32, 34), (-32, 70)], 1.0)
        P.line([(-18, 41), (-18, 70)], 1.0)
        P.rect(-37, 70, -13, 79, "swing", 5)
    if v == 2:
        for a in (0.5, 2.6, 4.0):
            P.circle(32 * math.cos(a), 6 + 13 * math.sin(a), 4.6, "fruit", 5)
    return {"v": v}


# ------------------------------------------------------------------ 13. nhà sàn
@subject("stilt_house", variants=3, group="stilt_house", tags=("place", "vietnam", "calm"), stand=False,
         prefer={"bg": ["clouds", "rays", "plain"], "scatter": ["clouds", "leaves", "petals"]})
def stilt_house(P, rng, v):
    if v == 1:
        _water(P, XL, XR, 76, 26, 2, ph=rng.uniform(0, 6))
        _sun(P, 38, -8, 8, rays=False)
    else:
        _ground(P, XL, XR, 78, 24, amp=1.5, lam=50)
        for row in range(2):   # mạ non bằng nét
            y = 89 + row * 8
            for x in range(-48, 50, 9):
                P.line([(x, y), (x - 1.5, y - 4)], 0.9)
                P.line([(x, y), (x + 1.5, y - 4)], 0.9)
    for x in (-30, -6, 18):
        P.rect(x - 5, 52, x + 5, 84, "stilt", WOOD)
    P.rect(-36, 45, 34, 54, "floor", 30)
    P.rect(-30, 26, 28, 45, "wall", 35)
    _window(P, -8, 35, 16, 11)
    P.add(K.rrect(10, 30, 20, 45, 1.0), "door", 25)
    P.poly([(-44, 28), (-24, -6), (22, -6), (42, 28)], "thatch", 40, details=[np.array([[-34, 12], [32, 12]])])
    P.line([(34, 52), (44, 82)], 1.3)
    P.line([(46, 52), (56, 82)], 1.3)
    for t in (0.33, 0.66):
        P.line([(34 + 10 * t, 52 + 30 * t), (46 + 10 * t, 52 + 30 * t)], 1.1)
    if v != 1:   # cây chuối bên trái
        P.add(G.thick(G.bezier((-46, 84), (-49, 60), (-45, 36), 20), 9, 9), "palm", WOOD)
        for a, L in ((-2.7, 18), (-1.6, 19), (-0.5, 17)):
            p1 = (-45 + L * math.cos(a), 36 + L * math.sin(a))
            poly, _vein = G.leaf((-45, 36), p1, 6.0, bend=3)
            P.add(poly, "frond", LEAF)
    return {"water": v == 1}


# ------------------------------------------------------------------ 14. cổng tam quan
@subject("pagoda_gate", variants=3, group="pagoda_gate", tags=("place", "vietnam", "calm"), stand=False,
         prefer={"bg": ["clouds", "rays", "plain"], "scatter": ["petals", "clouds", "leaves"]})
def pagoda_gate(P, rng, v):
    _ground(P, XL, XR, 86, 16, "yard", 38, amp=0.0)
    if v == 2:
        P.add(K.cloud(30, 44, 50, 34, 3, 0.9), "tree", LEAF)
    for sx in (-1, 1):
        a, b = sx * 17, sx * 44
        a, b = min(a, b), max(a, b)
        cx = (a + b) / 2
        P.rect(a, 48, b, 86, "sidewall", 35)
        P.add(G.arch(cx - 7, 62, cx + 7, 86, 30), "sidegate", WOOD)
        _curved_roof(P, a - 2, b + 2, 50, 10, "sideroof", ROOF, lift=5)
    P.rect(-18, 34, 18, 86, "mainwall", 35)
    P.add(G.arch(-11, 52, 11, 86, 30), "maingate", WOOD, details=[np.array([[0, 63], [0, 86]])])
    _curved_roof(P, -22, 22, 40, 10, "roof1", ROOF, lift=6)
    P.rect(-13, 12, 13, 30.5, "upper", 35)
    _curved_roof(P, -18, 18, 17, 11, "roof2", ROOF, lift=6)
    P.circle(0, 2, 4.8, "pearl", SUN)
    if v != 2:
        _cloud(P, -34, 4, 26, 10, 1.3)
        _bird(P, 34, 6)
    P.rect(-24, 86, 24, 95, "step", STONE)
    return {"v": v}


# ------------------------------------------------------------------ 15. nhà gỗ trong tuyết
@subject("snowy_cabin", variants=3, group="snowy_cabin", tags=("place", "night", "cozy", "winter"), stand=False,
         prefer={"bg": ["night", "polka", "plain"], "scatter": ["stars", "sparkles", "moons"]})
def snowy_cabin(P, rng, v):
    if v == 1:
        _moon(P, -36, -6, 13)
    P.blob([(XL - 2, 84), (-30, 78), (0, 82), (30, 77), (XR + 2, 83), (XR + 2, 102), (XL - 2, 102)], "snowground", SNOW)
    for x, yb, h in ((-48, 88, 40), (48, 88, 38)):
        _pine(P, x, yb, h, 22, snow=True)
    for x, y, r in ((21, -21, 5.5), (28, -33, 6.5), (36, -46, 7.5)):
        P.circle(x, y, r, "smoke", SKY)
    P.rect(14, -4, 24, 30, "chimney", 10)
    P.rect(11, -13, 27, -2, "chimsnow", SNOW)
    logs = [np.array([[-30, y], [30, y]]) for y in (52, 63, 74)]
    P.rect(-30, 41, 30, 86, "logs", WOOD, details=logs)
    P.poly([(-38, 42), (0, 8), (38, 42)], "roof", ROOF)
    P.add(K.spline([(-40, 44), (-31, 36), (0, 6), (31, 36), (40, 44), (30, 47), (16, 40), (0, 47), (-16, 40), (-30, 47)], True, 8),
          "roofsnow", SNOW)
    P.add(K.rrect(-19, 58, -5, 86, 1.5), "door", 25)
    P.dot(-8, 72, 1.3)
    _window(P, 13, 64, 14, 14)
    if v == 2:
        P.rect(-50, 88, -36, 100, "gift", 5)
        P.rect(36, 90, 50, 100, "gift2", 120)
    return {"v": v}
