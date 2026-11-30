"""Chủ thể: cây cỏ, hoa, bầu trời (dịu, dễ thương, vùng kín ≥ 7 đơn vị thiết kế). Toạ độ thiết kế ~100 đơn vị, y hướng xuống."""
from __future__ import annotations

import math

import numpy as np

from .. import geom as G
from . import kit as K
from .catalog import subject

GREEN, LEAF2, BROWN, POT, YELLOW, PINK, RED, SKY, WATER, CREAM = 110, 130, 25, 18, 50, 340, 5, 210, 195, 40
TAU = G.TAU


# ------------------------------------------------------------------ dùng chung
def _face(P, x, y, w, *, sleepy=False, cheeks=True, smile=True, er=2.3):
    for sx in (-1, 1):
        if sleepy:
            P.arc(x + sx * w, y - 1.2, 3.6, 0.35, math.pi - 0.35, 1.2)
        else:
            P.dot(x + sx * w, y, er)
    if smile:
        P.arc(x, y + w * 0.35, w * 0.42, 0.35, math.pi - 0.35, 1.1)
    if cheeks:
        for sx in (-1, 1):
            P.ellipse(x + sx * (w + 5.2), y + w * 0.55 + 1.5, 4.4, 3.7, "cheek", PINK)


def _pot(P, x, yb, wt, wb, h, v=0, face=False):
    """Chậu: thân hình thang + vành. yb = đáy. Trả y miệng chậu."""
    rim_h = 9
    yt = yb - h
    body = np.array([[x - wt / 2, yt + rim_h - 1], [x + wt / 2, yt + rim_h - 1], [x + wb / 2, yb], [x - wb / 2, yb]])
    dets = []
    if v % 3 == 1:            # vạch ngang lượn sóng chia thân chậu
        ym = yt + rim_h + (h - rim_h) * 0.45
        f = (ym - (yt + rim_h - 1)) / (yb - (yt + rim_h - 1))
        half = wt / 2 + (wb / 2 - wt / 2) * f
        xs = np.linspace(x - half - 0.5, x + half + 0.5, 30)
        dets.append(np.c_[xs, ym + 2.2 * np.sin((xs - x) / half * 3 * math.pi)])
    P.poly(body, "pot", POT, details=dets)
    P.rect(x - wt / 2 - 4, yt, x + wt / 2 + 4, yt + rim_h, "rim", POT + 8, r=2.5)
    if face:
        _face(P, x, yt + rim_h + (h - rim_h) * 0.5, 7, cheeks=True)
    elif v % 3 == 2:          # chấm tròn trang trí
        cy = yt + rim_h + (h - rim_h) * 0.5
        for dx in (-wt * 0.28, 0, wt * 0.28):
            P.circle(x + dx, cy, 4.2, "potdot", None)
    return yt


def _ground(P, x, y, rx, ry=9, g="ground", hint=100):
    P.ellipse(x, y, rx, ry, g, hint)


def _lobe_flower(P, x, y, R, rot, g, hint, rc=0.36, notch=0.0, k=5, divide=False):
    """Hoa một vùng cánh (k thuỳ) + nhuỵ; notch > 0: cánh có khía ở đầu (hoa đào); divide: vạch chia cánh."""
    t = np.linspace(0, TAU, 50 * k, endpoint=False)
    r = R * (0.68 + 0.32 * np.abs(np.cos(k * (t - rot) / 2)) ** 0.55)
    if notch > 0:
        ph = np.mod(k * (t - rot) / TAU, 1.0)           # 0 ở giữa thuỳ
        d = np.minimum(ph, 1 - ph)
        r = r - R * notch * np.exp(-(d / 0.045) ** 2)
    out = np.c_[x + r * np.cos(t), y + r * np.sin(t)]
    dets = []
    if divide:
        for j in range(k):
            a = rot + (j + 0.5) * TAU / k
            dets.append(np.array([[x + R * rc * 0.95 * math.cos(a), y + R * rc * 0.95 * math.sin(a)],
                                  [x + R * 0.72 * math.cos(a), y + R * 0.72 * math.sin(a)]]))
    P.add(out, g, hint, details=dets)
    P.circle(x, y, max(3.8, R * rc), g + "c", YELLOW if hint != YELLOW else 30)


def _leaf(P, p0, p1, hw, g="leaf", hint=GREEN, vein=True, bend=0.0):
    poly, v = G.leaf(p0, p1, hw, bend=bend)
    dets = [v[: max(2, int(len(v) * 0.55))]] if vein and hw >= 7 else []
    P.add(poly, g, hint, details=dets)


# ================================================================== CÂY CỎ
@subject("mushrooms", variants=4, tags=("garden", "cozy"), prefer={"bg": ["hills", "polka", "rays"], "scatter": ["leaves", "flowers", "sparkles"]})
def mushrooms(P, rng, v):
    _ground(P, 0, 98, 52, 9, "grass", 100)
    specs = {0: [(0, 1.0)], 1: [(-18, 1.0), (37, 0.6)], 2: [(-37, 0.6), (2, 1.0), (41, 0.55)], 3: [(0, 1.0)]}[v]
    specs = sorted(specs, key=lambda s: s[1])
    for i, (x, sc) in enumerate(specs):
        h = 40 * sc
        sw = 11 * sc + 2
        rx, ry = 34 * sc, 26 * sc
        yb = 98 - h
        P.rect(x - sw, yb - 2, x + sw, 99, "stem", CREAM, r=sw * 0.7)
        if v == 3:
            _face(P, x, yb + h * 0.42, 6, cheeks=True)
        t = np.linspace(math.pi, TAU, 50)
        dome = np.c_[x + rx * np.cos(t), yb + ry * np.sin(t)]
        under = G.bezier((x + rx, yb), (x, yb + ry * 0.35), (x - rx, yb), 24)[1:-1]
        spots = []
        for fx, fy, fr in ((-0.5, -0.42, 0.17), (0.08, -0.72, 0.15), (0.52, -0.38, 0.15), (-0.12, -0.25, 0.12)):
            r = max(4.0, rx * fr)
            spots.append((x + fx * rx, yb + fy * ry, r))
        P.add(np.r_[dome, under], "cap", RED if i % 2 == 0 else 20)
        for sx, sy, r in spots[: 3 if sc < 0.8 else 4]:
            P.circle(sx, sy, r, "spot", CREAM)
    # cỏ
    for gx in (-58, 56):
        P.line([(gx - 5, 96), (gx - 7, 84)], 1.1)
        P.line([(gx, 96), (gx + 1, 81)], 1.1)
        P.line([(gx + 5, 96), (gx + 8, 86)], 1.1)
    return {"n": len(specs)}


