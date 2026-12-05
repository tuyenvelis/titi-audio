"""Bối cảnh nhìn từ trên xuống: mặt bàn + cuốn sổ lấy từ thư viện (config/art.yaml → book: kiểu bàn × tông, kiểu gáy lò xo /
lò xo đôi / băng dán / khâu chỉ, màu giấy, bìa lộ viền, số tờ lót, bo góc, khổ — mỗi video một bộ cố định), bóng đổ,
vân giấy, vignette; bút dạ vector (thân, nắp, màu = màu đang tô), nghiêng ~30°, có bóng — nhấc bút thì bóng xa hơn. KHÔNG vẽ tay."""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

import cv2
import numpy as np

from .plan import PIC_H, PIC_W


@dataclass
class Layout:
    fmt: str
    w: int
    h: int
    f: float                 # px đầu ra / px gốc (1080)
    s: float                 # px đầu ra / đơn vị trang
    page: tuple              # x, y, w, h (px đầu ra) vùng tranh (vuông hoặc 4:5, căn giữa vùng tranh)
    paper: tuple             # x, y, w, h giấy — CỐ ĐỊNH theo định dạng khung (không đổi theo trang)
    label: tuple             # x, y, w, h dải nhãn in trên giấy (giữa lò xo và khung tranh)
    rest: tuple              # chỗ nghỉ của đầu bút (px đầu ra)
    base: tuple              # kích thước gốc (1920,1080) | (1080,1920)
    book: dict = field(default_factory=dict)   # bộ bàn + sổ (book_spec); rỗng = sổ lò xo cổ điển

    def to_units(self, x: float, y: float) -> tuple[float, float]:
        return ((x - self.page[0]) / self.s, (y - self.page[1]) / self.s)


# khổ giấy cổ điển (px gốc): rộng, cao, tâm x, mép trên; vùng tranh tối đa (rộng, cao). Khổ khác lấy từ thư viện sổ (book_spec).
PAPER = {"ngang": {"w": 800, "h": 1012, "cx": 1010, "y0": 34, "pic": (PIC_W, PIC_H), "rest": (1660.0, 870.0), "base": (1920, 1080)},
         "doc": {"w": 1000, "h": 1389, "cx": 540, "y0": 190, "pic": (932, 1165), "rest": (800.0, 1740.0), "base": (1080, 1920)}}
SPIRAL_H = 54          # phần gáy (lò xo / băng dán) ở đầu giấy
LABEL_H = 128          # dải nhãn
LABEL_GAP = 8
MARGIN = 34


def _paper(fmt: str, book: dict | None) -> dict:
    """Khổ giấy của định dạng theo bộ sổ: rộng/cao lấy từ book.size; tâm x giữ nguyên; ngang căn giữa theo chiều dọc, dọc giữ
    mép trên (chừa chỗ chữ phía trên). Vùng tranh tối đa = khổ trừ lề, gáy, dải nhãn."""
    P = dict(PAPER["doc" if fmt == "doc" else "ngang"])
    sz = ((book or {}).get("size") or {}).get("doc" if fmt == "doc" else "ngang")
    if sz:
        w, h = float(sz[0]), float(sz[1])
        P["w"], P["h"] = w, h
        if fmt != "doc":
            P["y0"] = (P["base"][1] - h) / 2
        P["pic"] = (w - 2 * MARGIN, h - SPIRAL_H - LABEL_H - LABEL_GAP - MARGIN)
    return P


