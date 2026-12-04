"""KIỂM CODE CUỐN CHIẾU (chủ kênh 02/12/2026 sau p001/p002) — ngay sau khi viết xong MỘT CẢNH (hai bước) / MỘT LƯỢT (luồng cũ),
TRƯỚC khi cập nhật "truyện đến đây" và viết phần sau, để lỗi ở cảnh đầu không lan sang các cảnh sau.

Kiểm code cục bộ, không gọi model: chữ Hán / dấu vết Trung, tên ngoài bảng, chữ số, tiền ngoài bảng, độ dài câu (lint câu_dài) +
ba kiểm Việt hóa (`viet.py`: họ, đơn vị tiền, cụm thời cổ). Có lỗi → sửa theo câu đúng các câu lỗi của cảnh đó (`fix_lines`,
một vòng), kiểm lại. Vẫn lỗi → ghi `adapt/scene_checks.json` (báo cáo), đi tiếp, không dừng. Lượt kiểm bằng model giữ nguyên.
"""
from __future__ import annotations

from ..util import log
from . import hard
from .common import SPEECH, Ctx
from .translate import MARK, fix_lines
from .viet import script_issues


def long_lines(ctx: Ctx, bible: dict, lines: list[str]) -> list[dict]:
    """Câu quá dài (lint câu_dài) → S3 kèm cách sửa (id = số dòng, 1-based)."""
    text = "\n".join(MARK.sub("", l).rstrip() for l in lines) + "\n"
    return [{**f, "severity": "S3", "fix": "tách thành hai câu ngắn, giữ đủ ý và người nói"}
            for f in hard.lint_issues(ctx.cfg, text, bible, {"câu_dài"})]


def findings(ctx: Ctx, loc: dict, bible: dict, lines: list[str]) -> list[dict]:
    """Lỗi code cục bộ của một cảnh (id = số dòng trong cảnh, 1-based)."""
    sp = [(i, l) for i, l in enumerate(lines, 1) if l.startswith(SPEECH)]
    F = hard.han_traces(sp) + hard.cn_traces(sp) + hard.strange_names(sp, loc) + hard.digits(sp) + hard.money_in_table(sp, loc)
    return F + script_issues(sp, loc) + long_lines(ctx, bible, lines)


def scan(ctx: Ctx, loc: dict, bible: dict, lines: list[str], step: str) -> dict:
    """Hai bước: kiểm code một cảnh, KHÔNG sửa (lỗi sửa chung ở lượt kiểm nhóm) → bản ghi báo cáo adapt/scene_checks.json."""
    F = _sev(findings(ctx, loc, bible, lines))
    return {"step": step, "before": len(F), "after": len(F), "fixed": [], "left": [f"{f['check']}: {f['msg']}" for f in F][:40]}


def _sev(F: list[dict]) -> list[dict]:
    return [f for f in F if f.get("severity") in ("chặn", "S1", "S2", "S3")]


def check_fix(ctx: Ctx, loc: dict, bible: dict, sents: list[dict], lines: list[str], keys: dict, step: str) -> tuple[list[str], dict]:
    """→ (dòng sau sửa, bản ghi {step, before, after, fixed, left})."""
    F0 = _sev(findings(ctx, loc, bible, lines))
    rec = {"step": step, "before": len(F0), "after": len(F0), "fixed": [], "left": []}
    if not F0:
        return lines, rec

    def block(ls):
        return [f for f in findings(ctx, loc, bible, ls) if f["severity"] == "chặn"]
    fx = fix_lines(ctx, loc, sents, lines, F0, keys, step, recheck=block)
    out = fx["lines"] if fx["applied"] else lines
    F1 = _sev(findings(ctx, loc, bible, out))
    rec.update({"after": len(F1), "fixed": fx["ids"], "left": [f"{f['check']}: {f['msg']}" for f in F1][:40]})
    log(f"  cuốn chiếu {step}: lỗi code {len(F0)} → {len(F1)}" + (f" (sửa {len(fx['ids'])} câu)" if fx["ids"] else "")
        + ("" if fx["applied"] else f" (không sửa: {fx['reason']})"))
    return out, rec