@subject("potted_cactus", variants=4, tags=("cozy", "home"), prefer={"bg": ["shelf", "table", "stripes"], "scatter": ["sparkles", "hearts"]})
def potted_cactus(P, rng, v):
    yt = _pot(P, 0, 100, 56, 42, 32, v, face=(v == 0))
    top = yt + 2
    if v in (0, 3):
        xs = [0] if v == 0 else [-12, 13]
        for j, x in enumerate(xs):
            hh = 62 if v == 0 else (54 if j == 0 else 40)
            w = 26 if v == 0 else 20
            # tay
            for side, yy, L in ((-1, 0.45, 16), (1, 0.62, 13)):
                if v == 3 and j == 1 and side < 0:
                    continue
                y0 = top - hh * yy
                path = K.spline([(x + side * w * 0.3, y0), (x + side * (w * 0.5 + L * 0.7), y0 + 2), (x + side * (w * 0.5 + L), y0 - 6),
                                 (x + side * (w * 0.5 + L), y0 - 18)], closed=False, n=10)
                P.add(G.thick(path, 11, 10), "arm", GREEN)
                P.circle(path[-1][0], path[-1][1], 5.2, "arm", GREEN)
            body = K.rrect(x - w / 2, top - hh, x + w / 2, top + 4, w / 2)
            ribs = [np.array([[x, top - hh + 6], [x, top - 2]])] if w >= 24 else []
            P.add(body, "body", GREEN, details=ribs)
            for k in range(5):
                yy = top - hh * (0.2 + 0.15 * k)
                P.line([(x - w * 0.32, yy), (x - w * 0.32 - 3, yy - 1.5)], 0.8)
                P.line([(x + w * 0.32, yy + 6), (x + w * 0.32 + 3, yy + 4.5)], 0.8)
            if v == 0:
                _lobe_flower(P, x, top - hh - 2, 9, 0.3, "flower", PINK)
    elif v == 1:      # xương rồng tròn
        P.ellipse(0, top - 22, 30, 26, "body", GREEN,
                  details=[G.bezier((-12, top - 44), (-18, top - 22), (-12, top)), G.bezier((12, top - 44), (18, top - 22), (12, top))])
        for ang in np.linspace(-2.6, -0.5, 6):
            P.line([(30 * math.cos(ang) * 0.95, top - 22 + 26 * math.sin(ang) * 0.95),
                    (34 * math.cos(ang), top - 22 + 30 * math.sin(ang))], 0.9)
        _lobe_flower(P, 0, top - 50, 11, 0.0, "flower", PINK)
    else:             # tai thỏ (bàn tay tiên) — các bản dẹt
        pads = [(0, top - 22, 17, 24, 0.0), (-20, top - 50, 12, 17, -0.5), (19, top - 48, 12, 16, 0.5), (2, top - 62, 10, 13, 0.1)]
        for (x, y, rx, ry, rot) in pads:
            P.ellipse(x, y, rx, ry, "pad", GREEN, rot=rot)
            for k in range(3):
                P.dot(x + rx * 0.4 * math.cos(k * 2.1), y + ry * 0.4 * math.sin(k * 2.1), 0.9)
        P.ellipse(2, top - 77, 6, 6, "fruit", PINK)
    return {"kind": ["saguaro", "barrel", "pear", "duo"][v]}


def _lotus(P, x, y, s, g="lotus"):
    """Hoa sen: một bóng hoa 5 cánh nhọn, vạch chia cánh (cánh nào cũng dày), đài xanh. Đáy ở (x, y)."""
    def S(px, py):
        return (x + px * s, y + py * s)
    half = [(-12, 2), (-34, -4), (-48, -26), (-31, -22), (-30, -44), (-13, -31), (0, -56)]
    right = [(-px, py) for px, py in half[::-1][1:]]
    outline = K.spline([S(*p) for p in half + right], True, 7)
    dets = []
    for vx, vy, bx in ((-31, -22, -15), (-13, -31, -6), (31, -22, 15), (13, -31, 6)):
        dets.append(G.bezier(S(vx, vy), S((vx + bx) / 2 + (2 if vx < 0 else -2), (vy - 2) / 2), S(bx, 0), 14))
    P.add(outline, g, PINK, details=dets)
    P.ellipse(x, y + 2 * s, 20 * s, 6.5 * s, g + "base", GREEN)


def _pad(P, x, y, rx, ry, ang):
    t = np.linspace(ang + 0.35, ang + TAU - 0.35, 60)
    poly = np.r_[[[x, y]], np.c_[x + rx * np.cos(t), y + ry * np.sin(t)]]
    P.add(poly, "pad", GREEN)
    for a in (ang + 1.6, ang + 3.1, ang + 4.6):
        P.line([(x + rx * 0.2 * math.cos(a), y + ry * 0.2 * math.sin(a)), (x + rx * 0.7 * math.cos(a), y + ry * 0.7 * math.sin(a))], 0.8)


