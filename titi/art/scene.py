"""Bối cảnh nhìn từ trên xuống: mặt bàn gỗ (6 tông trầm ấm), sổ lò xo (giấy kem, vòng xoắn vẽ bằng code), bóng đổ,
vân giấy, vignette; bút dạ vector (thân, nắp, màu = màu đang tô), nghiêng ~30°, có bóng — nhấc bút thì bóng xa hơn. KHÔNG vẽ tay."""
from __future__ import annotations

import math
from dataclasses import dataclass

import cv2
import numpy as np

from .plan import REF_PAGE_H_PX


@dataclass
class Layout:
    fmt: str
    w: int
    h: int
    f: float                 # px đầu ra / px gốc (1080)
    s: float                 # px đầu ra / đơn vị trang
    page: tuple              # x, y, w, h (px đầu ra) vùng tranh
    paper: tuple             # x, y, w, h giấy
    rest: tuple              # chỗ nghỉ của đầu bút (px đầu ra)
    base: tuple              # kích thước gốc (1920,1080) | (1080,1920)

    def to_units(self, x: float, y: float) -> tuple[float, float]:
        return ((x - self.page[0]) / self.s, (y - self.page[1]) / self.s)


def layout(fmt: str, size: tuple[int, int], W: int, H: int) -> Layout:
    w, h = int(size[0]), int(size[1])
    if fmt == "doc":
        f = w / 1080
        pw = 940.0
        ph = pw * H / W
        cx, cy = 540.0, 880.0
        rest = (800.0, 1740.0)
        base = (1080, 1920)
    else:
        f = h / 1080
        ph = float(REF_PAGE_H_PX)
        pw = ph * W / H
        cx, cy = 1010.0, 544.0
        rest = (1660.0, 870.0)
        base = (1920, 1080)
    paw, pah = pw + 68, ph + 126
    px0, py0 = cx - paw / 2, cy - pah / 2
    page = (round((px0 + 34) * f), round((py0 + 92) * f), round(pw * f), round(ph * f))
    paper = (round(px0 * f), round(py0 * f), round(paw * f), round(pah * f))
    return Layout(fmt, w, h, f, page[3] / H, page, paper, (rest[0] * f, rest[1] * f), base)