def layout(fmt: str, size: tuple[int, int], W: int, H: int, book: dict | None = None) -> Layout:
    w, h = int(size[0]), int(size[1])
    P = _paper(fmt, book)
    f = (w / 1080) if fmt == "doc" else (h / 1080)
    pw0, ph0 = P["pic"]
    sc = min(pw0 / W, ph0 / H)
    pw, ph = W * sc, H * sc
    x0, y0 = P["cx"] - P["w"] / 2, P["y0"]
    ay = y0 + SPIRAL_H + LABEL_H + LABEL_GAP
    px = x0 + MARGIN + (pw0 - pw) / 2
    py = ay + (ph0 - ph) / 2
    page = (round(px * f), round(py * f), round(pw * f), round(ph * f))
    paper = (round(x0 * f), round(y0 * f), round(P["w"] * f), round(P["h"] * f))
    label = (round((x0 + MARGIN) * f), round((y0 + SPIRAL_H) * f), round(pw0 * f), round(LABEL_H * f))
    return Layout(fmt, w, h, f, page[3] / H, page, paper, label, (P["rest"][0] * f, P["rest"][1] * f), P["base"], dict(book or {}))


# ------------------------------------------------------------------ thư viện bàn + sổ
def desk_options(A: dict) -> list[tuple[str, tuple]]:
    """Mọi cặp (kiểu bàn, tông màu) trong thư viện (config/art.yaml → book.desks). Cấu hình cũ (render.desks = danh sách màu)
    → toàn ván gỗ."""
    B = (A.get("book") or {}).get("desks")
    if not B:
        return [("go_van", tuple(t)) for t in A["render"].get("desks") or [[92, 64, 46]]]
    return [(k, tuple(t)) for k, tones in B.items() for t in tones]


def book_spec(desk: int, A: dict) -> dict:
    """Bộ bàn + sổ của MỘT video (xác định theo `desk` — băm id truyện): kiểu bàn + tông, kiểu gáy, màu kim loại / băng gáy,
    màu giấy, màu bìa lộ viền, số tờ lót, bo góc, khổ (cùng chỉ số khổ cho ngang và dọc). Thư viện ở config/art.yaml → book."""
    B = A.get("book") or {}
    opts = desk_options(A)
    kind, tone = opts[int(desk) % len(opts)]
    rng = random.Random(int(desk) * 1_000_003 + 7)
    N = B.get("notebook") or {}
    sizes = N.get("sizes") or {}
    ns = min(len(sizes.get("ngang") or []), len(sizes.get("doc") or []))
    si = rng.randrange(ns) if ns else -1
    pick = lambda key, dflt: rng.choice(N[key]) if N.get(key) else dflt   # noqa: E731
    binding = pick("bindings", "spiral")
    return {"desk": kind, "tone": list(tone),
            "binding": binding,
            "wire_rgb": list(pick("wire_rgb", [138, 138, 146])),
            "tape_rgb": list(pick("tape_rgb", [96, 70, 58])),
            "paper_rgb": list(pick("paper_rgb", A["render"]["paper_rgb"])),
            "cover_rgb": list(pick("cover_rgb", [80, 60, 50])),
            "stack": int(pick("stack", 2)),
            "radius": float(pick("radius", 9)),
            "size": {"ngang": list(sizes["ngang"][si]), "doc": list(sizes["doc"][si])} if si >= 0 else {}}


# ------------------------------------------------------------------ nền
def _noise(rng, h: int, w: int, gy: int, gx: int, interp=cv2.INTER_CUBIC) -> np.ndarray:
    """Nhiễu trơn: lưới gy × gx giá trị ngẫu nhiên phóng lên h × w."""
    return cv2.resize(rng.normal(size=(max(2, gy), max(2, gx))).astype(np.float32), (w, h), interpolation=interp)


def _wood_grain(rng, h: int, w: int, f: float, along: str = "x") -> np.ndarray:
    """Thớ gỗ chạy dọc trục `along`: sọc mảnh kéo dài + vòng thớ uốn lượn (hệ số quanh 0)."""
    if along == "x":
        streak = _noise(rng, h, w, int(h / (3 * f)), max(2, int(w / (260 * f))))
        warp = _noise(rng, h, w, max(2, int(h / (90 * f))), max(2, int(w / (500 * f))))
        yy = np.arange(h, dtype=np.float32)[:, None] / (22 * f)
        ring = np.sin(2 * np.pi * (yy + 1.6 * warp))
    else:
        streak = _noise(rng, h, w, max(2, int(h / (260 * f))), int(w / (3 * f)))
        warp = _noise(rng, h, w, max(2, int(h / (500 * f))), max(2, int(w / (90 * f))))
        xx = np.arange(w, dtype=np.float32)[None, :] / (22 * f)
        ring = np.sin(2 * np.pi * (xx + 1.6 * warp))
    return 0.05 * streak + 0.035 * ring


