"""Sổ đăng ký bố cục trang (registry): mọi "họ"/bố cục trang tô màu cắm vào đây; bộ chọn trang, vân tay, sổ chống trùng
chỉ làm việc qua tên trong registry.

    from titi.art.registry import register
    register("ten_bo_cuc", builder, weight=1.0, kind="compose", group="ten_nhom")

builder(rng: random.Random, W: int, H: int, detail: int) -> titi.art.page.Sketch
  - W = 1000, H = 1000 (vuông) hoặc 1250 (4:5); đơn vị trang. detail 0..2: tăng chi tiết khi trang thiếu vùng.
  - Sketch.add(poly, group=..., hint=hue|None, lw=..., details=[polyline...]) theo thứ tự hoạ sĩ; Sketch.strokes cho nét không vùng.
  - Sketch.params: dict JSON được, đủ phân biệt trang (vân tay = tên + băm params).
  - Chỉ dùng rng được truyền vào (xác định theo seed). Không vẽ người/tay.
weight: trọng số khi chọn ngẫu nhiên. kind: "family" (5 họ gốc) | "compose" | … . group: luật "không trùng nhóm với 3 trang
gần nhất" so theo group (mặc định = tên).
Registry tự nạp titi.art.families (5 họ gốc) và titi.art.compose nếu gói đó tồn tại (gói compose tự gọi register khi import).
"""
from __future__ import annotations

import importlib
import importlib.util
import random
from dataclasses import dataclass, field
from typing import Callable


@dataclass
class Entry:
    name: str
    builder: Callable
    weight: float = 1.0
    kind: str = "family"
    group: str = ""
    tags: tuple = field(default_factory=tuple)


_REG: dict[str, Entry] = {}
_LOADED = False


def register(name: str, builder: Callable, *, weight: float = 1.0, kind: str = "family", group: str | None = None, tags=()) -> Callable:
    """Đăng ký (hoặc thay) một bố cục. Trả lại builder để dùng như decorator-helper."""
    _REG[name] = Entry(name, builder, float(weight), kind, group or name, tuple(tags))
    return builder


def unregister(name: str) -> None:
    _REG.pop(name, None)


def _load() -> None:
    global _LOADED
    if _LOADED:
        return
    _LOADED = True
    importlib.import_module("titi.art.families")
    if importlib.util.find_spec("titi.art.compose") is not None:
        importlib.import_module("titi.art.compose")    # lỗi bên trong gói compose thì báo ra, không nuốt


def get(name: str) -> Entry:
    _load()
    if name not in _REG:
        raise KeyError(f"bố cục lạ '{name}' — có: {', '.join(sorted(_REG))}")
    return _REG[name]


def names(kind: str | None = None) -> list[str]:
    _load()
    return [n for n, e in _REG.items() if kind is None or e.kind == kind]


def entries() -> dict[str, Entry]:
    _load()
    return dict(_REG)


def group_of(name: str) -> str:
    _load()
    e = _REG.get(name)
    return e.group if e else name


def enabled(A: dict) -> list[str]:
    """Tên được phép theo config/art.yaml: pages.families = "all" | [tên…]; pages.disabled = [tên…]."""
    _load()
    P = A.get("pages", {})
    allow = P.get("families", "all")
    ns = list(_REG) if allow in (None, "all") else [n for n in allow if n in _REG]
    return [n for n in ns if n not in set(P.get("disabled") or [])]


def pick(rng: random.Random, A: dict, *, exclude_groups=()) -> str:
    """Chọn theo trọng số (registry × pages.weights trong config), bỏ nhóm bị loại; không còn gì thì bỏ điều kiện loại."""
    W = (A.get("pages", {}) or {}).get("weights") or {}
    ns = enabled(A)
    cand = [n for n in ns if _REG[n].group not in set(exclude_groups)] or ns
    ws = [max(0.0, _REG[n].weight * float(W.get(n, 1.0))) for n in cand]
    if sum(ws) <= 0:
        ws = [1.0] * len(cand)
    return rng.choices(cand, weights=ws)[0]