@subject("lotus_pond", variants=3, tags=("water", "calm"), stand=False, prefer={"bg": ["waves", "rings", "plain"], "scatter": ["drops", "bubbles", "sparkles"]},
         avoid={"bg": ["bricks"]})
def lotus_pond(P, rng, v):
    P.rect(-72, 56, 72, 102, "water", WATER, r=16)
    _pad(P, -40, 80, 21, 8.5, -0.9)
    _pad(P, 40, 84, 20, 8, -2.3)
    if v == 1:
        P.line(G.bezier((30, 70), (34, 40), (26, 22), 20), 1.8)
        P.add(G.petal(26, 22, math.radians(-100), 0, 22, 8.5, 0.8), "bud", PINK)
        _lotus(P, -6, 68, 1.0)
    elif v == 2:
        _lotus(P, -26, 62, 0.8)
        _lotus(P, 22, 70, 1.0)
    else:
        _lotus(P, 0, 70, 1.15)
    for x in (-12, 16):
        P.arc(x, 92, 7, 0.3, math.pi - 0.3, 0.9)
    return {"n": 1 + (v == 2)}


@subject("bamboo", variants=3, tags=("calm", "garden"), prefer={"bg": ["rings", "hills", "plain", "clouds"], "scatter": ["leaves"]})
def bamboo(P, rng, v):
    if v == 2:
        P.circle(10, 30, 38, "moon", YELLOW)
    _ground(P, 0, 100, 50, 9, "grass", 100)
    stalks = [(-24, 15, 0.04, -14), (4, 17, -0.03, -34), (30, 14, 0.06, 4)] if v != 1 else [(-14, 17, 0.04, -30), (18, 16, -0.05, -8)]
    leaves = []
    for i, (x0, w, lean, top) in enumerate(stalks):
        n = 3
        seg = (98 - top) / n
        for k in range(n):
            y1 = 98 - k * seg
            y0 = y1 - seg
            xa, xb = x0 + lean * (98 - y1), x0 + lean * (98 - y0)
            poly = [(xa - w / 2, y1), (xa + w / 2, y1), (xb + w / 2, y0), (xb - w / 2, y0)]
            P.add(np.array(poly), f"stalk{i % 2}", GREEN)
            P.line([(xb - w / 2 - 2, y0), (xb + w / 2 + 2, y0)], 1.6)
            P.arc(xb, y0 + 4, w * 0.3, 0.6, math.pi - 0.6, 0.9)
        # lá: cây ngoài cùng tỏa ra ngoài; cây giữa chỉ có chùm lá ở ngọn
        outer = -1 if i == 0 else (1 if i == len(stalks) - 1 else 0)
        nodes = [(2, outer), (1, outer)] if outer else [(3, 1 if v % 2 else -1)]
        for k, side in nodes:
            y = 98 - k * seg + (8 if k == 3 else 0)
            xn = x0 + lean * (98 - y) + side * w / 2
            leaves.append((xn, y, side))
    for xn, y, side in leaves:
        for da in (-0.55, 0.05):
            a = (-0.3 if side > 0 else math.pi + 0.3) + da * side
            L = 34
            _leaf(P, (xn - side * 2, y), (xn + L * math.cos(a), y + L * math.sin(a)), 7.5, "leaf", LEAF2, vein=False)
    return {"stalks": len(stalks), "moon": v == 2}


def _blossom_branch(P, rng, v, kind):
    """Cành mai/đào. kind 'mai': 5 cánh tròn vàng; 'dao': cánh khía hồng, có vạch chia cánh."""
    hint = YELLOW if kind == "mai" else PINK
    if v == 2:        # cắm bình
        specs = [([(-16, 62), (-21, 34), (-30, 6), (-42, -18)], 11, 10.5), ([(16, 62), (23, 34), (34, 14), (48, -2)], 11, 10.5),
                 ([(0, 62), (1, 30), (4, -16)], 11, 10.5)]
    elif v == 1:
        specs = [([(-60, 30), (-30, 10), (0, 4), (30, 12), (58, 34)], 12.5, 11.5), ([(-30, 12), (-24, -12), (-16, -30)], 11.5, 11.5),
                 ([(10, 7), (26, -14), (42, -22)], 11.5, 11.5)]
    else:
        specs = [([(-58, 60), (-28, 30), (2, 14), (30, -8), (52, -32)], 12.5, 10.5), ([(-28, 32), (-36, 4), (-32, -22)], 10.5, 10.5),
                 ([(4, 16), (30, 26), (54, 20)], 10.5, 10.5)]
    paths = [K.spline(pts, closed=False, n=12) for pts, _, _ in specs]
    # lá non (vẽ trước cành: cành che gốc lá)
    for p, t in ((paths[0], 0.4), (paths[1], 0.5)):
        i = int(len(p) * t)
        d = p[i + 1] - p[i - 1]
        a = math.atan2(d[1], d[0]) - 1.1
        nx, ny = d[1], -d[0]
        nn = math.hypot(nx, ny) or 1.0
        b0 = (p[i][0] + nx / nn * 4.5, p[i][1] + ny / nn * 4.5)     # gốc lá ở mép cành (cành chỉ che chân lá)
        if math.cos(a) * nx + math.sin(a) * ny < 0:
            b0 = (p[i][0] - nx / nn * 4.5, p[i][1] - ny / nn * 4.5)
        _leaf(P, b0, (b0[0] + 19 * math.cos(a), b0[1] + 19 * math.sin(a)), 6.8, "leaf", GREEN, vein=False)
    # cành phụ trước, cành chính sau (che gốc cành phụ, không để mảnh vụn)
    for k in (1, 2, 0):
        p = paths[k]
        _, w0, w1 = specs[k]
        P.add(G.thick(p, w0, w1), "branch", BROWN)
        P.circle(p[-1][0], p[-1][1], w1 / 2, "branch", BROWN)
    if v == 2:
        P.blob([(-22, 62), (22, 62), (30, 80), (22, 100), (-22, 100), (-30, 80)], "vase", 200)
        P.rect(-24, 50, 24, 64, "vaseneck", 200, r=2)
    # hoa + nụ dọc cành (cách nhau)
    placed = []
    nf = 0
    for j, p in enumerate(paths):
        # hoa ở ngọn mọi cành; cành chính thêm hoa giữa (không sát gốc → không để mẩu cành vụn)
        ts = (1.0,) if j else ((1.0, 0.6) if v == 2 else (1.0, 0.62, 0.32))
        for t in ts:
            i = min(len(p) - 1, int(len(p) * t))
            x, y = p[i]
            if any(math.hypot(x - a, y - b) < 24 for a, b in placed):
                continue
            placed.append((x, y))
            R = 12.5 if (nf % 3) != 2 else 10.5
            if kind == "mai":
                _lobe_flower(P, x, y, R, rng.uniform(0, TAU), "flower", YELLOW, rc=0.34)
                for a in np.linspace(0, TAU, 6, endpoint=False):
                    P.dot(x + R * 0.46 * math.cos(a + 0.3), y + R * 0.46 * math.sin(a + 0.3), 0.8)
            else:
                _lobe_flower(P, x, y, R + 5, rng.uniform(0, TAU), "flower", PINK, rc=0.3, notch=0.1, divide=True)
            nf += 1
    # nụ
    for j, p in enumerate(paths):
        for t in ((0.8, 0.5) if j else (0.8,)):
            i = int(len(p) * t)
            x, y = p[i]
            if all(math.hypot(x - a, y - b) > 24 for a, b in placed):
                P.circle(x, y - 10, 5.4, "bud", hint)
                P.line([(x, y - 5.5), (x, y - 4.4)], 1.2)
                placed.append((x, y))
    return {"kind": kind, "flowers": nf, "vase": v == 2}


