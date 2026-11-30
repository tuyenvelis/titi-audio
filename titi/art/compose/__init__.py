"""Bộ ghép trang tô màu: trang = [khung + viền] × [chủ thể] × [nền] × [hoạ tiết rắc], vẽ bằng code, tham số theo seed.

Mỗi chủ thể đăng ký vào titi.art.registry thành một bố cục kind="compose", group = nhóm chủ thể (luật "không trùng nhóm với
N trang gần nhất" của ledger → không lặp chủ thể). Vân tay = tên + băm params (chủ thể, biến thể, viền, nền, hoạ tiết…).

- kit.py         hình cơ bản, Pen (toạ độ thiết kế), Comp (lớp), BandPath, kiểm tra vùng mảnh + tự sửa
- composer.py    ghép trang, thử lại theo seed tới khi không còn vùng mảnh và số vùng trong khoảng nhắm
- borders.py / backgrounds.py / scatters.py   viền / nền / hoạ tiết rắc
- subjects_*.py  thư viện chủ thể (con vật, đồ vật, nơi chốn, cây cỏ, bầu trời)
- defaults.py    hằng số (có thể chuyển vào config/art.yaml → compose:)
- preview.py     `python -m titi.art.compose.preview` → lưới trang đã tô (.cache/art_preview/compose_grid.jpg)
"""
from __future__ import annotations

from . import backgrounds, borders, scatters  # noqa: F401  (đăng ký kiểu)
from . import subjects_animals  # noqa: F401
from .catalog import BGS, BORDERS, SCATTERS, SUBJECTS
from .composer import builder_for
from .defaults import DEFAULTS

for _m in ("subjects_objects", "subjects_places", "subjects_nature"):
    try:
        __import__(f"{__name__}.{_m}")
    except ModuleNotFoundError as e:       # mô-đun chưa có thì bỏ qua; lỗi khác trong mô-đun thì báo ra
        if e.name != f"{__name__}.{_m}":
            raise


def _register() -> None:
    from ..registry import register
    for name, sj in SUBJECTS.items():
        register(name, builder_for(name), weight=float(DEFAULTS["weight"]) * sj.weight, kind="compose", group=sj.group,
                 tags=sj.tags)


_register()

__all__ = ["SUBJECTS", "BORDERS", "BGS", "SCATTERS", "builder_for"]
