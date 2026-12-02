"""Cổng G0 → G1 → G2 (docs/ADAPT.md §Cổng). Pass/fail do CODE quyết từ các phát hiện; verdict gắn mã băm bản đang xét.

adapt/verdict.json:
  {"stage": "G0|G1|G2", "pass": bool, "script_sha": sha1(file bản đang xét), "artifact": "adapt/localization.json|
   adapt/script_faithful.txt|script.txt", "practice": bool, "at": ISO, "failures": [...], "needs_review": [...],
   "inputs": {...}, "counts": {...}}
Sửa bản đang xét (vd sửa tay script.txt) → mã băm lệch → verdict cũ hết hiệu lực, mọi bước sau từ chối chạy.
"""
from __future__ import annotations

from datetime import datetime

from ..util import read_json, write_json
from .common import STAGES, acfg, file_sha, stage_ge

ARTIFACT = {"G0": ("adapt", "localization.json"), "G2": ("script.txt",)}


def fail_sev() -> set[str]:
    return set((acfg().get("gate") or {}).get("fail_severities") or ["S1", "chặn"])


def blocking(failures: list[dict]) -> list[dict]:
    fs = fail_sev()
    return [f for f in failures if f.get("severity") in fs]


def write_verdict(st, stage: str, failures: list[dict], needs_review: list[dict], *, practice: bool, inputs: dict | None = None,
                  counts: dict | None = None, practice_pass: bool = False) -> dict:
    """practice_pass: BÀI TẬP còn lỗi chặn sau các vòng sửa tại chỗ → "đạt có cảnh báo (practice)": pass = True, lỗi chặn ghi ở
    practice_warn (REVIEW.md), luồng đi tiếp ra video. Truyện thật không bao giờ dùng."""
    path = st.p(*ARTIFACT[stage])
    b = blocking(failures)
    warn = bool(practice and practice_pass and b)
    v = {"stage": stage, "pass": not b or warn, "script_sha": file_sha(path), "artifact": "/".join(ARTIFACT[stage]),
         "practice_warn": [f"{f.get('where') or ''}:{f.get('line') or 0} · {f.get('msg')}" for f in b] if warn else [],
         "note": "đạt có cảnh báo (practice)" if warn else "",
         "practice": bool(practice), "at": datetime.now().isoformat(timespec="seconds"), "failures": failures,
         "needs_review": needs_review, "inputs": inputs or {}, "counts": counts or {}}
    write_json(st.p("adapt", "verdict.json"), v)
    if stage == "G2":          # chạy lại G0 ghi đè verdict.json → giữ bản G2 riêng để biết đã có kịch bản (sửa tại chỗ, không sinh lại)
        write_json(st.p("adapt", "verdict_g2.json"), v)
    hist = read_json(st.p("adapt", "verdict_history.json"), default=[]) or []
    hist.append({k: v[k] for k in ("stage", "pass", "script_sha", "at")} | {"blocking": len(b), "note": v["note"]})
    write_json(st.p("adapt", "verdict_history.json"), hist[-50:])
    return v


def last_g2(st) -> dict:
    """Verdict G2 gần nhất (kể cả khi G0 vừa chạy lại và ghi đè verdict.json)."""
    v = read_json(st.p("adapt", "verdict.json"), default={}) or {}
    return v if v.get("stage") == "G2" else (read_json(st.p("adapt", "verdict_g2.json"), default={}) or {})


def verdict(st) -> dict:
    v = read_json(st.p("adapt", "verdict.json"), default={}) or {}
    if not v:
        return {}
    stg = v.get("stage")
    cur = stg in ARTIFACT and v.get("script_sha") == file_sha(st.p(*ARTIFACT[stg]))
    return {**v, "current": bool(cur)}


def ok(st, need: str = "G2") -> tuple[bool, str]:
    v = verdict(st)
    if not v:
        return False, "chưa có verdict chuyển thể (adapt/verdict.json) — chạy `titi remake`"
    if not stage_ge(v.get("stage"), need):
        return False, f"chuyển thể mới tới {v.get('stage')}, cần {need} — chạy `titi remake`"
    if not v.get("current"):
        return False, f"{v.get('artifact')} đã đổi sau verdict {v.get('stage')} (mã băm không khớp) — chạy lại `titi remake`"
    if not v.get("pass"):
        b = blocking(v.get("failures") or [])
        return False, f"verdict {v['stage']} CHƯA ĐẠT ({len(b)} lỗi chặn): " + "; ".join(str(f.get("msg"))[:100] for f in b[:3])
    return True, ""


_ = STAGES