@subject("mai_branch", variants=4, group="tet_blossom", tags=("tet", "spring"), stand=False,
         prefer={"bg": ["rays", "rings", "lattice", "plain"], "scatter": ["petals", "sparkles"]})
def mai_branch(P, rng, v):
    return _blossom_branch(P, rng, v % 3, "mai") | {"v4": v == 3}


@subject("dao_branch", variants=4, group="tet_blossom", tags=("tet", "spring"), stand=False,
         prefer={"bg": ["rays", "rings", "lattice", "plain"], "scatter": ["petals", "hearts"]})
def dao_branch(P, rng, v):
    return _blossom_branch(P, rng, v % 3, "dao") | {"v4": v == 3}


def _monstera_leaf(P, base, tip, w):
    """Lá trầu bà Nam Mỹ: hình tim, xẻ thuỳ sâu hai bên (khe hẹp), gân giữa."""
    bx, by = base
    tx, ty = tip
    ang = math.atan2(ty - by, tx - bx)
    L = math.hypot(tx - bx, ty - by)

    def wid(x):
        u = np.clip(x / L, 0, 1)
        return w * np.sin(np.pi * np.clip(u * 0.92 + 0.08, 0, 1)) ** 0.6 * (1.05 - 0.3 * u)

    slits = [0.3, 0.5, 0.7]
    sides = []
    for sg in (1, -1):
        pts = []
        prev = -1.0
        for x in np.linspace(0, L, 60):
            for f in slits:
                xs_ = f * L
                if prev < xs_ <= x:
                    pts.append((xs_ - 3.2, sg * float(wid(xs_ - 3.2))))
                    pts.append((xs_ + 3.0, sg * float(wid(xs_)) * 0.36))
                    pts.append((xs_ + 3.2, sg * float(wid(xs_ + 3.2))))
            if all(abs(x - f * L) > 4.0 for f in slits):
                pts.append((float(x), sg * float(wid(x))))
            prev = x
        sides.append(np.array(pts))
    up, dn = sides
    poly = np.r_[[[0.0, 0.0]], up[1:], dn[::-1][1:-1]]
    poly = G.rotate(poly, ang) + (bx, by)
    rib = G.rotate(np.array([[L * 0.04, 0], [L * 0.86, 0]]), ang) + (bx, by)
    P.add(poly, "leaf", GREEN, details=[rib])


@subject("monstera", variants=3, tags=("home", "cozy"), prefer={"bg": ["stripes", "shelf", "rays"], "scatter": ["leaves", "sparkles"]})
def monstera(P, rng, v):
    if v == 1:     # một chiếc lá to
        P.add(G.thick(G.bezier((0, 100), (2, 80), (-2, 62), 20), 9.5), "stem", GREEN)
        _monstera_leaf(P, (-2, 64), (-6, -40), 40)
        return {"kind": "single"}
    yt = _pot(P, 0, 100, 52, 40, 30, v + 1)
    tips = [(-48, -16), (40, -28), (-6, -52)] if v == 0 else [(-52, 0), (50, -8), (-20, -50), (22, -48)]
    for j, tip in enumerate(tips):
        base = ((tip[0]) * 0.28, yt - 22 - 6 * (j % 2))
        P.add(G.thick(G.bezier((0, yt + 2), (base[0] * 0.5, (yt + base[1]) / 2), base, 16), 9.5), "stem", LEAF2)
        _monstera_leaf(P, base, tip, 22 if v == 0 else 19)
    return {"kind": "pot", "n": len(tips)}


