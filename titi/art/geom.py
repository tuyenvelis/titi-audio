"""Hình học vector cho trang tô màu (đơn vị trang: rộng 1000)."""
from __future__ import annotations

import math

import numpy as np

TAU = 2 * math.pi


def circle(cx: float, cy: float, r: float, n: int | None = None, a0: float = 0.0) -> np.ndarray:
    n = n or max(20, int(TAU * r / 4))
    t = a0 + np.linspace(0, TAU, n, endpoint=False)
    return np.c_[cx + r * np.cos(t), cy + r * np.sin(t)]


def ellipse(cx, cy, rx, ry, rot=0.0, n=None) -> np.ndarray:
    n = n or max(24, int(TAU * max(rx, ry) / 4))
    t = np.linspace(0, TAU, n, endpoint=False)
    p = np.c_[rx * np.cos(t), ry * np.sin(t)]
    return rotate(p, rot) + (cx, cy)


def rotate(p: np.ndarray, ang: float, cx: float = 0.0, cy: float = 0.0) -> np.ndarray:
    c, s = math.cos(ang), math.sin(ang)
    q = np.asarray(p, float) - (cx, cy)
    return np.c_[q[:, 0] * c - q[:, 1] * s, q[:, 0] * s + q[:, 1] * c] + (cx, cy)


def petal(cx, cy, ang, r0, r1, hw, sharp=1.0, n=36) -> np.ndarray:
    """Cánh hoa hình hạt hạnh từ bán kính r0 tới r1 theo hướng ang, nửa bề ngang hw. sharp<1 → tròn hơn."""
    t = np.linspace(0, 1, n)
    w = hw * np.sin(np.pi * t) ** sharp
    x = r0 + (r1 - r0) * t
    p = np.r_[np.c_[x, w], np.c_[x[::-1], -w[::-1]][1:-1]]
    return rotate(p, ang) + (cx, cy)


def leaf(p0, p1, hw, n=30, bend=0.0) -> tuple[np.ndarray, np.ndarray]:
    """Lá giữa hai điểm; trả (đa giác, gân lá). bend: cong theo pháp tuyến (đơn vị)."""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    d = p1 - p0
    L = float(np.hypot(*d)) or 1.0
    ang = math.atan2(d[1], d[0])
    t = np.linspace(0, 1, n)
    mid = bend * np.sin(np.pi * t)
    w = hw * np.sin(np.pi * t) ** 0.85
    up = np.c_[t * L, mid + w]
    dn = np.c_[t * L, mid - w][::-1][1:-1]
    poly = rotate(np.r_[up, dn], ang) + p0
    vein = rotate(np.c_[t[2:-4] * L, mid[2:-4]], ang) + p0
    return poly, vein


def rounded_rect(x0, y0, x1, y1, r, n=10) -> np.ndarray:
    r = max(0.0, min(r, (x1 - x0) / 2, (y1 - y0) / 2))
    pts = []
    for cx, cy, a in ((x1 - r, y0 + r, -math.pi / 2), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, math.pi / 2), (x0 + r, y0 + r, math.pi)):
        t = a + np.linspace(0, math.pi / 2, n)
        pts.append(np.c_[cx + r * np.cos(t), cy + r * np.sin(t)])
    return np.concatenate(pts)


def arch(x0, y0, x1, y1, n=40) -> np.ndarray:
    """Vòm: chữ nhật đáy + bán nguyệt đỉnh (lồi)."""
    r = (x1 - x0) / 2
    cx, cy = (x0 + x1) / 2, y0 + r
    t = np.linspace(math.pi, TAU, n)
    top = np.c_[cx + r * np.cos(t), cy + r * np.sin(t)]
    return np.r_[[[x0, y1]], top, [[x1, y1]]]


def regular(cx, cy, r, k, rot=0.0) -> np.ndarray:
    t = rot + np.linspace(0, TAU, k, endpoint=False)
    return np.c_[cx + r * np.cos(t), cy + r * np.sin(t)]


