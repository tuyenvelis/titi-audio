"""Trang tô màu: hình vector (Sketch) → raster nét (lineart) + bản đồ vùng (region ids) + màu.

Vẽ theo thứ tự hoạ sĩ: mỗi hình GHI VÀO BẢN ĐỒ ID TRƯỚC (fillPoly), xóa nét cũ bên dưới nó, rồi mới vẽ viền — nên vùng
có sẵn, không cần flood-fill trên ảnh nét. Mọi điểm đi qua cùng một trường "rung tay" (Wobble) nên viền và vùng khớp nhau.
Vùng = thành phần liên thông của id (nét chi tiết như gân lá có thể chia đôi một hình). Vùng quá nhỏ gộp vào vùng kề.
"""
from __future__ import annotations

import colorsys
import hashlib
import heapq
import json
import math
import random
from dataclasses import dataclass, field

import cv2
import numpy as np
from scipy import ndimage

from . import geom as G


@dataclass
class Shape:
    poly: np.ndarray
    group: str = ""
    hint: float | None = None          # sắc độ gợi ý (độ, 0–360) — trời xanh, đồi xanh lá…
    lw: float = 1.0                    # hệ số bề ngang nét
    details: list = field(default_factory=list)   # đường hở vẽ sau viền (gân lá, vạch chia)
    fill: bool = True


@dataclass
class Sketch:
    W: float
    H: float
    shapes: list = field(default_factory=list)
    strokes: list = field(default_factory=list)   # (polyline, lw) không có vùng (chim…)
    params: dict = field(default_factory=dict)

    def add(self, poly, group="", hint=None, lw=1.0, details=None, fill=True) -> Shape:
        s = Shape(np.asarray(poly, float), group, hint, lw, list(details or []), fill)
        if len(s.poly) >= 3:
            self.shapes.append(s)
        return s


def _draw_stroke(alpha: np.ndarray, pts: np.ndarray, closed: bool, width: float, rng: random.Random) -> None:
    if len(pts) < 2:
        return
    if closed:
        pts = np.r_[pts, pts[:1]]
    ip = np.round(pts * 4).astype(np.int32)
    by_t: dict[int, list] = {}
    ph = rng.uniform(0, 6.28)
    step = 7
    for i, j in enumerate(range(0, len(ip) - 1, step)):
        t = max(1, int(round(width * (1 + 0.13 * math.sin(ph + i * 0.55) + rng.gauss(0, 0.04)))))
        by_t.setdefault(t, []).append(ip[j:j + step + 1])
    for t, chunks in by_t.items():
        cv2.polylines(alpha, chunks, False, 255, thickness=t, lineType=cv2.LINE_AA, shift=2)


