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

ARTIFACT = {"G0": ("adapt", "localization.json"), "G1": ("adapt", "script_faithful.txt"), "G2": ("script.txt",)}


def fail_sev() -> set[str]:
    return set((acfg().get("g2") or {}).get("fail_severities") or ["S1", "S2", "chặn"])


def blocking(failures: list[dict]) -> list[dict]:
    fs = fail_sev()
    return [f for f in failures if f.get("severity") in fs]


def plan_approved(st, loc_sha: str) -> bool:
    a = read_json(st.p("adapt", "plan_approval.json"), default={}) or {}
    return bool(a.get("localization_sha")) and a["localization_sha"] == loc_sha


def approve_plan(st, note: str = "") -> dict:
    """Chủ kênh duyệt các dòng "cần duyệt" của bảng Việt hóa HIỆN TẠI (gắn mã băm). Chỉ gọi từ lệnh có TTY (cli kiểm)."""
    d = {"localization_sha": file_sha(st.p("adapt", "localization.json")), "at": datetime.now().isoformat(timespec="seconds"),
         "note": note}
    write_json(st.p("adapt", "plan_approval.json"), d)
    return d


def write_verdict(st, stage: str, failures: list[dict], needs_review: list[dict], *, practice: bool, inputs: dict | None = None,
                  counts: dict | None = None) -> dict:
    path = st.p(*ARTIFACT[stage])
    v = {"stage": stage, "pass": not blocking(failures), "script_sha": file_sha(path), "artifact": "/".join(ARTIFACT[stage]),
         "practice": bool(practice), "at": datetime.now().isoformat(timespec="seconds"), "failures": failures,
         "needs_review": needs_review, "inputs": inputs or {}, "counts": counts or {}}
    write_json(st.p("adapt", "verdict.json"), v)
    hist = read_json(st.p("adapt", "verdict_history.json"), default=[]) or []
    hist.append({k: v[k] for k in ("stage", "pass", "script_sha", "at")} | {"blocking": len(blocking(failures))})
    write_json(st.p("adapt", "verdict_history.json"), hist[-50:])
    return v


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
