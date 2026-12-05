"""Hằng số mặc định của bộ ghép trang (compose). Chủ kênh có thể chuyển các khoá này sang config/art.yaml → `compose:`
(code đọc qua `knob(name)`: ưu tiên A["compose"][name] nếu có, không thì lấy ở đây).
"""
from __future__ import annotations

DEFAULTS = {
    "margin": 45,                 # lề trang (đơn vị trang, rộng 1000)
    "min_width_markers": 1.5,     # mỗi vùng: đường kính hình tròn nội tiếp lớn nhất ≥ 1.5 × bề ngang bút dạ (đổi sang đơn vị trang)
    "target_regions": [80, 215],  # khoảng số vùng nhắm tới (trong [min_regions, max_regions] của pages)
    "attempts": 7,                # số lần thử lại (xác định theo seed) khi trang có vùng mảnh hoặc lệch số vùng
    "verify_page": True,          # kiểm lại trang ứng viên bằng page.Page (chậm hơn ~0.3 s/lần, chắc hơn)
    "weight": 0.35,               # trọng số mỗi chủ thể khi chọn trang (5 họ gốc trọng số 1.0)
    "subject_fill": [0.80, 0.96],  # chủ thể chiếm bao nhiêu phần hộp đặt
    "frames": {"round": 0.32, "soft": 0.24, "arch": 0.16, "oval": 0.14, "octagon": 0.14},   # khung trang (arch chỉ ở trang dọc)
}


def knob(name: str, A: dict | None = None):
    if A is not None:
        c = A.get("compose") or {}
        if name in c:
            return c[name]
    return DEFAULTS[name]