class Page:
    """Một trang đã raster: alpha (nét, độ phân giải gốc = ms px/đơn vị), filled (vùng, 1 px/đơn vị, đã lấp dưới nét)."""

    def __init__(self, sketch: Sketch, family: str, seed: int, aspect: str, A: dict):
        self.family, self.seed, self.aspect = family, seed, aspect
        self.W, self.H = int(sketch.W), int(sketch.H)
        self.params = sketch.params
        P = A["pages"]
        self.ms = int(P.get("master_px_per_unit", 2))
        rng = random.Random(seed * 31 + 7)
        wob = G.Wobble(rng, float(P["wobble_units"]))
        lw0 = float(P["line_units"]) * self.ms
        ms = self.ms
        ids = np.zeros((self.H * ms, self.W * ms), np.uint16)
        alpha = np.zeros_like(ids, dtype=np.uint8)
        self.shapes = sketch.shapes
        for i, sh in enumerate(sketch.shapes, start=1):
            pts = wob(G.resample(sh.poly, 3.0, True)) * ms
            ip = np.round(pts * 4).astype(np.int32)
            if sh.fill:
                cv2.fillPoly(ids, [ip], int(i), lineType=cv2.LINE_8, shift=2)
                cv2.fillPoly(alpha, [ip], 0, lineType=cv2.LINE_8, shift=2)
            _draw_stroke(alpha, pts, True, lw0 * sh.lw, rng)
            for d in sh.details:
                _draw_stroke(alpha, wob(G.resample(d, 3.0, False)) * ms, False, lw0 * sh.lw * 0.9, rng)
        for pl, lw in sketch.strokes:
            _draw_stroke(alpha, wob(G.resample(pl, 3.0, False)) * ms, False, lw0 * lw, rng)
        self.alpha = alpha
        self._finalize(ids, A)

    # ---------------- vùng ----------------
    def _finalize(self, ids: np.ndarray, A: dict) -> None:
        P = A["pages"]
        ms = self.ms
        mask = ((ids > 0) & (self.alpha < 50)).astype(np.uint8)
        n, comp = cv2.connectedComponents(mask, connectivity=4, ltype=cv2.CV_32S)
        # hình gốc của mỗi thành phần
        cf, idf = comp.ravel(), ids.ravel()
        shape_of = np.zeros(n, np.int64)
        order = np.flatnonzero(cf)
        shape_of[cf[order[::-1]]] = idf[order[::-1]]
        area = np.bincount(cf, minlength=n).astype(float) / (ms * ms)
        # về 1 px/đơn vị, lấp nét bằng nhãn gần nhất (trong phần có hình)
        c1 = comp[::ms, ::ms]
        u1 = ids[::ms, ::ms] > 0
        idx = ndimage.distance_transform_edt(c1 == 0, return_distances=False, return_indices=True)
        filled = c1[idx[0], idx[1]]
        filled[~u1] = 0
        pairs = _pairs(filled)
        # gộp vùng nhỏ: vào vùng kề có biên chung dài nhất
        parent = np.arange(n)

        def find(a):
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        nb: dict[int, dict[int, int]] = {}
        for (a, b), c in pairs.items():
            nb.setdefault(a, {})[b] = c
            nb.setdefault(b, {})[a] = c
        ar = area.copy()
        ar[0] = 0
        from .plan import marker_units
        mw = marker_units(self.H, A, self.W)
        thr = max(float(P["min_region_units2"]), (float(P.get("min_region_marker", 1.5)) * mw) ** 2)   # vùng ≥ (1,5 × bề ngang bút)²
        alive = set(np.unique(filled).tolist()) - {0}   # thành phần quá nhỏ biến mất khi về 1 px/đơn vị → bỏ

        def merge_small(limit_count: int | None):
            heap = [(ar[i], i) for i in alive]
            heapq.heapify(heap)
            while heap:
                a_min, i = heapq.heappop(heap)
                if i not in alive or a_min != ar[i]:
                    continue           # mục cũ (vùng đã gộp/đổi diện tích)
                if limit_count is None and a_min >= thr:
                    return
                if limit_count is not None and len(alive) <= limit_count:
                    return
                best, bc = None, -1
                for j, c in nb.get(i, {}).items():
                    rj = find(j)
                    if rj != i and rj in alive and c > bc:
                        best, bc = rj, c
                alive.discard(i)
                if best is None:
                    parent[i] = 0
                    continue
                parent[i] = best
                ar[best] += ar[i]
                heapq.heappush(heap, (ar[best], best))
                for j, c in nb.get(i, {}).items():
                    rj = find(j)
                    if rj != best and rj != 0:
                        nb.setdefault(best, {})[rj] = nb.get(best, {}).get(rj, 0) + c
                        nb.setdefault(rj, {})[best] = nb[best][rj]

        merge_small(None)
        merge_small(int(P["max_regions"]))
        roots = np.array([find(i) if i else 0 for i in range(n)])
        keep = sorted(alive)
        lut = np.zeros(n, np.int32)
        for k, r in enumerate(keep, start=1):
            lut[r] = k
        lut = lut[roots]
        lut[0] = 0
        self.filled = lut[filled]
        self.N = len(keep)
        # meta mỗi vùng
        f = self.filled
        lab = np.arange(1, self.N + 1)
        cnt = ndimage.sum_labels(np.ones_like(f), f, lab)
        cy = ndimage.sum_labels(np.indices(f.shape)[0], f, lab) / np.maximum(cnt, 1)
        cx = ndimage.sum_labels(np.indices(f.shape)[1], f, lab) / np.maximum(cnt, 1)
        self.area = np.r_[0, cnt]
        self.cent = np.c_[np.r_[0, cx], np.r_[0, cy]]
        self.bbox = [None] + list(ndimage.find_objects(f, max_label=self.N))
        sh_of_root = {}
        for r in keep:
            sh_of_root[lut[r]] = int(shape_of[r])
        self.group = [""] + [self.shapes[sh_of_root[k] - 1].group if sh_of_root.get(k) else "" for k in lab]
        self.hint = [None] + [self.shapes[sh_of_root[k] - 1].hint if sh_of_root.get(k) else None for k in lab]
        self.adj = {k: set() for k in range(1, self.N + 1)}
        for (a, b) in _pairs(f):
            self.adj[a].add(b)
            self.adj[b].add(a)

    # ---------------- màu ----------------
    def colorize(self, palette: list[tuple], A: dict, palette_name: str = "") -> None:
        """Mỗi vùng một màu bút (chỉ số trong bộ), hai vùng kề không trùng; ưu tiên cùng màu cho cả nhóm (cánh cùng vòng…)."""
        self.palette_name = palette_name
        rng = random.Random(self.seed * 17 + 3)
        P = len(palette)
        hues = [colorsys.rgb_to_hls(*(c / 255 for c in rgb))[0] * 360 for rgb in palette]
        col = np.full(self.N + 1, -1, int)
        use = np.zeros(P + 16, float)
        groups: dict[str, list[int]] = {}
        for r in range(1, self.N + 1):
            groups.setdefault(self.group[r] or f"_{r}", []).append(r)
        gorder = sorted(groups.values(), key=lambda g: -sum(self.area[r] for r in g))

        light = [colorsys.rgb_to_hls(*(c / 255 for c in rgb))[1] for rgb in palette]
        total = float(self.area[1:].sum()) or 1.0

        def pick(cands: list[int], hint, big: float = 0.0) -> int:
            def score(c):
                s = use[c] * 0.6 + rng.random()
                if big > 0.12 and c < P:      # nền lớn → bút sáng (trang dịu, đỡ nặng mắt)
                    s += (1 - light[c]) * 8 * big
                if hint is not None and c < P:
                    dh = abs((hues[c] - hint + 180) % 360 - 180)
                    s += dh / 40.0
                return s
            return min(cands, key=score)

        for g in gorder:
            forb = set()
            for r in g:
                forb |= {col[j] for j in self.adj[r] if col[j] >= 0}
            internal = any(j in g for r in g for j in self.adj[r])
            ok = [c for c in range(P) if c not in forb]
            if ok and not internal:
                c = pick(ok, self.hint[g[0]], sum(self.area[r] for r in g) / total)
                for r in g:
                    col[r] = c
                use[c] += len(g) ** 0.5
                continue
            # tô từng vùng (DSatur trong nhóm)
            rest = list(g)
            gfrac = sum(self.area[r] for r in g) / total
            while rest:
                rest.sort(key=lambda r: -len({col[j] for j in self.adj[r] if col[j] >= 0}))
                r = rest.pop(0)
                forb = {col[j] for j in self.adj[r] if col[j] >= 0}
                ok = [c for c in range(P) if c not in forb]
                if not ok:   # hết màu: thêm bút phụ (màu bộ, sáng hơn) — vẫn khác chỉ số
                    ok = [c for c in range(P, P + 16) if c not in forb][:1]
                c = pick(ok, self.hint[r], max(self.area[r] / total, gfrac))
                col[r] = c
                use[c] += 1
        self.color = col
        J = A["color"]["jitter"]
        base = []
        for c in range(int(col.max()) + 1):
            rgb = palette[c % P]
            if c >= P:
                h, l, s = colorsys.rgb_to_hls(*(x / 255 for x in rgb))
                rgb = tuple(int(255 * x) for x in colorsys.hls_to_rgb(h, min(0.92, l + 0.14 * (1 + c // P)), s * 0.8))
            base.append(tuple(int(x) for x in rgb))
        self.markers = base                      # màu bút (theo chỉ số)
        rgbs = np.zeros((self.N + 1, 3), np.uint8)
        for r in range(1, self.N + 1):
            h, l, s = colorsys.rgb_to_hls(*(x / 255 for x in base[col[r]]))
            h = (h + rng.uniform(-J["h"], J["h"])) % 1
            l = min(1, max(0, l * (1 + rng.uniform(-J["l"], J["l"]))))
            s = min(1, max(0, s * (1 + rng.uniform(-J["s"], J["s"]))))
            rgbs[r] = [int(round(255 * x)) for x in colorsys.hls_to_rgb(h, l, s)]
        # trang tô xong không được tối: độ sáng trung bình (theo diện tích) ≥ color.min_mean_luma — thiếu thì pha sáng cả bộ
        need = float(A["color"].get("min_mean_luma", 0))
        luma = lambda c: 0.299 * c[..., 0] + 0.587 * c[..., 1] + 0.114 * c[..., 2]  # noqa: E731
        Y = float((luma(rgbs[1:].astype(float)) * self.area[1:]).sum() / max(1.0, self.area[1:].sum()))
        self.lightened = 0.0
        if Y < need:
            t = (need - Y) / max(1.0, 255 - Y)
            rgbs = np.clip(rgbs + (255 - rgbs.astype(float)) * t, 0, 255).astype(np.uint8)
            self.markers = [tuple(int(round(x + (255 - x) * t)) for x in m) for m in self.markers]
            self.lightened = round(t, 3)
        self.mean_luma = float((luma(rgbs[1:].astype(float)) * self.area[1:]).sum() / max(1.0, self.area[1:].sum()))
        self.rgb = rgbs

    # ---------------- tiện ích ----------------
    def region_map(self, scale: float) -> np.ndarray:
        """Bản đồ vùng ở độ phân giải hiển thị (scale px/đơn vị)."""
        w, h = int(round(self.W * scale)), int(round(self.H * scale))
        return cv2.resize(self.filled, (w, h), interpolation=cv2.INTER_NEAREST)

    def line_alpha(self, scale: float) -> np.ndarray:
        w, h = int(round(self.W * scale)), int(round(self.H * scale))
        return cv2.resize(self.alpha, (w, h), interpolation=cv2.INTER_AREA)

    def fingerprint(self) -> str:
        return self.family + ":" + hashlib.sha1(json.dumps(self.params, sort_keys=True, default=str).encode()).hexdigest()[:16]

    def dhash(self) -> str:
        return dhash(self.alpha)

    def spec(self) -> dict:
        return {"family": self.family, "seed": self.seed, "aspect": self.aspect, "palette": getattr(self, "palette_name", ""),
                "regions": self.N, "fingerprint": self.fingerprint(), "dhash": self.dhash()}


def _pairs(f: np.ndarray) -> dict[tuple[int, int], int]:
    out: dict[tuple[int, int], int] = {}
    for a, b in ((f[:, :-1], f[:, 1:]), (f[:-1, :], f[1:, :])):
        m = (a != b) & (a > 0) & (b > 0)
        lo = np.minimum(a[m], b[m]).astype(np.int64)
        hi = np.maximum(a[m], b[m]).astype(np.int64)
        u, c = np.unique(lo * 1_000_000 + hi, return_counts=True)
        for k, n in zip(u.tolist(), c.tolist()):
            key = (k // 1_000_000, k % 1_000_000)
            out[key] = out.get(key, 0) + n
    return out


def dhash(alpha: np.ndarray, size: int = 16) -> str:
    """dHash 256 bit của ảnh nét (làm mờ trước để chịu rung)."""
    a = cv2.resize(alpha, (256, int(256 * alpha.shape[0] / alpha.shape[1])), interpolation=cv2.INTER_AREA)
    a = cv2.GaussianBlur(a.astype(np.float32), (0, 0), 3)
    s = cv2.resize(a, (size + 1, size), interpolation=cv2.INTER_AREA)
    bits = (s[:, 1:] > s[:, :-1]).ravel()
    return "".join("1" if b else "0" for b in bits)


def hamming(a: str, b: str) -> int:
    return sum(x != y for x, y in zip(a, b)) + abs(len(a) - len(b))
