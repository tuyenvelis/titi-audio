"""CỔNG G2 + SỬA TẠI CHỖ (chủ kênh 02/12/2026 sau p002 — "trượt G2 không sinh lại truyện").

- Kiểm G2 = kiểm code trên bản còn ⟦n⟧ (adapt/script_marked.txt: phủ dòng, câu trùng, tiền) + kiểm code cuối trên script.txt
  (review.final_checks: lint, dấu vết Trung, tên lạ, chữ số, tiền, ba kiểm Việt hóa…) + lỗi model còn lại mang theo (lượt kiểm,
  đọc toàn truyện).
- Trượt (còn lỗi chặn) → SỬA TẠI CHỖ trên script.txt hiện có: chỉ các câu có trong danh sách lỗi chặn (translate.fix_lines: sửa theo
  câu, giữ tag / người nói; câu sửa sinh lỗi chặn mới thì giữ câu cũ), đồng bộ sang script_marked.txt (giữ ⟦n⟧), kiểm lại. Tối đa
  `gate.fix_rounds` vòng (2). KHÔNG chạy lại dịch / viết lại cảnh / đọc toàn truyện / lời bình / bước 7 chỉ vì trượt cổng.
- Sau các vòng còn lỗi: truyện thật → verdict CHƯA ĐẠT (dừng, danh sách lỗi: dòng, câu, lý do cho chủ kênh quyết); bài tập
  (--practice) → verdict "đạt có cảnh báo (practice)" (lỗi ghi vào verdict.practice_warn → REVIEW.md), luồng đi tiếp ra video.
"""
from __future__ import annotations

from ..util import log, write_text
from . import gates
from .common import Ctx, acfg
from .translate import MARK, code_checks, fix_lines, parse_lines

MARKED_CHECKS = ("phủ_dòng", "câu_trùng", "tiền", "tỉ_lệ")


def _plain(l: str) -> str:
    return MARK.sub("", l).rstrip()


def failures(ctx: Ctx, loc: dict, bible: dict, marked: list[str], script: list[str], whole: dict, merged: dict,
             carried: list[dict], partial: bool) -> list[dict]:
    from .review import final_checks
    C = code_checks(ctx, loc, bible, whole, parse_lines(marked, merged))[0]
    FC = final_checks(ctx, "\n".join(script) + "\n", loc, bible, partial)
    return ([{**f, "where": "adapt/script_marked.txt"} for f in C if f["check"] in MARKED_CHECKS]
            + [{**f, "where": "script.txt"} for f in FC] + [dict(f) for f in carried])


def _index(script: list[str]) -> dict[str, list[int]]:
    ix: dict[str, list[int]] = {}
    for j, l in enumerate(script, 1):
        ix.setdefault(l, []).append(j)
    return ix


def _marked_to_script(marked: list[str], script: list[str]) -> dict[int, int]:
    """id dòng script_marked → id dòng script.txt (cùng chữ, theo thứ tự)."""
    ix, used, out, last = _index(script), set(), {}, 0
    for k, l in enumerate(marked, 1):
        c = [j for j in ix.get(_plain(l), []) if j not in used]
        j = next((j for j in c if j > last), c[0] if c else None)
        if j:
            out[k] = j
            used.add(j)
            last = j
    return out


def fix_round(ctx: Ctx, loc: dict, bible: dict, sents: list[dict], keys: dict, marked: list[str], script: list[str],
              F: list[dict], partial: bool, step: str) -> tuple[list[str], list[str], list[int], dict[int, int]]:
    """Một vòng sửa theo câu các lỗi chặn. → (marked mới, script mới, id script đã sửa, ánh xạ id marked cũ → mới)."""
    from .review import final_checks
    m2s = _marked_to_script(marked, script)
    s2m = {j: k for k, j in m2s.items()}
    items = []
    for f in gates.blocking(F):
        ln = int(f.get("line") or 0)
        if not ln:
            continue
        j = ln if f.get("where") == "script.txt" else m2s.get(ln)
        if j and 1 <= j <= len(script):
            items.append({**f, "line": j})
    ident = {k: k for k in range(1, len(marked) + 1)}
    if not items:
        return marked, script, [], ident
    tagged = [l + (" " + MARK.search(marked[s2m[j] - 1])[0].strip() if j in s2m and MARK.search(marked[s2m[j] - 1]) else "")
              for j, l in enumerate(script, 1)]

    def block(ls):
        return gates.blocking(final_checks(ctx, "\n".join(_plain(x) for x in ls) + "\n", loc, bible, partial))
    fx = fix_lines(ctx, loc, sents, tagged, items, keys, step, recheck=block)
    if not fx["applied"]:
        return marked, script, [], ident
    new_script = [_plain(l) for l in fx["lines"]]
    where = fx["where"] or {}
    new_marked, mp = list(marked), dict(ident)
    for j in sorted(fx["ids"], key=lambda j: -s2m.get(j, 0)):        # đồng bộ sang script_marked (giữ ⟦n⟧ của câu cũ)
        k = s2m.get(j)
        if not k:
            continue
        mk = MARK.search(marked[k - 1])
        rep = [_plain(fx["lines"][x - 1]) + (f" {mk[0].strip()}" if mk else "") for x in where.get(j, [])]
        new_marked[k - 1:k] = rep
        d = len(rep) - 1
        if d:
            mp = {a: (b + d if a > k else b) for a, b in mp.items()}
    return new_marked, new_script, list(fx["ids"]), mp


