"""REMAKE = DỊCH CHUYỂN THỂ (titi/adapt, docs/ADAPT.md). File này chỉ còn lớp mỏng cho lệnh/ mã cũ gọi `remake(...)`.

Remake cũ (R1 5 dòng → 20 dòng → nhịp, R2 viết theo nhịp, R3 chấm 12 tiêu chí) đã bỏ 11/2026: kịch bản giờ là bản dịch ĐỦ
nội dung nguồn, đổi bối cảnh Việt, rồi nâng kịch tính có kiểm (cổng G0 → G1 → G2).
"""
from __future__ import annotations

from .config import Config
from .project import Story


def remake(cfg: Config, st: Story, *, from_step: str = "auto", upto: str = "G2", scope=None) -> dict:
    """→ verdict của titi.adapt. `from_step` (remake cũ) bị bỏ qua; "bible"/"write" = làm lại từ G0/G1."""
    from . import adapt
    force = {"bible": "G0", "write": "G1", "qa": "G2"}.get(from_step)
    return adapt.run(cfg, st, upto=upto, practice=st.practice, scope=scope, force_stage=force)