def star(cx, cy, r0, r1, k=5, rot=-math.pi / 2) -> np.ndarray:
    t = rot + np.linspace(0, TAU, 2 * k, endpoint=False)
    r = np.where(np.arange(2 * k) % 2 == 0, r1, r0)
    return np.c_[cx + r * np.cos(t), cy + r * np.sin(t)]


def frame(kind: str, x0, y0, x1, y1) -> np.ndarray:
    if kind == "circle":
        return circle((x0 + x1) / 2, (y0 + y1) / 2, min(x1 - x0, y1 - y0) / 2)
    if kind == "arch":
        return arch(x0, y0, x1, y1)
    if kind == "octagon":
        w, h = x1 - x0, y1 - y0
        c = min(w, h) * 0.22
        return np.array([[x0 + c, y0], [x1 - c, y0], [x1, y0 + c], [x1, y1 - c], [x1 - c, y1], [x0 + c, y1], [x0, y1 - c], [x0, y0 + c]], float)
    r = {"rect": 14, "rounded": 70}.get(kind, 30)
    return rounded_rect(x0, y0, x1, y1, r)


def area(p: np.ndarray) -> float:
    x, y = p[:, 0], p[:, 1]
    return 0.5 * float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))


def centroid(p: np.ndarray) -> np.ndarray:
    x, y = p[:, 0], p[:, 1]
    x1, y1 = np.roll(x, -1), np.roll(y, -1)
    cr = x * y1 - x1 * y
    a = cr.sum() / 2
    if abs(a) < 1e-9:
        return p.mean(0)
    return np.array([((x + x1) * cr).sum() / (6 * a), ((y + y1) * cr).sum() / (6 * a)])


def clip_convex(subject: np.ndarray, clip: np.ndarray) -> np.ndarray:
    """Sutherland–Hodgman: cắt đa giác bất kỳ bằng đa giác LỒI."""
    subject = np.asarray(subject, float)
    lo, hi = clip.min(0), clip.max(0)
    if (subject.max(0) < lo).any() or (subject.min(0) > hi).any():
        return np.zeros((0, 2))
    if inside(clip, subject).all():          # nằm gọn trong khung: khỏi cắt (nhanh)
        return subject
    if area(clip) < 0:
        clip = clip[::-1]
    out = [tuple(p) for p in subject]
    n = len(clip)
    for i in range(n):
        if not out:
            break
        a, b = clip[i], clip[(i + 1) % n]
        ex, ey = b[0] - a[0], b[1] - a[1]
        inp, out = out, []

        def side(p):
            return ex * (p[1] - a[1]) - ey * (p[0] - a[0])

        s = inp[-1]
        for e in inp:
            se, ss = side(e), side(s)
            if se >= 0:
                if ss < 0:
                    out.append(_inter(s, e, ss, se))
                out.append(e)
            elif ss >= 0:
                out.append(_inter(s, e, ss, se))
            s = e
    return np.array(out, float) if len(out) >= 3 else np.zeros((0, 2))


def _inter(s, e, ss, se):
    t = ss / (ss - se)
    return (s[0] + (e[0] - s[0]) * t, s[1] + (e[1] - s[1]) * t)


def inside(poly: np.ndarray, pts: np.ndarray) -> np.ndarray:
    """Điểm trong đa giác (even-odd), vector hóa."""
    pts = np.atleast_2d(pts)
    x, y = pts[:, 0][:, None], pts[:, 1][:, None]
    px, py = poly[:, 0][None], poly[:, 1][None]
    qx, qy = np.roll(px, -1, 1), np.roll(py, -1, 1)
    cond = (py > y) != (qy > y)
    xi = px + (y - py) * (qx - px) / np.where(qy == py, 1e-12, qy - py)
    return (cond & (x < xi)).sum(1) % 2 == 1