def _sunflower(P, x, y, R, rng, face=False):
    k = 14
    a0 = rng.uniform(0, TAU)
    for j in range(k):
        P.add(G.petal(x, y, a0 + TAU * j / k, R * 0.55, R * 1.7, R * 0.36, 0.75), "petal", YELLOW)
    P.circle(x, y, R, "seed", BROWN)
    if face:
        _face(P, x, y - 2, R * 0.38, cheeks=False)
    else:
        for rr, n in ((R * 0.35, 6), (R * 0.68, 11)):
            for a in np.linspace(0, TAU, n, endpoint=False):
                P.dot(x + rr * math.cos(a + rr), y + rr * math.sin(a + rr), 0.9)


@subject("sunflower", variants=3, tags=("garden", "summer"), prefer={"bg": ["hills", "rays", "clouds", "stripes"], "scatter": ["clouds", "sparkles"]})
def sunflower(P, rng, v):
    heads = [(0, -12, 16, 0)] if v != 1 else [(-30, 2, 12, 0), (6, -26, 14, 1), (36, 14, 11, 2)]
    if v == 2:
        base_y = _pot(P, 0, 100, 48, 38, 30, 2, face=False)
    else:
        _ground(P, 0, 100, 58, 9, "grass", 100)
        base_y = 98
    for (x, y, R, i) in heads:
        P.add(G.thick(G.bezier((x * 0.4, base_y), (x * 0.8, (y + base_y) / 2 + 10), (x, y + R), 20), 9.5), "stem", GREEN)
        mid = ((x * 0.4 + x) / 2 + 1, (y + R + base_y) / 2 + 6)
        side = -1 if i % 2 else 1
        _leaf(P, mid, (mid[0] + side * 24, mid[1] - 10), 8, "leaf", GREEN)
    for (x, y, R, i) in heads:
        _sunflower(P, x, y, R, rng, face=(v == 2))
    return {"n": len(heads)}


def _tulip(P, x, y, s, hint):
    w, h = 11 * s, 22 * s
    pts = [(x - w, y - h * 0.55), (x - w * 0.55, y - h), (x - w * 0.15, y - h * 0.68), (x, y - h * 1.05), (x + w * 0.15, y - h * 0.68),
           (x + w * 0.55, y - h), (x + w, y - h * 0.55), (x + w * 0.85, y - h * 0.1), (x, y), (x - w * 0.85, y - h * 0.1)]
    poly = K.spline(pts, True, 8)
    dets = [G.bezier((x - w * 0.15, y - h * 0.68), (x - w * 0.3, y - h * 0.35), (x - w * 0.12, y - h * 0.18), 12),
            G.bezier((x + w * 0.15, y - h * 0.68), (x + w * 0.3, y - h * 0.35), (x + w * 0.12, y - h * 0.18), 12)]
    P.add(poly, "tulip", hint, details=dets)


@subject("tulip_pot", variants=3, tags=("home", "spring"), prefer={"bg": ["table", "shelf", "checker"], "scatter": ["hearts", "petals"]})
def tulip_pot(P, rng, v):
    yt = _pot(P, 0, 100, 50, 40, 32, v, face=(v == 2))
    n = [3, 5, 4][v]
    xs = np.linspace(-26, 26, n)
    hints = [RED, PINK, 30, PINK, RED]
    for j, x in enumerate(xs):
        hy = yt - 46 - 14 * (1 - abs(x) / 30) + 6 * (j % 2)
        P.add(G.thick(G.bezier((x * 0.3, yt + 2), (x * 0.7, (yt + hy) / 2), (x, hy), 16), 8.5), "stem", GREEN)
    for side in (-1, 1):
        _leaf(P, (side * 6, yt + 2), (side * 34, yt - 34), 7.5, "leaf", GREEN, vein=False, bend=side * 3)
    for j, x in enumerate(xs):
        hy = yt - 46 - 14 * (1 - abs(x) / 30) + 6 * (j % 2)
        _tulip(P, x, hy, 1.0 if n <= 3 else 0.85, hints[j % 5])
    return {"n": n}


@subject("round_tree", variants=4, tags=("garden", "calm"), prefer={"bg": ["hills", "clouds", "rays"], "scatter": ["clouds", "leaves", "petals"]})
def round_tree(P, rng, v):
    _ground(P, 0, 100, 60, 10, "grass", 100)
    if v == 2:        # cây thông 3 tầng
        P.rect(-8, 50, 8, 100, "trunk", BROWN, r=2)
        for k, (w, y0, h) in enumerate(((46, 54, 34), (38, 30, 32), (28, 6, 30))):
            P.poly([(-w, y0), (0, y0 - h - 14), (w, y0)], f"pine{k % 2}", LEAF2)
        P.add(K.star(0, -28, 10, 5.6, 5), "star", YELLOW)
        for (x, y) in ((-22, 44), (18, 22), (-10, 4), (12, 46)):
            P.circle(x, y, 4.5, "bauble", RED)
        return {"kind": "pine"}
    trunk = [(-10, 100), (-8, 56), (-14, 44), (0, 50), (14, 44), (8, 56), (11, 100)]
    P.poly(K.spline(trunk, True, 6), "trunk", BROWN)
    # tán tròn lượn sóng
    t = np.linspace(0, TAU, 14, endpoint=False)
    R = 42
    pts = np.c_[R * np.cos(t) * (1 + 0.08 * np.sin(3 * t)), 8 + R * 0.85 * np.sin(t)]
    pts = pts * (1 + 0.06 * np.cos(np.arange(14) * 2.0))[:, None]
    bumps = []
    for a, rr in zip(t, np.hypot(pts[:, 0], pts[:, 1] - 8)):
        bumps.append(rr + 4)
    tt = np.linspace(0, TAU, 220, endpoint=False)
    rad = np.interp(tt, np.r_[t, TAU], np.r_[bumps, bumps[0]]) * (1 + 0.05 * np.abs(np.sin(7 * tt)))
    canopy = np.c_[rad * np.cos(tt), 8 + rad * 0.85 * np.sin(tt)]
    dets = []
    if v == 3:        # tán chia ba khối
        dets = [G.bezier((-36, 34), (-10, 20), (-6, -36), 20), G.bezier((-8, 10), (16, 14), (38, 30), 20)]
    P.add(canopy, "canopy", 120 if v != 1 else PINK, details=dets)
    if v == 0:        # táo
        for (x, y) in ((-24, -6), (6, -20), (26, 2), (-6, 18), (20, 26), (-30, 22)):
            P.circle(x, y, 5.2, "apple", RED)
            P.line([(x, y - 5), (x + 1.5, y - 8)], 0.9)
    elif v == 1:      # cây hoa (anh đào)
        for (x, y) in ((-22, -10), (8, -22), (26, 4), (-4, 16), (-30, 18)):
            _lobe_flower(P, x, y, 8.5, rng.uniform(0, TAU), "bloom", 350, rc=0.4)
    else:             # tán ba khối + hốc cây + tổ chim nhỏ
        P.ellipse(1, 76, 4.5, 7, "hole", BROWN)
    return {"kind": ["apple", "blossom", "pine", "lobes"][v]}


