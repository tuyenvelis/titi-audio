"""Linh vật "Ti Ti" — mèo cam đeo tai nghe, 8 biểu cảm. Thiết kế gốc của kênh, vẽ hoàn toàn bằng code.

Vẽ hình học + spline Catmull-Rom/Bezier trên khung siêu lấy mẫu 4× rồi thu về 1024×1024 (RGBA, nền trong suốt).
Tất định: không ngẫu nhiên, chạy lại ra đúng từng điểm ảnh.

    python -m titi.brand.mascot            # dựng cả bộ vào assets/brand/mascot/
    python -m titi.brand.mascot vui gian   # chỉ vài biểu cảm (vẫn dựng lại _sheet.png)
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont

SIZE = 1024
SS = 4                      # siêu lấy mẫu
T = 15                      # độ dày nét viền (đơn vị khung 1024)

EXPRS = ["vui", "khoc", "gian", "soc", "nghi", "dac_thang", "so", "tim"]

# ---- bảng màu (cố định cho mọi biểu cảm) ----
OUT = (29, 26, 43, 255)          # #1d1a2b nét viền
FUR = (247, 172, 82, 255)        # cam mơ
FUR_D = (226, 128, 48, 255)      # vằn cam đậm
CREAM = (255, 240, 214, 255)     # mõm / bụng
PINK = (255, 143, 163, 255)      # má
EAR_IN = (255, 178, 190, 255)    # trong tai
NOSE = (238, 92, 120, 255)
HP = (22, 178, 164, 255)         # tai nghe xanh ngọc
HP_D = (12, 124, 117, 255)
HP_L = (128, 228, 214, 255)
MOUTH = (110, 30, 56, 255)
TONGUE = (255, 118, 140, 255)
WHITE = (255, 255, 255, 255)
TEAR = (96, 196, 245, 255)
TEAR_L = (205, 240, 255, 255)
ANGER = (232, 52, 60, 255)
GOLD = (255, 205, 58, 255)
HEART = (240, 62, 98, 255)
GLOOM = (70, 82, 178, 255)

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "assets" / "brand" / "mascot"
FONT = ROOT / "titi" / "art" / "fonts" / "BeVietnamPro-Bold.ttf"


# ---------------------------------------------------------------- hình học
def spline(pts, closed=True, n=14):
    """Catmull-Rom qua các điểm điều khiển → đường cong mịn."""
    P = list(pts)
    m = len(P)
    out = []
    rng = range(m) if closed else range(m - 1)
    for i in rng:
        p0 = P[(i - 1) % m] if closed else P[max(i - 1, 0)]
        p1 = P[i]
        p2 = P[(i + 1) % m] if closed else P[i + 1]
        p3 = P[(i + 2) % m] if closed else P[min(i + 2, m - 1)]
        for k in range(n):
            t = k / n
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * ((2 * p1[j]) + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2
                                    + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3) for j in (0, 1)))
    if not closed:
        out.append(tuple(P[-1]))
    return out


def bez(*p, n=40):
    """Bezier bậc bất kỳ (de Casteljau)."""
    out = []
    for k in range(n + 1):
        t = k / n
        q = [tuple(v) for v in p]
        while len(q) > 1:
            q = [((1 - t) * a[0] + t * b[0], (1 - t) * a[1] + t * b[1]) for a, b in zip(q, q[1:])]
        out.append(q[0])
    return out


def xform(pts, dx=0.0, dy=0.0, rot=0.0, sx=1.0, sy=1.0):
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    return [(dx + (x * sx) * c - (y * sy) * s, dy + (x * sx) * s + (y * sy) * c) for x, y in pts]


def mirror(pts):
    return [(SIZE - x, y) for x, y in pts]


def ellipse_pts(cx, cy, rx, ry, rot=0.0, n=96):
    return xform([(rx * math.cos(2 * math.pi * k / n), ry * math.sin(2 * math.pi * k / n)) for k in range(n)],
                 cx, cy, rot)


def heart_pts(cx, cy, w, rot=0.0, n=120):
    s = w / 32.0
    pts = []
    for k in range(n):
        t = 2 * math.pi * k / n
        x = 16 * math.sin(t) ** 3
        y = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((x * s, (y + 1.5) * s))
    return xform(pts, cx, cy, rot)


def star_pts(cx, cy, r, inner=0.38, k=4, rot=0.0):
    pts = []
    for i in range(2 * k):
        a = math.radians(rot - 90 + i * 180 / k)
        rr = r if i % 2 == 0 else r * inner
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return spline(pts, n=6)


def drop_pts(cx, cy, h, rot=0.0):
    """Giọt nước: đầu nhọn hướng lên (trước khi xoay)."""
    r = h * 0.36
    ctrl = [(0, -h * 0.62), (r * 0.55, -h * 0.18), (r, h * 0.2), (0, h * 0.38 + r * 0.25),
            (-r, h * 0.2), (-r * 0.55, -h * 0.18)]
    return xform(spline(ctrl, n=12), cx, cy, rot)


# ---------------------------------------------------------------- bút vẽ
class Pen:
    def __init__(self):
        self.img = Image.new("RGBA", (SIZE * SS, SIZE * SS), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)

    @staticmethod
    def _p(pts):
        return [(x * SS, y * SS) for x, y in pts]

    def poly(self, pts, fill, ol=True, w=T):
        P = self._p(pts)
        self.d.polygon(P, fill=fill)
        if ol:
            self.line(pts + [pts[0]], OUT, w)

    def line(self, pts, color, w, caps=True):
        P = self._p(pts)
        W = int(round(w * SS))
        self.d.line(P, fill=color, width=W, joint="curve")
        if caps:
            r = W / 2
            for x, y in (P[0], P[-1]):
                self.d.ellipse([x - r, y - r, x + r, y + r], fill=color)

    def stroke(self, pts, fill, w, ol=True):
        """Nét dày có viền (băng đô, tay, đuôi, dấu hỏi…)."""
        if ol:
            self.line(pts, OUT, w + 2 * T)
        self.line(pts, fill, w)

    def ell(self, cx, cy, rx, ry, fill, ol=True, rot=0.0, w=T):
        self.poly(ellipse_pts(cx, cy, rx, ry, rot), fill, ol, w)

    def clip(self, pts, fn, line_w=None):
        """Vẽ fn() rồi chỉ giữ phần nằm trong đa giác pts (hoặc trong nét dày line_w theo pts)."""
        layer = Image.new("RGBA", self.img.size, (0, 0, 0, 0))
        keep = self.d
        self.d = ImageDraw.Draw(layer)
        fn()
        self.d = keep
        mask = Image.new("L", self.img.size, 0)
        md = ImageDraw.Draw(mask)
        if line_w is None:
            md.polygon(self._p(pts), fill=255)
        else:
            P, W = self._p(pts), int(round(line_w * SS))
            md.line(P, fill=255, width=W, joint="curve")
            for x, y in (P[0], P[-1]):
                md.ellipse([x - W / 2, y - W / 2, x + W / 2, y + W / 2], fill=255)
        layer.putalpha(ImageChops.multiply(mask, layer.getchannel("A")))
        self.img.alpha_composite(layer)

    def result(self):
        return self.img.convert("RGBa").resize((SIZE, SIZE), Image.LANCZOS).convert("RGBA")


# ---------------------------------------------------------------- nhân vật (phần cố định)
HEAD = [(512, 226), (642, 234), (754, 288), (830, 390), (848, 500), (814, 612), (718, 692), (512, 728),
        (306, 692), (210, 612), (176, 500), (194, 390), (270, 288), (382, 234)]
BODY = [(512, 652), (642, 664), (720, 744), (752, 860), (774, 990), (786, 1110), (238, 1110), (250, 990),
        (272, 860), (304, 744), (382, 664)]
EAR = [(-108, 70), (-96, -40), (-62, -138), (-26, -194), (6, -190), (50, -126), (92, -30), (108, 70)]
EAR_INNER = [(-64, 50), (-56, -30), (-34, -112), (-14, -146), (6, -140), (32, -88), (56, -10), (64, 50)]
EYE_L, EYE_R = (404, 482), (620, 482)
NOSE_C = (512, 552)


def _ears(p, flat=False):
    for side in (-1, 1):
        if flat:
            base, rot = (512 + side * 214, 330), side * 62
        else:
            base, rot = (512 + side * 180, 300), side * 19
        outer = xform(spline(EAR), base[0], base[1], rot, sx=side)
        inner = xform(spline(EAR_INNER), base[0], base[1] + 6, rot, sx=side)
        p.poly(outer, FUR)
        p.poly(inner, EAR_IN, ol=False)


def _tail(p):
    path = spline([(700, 1040), (806, 1000), (872, 900), (866, 800), (826, 752)], closed=False, n=16)
    p.stroke(path, FUR, 58)

    def bands():
        p.line(path[-12:], FUR_D, 90)
        p.line(path[30:38], FUR_D, 90, caps=False)
    p.clip(path, bands, line_w=58)


def _body(p):
    p.poly(spline(BODY), FUR)
    p.clip(spline(BODY), lambda: p.ell(512, 930, 158, 150, CREAM, ol=False))


def _head(p):
    head = spline(HEAD)
    p.poly(head, FUR)

    def stripes():
        for dx, top, ln, wd in ((0, 222, 86, 30), (-52, 236, 58, 24), (52, 236, 58, 24)):
            cx = 512 + dx
            p.poly(spline([(cx - wd / 2, top), (cx + wd / 2, top), (cx + wd * 0.12, top + ln),
                           (cx - wd * 0.12, top + ln)], n=8), FUR_D, ol=False)
        for side in (-1, 1):   # vằn má
            for k, y in enumerate((548, 584)):
                x0 = 512 + side * 334
                p.poly(spline([(x0 - side * 6, y - 11), (x0 + side * (-46 + k * 8), y - 2),
                               (x0 + side * (-46 + k * 8), y + 4), (x0 - side * 6, y + 11)], n=6), FUR_D, ol=False)
    p.clip(head, stripes)
    p.line(head + [head[0]], OUT, T)


def _pale(p):
    """Tái mặt (sợ): dải xanh tím mờ dần từ đỉnh đầu xuống."""
    def bands():
        for y in range(220, 440, 4):
            a = int(215 * (1 - (y - 220) / 220) ** 1.2)
            p.d.rectangle([150 * SS, y * SS, 880 * SS, (y + 4) * SS], fill=(132, 146, 232, a))
    p.clip(spline(HEAD), bands)


def _headphones(p):
    band = [(512 + 324 * math.cos(math.radians(a)), 474 - 278 * math.sin(math.radians(a)))
            for a in range(172, 7, -3)]
    p.stroke(band, HP, 46)
    p.line(band[12:44], HP_L, 10)        # vệt sáng trên băng đô
    for side in (-1, 1):
        cx = 512 + side * 334
        # chạc nối
        p.poly(spline([(cx - 26, 380), (cx + 26, 380), (cx + 30, 420), (cx - 30, 420)], n=6), HP_D)
        shell = spline([(cx - 58, 420), (cx + 58, 420), (cx + 76, 500), (cx + 58, 590), (cx - 58, 590),
                        (cx - 76, 500)], n=12)
        p.poly(shell, HP)
        p.clip(shell, lambda cx=cx: p.ell(cx - side * 26, 470, 20, 44, HP_L, ol=False, rot=side * 8))
        p.ell(cx + side * 4, 512, 30, 30, HP_D, w=10)   # nút tròn trên chụp


def _cheeks(p, big=False):
    for side in (-1, 1):
        rx, ry = (56, 34) if big else (46, 28)
        p.ell(512 + side * 196, 580, rx, ry, PINK, ol=False)


def _muzzle(p):
    p.ell(474, 592, 62, 46, CREAM, ol=False)
    p.ell(550, 592, 62, 46, CREAM, ol=False)


def _nose(p):
    x, y = NOSE_C
    p.poly(spline([(x - 22, y - 12), (x + 22, y - 12), (x + 4, y + 12), (x - 4, y + 12)], n=8), NOSE, w=9)


# ---------------------------------------------------------------- mắt
def eye_open(p, c, rx=40, ry=54, look=(0, 0), shine=True):
    x, y = c
    p.ell(x, y, rx, ry, OUT, ol=False)
    if shine:
        p.ell(x - rx * 0.28 + look[0], y - ry * 0.34 + look[1], rx * 0.36, rx * 0.36, WHITE, ol=False)
        p.ell(x + rx * 0.32 + look[0], y + ry * 0.36 + look[1], rx * 0.16, rx * 0.16, WHITE, ol=False)


def eye_happy(p, c):
    x, y = c
    p.line(bez((x - 46, y + 18), (x, y - 56), (x + 46, y + 18), n=30), OUT, 24)


def eye_white(p, c, rx=52, ry=62, pupil=17, off=(0, 0)):
    x, y = c
    p.ell(x, y, rx, ry, WHITE, w=13)
    p.ell(x + off[0], y + off[1], pupil, pupil * 1.15, OUT, ol=False)


def eye_heart(p, c, w=118):
    x, y = c
    p.poly(heart_pts(x, y, w), HEART, w=12)
    p.ell(x - w * 0.2, y - w * 0.16, w * 0.12, w * 0.09, WHITE, ol=False, rot=-30)


def eye_lid(p, c, cover, rx=44, ry=56, look=(0, 0), lid_w=18):
    """Mắt mở bị mí che theo đường cover = [(x1,y1),(x2,y2)] (che phần phía trên đường)."""
    x, y = c
    eye_open(p, c, rx, ry, look)
    (x1, y1), (x2, y2) = cover
    p.poly([(x1 - 30, y1), (x2 + 30, y2), (x2 + 30, y - 120), (x1 - 30, y - 120)], FUR, ol=False)
    p.line([(x1 - 4, y1), (x2 + 4, y2)], OUT, lid_w)


def brow(p, a, b, bend=0.0, w=20):
    mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2 - bend
    p.line(bez(a, (mx, my), b, n=24), OUT, w)


# ---------------------------------------------------------------- miệng
def mouth_w(p):
    x, y = NOSE_C
    p.line([(x, y + 10), (x, y + 26)], OUT, 11)
    for side in (-1, 1):
        p.line(bez((x, y + 26), (x + side * 8, y + 52), (x + side * 46, y + 50), (x + side * 52, y + 28), n=24),
               OUT, 11)


def open_mouth(p, shape, tongue=(512, 0, 0, 0)):
    pts = spline(shape, n=12)
    p.poly(pts, MOUTH, w=12)
    tx, ty, trx, tr_y = tongue
    if trx:
        p.clip(pts, lambda: p.ell(tx, ty, trx, tr_y, TONGUE, ol=False))
        p.line(pts + [pts[0]], OUT, 12)


# ---------------------------------------------------------------- tay
def paw(p, c, rot=0.0, rx=46, ry=40, toes=True, fist=False):
    x, y = c
    p.ell(x, y, rx, ry, FUR, rot=rot)
    if toes:
        for k in (-1, 1):
            if fist:
                a = xform([(k * rx * 0.3, -ry * 0.95), (k * rx * 0.26, -ry * 0.4)], x, y, rot)
            else:
                a = xform([(k * rx * 0.3, ry * 0.25), (k * rx * 0.3, ry * 0.85)], x, y, rot)
            p.line(a, OUT, 9)


def arm(p, path, c, rot=0.0, w=66, **kw):
    pts = spline(path, closed=False, n=10)
    p.stroke(pts, FUR, w)
    paw(p, c, rot, **kw)


# ---------------------------------------------------------------- hiệu ứng
def sparkle(p, c, r, color=GOLD):
    p.poly(star_pts(c[0], c[1], r), color, w=11)


def anger_mark(p, c, s=1.0):
    x, y = c
    for q in range(4):
        rot = q * 90 + 45
        arc = xform(bez((-14, -58), (-14, -20), (-58, -14), n=20), 0, 0, rot, sx=s, sy=s)
        arc = [(x + a, y + b) for a, b in arc]
        p.stroke(arc, ANGER, 20, ol=True)


def question(p, c, s=1.0, color=GOLD):
    x, y = c
    hook = spline([(-44, -38), (-30, -78), (8, -92), (44, -72), (46, -30), (10, -2), (0, 30)], closed=False, n=10)
    hook = [(x + a * s, y + b * s) for a, b in hook]
    p.stroke(hook, color, 30 * s)
    p.ell(x, y + 82 * s, 20 * s, 20 * s, color, w=T)


def shock_lines(p, c, side, n=3, r0=0, ln=60):
    x, y = c
    for k in range(n):
        a = math.radians(-90 + side * (25 + k * 28))
        p.line([(x + math.cos(a) * r0, y + math.sin(a) * r0),
                (x + math.cos(a) * (r0 + ln), y + math.sin(a) * (r0 + ln))], OUT, 14)


def sweat(p, c, h=80, rot=0.0):
    p.poly(drop_pts(c[0], c[1], h, rot), TEAR, w=11)
    p.ell(c[0] - h * 0.1, c[1] + h * 0.1, h * 0.09, h * 0.12, WHITE, ol=False)


def tears(p):
    for side in (-1, 1):
        ex = 512 + side * 108
        x0 = ex + side * 4
        stream = spline([(x0 - 30, 520), (x0 + 30, 520), (x0 + 38 + side * 6, 640), (x0 + 46 + side * 20, 726),
                         (x0 - 22 + side * 20, 732), (x0 - 30 + side * 4, 640)], n=10)
        p.poly(stream, TEAR, w=12)
        p.line([(x0 - 8 + side * 2, 560), (x0 - 6 + side * 8, 660)], TEAR_L, 11)


# ---------------------------------------------------------------- 8 biểu cảm
def _face(p, expr):
    L, R = EYE_L, EYE_R
    if expr == "vui":
        eye_happy(p, L); eye_happy(p, R)
        brow(p, (370, 392), (430, 384), bend=10, w=16); brow(p, (594, 384), (654, 392), bend=10, w=16)
        open_mouth(p, [(452, 582), (512, 590), (572, 582), (560, 632), (512, 664), (464, 632)], (512, 664, 40, 30))
        _nose(p)
    elif expr == "khoc":
        eye_lid(p, L, [(358, 456), (448, 470)], look=(0, 0))
        eye_lid(p, R, [(576, 470), (666, 456)])
        tears(p)
        brow(p, (360, 408), (440, 376), bend=-6, w=20); brow(p, (584, 376), (664, 408), bend=-6, w=20)
        open_mouth(p, [(512, 596), (552, 610), (568, 650), (544, 662), (512, 652), (480, 662), (456, 650),
                       (472, 610)], (512, 664, 34, 22))
        _nose(p)
    elif expr == "gian":
        eye_lid(p, L, [(356, 446), (450, 486)], rx=42, ry=52, lid_w=26)
        eye_lid(p, R, [(574, 486), (668, 446)], rx=42, ry=52, lid_w=26)
        open_mouth(p, [(456, 640), (480, 612), (512, 604), (544, 612), (568, 640), (512, 634)])
        for side in (-1, 1):   # răng nanh
            p.poly([(512 + side * 24, 611), (512 + side * 42, 618), (512 + side * 30, 636)], WHITE, w=7)
        _nose(p)
    elif expr == "soc":
        eye_white(p, L, 54, 66, 15); eye_white(p, R, 54, 66, 15)
        brow(p, (362, 380), (440, 372), bend=22, w=18); brow(p, (584, 372), (662, 380), bend=22, w=18)
        open_mouth(p, spline([(512, 588), (544, 612), (548, 650), (512, 674), (476, 650), (480, 612)], n=4)[::1],
                   (512, 676, 28, 16))
        _nose(p)
    elif expr == "nghi":
        p.line(bez((358, 492), (404, 478), (452, 488), n=20), OUT, 22)        # mắt nheo
        brow(p, (356, 446), (452, 458), bend=-4, w=22)
        eye_open(p, R, 42, 54, look=(4, 0))
        brow(p, (576, 396), (668, 386), bend=34, w=20)
        p.line(bez((486, 606), (514, 596), (538, 604), (560, 596), n=20), OUT, 12)
        _nose(p)
    elif expr == "dac_thang":
        eye_lid(p, L, [(358, 476), (450, 470)], look=(10, 6), lid_w=22)
        eye_lid(p, R, [(574, 470), (666, 476)], look=(10, 6), lid_w=22)
        brow(p, (364, 414), (440, 418), bend=4, w=18); brow(p, (584, 404), (660, 390), bend=10, w=18)
        p.line(bez((470, 590), (500, 616), (540, 612), (574, 576), n=30), OUT, 13)
        p.line([(568, 572), (582, 568)], OUT, 13)
        _nose(p)
    elif expr == "so":
        eye_white(p, L, 50, 58, 10, off=(4, 6)); eye_white(p, R, 50, 58, 10, off=(-4, 6))
        brow(p, (364, 414), (444, 388), bend=-4, w=18); brow(p, (580, 388), (660, 414), bend=-4, w=18)
        zz = [(456, 614), (474, 598), (493, 616), (512, 598), (531, 616), (550, 598), (568, 614)]
        p.line(zz, OUT, 12)
        _nose(p)
    elif expr == "tim":
        eye_heart(p, L); eye_heart(p, R)
        open_mouth(p, [(474, 590), (512, 596), (550, 590), (540, 622), (512, 638), (484, 622)], (512, 640, 26, 18))
        _nose(p)
    else:
        raise ValueError(f"biểu cảm không có: {expr}")


def _arms_back(p, expr):
    if expr == "vui":
        for side in (-1, 1):
            arm(p, [(512 + side * 200, 830), (512 + side * 290, 770), (512 + side * 322, 690)],
                (512 + side * 326, 676), rot=side * 20)


def _arms_front(p, expr):
    if expr == "khoc":
        for side in (-1, 1):
            arm(p, [(512 + side * 236, 860), (512 + side * 190, 930), (512 + side * 120, 958)],
                (512 + side * 112, 956), rot=side * -10)
    elif expr == "gian":
        for side in (-1, 1):
            arm(p, [(512 + side * 238, 850), (512 + side * 236, 900), (512 + side * 176, 900)],
                (512 + side * 168, 878), fist=True, rx=50, ry=46)
    elif expr == "soc":
        for side in (-1, 1):
            arm(p, [(512 + side * 240, 840), (512 + side * 250, 760), (512 + side * 214, 668)],
                (512 + side * 206, 650), rot=side * 14)
    elif expr == "nghi":
        arm(p, [(276, 850), (360, 840), (430, 770), (458, 724)], (468, 712), rot=12)
    elif expr == "dac_thang":
        b_paw = (346, 846)
        arm(p, [(734, 790), (748, 880), (660, 912), (380, 872)], b_paw, rot=200, toes=False)
        arm(p, [(290, 790), (276, 884), (370, 920), (650, 880)], (680, 850), rot=-20, toes=False)
        paw(p, b_paw, rot=200, toes=False)
    elif expr == "so":
        for side in (-1, 1):
            arm(p, [(512 + side * 238, 850), (512 + side * 190, 760), (512 + side * 70, 708)],
                (512 + side * 56, 702), rot=side * -20)
    elif expr == "tim":
        p.poly(heart_pts(512, 852, 210), HEART, w=T)
        p.ell(452, 808, 22, 15, WHITE, ol=False, rot=-35)
        for side in (-1, 1):
            arm(p, [(512 + side * 240, 850), (512 + side * 200, 880), (512 + side * 108, 856)],
                (512 + side * 98, 840), rot=side * -60)


def _fx(p, expr):
    if expr == "vui":
        sparkle(p, (150, 290), 52); sparkle(p, (884, 250), 40); sparkle(p, (900, 380), 24)
    elif expr == "gian":
        anger_mark(p, (812, 260), 1.15)
    elif expr == "soc":
        shock_lines(p, (300, 180), -1, ln=62, r0=0)
        shock_lines(p, (724, 180), 1, ln=62, r0=0)
        sweat(p, (866, 330), 92, rot=12)
    elif expr == "nghi":
        question(p, (862, 210), 1.2)
    elif expr == "dac_thang":
        sparkle(p, (866, 264), 46); sparkle(p, (168, 300), 26)
    elif expr == "so":
        for x, y0, y1 in ((452, 292, 352), (486, 284, 362), (538, 284, 362), (572, 292, 352)):
            p.line([(x, y0), (x, y1)], GLOOM, 12)
        sweat(p, (150, 330), 80, rot=-12); sweat(p, (872, 360), 92, rot=12)
        for side in (-1, 1):   # run rẩy
            for k in range(2):
                x = 512 + side * (812 + k * 38)
                p.line(bez((x, 760 - k * 10), (x + side * 18, 800), (x, 840 + k * 10), n=16), OUT, 11)
    elif expr == "tim":
        p.poly(heart_pts(870, 240, 86, rot=14), HEART, w=12)
        p.poly(heart_pts(150, 300, 58, rot=-14), HEART, w=11)
        p.poly(heart_pts(902, 400, 40, rot=20), HEART, w=10)


def draw(expr: str) -> Image.Image:
    """Vẽ một biểu cảm → ảnh RGBA 1024×1024 nền trong suốt, nhân vật cắt ngang thân ở mép dưới."""
    if expr not in EXPRS:
        raise ValueError(f"biểu cảm không có: {expr} (có: {', '.join(EXPRS)})")
    p = Pen()
    _tail(p)
    _ears(p, flat=(expr == "so"))
    _arms_back(p, expr)
    _body(p)
    _head(p)
    if expr == "so":
        _pale(p)
    _headphones(p)
    _cheeks(p, big=expr in ("tim", "vui"))
    _muzzle(p)
    _face(p, expr)
    _arms_front(p, expr)
    _fx(p, expr)
    return p.result()


# ---------------------------------------------------------------- tờ duyệt
def _font(sz):
    try:
        return ImageFont.truetype(str(FONT), sz)
    except OSError:
        return ImageFont.load_default()


def sheet(imgs: dict) -> Image.Image:
    cell, pad, lab = 300, 20, 44
    small_h = 70
    W = 4 * cell + 5 * pad
    thumb_w, thumb_h = 168, 94
    H = 2 * (cell + lab) + 3 * pad + (small_h + 30) + 2 * (thumb_h + 14) + 2 * pad
    bg = (239, 227, 204, 255)
    sh = Image.new("RGBA", (W, H), bg)
    d = ImageDraw.Draw(sh)
    f = _font(26)
    for i, e in enumerate(EXPRS):
        r, c = divmod(i, 4)
        x, y = pad + c * (cell + pad), pad + r * (cell + lab + pad)
        d.rounded_rectangle([x, y, x + cell, y + cell], 18, fill=(246, 238, 222, 255), outline=(214, 196, 166, 255),
                            width=2)
        im = imgs[e].resize((cell - 16, cell - 16), Image.LANCZOS)
        sh.alpha_composite(im, (x + 8, y + 16))
        tw = d.textlength(e, font=f)
        d.text((x + (cell - tw) / 2, y + cell + 6), e, font=f, fill=(60, 48, 40, 255))
    # hàng cỡ nhỏ: ~70 px cao
    y0 = pad + 2 * (cell + lab + pad)
    d.text((pad, y0), "70 px", font=_font(18), fill=(90, 74, 60, 255))
    step = (W - 2 * pad - 70) / len(EXPRS)
    for i, e in enumerate(EXPRS):
        im = imgs[e].resize((small_h, small_h), Image.LANCZOS)
        sh.alpha_composite(im, (int(pad + 70 + i * step), y0))
    # hàng mô phỏng thumbnail 168×94, linh vật ~40% bề ngang bên phải
    y1 = y0 + small_h + 30
    d.text((pad, y1), "168×94", font=_font(18), fill=(90, 74, 60, 255))
    tstep = (W - 2 * pad - 70) / 4
    for i, e in enumerate(EXPRS):
        r, c = divmod(i, 4)
        tx, ty = int(pad + 70 + c * tstep), y1 + r * (thumb_h + 14)
        th = Image.new("RGBA", (thumb_w, thumb_h), (0, 0, 0, 255))
        g = ImageDraw.Draw(th)
        for yy in range(thumb_h):
            k = yy / thumb_h
            g.line([(0, yy), (thumb_w, yy)], fill=(int(40 + 30 * k), int(28 + 10 * k), int(60 - 10 * k), 255))
        g.rectangle([8, 26, 92, 40], fill=(255, 224, 120, 255))
        g.rectangle([8, 46, 80, 58], fill=(255, 255, 255, 255))
        ms = int(thumb_w * 0.42)
        th.alpha_composite(imgs[e].resize((ms, ms), Image.LANCZOS), (thumb_w - ms - 2, thumb_h - ms))
        sh.alpha_composite(th, (tx, ty))
        d.text((tx + thumb_w + 8, ty + thumb_h // 2 - 10), e, font=_font(16), fill=(90, 74, 60, 255))
    return sh


README = """Linh vật "Ti Ti" — mèo cam đeo tai nghe xanh ngọc (8 biểu cảm).