def desk(L: Layout, tone: tuple, seed: int, kind: str = "go_van") -> np.ndarray:
    """Mặt bàn (float32 H×W×3) theo kiểu trong thư viện. Mọi kiểu: tông trầm, tương phản thấp (người nghe lúc ngủ)."""
    rng = np.random.default_rng(seed)
    h, w, f = L.h, L.w, L.f
    fine = _noise(rng, h, w, h // 2, w // 6, cv2.INTER_LINEAR)
    rows, cols = np.arange(h)[:, None], np.arange(w)[None, :]
    if kind == "go_tam":                      # một tấm gỗ liền, thớ dài uốn lượn
        k = 1 + _wood_grain(rng, h, w, f) + 0.02 * fine
    elif kind == "go_xuong_ca":               # sàn gỗ ghép ô: mỗi ô 3 thanh, ô kề xoay 90°
        B = max(60, int(210 * f))
        bi, bj = rows // B, cols // B
        vert = ((bi + bj) % 2).astype(bool)
        sw = B / 3
        strip = np.where(vert, (cols % B) // sw, (rows % B) // sw).astype(np.int64)
        idx = (bi * 997 + bj * 31 + strip * 7) % 257
        off = rng.uniform(-0.07, 0.07, size=257).astype(np.float32)[idx]
        gx, gy = _wood_grain(rng, h, w, f, "x"), _wood_grain(rng, h, w, f, "y")
        seam_h = ((rows % B) % int(sw) < max(1, int(1.5 * f))) & ~vert
        seam_v = ((cols % B) % int(sw) < max(1, int(1.5 * f))) & vert
        edge = ((rows % B) < max(1, int(1.5 * f))) | ((cols % B) < max(1, int(1.5 * f)))
        k = 1 + np.where(vert, gy, gx) + off + 0.02 * fine - 0.18 * (seam_h | seam_v | edge)
    elif kind == "cam_thach":                 # đá vân: nền loang nhẹ, vài gân mảnh chạy chéo, uốn khúc mạnh (nhiễu nhiều tầng)
        turb = sum(_noise(rng, h, w, max(2, int(h / (o * f))), max(2, int(w / (o * f)))) * (0.55 ** i)
                   for i, o in enumerate((520, 220, 90, 36)))
        a = rng.uniform(0.3, 1.2)
        u = (cols * math.cos(a) + rows * math.sin(a)) / (560 * f)
        ph = np.abs(np.sin(np.pi * (u + 0.22 * turb)))
        vein = np.exp(-ph / 0.03) + 0.5 * np.exp(-np.abs(np.sin(np.pi * (2.3 * u + 0.35 * turb + 0.4))) / 0.015)
        cloud = _noise(rng, h, w, max(2, int(h / (300 * f))), max(2, int(w / (300 * f))))
        k = 1 + 0.03 * cloud + 0.012 * turb - 0.16 * np.clip(vein, 0, 1) + 0.01 * fine
    elif kind in ("vai_lanh", "khan_caro"):   # vải: sợi ngang + sợi dọc, sợi to nhỏ không đều
        th = _noise(rng, h, w, int(h / (2.2 * f)), max(2, int(w / (120 * f))))
        tv = _noise(rng, h, w, max(2, int(h / (120 * f))), int(w / (2.2 * f)))
        k = 1 + 0.035 * th + 0.035 * tv + 0.02 * fine
        if kind == "khan_caro":               # khăn kẻ ô: dải đậm xen nhạt, chỗ giao đậm nhất
            P = max(40, int(118 * f))
            bx = ((cols // (P // 2)) % 2 == 0).astype(np.float32)
            by = ((rows // (P // 2)) % 2 == 0).astype(np.float32)
            k = k * (1 - 0.13 * bx - 0.13 * by)
    elif kind == "tre":                       # mành tre: nan ngang hẹp, mắt tre rải rác, mép nan tối
        ph = max(14, int(46 * f))
        nan = rows // ph
        off = rng.uniform(-0.06, 0.06, size=int(nan.max()) + 1).astype(np.float32)[nan]
        pos = (rows % ph) / ph
        bulge = 0.06 * np.sin(np.pi * pos) - 0.03
        edge = np.where(pos < 0.06, -0.25, 0).astype(np.float32)
        streak = _noise(rng, h, w, int(h / (3 * f)), max(2, int(w / (300 * f))))
        node = np.zeros((h, w), np.float32)
        for r in range(int(nan.max()) + 1):
            for x in rng.uniform(0, w, size=int(rng.integers(1, 4))):
                y0 = r * ph
                cv2.rectangle(node, (int(x), y0), (int(x + 5 * f), y0 + ph), 1.0, -1)
        node = cv2.GaussianBlur(node, (0, 0), 1.5 * f)
        k = 1 + off + bulge + edge + 0.03 * streak - 0.12 * node + 0.015 * fine
    else:                                     # go_van (mặc định) — ván gỗ ghép ngang, đường ghép mảnh; da_thuoc dùng nền này
        low = _noise(rng, h, w, h // 5, w // 220)
        ph = max(40, int(270 * f))
        plank = rows[:, 0] // ph
        off = rng.uniform(-0.05, 0.05, size=int(plank.max()) + 1).astype(np.float32)[plank][:, None]
        seam = np.where((rows % ph) < max(1, int(2 * f)), -0.22, 0).astype(np.float32)
        k = 1 + 0.06 * low + 0.03 * fine + off + seam
    img = np.asarray(tone, np.float32)[None, None, :] * np.asarray(k, np.float32)[..., None]
    if kind == "da_thuoc":                    # tấm lót da trên mặt ván: hạt da mịn, đường chỉ khâu viền
        img = _leather_pad(L, img, rng)
    return np.clip(img, 0, 255)


def _leather_pad(L: Layout, wood: np.ndarray, rng) -> np.ndarray:
    h, w, f = L.h, L.w, L.f
    px, py, pw, ph = L.paper
    pad = int(70 * f)
    x0, y0, x1, y1 = max(0, px - pad - int(40 * f)), max(0, py - pad // 2), min(w, px + pw + pad + int(40 * f)), min(h, py + ph + pad // 2)
    a = _rrect_alpha(h, w, x0, y0, x1, y1, 22 * f)
    tone = np.asarray(L.book.get("cover_rgb") or [70, 50, 42], np.float32) * 0.85
    peb = _noise(rng, h, w, int(h / (3 * f)), int(w / (3 * f)), cv2.INTER_LINEAR)
    leather = tone[None, None, :] * (1 + 0.04 * peb + 0.03 * _noise(rng, h, w, h // 80, w // 80))[..., None]
    st = np.zeros((h, w), np.uint8)
    d = int(14 * f)
    pts = np.array([[x0 + d, y0 + d], [x1 - d, y0 + d], [x1 - d, y1 - d], [x0 + d, y1 - d]], np.int32)
    for (ax, ay), (bx, by) in zip(pts, np.roll(pts, -1, 0)):
        n = int(math.hypot(bx - ax, by - ay) / (16 * f))
        for t in range(n):
            u0, u1 = t / n, (t + 0.55) / n
            cv2.line(st, (int(ax + (bx - ax) * u0), int(ay + (by - ay) * u0)), (int(ax + (bx - ax) * u1), int(ay + (by - ay) * u1)),
                     255, max(1, int(2 * f)), cv2.LINE_AA)
    stitch = (st.astype(np.float32) / 255)[..., None]
    leather = leather * (1 - stitch) + leather * 1.35 * stitch
    sh = cv2.GaussianBlur(a, (0, 0), 6 * f)
    out = wood * (1 - 0.35 * np.roll(np.roll(sh, int(5 * f), 0), int(4 * f), 1)[..., None])
    return out * (1 - a[..., None]) + leather * a[..., None]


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
    """MỘT cuốn sổ cố định suốt video (kích thước, vị trí không đổi): bìa cứng lộ viền + các tờ lót bên dưới + bóng đổ, tờ trên
    cùng (giấy + lỗ + nhãn in + tranh), gáy vẽ đè (lò xo / lò xo đôi / băng dán / khâu chỉ). Lật trang: tờ cũ (đã tô xong) gập
    lên qua gáy ở mép trên rồi biến mất, lộ tờ mới. `spec`: dict của book_spec, hoặc màu giấy (cách gọi cũ → sổ lò xo)."""

    def __init__(self, L: Layout, spec, seed: int):
        f = L.f
        self.L, self.f = L, f
        spec = dict(spec) if isinstance(spec, dict) else {"paper_rgb": list(spec)}
        self.spec = spec
        self.paper_rgb = spec.get("paper_rgb") or [232, 222, 200]
        binding = spec.get("binding") or "spiral"
        m = int(60 * f)
        px, py, pw, ph = L.paper
        self.m = m
        self.x0, self.y0 = px - m, py - m
        self.w, self.h = pw + 2 * m, ph + 2 * m
        h, w = self.h, self.w
        r = float(spec.get("radius", 9)) * f
        self.a_sheet = _rrect_alpha(h, w, m, m, m + pw, m + ph, r)[..., None]
        tex = paper_texture(w, h, self.paper_rgb, seed + 991)
        back = np.zeros((h, w, 3), np.float32)
        back_a = np.zeros((h, w), np.float32)
        cover = spec.get("cover_rgb")
        if cover:                                  # bìa cứng: nhỉnh hơn giấy, lộ viền hai bên + đáy
            ca = _rrect_alpha(h, w, m - 7 * f, m - 4 * f, m + pw + 7 * f, m + ph + 13 * f, r + 3 * f)
            grain = _noise(np.random.default_rng(seed + 5), h, w, h // 6, w // 6, cv2.INTER_LINEAR)
            back = paper_texture(w, h, cover, seed + 17) * (1 + 0.04 * grain)[..., None] * ca[..., None]
            back_a = ca
        n = max(1, int(spec.get("stack", 2)))
        for i in range(n, 0, -1):                  # tờ lót: tờ sâu hơn lệch xa hơn, tối hơn
            dx, dy = 6 * f * i / n, 8 * f * i / n
            ai = _rrect_alpha(h, w, m + dx, m + dy, m + pw + dx, m + ph + dy, r)
            back = back * (1 - ai[..., None]) + tex * (0.88 - 0.08 * i / n) * ai[..., None]
            back_a = np.maximum(back_a, ai)
        self.back_rgb = back.astype(np.float32)
        self.back_a = back_a[..., None]
        hole = np.zeros((h, w), np.uint8)
        sh = np.zeros((h, w), np.uint8)
        if binding in ("spiral", "double_wire"):
            yh = m + 26 * f
            self.wire_rgb, self.wire_a = self._wires(spec, binding, yh, hole, sh)
        else:                                      # gáy dán băng vải (glue_tape) / gáy khâu chỉ (stitched)
            yh = m + 40 * f
            self.wire_rgb, self.wire_a = self._tape(spec, binding, yh, seed, sh)
        self.hinge = yh
        self.wire_sh = cv2.GaussianBlur(sh.astype(np.float32) / 255, (0, 0), 2 * f)[..., None]
        self.holes = hole.astype(np.float32)[..., None] / 255
        allA = np.maximum(self.back_a[..., 0], self.a_sheet[..., 0])
        sa = cv2.GaussianBlur(allA, (0, 0), 11 * f)
        M = np.float32([[1, 0, 10 * f], [0, 1, 15 * f]])
        self.shadow = (cv2.warpAffine(sa, M, (w, h)) * 0.5)[..., None]
        self.page_off = (L.page[0] - self.x0, L.page[1] - self.y0)
        self.label_off = (L.label[0] - self.x0, L.label[1] - self.y0)
        self.page_size = (L.page[2], L.page[3])

    def _wires(self, spec, binding, yh, hole, sh):
        """Lò xo (một vòng mỗi lỗ tròn) hoặc lò xo đôi (hai vòng mảnh mỗi lỗ vuông + thanh kim loại dọc gáy)."""
        f, m, h, w = self.f, self.m, self.h, self.w
        pw = self.L.paper[2]
        pairs = binding == "double_wire"
        step = (34 if pairs else 30) * f
        k = int((pw - 50 * f) / step)
        xs = m + (pw - (k - 1) * step) / 2 + np.arange(k) * step
        thick = max(2, int((4 if pairs else 6) * f))
        wire = np.zeros((h, w), np.uint8)
        hi = np.zeros((h, w), np.uint8)
        t = np.linspace(0, 1, 16)
        for x0 in xs:
            if pairs:
                cv2.rectangle(hole, (int((x0 - 9 * f) * 4), int((yh - 5 * f) * 4)), (int((x0 + 9 * f) * 4), int((yh + 5 * f) * 4)),
                              255, -1, cv2.LINE_AA, 2)
            else:
                cv2.ellipse(hole, (int(x0 * 4), int(yh * 4)), (int(5 * f * 4), int(7 * f * 4)), 0, 0, 360, 255, -1, cv2.LINE_AA, 2)
            for x in ((x0 - 5 * f, x0 + 5 * f) if pairs else (x0,)):
                bx = x - 2 * f + (3 if pairs else 6) * f * t
                by = yh - (yh - (m - 16 * f)) * np.sin(t * math.pi / 2) ** 0.8
                curve = np.c_[bx, by]
                cv2.polylines(sh, [np.round((curve + (4 * f, 5 * f)) * 4).astype(np.int32)], False, 255, thick, cv2.LINE_AA, 2)
                cv2.polylines(wire, [np.round(curve * 4).astype(np.int32)], False, 255, thick, cv2.LINE_AA, 2)
                cv2.polylines(hi, [np.round((curve - (1.2 * f, 0)) * 4).astype(np.int32)], False, 255, max(1, int(1.6 * f)),
                              cv2.LINE_AA, 2)
        if pairs:
            yb = int((m - 15 * f) * 4)
            cv2.line(wire, (int((xs[0] - 8 * f) * 4), yb), (int((xs[-1] + 8 * f) * 4), yb), 255, max(2, int(3 * f)), cv2.LINE_AA, 2)
        metal = np.asarray(spec.get("wire_rgb") or [138, 138, 146], np.float32)
        wa = wire.astype(np.float32)[..., None] / 255
        hh = hi.astype(np.float32)[..., None] / 255
        wr = np.zeros((h, w, 3), np.float32) + metal
        wr = wr * (1 - hh) + np.minimum(255, metal * 1.6 + 10) * hh
        return wr, np.maximum(wa, hh)

    def _tape(self, spec, binding, yh, seed, sh):
        """Băng vải dán gáy phủ mép trên (sợi vải, sáng ở mép gập, tối ở mép dưới); khâu chỉ = băng + đường mũi chỉ."""
        f, m, h, w = self.f, self.m, self.h, self.w
        pw = self.L.paper[2]
        tape = np.asarray(spec.get("tape_rgb") or [96, 70, 58], np.float32)
        ta = _rrect_alpha(h, w, m - 5 * f, m - 9 * f, m + pw + 5 * f, yh + 6 * f, 4 * f)
        rng = np.random.default_rng(seed + 31)
        weave = (1 + 0.05 * _noise(rng, h, w, int(h / (2 * f)), max(2, int(w / (90 * f))))
                 + 0.04 * _noise(rng, h, w, max(2, int(h / (90 * f))), int(w / (2 * f)), cv2.INTER_LINEAR))
        ys = np.arange(h, dtype=np.float32)[:, None]
        light = 1 + 0.10 * np.exp(-((ys - (m - 2 * f)) / (6 * f)) ** 2) - 0.14 * np.exp(-((ys - (yh + 4 * f)) / (3 * f)) ** 2)
        tr = tape[None, None, :] * (weave * light)[..., None]
        if binding == "stitched":
            th = np.zeros((h, w), np.uint8)
            yy = int((m + 16 * f) * 4)
            st = 22 * f
            for i in range(int((pw - 30 * f) / st)):
                xa = m + 15 * f + i * st
                cv2.line(th, (int(xa * 4), yy), (int((xa + 0.6 * st) * 4), yy), 255, max(2, int(2.4 * f)), cv2.LINE_AA, 2)
            tha = (th.astype(np.float32) / 255)[..., None]
            thread = np.minimum(255, tape * 0.4 + 150)
            tr = tr * (1 - tha) + thread * tha
        sh[:] = (np.clip(np.roll(ta, int(4 * f), 0), 0, 1) * 255).astype(np.uint8)
        return tr.astype(np.float32), ta[..., None]

    # ---- tờ giấy
    def sheet(self, seed: int, label: np.ndarray | None = None) -> np.ndarray:
        """Tờ giấy mới (vân giấy riêng theo seed) + lỗ + bóng lò xo + nhãn in (ink: HxWx3 hệ số nhân, cỡ dải nhãn)."""
        rgb = paper_texture(self.w, self.h, self.paper_rgb, seed)
        rgb *= (1 - 0.35 * self.wire_sh)
        rgb = rgb * (1 - self.holes) + np.array([58, 50, 44], np.float32) * self.holes
        if label is not None:
            lx, ly = self.label_off
            lh, lw = label.shape[:2]
            rgb[ly:ly + lh, lx:lx + lw] *= label
        return rgb.astype(np.float32)

    def page_view(self, sheet: np.ndarray, page_shape=None) -> np.ndarray:
        """Vùng tranh trên tờ (view — sửa vào đây là sửa tờ)."""
        ox, oy = self.page_off
        pw, ph = (page_shape[1], page_shape[0]) if page_shape is not None else self.page_size
        return sheet[oy:oy + ph, ox:ox + pw]

    def set_page(self, sheet: np.ndarray, page_rgb: np.ndarray) -> None:
        ox, oy = self.page_off
        ph, pw = page_rgb.shape[:2]
        sheet[oy:oy + ph, ox:ox + pw] = page_rgb

    # ---- ghép
    def _region(self, frame):
        H, Wf = frame.shape[:2]
        fx0, fy0 = max(0, self.x0), max(0, self.y0)
        fx1, fy1 = min(Wf, self.x0 + self.w), min(H, self.y0 + self.h)
        sl = (slice(fy0 - self.y0, fy1 - self.y0), slice(fx0 - self.x0, fx1 - self.x0))
        return frame[fy0:fy1, fx0:fx1], sl

    def composite(self, frame: np.ndarray, sheet: np.ndarray, wires: bool = True) -> None:
        """Bàn → bóng → các tờ dưới → tờ trên cùng → lò xo (frame float32, sửa tại chỗ)."""
        reg, sl = self._region(frame)
        reg *= 1 - self.shadow[sl]
        a = self.back_a[sl]
        reg[:] = reg * (1 - a) + self.back_rgb[sl] * a
        a = self.a_sheet[sl]
        reg[:] = reg * (1 - a) + sheet[sl] * a
        if wires:
            self.wires(frame)

    def wires(self, frame: np.ndarray) -> None:
        reg, sl = self._region(frame)
        a = self.wire_a[sl]
        reg[:] = reg * (1 - a) + self.wire_rgb[sl] * a

    def flip(self, frame: np.ndarray, new_sheet: np.ndarray, old_sheet: np.ndarray, u: float) -> None:
        """Khung lật trang (u 0→1): tờ cũ gập lên quanh gáy lò xo (co theo cos θ, sáng/tối theo góc, đổ bóng lên tờ mới),
        qua 90° thì thấy mặt sau giấy lật ngược lên phía trên rồi mờ đi. Sổ (đế, khổ, vị trí) không đổi."""
        u = min(1.0, max(0.0, u))
        th = math.pi * (u * u * (3 - 2 * u))
        H, Wf = frame.shape[:2]
        self.composite(frame, new_sheet, wires=False)
        k = math.cos(th)
        sx = 1 + 0.05 * math.sin(th)
        cx = self.x0 + self.w / 2
        yh = self.y0 + self.hinge
        if abs(k) < 0.02:
            k = 0.02 if k >= 0 else -0.02
        M = np.float32([[sx, 0, self.x0 * sx + cx * (1 - sx)], [0, k, (self.y0 - yh) * k + yh]])
        a = cv2.warpAffine(self.a_sheet[..., 0], M, (Wf, H), flags=cv2.INTER_LINEAR)[..., None]
        # bóng tờ đang lật đổ lên tờ mới
        sk = math.sin(th)
        if k > 0:
            sh = cv2.GaussianBlur(a[..., 0], (0, 0), (4 + 16 * sk) * self.f)
            Ms = np.float32([[1, 0, 10 * sk * self.f], [0, 1, 26 * sk * self.f]])
            sh = cv2.warpAffine(sh, Ms, (Wf, H))[..., None]
            frame *= 1 - 0.45 * sk * sh
            src = old_sheet
            shade = 0.78 + 0.22 * k
            img = cv2.warpAffine(src, M, (Wf, H), flags=cv2.INTER_LINEAR) * shade
            frame[:] = frame * (1 - a) + img * a
            self.wires(frame)
        else:
            self.wires(frame)
            if not hasattr(self, "_back_tex"):
                self._back_tex = paper_texture(self.w, self.h, self.paper_rgb, 7)
            back = self._back_tex * (0.86 + 0.1 * (-k))
            img = cv2.warpAffine(back, M, (Wf, H), flags=cv2.INTER_LINEAR)
            fade = min(1.0, (1 - u) / 0.25)        # 25% cuối: mặt sau mờ dần (đã lật qua gáy)
            a = a * fade
            frame[:] = frame * (1 - a) + img * a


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
        elif frame.dtype == np.uint8:
            k = ("u8", key_a, int(round(min(1, max(0, lift)) * (self.LEVELS - 1))))
            if k not in self.cache:
                self.cache[k] = np.clip(img, 0, 255).astype(np.uint8)
            img = self.cache[k]
        _blend(frame, x + ox, y + oy, img, a)


def _blend(frame, x, y, img, a, mode="over") -> None:
    H, W = frame.shape[:2]
    x, y = int(round(x)), int(round(y))
    h, w = a.shape[:2]
    fx0, fy0, fx1, fy1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if fx1 <= fx0 or fy1 <= fy0:
        return
    sl = (slice(fy0 - y, fy1 - y), slice(fx0 - x, fx1 - x))
    if frame.dtype == np.uint8:   # khung uint8 (render): trộn bằng cv2.blendLinear — không đổi cả vùng sang float (nhanh ~3×)
        aa = np.ascontiguousarray(a[sl][..., 0] if a.ndim == 3 else a[sl], np.float32)
        reg = frame[fy0:fy1, fx0:fx1]
        src = np.zeros_like(reg) if mode == "shadow" else np.ascontiguousarray(img[sl] if img.dtype == np.uint8 else np.clip(img[sl], 0, 255).astype(np.uint8))
        frame[fy0:fy1, fx0:fx1] = cv2.blendLinear(np.ascontiguousarray(reg), src, 1 - aa, aa)
        return
    reg = frame[fy0:fy1, fx0:fx1].astype(np.float32)
    aa = a[sl]
    if mode == "shadow":
        reg *= 1 - aa
    else:
        reg = reg * (1 - aa) + img[sl] * aa
    frame[fy0:fy1, fx0:fx1] = reg if frame.dtype == np.float32 else np.clip(reg, 0, 255).astype(frame.dtype)