def _rosette(P, x, y, s, hint=LEAF2):
    for k in range(8):
        a = TAU * k / 8
        P.ellipse(x + 17 * s * math.cos(a), y + 17 * s * math.sin(a) * 0.8, 10 * s, 7.5 * s, "r1", hint, rot=a)
    for k in range(6):
        a = TAU * k / 6 + 0.5
        P.ellipse(x + 9 * s * math.cos(a), y + 9 * s * math.sin(a) * 0.8, 8 * s, 6.2 * s, "r2", hint + 15, rot=a)
    P.circle(x, y, 6.5 * s, "r3", hint + 30)


@subject("succulents", variants=3, tags=("home", "cozy"), prefer={"bg": ["shelf", "table", "polka"], "scatter": ["sparkles", "hearts"]})
def succulents(P, rng, v):
    if v == 1:        # chậu dài 3 cây
        P.rect(-58, 72, 58, 100, "planter", POT, r=4, details=[np.array([[-58, 86], [58, 86]])])
        P.rect(-62, 66, 62, 74, "rim", POT + 8, r=2.5)
        for x, s in ((-34, 0.85), (0, 1.0), (34, 0.8)):
            _rosette(P, x, 54, s)
        return {"kind": "trough"}
    yt = _pot(P, 0, 100, 54, 42, 32, v, face=(v == 0))
    if v == 2:        # chuỗi ngọc rủ
        for side in (-1, 1):
            for k in range(5):
                P.circle(side * (33 + 1.5 * k), yt + 10 + k * 8.8, 4.3, "pearl", GREEN)
    _rosette(P, 0, yt - 14, 1.15)
    return {"kind": "pot", "pearls": v == 2}


def _rose(P, x, y, R):
    out = K.flower_shape(x, y, R * 1.55, 5, -math.pi / 2)[0]
    P.add(out, "petal", RED)
    dets = [K.spline([(x - R * 0.55, y - R * 0.1), (x - R * 0.2, y - R * 0.55), (x + R * 0.45, y - R * 0.35), (x + R * 0.5, y + R * 0.2),
                      (x, y + R * 0.45), (x - R * 0.35, y + R * 0.15)], closed=False, n=8)]
    P.circle(x, y, R, "head", RED, details=dets)


@subject("rose", variants=3, tags=("romance", "garden"), stand=False, prefer={"bg": ["rings", "lattice", "polka", "diagonal"], "scatter": ["hearts", "petals"]})
def rose(P, rng, v):
    if v == 1:        # bó ba bông + nơ
        for x in (-16, 0, 16):
            P.add(G.thick(np.array([(x * 2.2, -8), (x * 0.3, 60), (x * 0.8, 100)], float), 9.5), "stem", GREEN)
        for side in (-1, 1):
            _leaf(P, (side * 10, 20), (side * 44, 4), 8, "leaf", GREEN)
        P.ellipse(-13, 62, 13, 8.5, "bow", 200, rot=0.3)
        P.ellipse(13, 62, 13, 8.5, "bow", 200, rot=-0.3)
        P.poly([(-4, 64), (-16, 92), (-6, 88), (-1, 70)], "tail", 200)
        P.poly([(4, 64), (16, 92), (6, 88), (1, 70)], "tail", 200)
        P.circle(0, 62, 5.5, "knot", 200)
        for x, y in ((-34, -6), (34, -6), (0, -22)):
            _rose(P, x, y, 13)
        return {"kind": "bouquet"}
    if v == 2:        # bình nhỏ
        P.add(G.thick(G.bezier((0, 70), (2, 20), (0, -4), 16), 9.5), "stem", GREEN)
        P.blob([(-14, 50), (14, 50), (20, 76), (12, 100), (-12, 100), (-20, 76)], "vase", 200)
        _leaf(P, (1, 38), (30, 24), 8, "leaf", GREEN)
        _rose(P, 0, -18, 19)
        return {"kind": "vase"}
    P.add(G.thick(G.bezier((0, 100), (-6, 50), (0, 10), 20), 9.5), "stem", GREEN)
    _leaf(P, (-3, 62), (-38, 44), 9, "leaf", GREEN)
    _leaf(P, (-2, 40), (32, 24), 8.5, "leaf", GREEN)
    _rose(P, 0, -4, 20)
    return {"kind": "single"}