Thiết kế gốc của kênh Ti Ti Audio, vẽ hoàn toàn bằng code: titi/brand/mascot.py
(không dùng ảnh tải từ mạng, không sticker có chủ, không AI sinh ảnh). Chạy lại tất định:

    python -m titi.brand.mascot

Mỗi file <mã>.png: RGBA 1024×1024 nền trong suốt, nhân vật căn giữa, cắt ngang thân ở mép dưới
(ghép sát mép dưới thumbnail). _sheet.png: tờ duyệt (lưới 8 biểu cảm + mô phỏng cỡ 70 px và thumbnail 168×94).

Mã: vui, khoc, gian, soc, nghi, dac_thang, so, tim.
"""


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    want = argv or EXPRS
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    imgs = {}
    for e in EXPRS:
        path = OUT_DIR / f"{e}.png"
        if e in want or not path.exists():
            imgs[e] = draw(e)
            imgs[e].save(path)
            print("đã vẽ", path)
        else:
            imgs[e] = Image.open(path).convert("RGBA")
    sheet(imgs).save(OUT_DIR / "_sheet.png")
    (OUT_DIR / "README.txt").write_text(README, encoding="utf-8")
    print("tờ duyệt", OUT_DIR / "_sheet.png")


if __name__ == "__main__":
    main()
