"""Bí danh tương thích: sổ trạng thái/quyết toán cũ đã cất vào legacy/titi_adapt/ledger.py (luồng remake rút gọn 12/2026).
titi/hooks.py còn import `ent_keys`, `vn_ids` từ đây — hai hàm thuần nay ở titi/adapt/common.py."""
from .common import ent_keys, vn_ids, zh_amount  # noqa: F401

__all__ = ["ent_keys", "vn_ids", "zh_amount"]