@subject("leaf_wreath", variants=3, tags=("calm",), stand=False, prefer={"bg": ["plain", "polka", "rings"], "scatter": ["sparkles", "stars"]})
def leaf_wreath(P, rng, v):
    R = 44
    n = 18
    deco = 4
    dang = [math.radians(d) for d in (-160, -90, -20, 160)]
    bow = math.pi / 2

    def gap(a, b):
        return abs((a - b + math.pi) % TAU - math.pi)

    for k in range(n):
        a = TAU * (k + 0.5) / n
        # lá chĩa theo chiều tăng góc: bỏ lá ngay trước vật trang trí (sẽ đâm vào) và sát sau nó
        if gap(a, bow) < 0.5 or any(0 <= ((d - a) % TAU) < 0.5 or 0 <= ((a - d) % TAU) < 0.22 for d in dang):
            continue
        side = 1 if k % 2 else -1
        p0 = (R * math.cos(a), R * math.sin(a))
        b = a + math.pi / 2 + side * 0.78
        _leaf(P, p0, (p0[0] + 22 * math.cos(b), p0[1] + 22 * math.sin(b)), 7.6, "leaf", GREEN if side > 0 else LEAF2, vein=False)
    # vành dây: chỉ vẽ ở khoảng trống (nét vẽ sau cùng sẽ cắt ngang hình nếu đi qua)
    run = []
    for a in np.linspace(0, TAU, 241):
        if gap(a, bow) < 0.5 or any(gap(a, d) < 0.3 for d in dang):
            if len(run) > 2:
                P.line(np.array(run), 1.4)
            run = []
        else:
            run.append((R * math.cos(a), R * math.sin(a)))
    if len(run) > 2:
        P.line(np.array(run), 1.4)
    for a in dang:
        x, y = R * math.cos(a), R * math.sin(a)
        if v == 1:
            P.add(K.star(x, y, 12, 7.0, 5, a), "star", YELLOW)
        elif v == 2:
            P.add(K.heart(x, y, 21, a + math.pi / 2), "heart", RED)
        else:
            for d in (-1, 1):
                P.circle(x + d * 4.8 * math.cos(a + 1.57), y + d * 4.8 * math.sin(a + 1.57), 5.0, "berry", RED)
    # nơ dưới: đuôi trước, quai sau, nút cuối
    P.poly([(-2, R + 4), (-17, R + 32), (-6, R + 29), (3, R + 10)], "tail", 350)
    P.poly([(2, R + 4), (17, R + 32), (6, R + 29), (-3, R + 10)], "tail", 350)
    P.ellipse(-14, R + 1, 13, 9, "bow", 350, rot=0.3)
    P.ellipse(14, R + 1, 13, 9, "bow", 350, rot=-0.3)
    P.circle(0, R + 3, 5.6, "knot", 350)
    return {"deco": ["berries", "stars", "hearts"][v]}


# ================================================================== BẦU TRỜI
SKY_PREF = {"bg": ["night", "clouds", "rings", "rays", "plain"], "scatter": ["stars", "sparkles", "moons", "clouds"]}


@subject("crescent_moon", variants=4, group="moon", tags=("night", "sleep"), stand=False, prefer=SKY_PREF)
def crescent_moon(P, rng, v):
    ang = -0.55
    R = 40
    P.add(K.crescent(0, 0, R, 0.6, ang), "moon", YELLOW)
    # mặt ở giữa phần dày nhất (đối diện hướng khuyết): dải trăng theo hướng đó từ ~16 tới R
    dx, dy = -math.cos(ang), -math.sin(ang)
    tx, ty = -dy, dx                     # tiếp tuyến
    mx, my = dx * 28, dy * 28
    P.arc(mx - tx * 7 - dx * 2, my - ty * 7 - dy * 2, 3.8, 0.35, math.pi - 0.35, 1.2)
    P.arc(mx + tx * 2 - dx * 3, my + ty * 2 - dy * 3, 2.6, 0.3, math.pi - 0.3, 1.0)
    P.ellipse(mx + tx * 9, my + ty * 9, 4.0, 3.7, "cheek", PINK)
    if v == 1:
        P.add(K.cloud(4, 46, 62, 18, 4, 1.0), "cloud", SKY)
        P.add(K.cloud(-30, 30, 34, 12, 3, 2.0), "cloud", SKY)
    elif v == 2:      # sao treo
        for x, L in ((14, 30), (28, 18), (40, 36)):
            P.line([(x, -R * 0.62 + 6 if x < 30 else -R * 0.3), (x, -R * 0.62 + L + 20)], 0.9)
            P.add(K.star(x, -R * 0.62 + L + 30, 12, 7.0, 5), "star", YELLOW)
    elif v == 3:      # nằm trên mây + "z z"
        P.add(K.cloud(-6, 50, 80, 20, 4, 0.7), "cloud", SKY)
        for (x, y, z) in ((22, -40, 6), (34, -52, 8)):
            P.line([(x, y), (x + z, y), (x, y + z), (x + z, y + z)], 1.1)
    for x, y in ((42, -32), (-48, 40)):
        P.add(K.star(x, y, 11, 5.8, 4), "spark", YELLOW)
    return {"deco": ["plain", "clouds", "stars", "bed"][v]}


@subject("star_cluster", variants=3, group="stars", tags=("night", "sleep"), stand=False, prefer=SKY_PREF)
def star_cluster(P, rng, v):
    if v == 2:        # sao băng
        for k, (w, off) in enumerate(((9, -10), (9, 0), (9, 10))):
            path = G.bezier((-56, 46 + off), (-20, 30 + off * 0.8), (4, 6 + off * 0.5), 30)
            P.add(G.thick(path, w, w), f"trail{k}", [200, 280, 330][k])
        P.add(K.spline(K.star(14, -4, 30, 17, 5), True, 5), "star", YELLOW)
        _face(P, 14, -4, 7, cheeks=True)
        return {"kind": "shooting"}
    P.add(K.spline(K.star(0, 0, 36, 20, 5), True, 5), "star", YELLOW)
    _face(P, 0, 0, 8, sleepy=(v == 1), cheeks=True)
    pos = [(-50, -34, 17), (48, -32, 16), (-44, 42, 16), (50, 36, 17)]
    for i, (x, y, r) in enumerate(pos):
        P.add(K.spline(K.star(x, y, r, r * 0.56, 5, -1.57 + 0.2 * i), True, 5), "small", 45 + 10 * (i % 2))
        if v == 1:
            P.line([(x, y - r), (x, -60)], 0.9)
    return {"kind": ["happy", "sleepy"][v]}