def gate(ctx: Ctx, loc: dict, bible: dict, sents: list[dict], keys: dict, marked: list[str], script: list[str], whole: dict,
         merged: dict, carried: list[dict], partial: bool, inputs: dict, counts: dict) -> dict:
    """Kiểm G2 → sửa tại chỗ ≤ gate.fix_rounds vòng → verdict. Ghi script.txt + adapt/script_marked.txt khi có sửa."""
    rounds = int((acfg().get("gate") or {}).get("fix_rounds", 2))
    from .translate import fix_scene_codes                # [SCENE] lạ → mã bảng G0 (cả đường kiểm lại kịch bản đã có)
    script, sc_fixed = fix_scene_codes(script, loc.get("scene_codes") or {}, ctx.cfg.scene_codes)
    if sc_fixed:
        marked = fix_scene_codes(marked, loc.get("scene_codes") or {}, ctx.cfg.scene_codes)[0]
        write_text(ctx.p("script_marked.txt"), "\n".join(marked) + "\n")
        for i, old, new in sc_fixed:
            log(f"  ⚠ dòng {i}: mã cảnh lạ [SCENE:{old}] → [SCENE:{new}] (mã của cảnh trong bảng Việt hóa)")
    F = failures(ctx, loc, bible, marked, script, whole, merged, carried, partial)
    hist = []
    for r in range(1, rounds + 1):
        b = gates.blocking(F)
        if not b:
            break
        marked, script, ids, mp = fix_round(ctx, loc, bible, sents, keys, marked, script, F, partial, f"g2fix r{r}")
        carried = [{**f, "line": mp.get(int(f["line"]), f["line"])} if f.get("line") else f for f in carried]
        if ids:
            write_text(ctx.st.p("script.txt"), "\n".join(script) + "\n")
            write_text(ctx.p("script_marked.txt"), "\n".join(marked) + "\n")
        F = failures(ctx, loc, bible, marked, script, whole, merged, carried, partial)
        hist.append({"round": r, "blocking_before": len(b), "fixed_lines": ids, "blocking_after": len(gates.blocking(F))})
        log(f"  G2 sửa tại chỗ vòng {r}: lỗi chặn {len(b)} → {len(gates.blocking(F))} (sửa {len(ids)} câu)")
        if not ids:
            break
    write_text(ctx.st.p("script.txt"), "\n".join(script) + "\n")
    b = gates.blocking(F)
    allow = False      # chủ kênh 05/12/2026 "làm như bản thương mại": bài tập còn lỗi chặn cũng DỪNG như truyện thật (bỏ "đạt có cảnh báo")
    if b and ctx.practice:
        log(f"  ✘ bài tập: còn {len(b)} lỗi chặn sau {len(hist)} vòng sửa — DỪNG như truyện thật (sửa gốc rồi `titi remake` lại)")
    return gates.write_verdict(ctx.st, "G2", F, loc.get("needs_review") or [], practice=ctx.practice, inputs=inputs,
                               counts={**counts, "fix_rounds": hist}, practice_pass=allow)


def lines_report(F: list[dict], script: list[str]) -> list[str]:
    """Danh sách lỗi chặn cho chủ kênh: dòng, câu, lý do."""
    out = []
    for f in gates.blocking(F):
        ln = int(f.get("line") or 0)
        q = script[ln - 1][:90] if f.get("where") == "script.txt" and 1 <= ln <= len(script) else (f.get("quote") or "")
        out.append(f"{f.get('where') or ''}:{ln} · {q} · {f.get('msg')}")
    return out
