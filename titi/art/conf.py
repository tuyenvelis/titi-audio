"""Đọc config/art.yaml (+ config/art.local.yaml nếu có, không commit)."""
from __future__ import annotations

import copy
from functools import lru_cache
from pathlib import Path

from ..util import ROOT, read_yaml

FONTS = Path(__file__).resolve().parent / "fonts"


def _merge(a: dict, b: dict) -> dict:
    for k, v in (b or {}).items():
        if isinstance(v, dict) and isinstance(a.get(k), dict):
            _merge(a[k], v)
        else:
            a[k] = v
    return a


@lru_cache(maxsize=1)
def _load() -> dict:
    d = read_yaml(ROOT / "config" / "art.yaml")
    loc = ROOT / "config" / "art.local.yaml"
    if loc.exists():
        _merge(d, read_yaml(loc))
    return d


def settings(override: dict | None = None) -> dict:
    """Bản sao cấu hình (an toàn để sửa trong test)."""
    d = copy.deepcopy(_load())
    return _merge(d, override or {})


def palette_rgb(A: dict, name: str) -> list[tuple[int, int, int]]:
    return [hex_rgb(h) for h in A["palettes"][name]]


def hex_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def watermark_settings() -> dict:
    """Thiết lập chữ trôi chống reup: lấy từ pipeline.yaml (visual.watermark) qua titi/watermark.py; lỗi cấu hình → mặc định."""
    from .. import watermark as WM
    try:
        from ..config import load
        return WM.settings(load())
    except Exception:  # noqa: BLE001 — test/standalone không có đủ config
        d = copy.deepcopy(WM.DEFAULT)
        return d