@subject("cloud_puffs", variants=3, group="clouds", tags=("sky", "rain", "sleep"), stand=False, prefer=SKY_PREF)
def cloud_puffs(P, rng, v):
    if v == 2:        # mặt trời ló sau mây
        P.circle(16, -6, 24, "sun", YELLOW)
        for k in range(10):
            a = TAU * k / 10 - 0.2
            P.poly([(16 + 29 * math.cos(a - 0.16), -6 + 29 * math.sin(a - 0.16)), (16 + 44 * math.cos(a), -6 + 44 * math.sin(a)),
                    (16 + 29 * math.cos(a + 0.16), -6 + 29 * math.sin(a + 0.16))], "ray", YELLOW)
    P.add(K.cloud(-4, 28, 96, 40, 4, 0.5), "cloud", SKY)
    _face(P, -6, 14, 9, sleepy=(v != 2), cheeks=True)
    if v == 0:
        P.add(K.cloud(36, -16, 40, 16, 3, 1.4), "cloud2", SKY)
        P.add(K.cloud(-40, -12, 34, 14, 3, 2.1), "cloud2", SKY)
    elif v == 1:      # mưa
        for k, x in enumerate((-36, -16, 4, 24, 42)):
            P.add(K.drop(x, 44 + 10 * (k % 2), 5.2), "drop", 200)
    return {"kind": ["sleepy", "rain", "sun"][v]}


@subject("rainbow", variants=3, tags=("sky", "happy"), stand=False, prefer={"bg": ["clouds", "rays", "polka", "plain"], "scatter": ["clouds", "sparkles", "hearts"]})
def rainbow(P, rng, v):
    R = 54
    bw = 9.5
    nb = 4
    hints = [5, 35, 55, 110, 210]
    for k in range(nb):
        ro, ri = R - k * bw, R - (k + 1) * bw
        t = np.linspace(math.pi, TAU, 70)
        poly = np.r_[np.c_[ro * np.cos(t), ro * np.sin(t)], np.c_[ri * np.cos(t[::-1]), ri * np.sin(t[::-1])]]
        P.add(poly, f"band{k}", hints[k])
    if v == 1:
        P.circle(0, -2, 13, "sun", YELLOW)
        _face(P, 0, -2, 4.5, cheeks=False)
    for sx in (-1, 1):
        P.add(K.cloud(sx * (R - nb * bw / 2), 12, 46, 20, 3, sx), "cloud", SKY)
        if v == 2:
            _face(P, sx * (R - nb * bw / 2), 4, 6, sleepy=True, cheeks=False)
    return {"bands": nb, "sun": v == 1}


@subject("smiling_sun", variants=3, group="sun", tags=("sky", "happy"), stand=False, prefer={"bg": ["rays", "clouds", "rings", "plain"], "scatter": ["clouds", "sparkles"]})
def smiling_sun(P, rng, v):
    R = 28
    if v == 0:
        n = 10
        for k in range(n):
            a = TAU * k / n
            L = 50 if k % 2 == 0 else 44
            P.poly([(33 * math.cos(a - 0.2), 33 * math.sin(a - 0.2)), (L * math.cos(a), L * math.sin(a)), (33 * math.cos(a + 0.2), 33 * math.sin(a + 0.2))],
                   f"ray{k % 2}", YELLOW + 10 * (k % 2))
    elif v == 1:
        t = np.linspace(0, TAU, 300, endpoint=False)
        r = 44 + 5 * np.sin(12 * t)
        P.add(np.c_[r * np.cos(t), r * np.sin(t)], "glow", 40)
    else:
        P.add(K.flower_shape(0, 0, 46, 12, 0.0)[0], "glow", 40)
    P.circle(0, 0, R + (2 if v else 0), "sun", YELLOW)
    _face(P, 0, -2, 9, sleepy=(v == 2), cheeks=True)
    return {"rays": ["spikes", "wavy", "petals"][v]}


@subject("planet", variants=3, group="space", tags=("night", "space"), stand=False, prefer={"bg": ["night", "rings", "polka"], "scatter": ["stars", "sparkles", "moons"]})
def planet(P, rng, v):
    rot = -0.32

    def ring(lower):
        t = np.linspace(0, math.pi, 60) + (0 if lower else math.pi)
        o = np.c_[50 * np.cos(t), 17 * np.sin(t)]
        i = np.c_[35 * np.cos(t[::-1]), 8 * np.sin(t[::-1])]
        return G.rotate(np.r_[o, i], rot)

    P.add(ring(False), "ring", 30)
    dets = [G.rotate(np.c_[np.linspace(-29, 29, 30), -9 + 3 * np.sin(np.linspace(0, 3, 30))], rot),
            G.rotate(np.c_[np.linspace(-27, 27, 30), 11 + 3 * np.sin(np.linspace(1, 4, 30))], rot)]
    P.circle(0, 0, 30, "planet", 280 if v != 2 else 20, details=dets if v != 1 else [])
    if v == 1:
        _face(P, 0, -4, 9, sleepy=True, cheeks=True)
    P.add(ring(True), "ring", 30)
    P.circle(48, -40, 9, "moonlet", 50 if v != 2 else 200)
    P.dot(46, -42, 1.4)
    for x, y, r in ((-50, -36, 12), (-42, 46, 11.5), (44, 44, 11)):
        P.add(K.star(x, y, r, r * 0.58, 5), "star", YELLOW)
    return {"kind": ["bands", "face", "warm"][v]}
