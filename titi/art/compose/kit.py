"""Bộ dụng cụ ghép trang: hình cơ bản, Pen (vẽ chủ thể trong hệ toạ độ thiết kế ~100 đơn vị), Comp (danh sách hình theo
lớp), BandPath (đường giữa dải viền), kiểm tra vùng mảnh trên raster nhanh (1 px/đơn vị, giống page.py) và tự sửa.

Đơn vị trang: rộng 1000. `u` = bề rộng tối thiểu của một vùng (1.5 × bề ngang bút dạ, đổi ra đơn vị trang) — mọi viền,
nền, hoạ tiết rắc đều tính kích thước theo `u` nên trang 4:5 (hiển thị nhỏ hơn) tự to nét hơn.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import cv2
import numpy as np

from .. import geom as G
from ..page import Sketch

TAU = G.TAU
CHECK_MARGIN = 1.0    # kiểm tra chặt hơn trang thật một chút (rung tay)
LINE_PAD = 2          # nét raster kiểm tra dày hơn 2 px: khe hở sát nhau coi như đã kín (rung tay có thể khép lại)
LAYERS = {"band": 0, "deco": 1, "panel": 2, "bg": 3, "ground": 4, "subject": 5, "scatter": 6, "top": 7}


# ------------------------------------------------------------------ hình cơ bản (trả np.ndarray Nx2)
def circ(x, y, r, n=None, a0=0.0):
    n = n or max(28, int(r * 1.6) + 20)
    return G.circle(x, y, r, n, a0)


def ell(x, y, rx, ry, rot=0.0, n=None):
    n = n or max(32, int(max(rx, ry) * 1.6) + 24)
    return G.ellipse(x, y, rx, ry, rot, n)


def rrect(x0, y0, x1, y1, r=0.0):
    if r <= 0.01:
        return np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], float)
    n = max(5, int(r * 0.8) + 4)
    return G.rounded_rect(x0, y0, x1, y1, r, n)


def spline(pts, closed=True, n=10):
    """Catmull-Rom qua các điểm (đường cong mềm cho thân con vật, đồi…)."""
    P = np.asarray(pts, float)
    m = len(P)
    if m < 3:
        return P
    out = []
    rng = range(m) if closed else range(m - 1)
    for i in rng:
        p0 = P[(i - 1) % m] if closed or i > 0 else P[0]
        p1 = P[i]
        p2 = P[(i + 1) % m]
        p3 = P[(i + 2) % m] if closed or i + 2 < m else P[-1]
        t = np.linspace(0, 1, n, endpoint=False)[:, None]
        t2, t3 = t * t, t * t * t
        q = 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3)
        out.append(q)
    if not closed:
        out.append(P[-1:])
    return np.concatenate(out)


def heart(x, y, s, rot=0.0, n=64):
    """Trái tim cao ~s (tâm hộp ở x,y)."""
    t = np.linspace(0, TAU, n, endpoint=False)
    hx = 16 * np.sin(t) ** 3
    hy = -(13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t))
    p = np.c_[hx, hy + 2.5] * (s / 32.0)
    return G.rotate(p, rot) + (x, y)


def star(x, y, r1, r0, k=5, rot=-math.pi / 2, round_=0.0):
    p = G.star(x, y, r0, r1, k, rot)
    if round_ > 0:
        p = spline(p, True, 6) if round_ >= 1 else p
    return p


def drop(x, y, r, rot=0.0, n=56):
    """Giọt nước: thân tròn bán kính ~r, chóp nhọn hướng lên (rot quay quanh tâm)."""
    t = np.linspace(0, TAU, n, endpoint=False)
    px = r * np.sin(t) * np.abs(np.sin(t / 2)) ** 1.1
    py = -r * np.cos(t) * 1.25
    p = np.c_[px, py - py.mean()]
    return G.rotate(p, rot) + (x, y)


def cloud(x, y, w, h, k=4, seed=0.0):
    """Mây đáy phẳng: k bướu; hộp ~ w × h; (x, y) = giữa đáy."""
    k = max(2, int(k))
    xs = np.linspace(-w / 2, w / 2, 160)
    top = np.zeros_like(xs)
    for j in range(k):
        bx = -w / 2 + w * (j + 0.5) / k
        f = 1.0 if j in (0, k - 1) else 1.3 + 0.15 * math.sin(seed * 2.3 + j * 1.9)
        r = w / (2 * k) * f
        top = np.maximum(top, np.sqrt(np.maximum(r * r - (xs - bx) ** 2, 0)))
    top = top / max(1e-6, top.max()) * h
    return np.c_[xs + x, y - top]


def flower_shape(x, y, R, k=5, rot=0.0, rc=0.36):
    """Hoa một nét viền: k cánh tròn (một vùng), vạch chia cánh (details), nhụy tròn. Trả (viền, [vạch], nhụy)."""
    t = np.linspace(0, TAU, 40 * k, endpoint=False)
    r = R * (0.7 + 0.3 * np.abs(np.cos(k * (t - rot) / 2)) ** 0.5)
    out = np.c_[x + r * np.cos(t), y + r * np.sin(t)]
    divs = []
    for j in range(k):
        a = rot + (j + 0.5) * TAU / k
        divs.append(np.array([[x + R * rc * 0.9 * math.cos(a), y + R * rc * 0.9 * math.sin(a)],
                              [x + R * 0.64 * math.cos(a), y + R * 0.64 * math.sin(a)]]))
    return out, divs, circ(x, y, R * rc)


def crescent(x, y, r, cut=0.62, ang=-0.6):
    """Trăng lưỡi liềm: đĩa r trừ đĩa lệch theo hướng ang; cut lớn → lưỡi mảnh hơn."""
    moon = G.circle(x, y, r, 180)
    d = r * (1.15 - cut)
    rc = r * 0.95
    cut_c = G.circle(x + d * math.cos(ang), y + d * math.sin(ang), rc, 180)
    a = G.inside(cut_c, moon)
    b = G.inside(moon, cut_c)
    if a.all() or not a.any() or not b.any():
        return moon
    i = int(np.flatnonzero(a & ~np.roll(a, -1))[0]) + 1
    keep = np.roll(moon, -i, 0)[~np.roll(a, -i)]
    j = int(np.flatnonzero(~b & np.roll(b, -1))[0]) + 1
    arc = np.roll(cut_c, -j, 0)[np.roll(b, -j)]
    return np.r_[keep, arc[::-1]]


def wave(x0, x1, y, amp, lam, ph=0.0, n=None):
    n = n or max(40, int((x1 - x0) / 4))
    xs = np.linspace(x0, x1, n)
    return np.c_[xs, y + amp * np.sin(TAU * xs / lam + ph)]


def band_between(a: np.ndarray, b: np.ndarray):
    """Đa giác giữa hai đường hở cùng chiều (a trên, b dưới)."""
    return np.r_[a, b[::-1]]


# ------------------------------------------------------------------ khung trang (lồi, đồng tâm khi lùi vào)
def frame_poly(kind: str, x0, y0, x1, y1, r: float) -> np.ndarray:
    """Khung lồi: round/soft = chữ nhật bo góc r; arch = vòm; oval = elip nội tiếp (r bỏ qua); octagon = bát giác (r = cạnh vát)."""
    if kind == "oval":
        a = np.linspace(0, TAU, max(80, int((x1 - x0 + y1 - y0) * 0.35)), endpoint=False)
        return np.c_[(x0 + x1) / 2 + (x1 - x0) / 2 * np.cos(a), (y0 + y1) / 2 + (y1 - y0) / 2 * np.sin(a)]
    if kind == "octagon":
        c = max(0.0, min(r, (x1 - x0) / 2.2, (y1 - y0) / 2.2))
        return np.array([[x0 + c, y0], [x1 - c, y0], [x1, y0 + c], [x1, y1 - c], [x1 - c, y1], [x0 + c, y1], [x0, y1 - c], [x0, y0 + c]],
                        float)
    if kind == "arch":
        R = (x1 - x0) / 2
        cx, cyc = (x0 + x1) / 2, y0 + R
        rb = max(0.0, min(r, R * 0.9))
        parts = []
        if rb > 0.5:
            a = np.linspace(0, math.pi / 2, max(6, int(rb * 0.5)))
            parts.append(np.c_[x1 - rb + rb * np.cos(a), y1 - rb + rb * np.sin(a)])
            a = np.linspace(math.pi / 2, math.pi, max(6, int(rb * 0.5)))
            parts.append(np.c_[x0 + rb + rb * np.cos(a), y1 - rb + rb * np.sin(a)])
        else:
            parts.append(np.array([[x1, y1], [x0, y1]], float))
        a = np.linspace(math.pi, TAU, max(40, int(R * 0.6)))
        parts.append(np.c_[cx + R * np.cos(a), cyc + R * np.sin(a)])
        return np.concatenate(parts)
    return rrect(x0, y0, x1, y1, max(0.0, r))


def inset_frame(kind, rect, r, d):
    x0, y0, x1, y1 = rect
    if kind == "octagon":      # lùi vào d: cạnh vát giữ song song → cạnh vát mới = c − d(2 − √2)
        return frame_poly(kind, x0 + d, y0 + d, x1 - d, y1 - d, r - d * (2 - math.sqrt(2)))
    return frame_poly(kind, x0 + d, y0 + d, x1 - d, y1 - d, r - d)


# ------------------------------------------------------------------ đường giữa dải viền
class BandPath:
    """Tham số hoá theo độ dài một đường khép kín; at(s, off): điểm lệch theo pháp tuyến HƯỚNG VÀO TRONG (off > 0 vào trong)."""

    def __init__(self, poly: np.ndarray, anchors=()):
        p = G.resample(np.asarray(poly, float), 1.5, True)
        self.p = p
        q = np.r_[p, p[:1]]
        seg = np.hypot(*np.diff(q, axis=0).T)
        self.s = np.r_[0, np.cumsum(seg)]
        self.L = float(self.s[-1])
        t = np.roll(p, -2, 0) - np.roll(p, 2, 0)
        t /= np.maximum(1e-9, np.hypot(t[:, 0], t[:, 1]))[:, None]
        n = np.c_[-t[:, 1], t[:, 0]]
        c = p.mean(0)
        if np.mean(((c - p) * n).sum(1)) < 0:
            n = -n
        self.t, self.n = t, n
        self.anchor_s = sorted(self.nearest(a) for a in anchors) if len(anchors) else [0.0]

    def nearest(self, pt) -> float:
        d = np.hypot(self.p[:, 0] - pt[0], self.p[:, 1] - pt[1])
        return float(self.s[int(np.argmin(d))])

    def _i(self, s):
        s = np.mod(np.asarray(s, float), self.L)
        return s

    def _f(self, s, arr):
        """Nội suy tuần hoàn (bảng đã nối điểm đầu vào cuối)."""
        return np.interp(s, self.s, np.r_[arr, arr[:1]])

    def at(self, s, off=0.0):
        s = self._i(s)
        x, y = self._f(s, self.p[:, 0]), self._f(s, self.p[:, 1])
        nx, ny = self._f(s, self.n[:, 0]), self._f(s, self.n[:, 1])
        nn = np.maximum(1e-9, np.hypot(nx, ny))
        nx, ny = nx / nn, ny / nn
        off = np.asarray(off, float)
        return np.c_[x + nx * off, y + ny * off] if np.ndim(s) else np.array([x + nx * off, y + ny * off])

    def angle(self, s) -> float:
        """Góc tiếp tuyến tại s (rad)."""
        s = float(self._i(s))
        return math.atan2(self._f(s, self.t[:, 1]), self._f(s, self.t[:, 0]))

    def inward(self, s) -> float:
        s = float(self._i(s))
        return math.atan2(self._f(s, self.n[:, 1]), self._f(s, self.n[:, 0]))

    def slots(self, spacing: float) -> list[float]:
        """Vị trí đều nhau giữa các mốc (góc khung) — góc khung luôn có một vị trí, hai bên đối xứng."""
        A = self.anchor_s
        out = []
        for i, a in enumerate(A):
            b = A[(i + 1) % len(A)] + (self.L if i + 1 >= len(A) else 0)
            Ls = b - a
            k = max(1, int(round(Ls / spacing)))
            out += [a + Ls * j / k for j in range(k)]
        return out

    def line(self, s0, s1, off, step=4.0):
        n = max(2, int(abs(s1 - s0) / step) + 1)
        return self.at(np.linspace(s0, s1, n), off)


# ------------------------------------------------------------------ danh sách hình theo lớp
@dataclass
class Item:
    poly: np.ndarray
    group: str
    hint: float | None = None
    lw: float = 1.0
    details: list = field(default_factory=list)
    fill: bool = True
    layer: str = "subject"
    removable: bool = False


class Comp:
    def __init__(self, W: int, H: int, u: float, thr: float):
        self.W, self.H, self.u, self.thr = W, H, float(u), float(thr)
        self.items: list[Item] = []
        self.strokes: list[tuple] = []   # (polyline, lw, layer)

    def add(self, poly, group, hint=None, lw=1.0, details=None, fill=True, layer="subject", removable=False):
        p = np.asarray(poly, float)
        if len(p) < 3 or not np.isfinite(p).all():
            return None
        dets = [np.asarray(d, float) for d in (details or []) if len(d) >= 2]
        it = Item(p, group, hint, lw, dets, fill, layer, removable)
        self.items.append(it)
        return it

    def clip_add(self, poly, clip, group, min_area=None, **kw):
        q = G.clip_convex(np.asarray(poly, float), clip)
        if len(q) < 3:
            return None
        if abs(G.area(q)) < (self.thr * 0.5 if min_area is None else min_area):
            return None
        return self.add(q, group, **kw)

    def stroke(self, pl, lw=1.0, layer="top"):
        pl = np.asarray(pl, float)
        if len(pl) >= 2:
            self.strokes.append((pl, float(lw), layer))

    def ordered(self) -> list[Item]:
        return sorted(self.items, key=lambda it: LAYERS.get(it.layer, 5))

    def sketch(self, params: dict) -> Sketch:
        S = Sketch(self.W, self.H)
        for it in self.ordered():
            S.add(it.poly, group=it.group, hint=it.hint, lw=it.lw, details=it.details, fill=it.fill)
        for pl, lw, _ in self.strokes:
            S.strokes.append((pl, lw))
        S.params = params
        return S


# ------------------------------------------------------------------ kiểm tra vùng (raster nhanh, giống page.py)
@dataclass
class Check:
    count: int          # số vùng ước tính (thành phần ≥ ngưỡng gộp)
    thin: list          # [(chỉ số item, [chỉ số item kề]), …] vùng mảnh hơn u
    small: int          # số mảnh vụn sẽ bị gộp


def raster(items: list[Item], strokes, W: int, H: int):
    ids = np.zeros((H, W), np.uint16)
    line = np.zeros((H, W), np.uint8)
    for i, it in enumerate(items, start=1):
        ip = np.round(it.poly * 4).astype(np.int32)
        if it.fill:
            cv2.fillPoly(ids, [ip], int(i), lineType=cv2.LINE_8, shift=2)
            cv2.fillPoly(line, [ip], 0, lineType=cv2.LINE_8, shift=2)
        t = max(2, int(round(2.8 * it.lw)) + LINE_PAD)
        cv2.polylines(line, [ip], True, 255, t, cv2.LINE_8, shift=2)
        for d in it.details:
            cv2.polylines(line, [np.round(d * 4).astype(np.int32)], False, 255, max(2, int(round(2.6 * it.lw)) + LINE_PAD), cv2.LINE_8, shift=2)
    for pl, lw, _ in strokes:
        cv2.polylines(line, [np.round(pl * 4).astype(np.int32)], False, 255, max(2, int(round(2.8 * lw)) + LINE_PAD), cv2.LINE_8, shift=2)
    return ids, line


def check(items: list[Item], strokes, W: int, H: int, u: float, thr: float) -> Check:
    ids, line = raster(items, strokes, W, H)
    mask = ((ids > 0) & (line == 0)).astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=4)
    if n <= 1:
        return Check(0, [], 0)
    dt = cv2.distanceTransform(mask, cv2.DIST_L2, 3)
    thick = np.zeros(n, bool)
    thick[np.unique(lab[dt >= (u + CHECK_MARGIN) / 2])] = True
    areas = stats[1:, cv2.CC_STAT_AREA]
    count = int((areas >= thr).sum())
    small = int((areas < thr).sum())
    thin = []
    bad = np.flatnonzero((areas >= thr * 0.3) & ~thick[1:])
    k5 = np.ones((5, 5), np.uint8)
    for b in bad:
        k = int(b + 1)
        x, y, w, h = stats[k, :4]
        x0, y0, x1, y1 = max(0, x - 6), max(0, y - 6), min(W, x + w + 6), min(H, y + h + 6)
        m = lab[y0:y1, x0:x1] == k
        # page.py tính diện tích cả nửa nét quanh vùng → ước bằng vùng nở 2 px
        if areas[b] < thr and int(cv2.dilate(m.astype(np.uint8), k5).sum()) < thr * 0.75:
            continue
        own = ids[y0:y1, x0:x1][m]
        owner = int(np.bincount(own).argmax())
        dil = cv2.dilate(m.astype(np.uint8), np.ones((11, 11), np.uint8)).astype(bool) & ~m
        nb = sorted(set(np.unique(ids[y0:y1, x0:x1][dil]).tolist()) - {0, owner})
        thin.append((owner - 1, [j - 1 for j in nb]))
    # cụm mảnh vụn kề nhau: page.py gộp chúng thành một vùng — cụm đủ lớn mà mảnh thì cũng là vùng mảnh
    sm_ids = np.flatnonzero(areas < thr) + 1
    if len(sm_ids):
        sm = np.zeros(n, bool)
        sm[sm_ids] = True
        smask = (sm[lab] & (lab > 0)).astype(np.uint8)
        cl = cv2.dilate(smask, np.ones((7, 7), np.uint8))
        cn, clab, cst, _ = cv2.connectedComponentsWithStats(cl, connectivity=8)
        if cn > 1:
            cdt = cv2.distanceTransform(cl, cv2.DIST_L2, 3)
            cthick = np.zeros(cn, bool)
            cthick[np.unique(clab[cdt >= (u + CHECK_MARGIN + 6) / 2])] = True
            for k in range(1, cn):
                if cthick[k] or cst[k, cv2.CC_STAT_AREA] < thr * 1.05:
                    continue
                x, y, w, h = cst[k, :4]
                x0, y0, x1, y1 = max(0, x - 6), max(0, y - 6), min(W, x + w + 6), min(H, y + h + 6)
                m = (clab[y0:y1, x0:x1] == k) & (smask[y0:y1, x0:x1] > 0)
                pieces = np.unique(lab[y0:y1, x0:x1][m])
                if len(pieces) < 2:
                    continue
                own = ids[y0:y1, x0:x1][m]
                owner = int(np.bincount(own).argmax())
                dil = cv2.dilate(m.astype(np.uint8), np.ones((11, 11), np.uint8)).astype(bool) & ~m
                nb = sorted(set(np.unique(np.r_[ids[y0:y1, x0:x1][dil], own]).tolist()) - {0, owner})
                thin.append((owner - 1, [j - 1 for j in nb]))
    return Check(count, thin, small)


def fix(comp: Comp, rounds: int = 10) -> Check:
    """Bỏ dần hình "phụ" (nền, hoạ tiết rắc, trang trí viền: removable) gây vùng mảnh. Trả kết quả kiểm tra cuối."""
    comp.items = comp.ordered()
    res = check(comp.items, comp.strokes, comp.W, comp.H, comp.u, comp.thr)
    for _ in range(rounds):
        if not res.thin:
            break
        drop_ = set()
        for owner, nbs in res.thin:
            later = [j for j in nbs if j > owner and comp.items[j].removable]
            if later:
                drop_.update(later)
            elif comp.items[owner].removable:
                drop_.add(owner)
        if not drop_:
            break
        comp.items = [it for i, it in enumerate(comp.items) if i not in drop_]
        res = check(comp.items, comp.strokes, comp.W, comp.H, comp.u, comp.thr)
    return res


# ------------------------------------------------------------------ Pen: chủ thể trong toạ độ thiết kế
class Pen:
    """Vẽ chủ thể ở hệ toạ độ tuỳ ý (~100 đơn vị, y hướng xuống), place() co giãn/lật vào hộp trên trang.
    Nét mảnh hơn u không được là vùng kín: dùng line() (nét hở) hoặc dot() (chấm mực) cho mắt, râu, miệng."""

    def __init__(self, prefix: str = "s"):
        self.prefix = prefix
        self.shapes: list[tuple] = []     # (poly, group, hint, lw, details, fill)
        self.marks: list[tuple] = []      # ("line", pts, lw) | ("dot", x, y, r)
        self.ground_y: float | None = None

    # -- hình kín
    def add(self, poly, g, hint=None, lw=1.0, details=(), fill=True):
        p = np.asarray(poly, float)
        self.shapes.append((p, f"{self.prefix}_{g}", hint, lw, [np.asarray(d, float) for d in details if len(d) >= 2], fill))
        return p

    def circle(self, x, y, r, g, hint=None, **kw):
        return self.add(circ(x, y, r), g, hint, **kw)

    def ellipse(self, x, y, rx, ry, g, hint=None, rot=0.0, **kw):
        return self.add(ell(x, y, rx, ry, rot), g, hint, **kw)

    def rect(self, x0, y0, x1, y1, g, hint=None, r=0.0, **kw):
        return self.add(rrect(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1), r), g, hint, **kw)

    def poly(self, pts, g, hint=None, **kw):
        return self.add(np.asarray(pts, float), g, hint, **kw)

    def blob(self, pts, g, hint=None, n=10, **kw):
        return self.add(spline(pts, True, n), g, hint, **kw)

    # -- nét hở / chấm mực
    def line(self, pts, lw=1.0):
        pts = np.asarray(pts, float)
        if len(pts) >= 2:
            self.marks.append(("line", pts, lw))

    def curve(self, p0, p1, p2, lw=1.0):
        self.line(G.bezier(p0, p1, p2, 24), lw)

    def arc(self, x, y, r, a0, a1, lw=1.0):
        a = np.linspace(a0, a1, max(8, int(abs(a1 - a0) * r * 0.8)))
        self.line(np.c_[x + r * np.cos(a), y + r * np.sin(a)], lw)

    def dot(self, x, y, r):
        self.marks.append(("dot", float(x), float(y), float(r)))

    # -- đặt vào trang
    def bbox(self):
        pts = [s[0] for s in self.shapes] + [m[1] for m in self.marks if m[0] == "line"]
        pts += [np.array([[m[1] - m[3], m[2] - m[3]], [m[1] + m[3], m[2] + m[3]]]) for m in self.marks if m[0] == "dot"]
        P = np.concatenate(pts)
        return P.min(0), P.max(0)

    def place(self, comp: Comp, box, *, flip=False, anchor="center", fill=1.0, layer="subject", s_min=0.0):
        """Co giãn đều vào hộp (x0,y0,x1,y1) nhân fill, căn giữa (anchor="bottom": đáy chạm đáy hộp). Trả (s, bbox trang, các đa giác)."""
        lo, hi = self.bbox()
        bw, bh = max(1e-6, hi[0] - lo[0]), max(1e-6, hi[1] - lo[1])
        x0, y0, x1, y1 = box
        s = min((x1 - x0) / bw, (y1 - y0) / bh) * fill
        s = max(s, min(s_min, min((x1 - x0) / bw, (y1 - y0) / bh)))
        cxd = (lo[0] + hi[0]) / 2
        cx = (x0 + x1) / 2
        if anchor == "bottom":
            ty = y1 - hi[1] * s
        else:
            ty = (y0 + y1) / 2 - (lo[1] + hi[1]) / 2 * s
        sx = -s if flip else s

        def T(p):
            p = np.asarray(p, float)
            out = np.c_[(p[:, 0] - cxd) * sx + cx, p[:, 1] * s + ty]
            return out[::-1] if flip else out

        polys = []
        for poly, g, hint, lw, dets, fl in self.shapes:
            q = T(poly)
            comp.add(q, g, hint=hint, lw=lw, details=[T(d) for d in dets], fill=fl, layer=layer)
            if fl:
                polys.append(q)
        for m in self.marks:
            if m[0] == "line":
                comp.stroke(T(m[1]), m[2], layer=layer)
            else:
                _, x, y, r = m
                c = T(np.array([[x, y]]))[0]
                comp.stroke(np.array([c - (0.25, 0), c + (0.25, 0)]), max(1.0, 2 * r * s / 2.8), layer=layer)
        bb = np.array([[(lo[0] - cxd) * s + cx, lo[1] * s + ty], [(hi[0] - cxd) * s + cx, hi[1] * s + ty]])
        if flip:
            bb[:, 0] = 2 * cx - bb[::-1, 0]
        gy = None if self.ground_y is None else self.ground_y * s + ty
        return s, (float(bb[0, 0]), float(bb[0, 1]), float(bb[1, 0]), float(bb[1, 1])), polys, gy


# ------------------------------------------------------------------ chỗ trống (rắc hoạ tiết tránh chủ thể)
class Room:
    """Bản đồ khoảng cách (0.5 px/đơn vị): tới chủ thể và tới mép khung trong; cộng các vòng tròn đã đặt."""

    def __init__(self, W, H, panel: np.ndarray, blockers: list[np.ndarray], res: float = 0.5):
        self.res = res
        w, h = int(W * res), int(H * res)
        pm = np.zeros((h, w), np.uint8)
        cv2.fillPoly(pm, [np.round(panel * res * 4).astype(np.int32)], 1, shift=2)
        bm = np.ones((h, w), np.uint8)
        for b in blockers:
            cv2.fillPoly(bm, [np.round(np.asarray(b) * res * 4).astype(np.int32)], 0, shift=2)
        d1 = cv2.distanceTransform(pm, cv2.DIST_L2, 3)
        d2 = cv2.distanceTransform(bm, cv2.DIST_L2, 3)
        self.d = np.minimum(d1, d2) / res
        self.circles: list[tuple] = []
        self.h, self.w = h, w

    def room(self, x, y) -> float:
        i, j = int(y * self.res), int(x * self.res)
        if not (0 <= i < self.h and 0 <= j < self.w):
            return 0.0
        r = float(self.d[i, j])
        for cx, cy, cr in self.circles:
            r = min(r, math.hypot(x - cx, y - cy) - cr)
        return r

    def take(self, x, y, r):
        self.circles.append((x, y, r))

    def place(self, rng, n, r_lo, r_hi, gap, box, tries=60, rmax=None):
        """Đặt tối đa n vòng tròn (bán kính r_lo..r_hi) không chạm gì (cách ≥ gap). Trả [(x,y,r)]."""
        x0, y0, x1, y1 = box
        out = []
        for _ in range(n):
            best = None
            for _t in range(tries):
                x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
                rm = self.room(x, y) - gap
                if rm >= r_lo:
                    r = min(rm, rng.uniform(r_lo, r_hi))
                    best = (x, y, r)
                    break
            if best is None:
                continue
            self.take(*best)
            out.append(best)
        return out
