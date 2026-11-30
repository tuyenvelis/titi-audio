"""Danh mục chủ thể / viền / nền / hoạ tiết rắc. Mỗi mục đăng ký bằng decorator; composer chọn theo rng (xác định theo seed).

Chủ thể: fn(P: kit.Pen, rng, v: int) -> dict tham số (v = biến thể 0..variants-1). Vẽ trong toạ độ thiết kế ~100 đơn vị
(y hướng xuống). Mọi vùng kín nên dày ≥ 7 đơn vị thiết kế; chi tiết mảnh hơn → P.line()/P.dot(). Không vẽ người/tay.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable


@dataclass
class Subj:
    name: str
    fn: Callable
    variants: int
    group: str
    tags: tuple = ()
    stand: bool = True                  # đứng trên mặt đất/bàn (cho phép nền "ground")
    prefer: dict = field(default_factory=dict)   # {"bg": [...], "scatter": [...], "border": [...]} ưu tiên ×3
    avoid: dict = field(default_factory=dict)    # {"bg": [...], ...} không dùng
    weight: float = 1.0


@dataclass
class Style:
    name: str
    fn: Callable
    weight: float = 1.0
    kind: str = ""                      # nền: "partition" | "field" | "ground" | "plain"
    bw: tuple = (2.3, 2.8)              # viền: bề rộng dải theo u


SUBJECTS: dict[str, Subj] = {}
BORDERS: dict[str, Style] = {}
BGS: dict[str, Style] = {}
SCATTERS: dict[str, Style] = {}


def subject(name: str, variants: int = 3, *, group: str | None = None, tags=(), stand: bool = True, prefer=None, avoid=None,
            weight: float = 1.0):
    def deco(fn):
        if name in SUBJECTS:
            raise ValueError(f"chủ thể trùng tên: {name}")
        SUBJECTS[name] = Subj(name, fn, int(variants), group or name, tuple(tags), stand, dict(prefer or {}), dict(avoid or {}), weight)
        return fn
    return deco


def border(name: str, *, bw=(2.3, 2.8), weight: float = 1.0):
    def deco(fn):
        BORDERS[name] = Style(name, fn, weight, "border", tuple(bw))
        return fn
    return deco


def background(name: str, *, kind: str = "partition", weight: float = 1.0):
    def deco(fn):
        BGS[name] = Style(name, fn, weight, kind)
        return fn
    return deco


def scatter(name: str, *, weight: float = 1.0):
    def deco(fn):
        SCATTERS[name] = Style(name, fn, weight, "scatter")
        return fn
    return deco