def ray_hit(poly: np.ndarray, c, ang: float) -> np.ndarray:
    """Giao điểm xa nhất của tia từ c theo góc ang với biên đa giác."""
    d = np.array([math.cos(ang), math.sin(ang)])
    a = poly
    b = np.roll(poly, -1, 0)
    e = b - a
    w = a - np.asarray(c, float)
    den = d[0] * e[:, 1] - d[1] * e[:, 0]
    ok = np.abs(den) > 1e-12
    t = np.where(ok, (w[:, 0] * e[:, 1] - w[:, 1] * e[:, 0]) / np.where(ok, den, 1), -1)
    u = np.where(ok, (w[:, 0] * d[1] - w[:, 1] * d[0]) / np.where(ok, den, 1), -1)
    m = ok & (t > 0) & (u >= 0) & (u <= 1)
    if not m.any():
        return np.asarray(c, float)
    return np.asarray(c, float) + d * t[m].max()


def shrink(poly: np.ndarray, d: float) -> np.ndarray:
    """Co đa giác lồi vào trong ~d (dời mỗi đỉnh theo pháp tuyến trung bình)."""
    if area(poly) < 0:
        poly = poly[::-1]
    prv, nxt = np.roll(poly, 1, 0), np.roll(poly, -1, 0)
    def nrm(v):
        n = np.c_[v[:, 1], -v[:, 0]]
        return n / np.maximum(1e-9, np.hypot(n[:, 0], n[:, 1]))[:, None]
    n1, n2 = nrm(poly - prv), nrm(nxt - poly)
    m = n1 + n2
    m = m / np.maximum(1e-9, np.hypot(m[:, 0], m[:, 1]))[:, None]
    cos = np.clip((m * n1).sum(1), 0.35, 1)
    return poly - m * (d / cos)[:, None]


def resample(p: np.ndarray, step: float, closed: bool) -> np.ndarray:
    p = np.asarray(p, float)
    if len(p) < 2:
        return p
    q = np.r_[p, p[:1]] if closed else p
    seg = np.hypot(*np.diff(q, axis=0).T)
    L = np.r_[0, np.cumsum(seg)]
    if L[-1] <= 0:
        return p
    n = max(int(L[-1] / step), 3 if closed else 2)
    s = np.linspace(0, L[-1], n, endpoint=not closed)
    return np.c_[np.interp(s, L, q[:, 0]), np.interp(s, L, q[:, 1])]


def bezier(p0, p1, p2, n=40) -> np.ndarray:
    t = np.linspace(0, 1, n)[:, None]
    p0, p1, p2 = (np.asarray(x, float) for x in (p0, p1, p2))
    return (1 - t) ** 2 * p0 + 2 * (1 - t) * t * p1 + t ** 2 * p2


def thick(path: np.ndarray, w0: float, w1: float | None = None) -> np.ndarray:
    """Đường → dải đa giác bề ngang w0→w1 (thân cây, cành)."""
    w1 = w0 if w1 is None else w1
    d = np.gradient(path, axis=0)
    n = np.c_[-d[:, 1], d[:, 0]]
    n /= np.maximum(1e-9, np.hypot(n[:, 0], n[:, 1]))[:, None]
    w = np.linspace(w0, w1, len(path))[:, None] / 2
    return np.r_[path + n * w, (path - n * w)[::-1]]


class Wobble:
    """Trường dịch chuyển mượt (tổng vài sóng sin) — áp cho MỌI điểm nên cạnh chung của hai hình vẫn trùng khít."""

    def __init__(self, rng, amp: float, k: int = 6):
        self.amp = amp
        self.w = []
        for _ in range(k):
            wl = rng.uniform(55, 230)
            a = rng.uniform(0, TAU)
            self.w.append((math.cos(a) * TAU / wl, math.sin(a) * TAU / wl, rng.uniform(0, TAU), rng.uniform(0, TAU)))
        self.norm = amp / math.sqrt(k / 2)

    def __call__(self, p: np.ndarray) -> np.ndarray:
        if self.amp <= 0 or len(p) == 0:
            return p
        dx = np.zeros(len(p))
        dy = np.zeros(len(p))
        for fx, fy, ph1, ph2 in self.w:
            ph = p[:, 0] * fx + p[:, 1] * fy
            dx += np.sin(ph + ph1)
            dy += np.sin(ph * 1.13 + ph2)
        return p + np.c_[dx, dy] * self.norm
