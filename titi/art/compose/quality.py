"""Đo chất lượng một trang đã raster (page.Page): bề rộng nhỏ nhất của các vùng (đường kính hình tròn nội tiếp lớn nhất)."""
from __future__ import annotations

import cv2
import numpy as np
from scipy import ndimage


def region_widths(pg) -> np.ndarray:
    """Mảng [N+1]: bề rộng (đơn vị trang) của mỗi vùng trên bản đồ vùng 1 px/đơn vị (nét đã chia cho vùng gần nhất)."""
    f = pg.filled
    edge = np.zeros(f.shape, bool)
    d = f[:, 1:] != f[:, :-1]
    edge[:, 1:] |= d
    edge[:, :-1] |= d
    d = f[1:, :] != f[:-1, :]
    edge[1:, :] |= d
    edge[:-1, :] |= d
    inner = ((f > 0) & ~edge).astype(np.uint8)
    dt = cv2.distanceTransform(np.pad(inner, 1), cv2.DIST_L2, 3)[1:-1, 1:-1]
    mx = ndimage.maximum(dt, f, np.arange(1, pg.N + 1))
    return np.r_[0.0, 2 * np.asarray(mx, float) + 1.0]


def thin_regions(pg, u: float) -> list[tuple[int, float]]:
    w = region_widths(pg)
    return [(int(r), float(w[r])) for r in range(1, pg.N + 1) if w[r] < u]