# ------------------------------------------------------------------ nền
def desk(L: Layout, tone: tuple, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    h, w = L.h, L.w
    low = rng.normal(size=(max(8, h // 5), max(6, w // 220))).astype(np.float32)
    grain = cv2.resize(low, (w, h), interpolation=cv2.INTER_CUBIC)
    fine = cv2.resize(rng.normal(size=(max(4, h // 2), max(4, w // 6))).astype(np.float32), (w, h), interpolation=cv2.INTER_LINEAR)
    ph = max(40, int(270 * L.f))
    rows = np.arange(h)
    plank = (rows // ph)
    off = rng.uniform(-0.05, 0.05, size=plank.max() + 1).astype(np.float32)[plank][:, None]
    seam = np.where((rows % ph) < max(1, int(2 * L.f)), -0.22, 0).astype(np.float32)[:, None]
    k = 1 + 0.06 * grain + 0.03 * fine + off + seam
    img = np.asarray(tone, np.float32)[None, None, :] * k[..., None]
    return np.clip(img, 0, 255)


def vignette(L: Layout, amount: float) -> np.ndarray:
    yy, xx = np.mgrid[0:L.h, 0:L.w].astype(np.float32)
    nx, ny = (xx / L.w - 0.5) * 2, (yy / L.h - 0.5) * 2
    r2 = (nx ** 2 + ny ** 2) / 2
    v = 1 - amount * np.clip(r2, 0, 1) ** 1.2
    v *= 1 + 0.04 * (-(nx + ny) / 2)          # ánh sáng ấm từ góc trên trái
    return v[..., None].astype(np.float32)


def paper_texture(w: int, h: int, rgb, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed + 11)
    fine = rng.normal(size=(h, w)).astype(np.float32)
    fine = cv2.GaussianBlur(fine, (0, 0), 0.7)
    low = cv2.resize(rng.normal(size=(max(2, h // 60), max(2, w // 60))).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
    k = 1 + 0.012 * fine + 0.012 * low
    return np.asarray(rgb, np.float32)[None, None, :] * k[..., None]


def _rrect_alpha(h, w, x0, y0, x1, y1, r) -> np.ndarray:
    a = np.zeros((h, w), np.uint8)
    pts = []
    for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        for t in np.linspace(a0, a0 + 90, 8):
            pts.append((cx + r * math.cos(math.radians(t)), cy + r * math.sin(math.radians(t))))
    cv2.fillPoly(a, [np.round(np.array(pts) * 16).astype(np.int32)], 255, cv2.LINE_AA, shift=4)
    return a.astype(np.float32) / 255


class Notebook:
    """Lớp sổ (giấy + lò xo + bóng) trong khung chữ nhật quanh giấy; ghép lên nền ở độ lệch bất kỳ (lật trang)."""

    def __init__(self, L: Layout, paper_rgb, seed: int):
        f = L.f
        m = int(60 * f)
        px, py, pw, ph = L.paper
        self.x0, self.y0 = px - m, py - m
        self.w, self.h = pw + 2 * m, ph + 2 * m
        h, w = self.h, self.w
        r = 9 * f
        a_main = _rrect_alpha(h, w, m, m, m + pw, m + ph, r)
        a_s1 = _rrect_alpha(h, w, m + 3 * f, m + 4 * f, m + pw + 3 * f, m + ph + 4 * f, r)
        a_s2 = _rrect_alpha(h, w, m + 6 * f, m + 8 * f, m + pw + 6 * f, m + ph + 8 * f, r)
        tex = paper_texture(w, h, paper_rgb, seed)
        rgb = tex * 0.80
        rgb = rgb * (1 - a_s1[..., None]) + tex * 0.86 * a_s1[..., None]
        rgb = rgb * (1 - a_main[..., None]) + tex * a_main[..., None]
        alpha = np.maximum(np.maximum(a_main, a_s1), a_s2)
        # lỗ và lò xo
        yh = m + 26 * f
        step = 30 * f
        n = int((pw - 50 * f) / step)
        xs = m + (pw - (n - 1) * step) / 2 + np.arange(n) * step
        hole = np.zeros((h, w), np.uint8)
        wire = np.zeros((h, w), np.uint8)
        hi = np.zeros((h, w), np.uint8)
        sh = np.zeros((h, w), np.uint8)
        for x in xs:
            cv2.ellipse(hole, (int(x * 4), int(yh * 4)), (int(5 * f * 4), int(7 * f * 4)), 0, 0, 360, 255, -1, cv2.LINE_AA, 2)
            t = np.linspace(0, 1, 16)
            bx = x - 2 * f + 6 * f * t
            by = yh - (yh - (m - 16 * f)) * np.sin(t * math.pi / 2) ** 0.8
            curve = np.c_[bx, by]
            cv2.polylines(sh, [np.round((curve + (4 * f, 5 * f)) * 4).astype(np.int32)], False, 255, max(1, int(6 * f)), cv2.LINE_AA, 2)
            cv2.polylines(wire, [np.round(curve * 4).astype(np.int32)], False, 255, max(2, int(6 * f)), cv2.LINE_AA, 2)
            cv2.polylines(hi, [np.round((curve - (1.2 * f, 0)) * 4).astype(np.int32)], False, 255, max(1, int(1.6 * f)), cv2.LINE_AA, 2)
        sh = cv2.GaussianBlur(sh.astype(np.float32) / 255, (0, 0), 2 * f)
        rgb *= (1 - 0.35 * sh * a_main)[..., None]
        ha = hole.astype(np.float32)[..., None] / 255
        rgb = rgb * (1 - ha * a_main[..., None]) + np.array([58, 50, 44], np.float32) * ha * a_main[..., None]
        wa = wire.astype(np.float32)[..., None] / 255
        rgb = rgb * (1 - wa) + np.array([138, 138, 146], np.float32) * wa
        hh = hi.astype(np.float32)[..., None] / 255
        rgb = rgb * (1 - hh) + np.array([222, 222, 228], np.float32) * hh
        alpha = np.maximum(alpha, wa[..., 0])
        self.rgb = rgb.astype(np.float32)
        self.alpha = alpha[..., None].astype(np.float32)
        sa = cv2.GaussianBlur(alpha, (0, 0), 11 * f)
        M = np.float32([[1, 0, 10 * f], [0, 1, 15 * f]])
        self.shadow = (cv2.warpAffine(sa, M, (w, h)) * 0.5)[..., None]
        self.page_off = (L.page[0] - self.x0, L.page[1] - self.y0)

    def set_page(self, page_rgb: np.ndarray) -> None:
        ox, oy = self.page_off
        ph, pw = page_rgb.shape[:2]
        self.rgb[oy:oy + ph, ox:ox + pw] = page_rgb

    def composite(self, frame: np.ndarray, dx: float = 0.0) -> None:
        """Ghép lên frame (float32, sửa tại chỗ) với độ lệch ngang dx (px)."""
        H, Wf = frame.shape[:2]
        x0 = self.x0 + int(round(dx))
        y0 = self.y0
        fx0, fy0 = max(0, x0), max(0, y0)
        fx1, fy1 = min(Wf, x0 + self.w), min(H, y0 + self.h)
        if fx1 <= fx0 or fy1 <= fy0:
            return
        sx0, sy0 = fx0 - x0, fy0 - y0
        sl = (slice(sy0, sy0 + fy1 - fy0), slice(sx0, sx0 + fx1 - fx0))
        reg = frame[fy0:fy1, fx0:fx1]
        reg *= 1 - self.shadow[sl]
        a = self.alpha[sl]
        reg[:] = reg * (1 - a) + self.rgb[sl] * a


# ------------------------------------------------------------------ bút dạ
class Marker:
    """Sprite bút dạ dựng sẵn theo màu × mức nhấc bút (9 mức). Đầu bút là điểm neo."""

    LEVELS = 9

    def __init__(self, L: Layout, A: dict):
        M = A["render"]["marker"]
        self.f = L.f
        self.len = M["length_px"]
        self.dia = M["diameter_px"]
        self.tilt = M["tilt_deg"]
        self.cache: dict = {}
        self.shadows: dict = {}

    def _local(self, rgb) -> tuple[np.ndarray, np.ndarray, float]:
        ss = 2 * self.f
        Lm, R = self.len, self.dia / 2
        Wl, Hl = int((Lm + 8) * ss), int((2 * R + 8) * ss)
        yy, xx = np.mgrid[0:Hl, 0:Wl].astype(np.float32)
        x = xx / ss - 2
        y = yy / ss - (R + 4)
        col = np.asarray(rgb, np.float32)
        r = np.zeros_like(x)
        c = np.zeros(x.shape + (3,), np.float32)

        def seg(x0, x1, rr, cc):
            m = (x >= x0) & (x < x1)
            r[m] = rr[m] if isinstance(rr, np.ndarray) else rr
            c[m] = cc
        seg(0, 14, 3 + 3 * (x / 14), col * 0.72)
        seg(14, 55, 6 + 13 * (x - 14) / 41, np.array([226, 222, 214], np.float32))
        seg(55, 67, R - 1, col * 0.9)
        seg(67, Lm - 66, R, col * 0.97)
        seg(190, 320, R, col * 0.45 + 255 * 0.55)
        seg(Lm - 66, Lm, np.where(x > Lm - 10, (R + 1) * np.sqrt(np.clip(1 - ((x - (Lm - 10)) / 10) ** 2, 0, 1)), R + 1), col * 0.82)
        clip = (x > Lm - 62) & (x < Lm - 6) & (np.abs(y + 1) < 3.2)
        c[clip] = col * 0.55 + 110
        inside = np.abs(y) <= r
        yn = np.clip(y / np.maximum(r, 1e-3), -1, 1)
        shade = 0.74 + 0.22 * np.sqrt(1 - yn ** 2) + 0.2 * np.exp(-((yn + 0.42) / 0.22) ** 2)
        rgb_img = np.clip(c * shade[..., None], 0, 255)
        a = inside.astype(np.float32)
        rgb_img = cv2.resize(rgb_img, (Wl // 2, Hl // 2), interpolation=cv2.INTER_AREA)
        a = cv2.resize(a, (Wl // 2, Hl // 2), interpolation=cv2.INTER_AREA)
        tip = (2 * self.f, (R + 4) * self.f)
        return rgb_img, a, tip

    def _place(self, img, a, tip, lift):
        sc = 1 + 0.05 * lift
        ang = math.radians(90 - self.tilt)          # thân bút hướng lên-phải, lệch 30° so với phương đứng
        c, s = math.cos(-ang) * sc, math.sin(-ang) * sc
        h, w = a.shape
        corners = np.array([[0, 0], [w, 0], [0, h], [w, h]], np.float32) - tip
        rot = corners @ np.array([[c, s], [-s, c]], np.float32)
        x0, y0 = np.floor(rot.min(0)) - 2
        x1, y1 = np.ceil(rot.max(0)) + 2
        M = np.float32([[c, -s, 0], [s, c, 0]])
        M[:, 2] = -(M[:, :2] @ np.float32(tip)) - (x0, y0)
        size = (int(x1 - x0), int(y1 - y0))
        ri = cv2.warpAffine(img, M, size, flags=cv2.INTER_LINEAR)
        ra = cv2.warpAffine(a, M, size, flags=cv2.INTER_LINEAR)
        return ri, ra[..., None], int(x0), int(y0)

    def sprite(self, key, rgb, lift: float):
        lv = int(round(min(1, max(0, lift)) * (self.LEVELS - 1)))
        k = (key, lv)
        if k not in self.cache:
            img, a, tip = self._local(rgb)
            self.cache[k] = self._place(img, a, tip, lv / (self.LEVELS - 1))
        return self.cache[k]

    def shadow(self, lift: float):
        lv = int(round(min(1, max(0, lift)) * (self.LEVELS - 1)))
        if lv not in self.shadows:
            L = lv / (self.LEVELS - 1)
            img, a, tip = self._local((0, 0, 0))
            _, ra, x0, y0 = self._place(img, a, tip, L)
            f = self.f
            pad = int(30 * f)
            ra = np.pad(ra[..., 0], pad)
            ra = cv2.GaussianBlur(ra, (0, 0), (2 + 9 * L) * f)
            dx, dy = (6 + 26 * L) * f, (8 + 32 * L) * f
            self.shadows[lv] = (ra[..., None] * (0.36 - 0.12 * L), x0 - pad + int(dx), y0 - pad + int(dy))
        return self.shadows[lv]

    def draw(self, frame: np.ndarray, x: float, y: float, lift: float, key_a, rgb_a, key_b=None, rgb_b=None, mix: float = 0.0) -> None:
        """Vẽ bóng + bút lên frame (float32 hoặc uint8 — sửa tại chỗ). mix: 0 → màu a, 1 → màu b (đang đổi bút)."""
        sa, sx, sy = self.shadow(lift)
        _blend(frame, x + sx, y + sy, None, sa, mode="shadow")
        img, a, ox, oy = self.sprite(key_a, rgb_a, lift)
        if key_b is not None and mix > 0:
            img_b, _, _, _ = self.sprite(key_b, rgb_b, lift)
            img = img * (1 - mix) + img_b * mix
        _blend(frame, x + ox, y + oy, img, a)


def _blend(frame, x, y, img, a, mode="over") -> None:
    H, W = frame.shape[:2]
    x, y = int(round(x)), int(round(y))
    h, w = a.shape[:2]
    fx0, fy0, fx1, fy1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if fx1 <= fx0 or fy1 <= fy0:
        return
    sl = (slice(fy0 - y, fy1 - y), slice(fx0 - x, fx1 - x))
    reg = frame[fy0:fy1, fx0:fx1].astype(np.float32)
    aa = a[sl]
    if mode == "shadow":
        reg *= 1 - aa
    else:
        reg = reg * (1 - aa) + img[sl] * aa
    frame[fy0:fy1, fx0:fx1] = reg if frame.dtype == np.float32 else np.clip(reg, 0, 255).astype(frame.dtype)
