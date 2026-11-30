"""Cổng NỘI DUNG cho mọi bước sau G2: chỉ chạy khi verdict chuyển thể (titi/adapt) của ĐÚNG bản script.txt hiện tại đạt.

THE gate = `titi.adapt.gates.ok(st, "G2")` (đạt + stage ≥ G2 + script_sha == sha1(script.txt)). Chưa có titi.adapt (đang xây)
thì đọc thẳng stories/<id>/adapt/verdict.json với cùng luật. `adapt.require_verdict: false` (pipeline.yaml) chỉ để chạy thử
nội bộ — mặc định BẬT.
"""
from __future__ import annotations

import hashlib

from .config import Config
from .project import Story
from .util import TitiError, read_json

STAGES = ["G0", "G1", "G2"]


def _sha1_file(p) -> str:
    return hashlib.sha1(p.read_bytes()).hexdigest() if p.exists() else ""


def status(st: Story, need: str = "G2") -> dict:
    """{ok, reason, verdict, current, stage, pass} — đọc verdict, so mã băm kịch bản."""
    v: dict = {}
    try:
        from .adapt import gates as AG   # type: ignore
        v = dict(AG.verdict(st) or {})
        ok, reason = AG.ok(st, need=need)
        current = bool(v.get("current", ok or v.get("script_sha") == _sha1_file(st.p("script.txt"))))
        return {"ok": bool(ok), "reason": reason or "", "verdict": v, "current": current, "stage": v.get("stage"), "pass": bool(v.get("pass"))}
    except ImportError:
        pass
    v = read_json(st.p("adapt", "verdict.json"), default={}) or {}
    if not v:
        return {"ok": False, "reason": "chưa có verdict chuyển thể (adapt/verdict.json) — chạy `titi remake`", "verdict": {},
                "current": False, "stage": None, "pass": False}
    current = v.get("script_sha") == _sha1_file(st.p("script.txt"))
    stage_ok = v.get("stage") in STAGES and STAGES.index(v["stage"]) >= STAGES.index(need)
    ok = bool(v.get("pass")) and stage_ok and current
    if ok:
        reason = ""
    elif not current:
        reason = "script.txt đã đổi sau verdict (mã băm không khớp) — chạy lại `titi remake`"
    elif not stage_ok:
        reason = f"verdict mới tới {v.get('stage')}, cần {need}"
    else:
        reason = f"verdict {v.get('stage')} CHƯA ĐẠT: " + "; ".join(f.get("msg", "") for f in (v.get("failures") or [])[:3])
    return {"ok": ok, "reason": reason, "verdict": v, "current": current, "stage": v.get("stage"), "pass": bool(v.get("pass"))}


def enforced(cfg: Config) -> bool:
    return bool((cfg.pipeline.get("adapt") or {}).get("require_verdict", True))


def require(cfg: Config, st: Story, step: str) -> None:
    """Chặn bước `step` (sau G2) nếu nội dung chưa đạt cho bản kịch bản hiện tại."""
    if not enforced(cfg):
        return
    s = status(st)
    if not s["ok"]:
        raise TitiError(f"Bước '{step}' bị chặn: nội dung chưa qua G2 cho bản script.txt hiện tại — {s['reason']}")


def review_line(st: Story) -> str:
    """Dòng "Nội dung" của REVIEW.md / qa: verdict G2 + mã băm khớp/không khớp."""
    s = status(st)
    v = s["verdict"]
    match = "khớp" if s["current"] else "không khớp"
    if not v:
        return f"Nội dung (verdict G2, mã băm {match}): CHƯA CÓ verdict — {s['reason']}"
    head = "ĐẠT" if s["ok"] else "CHƯA ĐẠT"
    tail = f" — {s['reason']}" if s["reason"] else ""
    nr = len(v.get("needs_review") or [])
    return f"Nội dung (verdict {v.get('stage', '?')}, mã băm {match}): {head}{tail}" + (f" · {nr} mục cần người xem" if nr else "")
