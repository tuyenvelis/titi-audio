"""Luồng SÁNG TÁC TỪ CỐT (docs/RULES.md §2.8) — mặc định của `titi go` / `titi remake` (chuyển thể cũ: `--chuyen-the`).

    from titi import write
    write.run(cfg, st, practice=None)   # → verdict (dict); file ở stories/<id>/write/

1 rút cốt (cot.json) → 2 dàn (outline.json, dan.md; tên do code bốc) → 3 kiểm dàn: code (gia phả, xưng hô, tuổi, mốc thời gian, ai biết
gì từ cảnh nào, có mặt, phép tính tiền, dấu dàn so 3 truyện gần nhất, câu trend) + model (logic) → sửa dàn MỘT vòng (outline_check.json)
→ 4 viết theo cảnh bằng cú pháp tag (script.txt) → 5 kiểm kịch bản: lint + cổng hiện có (bỏ kiểm chỉ dành cho chuyển thể) + MỘT lượt
model đọc độc lập (không đưa dàn) → sai câu nào sửa câu đó, một vòng (report.md, verdict.json) → 6 lời bình, câu nhãn, câu nhắc kênh,
AD_BREAK như hiện tại. Pass/fail do code (titi/adapt/gates: verdict G2 gắn mã băm script.txt — mọi bước sau DUYỆT 1 giữ nguyên).
Tệp tương thích cho các bước sau: adapt/localization.json (bảng: tên, cây, xưng hô, tiền), adapt/content_facts.json,
adapt/commentary.json, adapt/report.md, bible.json.
"""
from __future__ import annotations

import json
import shutil
import time

from ..adapt import gates
from ..adapt.common import Ctx, file_sha
from ..util import TitiError, log, read_text, write_json, write_text

__all__ = ["run"]


class WCtx(Ctx):
    """Ctx của luồng sáng tác: thư mục stories/<id>/write/ (cache, sổ lượt gọi), trần lượt gọi `budget.write`."""

    def __init__(self, cfg, st, practice: bool = False):
        super().__init__(cfg, st, practice=practice, group="write")
        self.dir = st.p("write")
        (self.dir / "cache").mkdir(parents=True, exist_ok=True)


def source_text(st) -> str:
    p = st.p("source.txt")
    if not p.exists() or not read_text(p).strip():
        raise TitiError(f"{st.id}: chưa có source.txt — chạy `titi ingest` (hoặc `titi go <link>`)")
    return read_text(p)


def _compat(ctx: WCtx, name: str) -> None:
    src = ctx.p(name)
    if src.exists():
        ctx.st.p("adapt").mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, ctx.st.p("adapt", name))


def run(cfg, st, *, practice: bool | None = None) -> dict:
    from . import check as CK
    from . import outline as OL
    from . import script as SC
    from ..adapt.localize import bible_view, record_used_names
    from ..adapt.review import final_checks
    practice = bool(st.practice) if practice is None else bool(practice)
    ctx = WCtx(cfg, st, practice=practice)
    t0 = time.time()
    log(f"Sáng tác từ cốt (RULES 2.8) · {st.id}{' · BÀI TẬP' if practice else ''}")
    # 1–3 dàn
    O, loc, orep = OL.run_outline(ctx, source_text(st))
    write_json(st.p("adapt", "localization.json"), loc)
    write_json(st.p("bible.json"), bible_view(loc))
    from ..kinship import family_md                 # DUYỆT 1 đọc adapt/localization.md: dàn + cây gia phả
    write_text(st.p("adapt", "localization.md"), read_text(ctx.p("dan.md")) + "\n" + family_md(bible_view(loc), "Gia phả"))
    blocking_outline = OL.outline_blocking(orep)
    log(f"  dàn: {len(O.get('scenes') or [])} cảnh · {len(O.get('persons') or [])} nhân vật · kiểm dàn sau sửa còn "
        f"{len(blocking_outline)} lỗi chặn · {time.time() - t0:.0f}s")
    if blocking_outline:
        v = gates.write_verdict(st, "G0", [{**f, "line": 0} for f in orep["code_after"] + orep["model_after"]], [], practice=practice,
                                inputs={"flow": "sáng_tác", "outline_sha": file_sha(ctx.p("outline.json"))}, counts=_counts(ctx))
        _report(ctx, v, orep, [], {}, {})
        log("G0 (dàn) · CHƯA ĐẠT — không viết khi dàn còn lỗi chặn code hoặc S1 logic (write/outline_check.md); chạy lại "
            "`titi remake` để làm tiếp từ chỗ dở (cache)")
        return v
    # 4 viết
    N = OL.named(O, loc["keys"])
    bible = bible_view(loc)
    body = SC.write_scenes(ctx, N, loc)
    write_text(ctx.p("script_draft.txt"), "\n".join(body) + "\n")
    log(f"  viết xong: {sum(1 for l in body if l.startswith(('[DẪN]', '[NAM', '[NỮ')))} câu lời · {time.time() - t0:.0f}s")
    # 5 kiểm: code + người đọc độc lập → sửa theo câu một vòng

    def recheck(ls):
        return SC.body_checks(ctx, ls, loc, bible)
    code = recheck(body)
    R = SC.read_independent(ctx, body)
    log(f"  kiểm kịch bản: code {sum(1 for f in code if f['severity'] == 'chặn')} lỗi chặn · người đọc độc lập "
        f"{sum(1 for f in R if f['severity'] in ('S1', 'S2', 'S3'))} lỗi ({sum(1 for f in R if f['severity'] == 'S1')} S1)")
    fx = SC.fix_lines(ctx, loc, body, code + R, recheck)
    log(f"  sửa theo câu: {len(fx['ids'])} câu" + (f" · hủy: {fx['reason']}" if fx["reason"] else "")
        + (f" · giữ câu cũ {fx['kept_old']}" if fx["kept_old"] else ""))
    R = SC.resolve(R, fx)
    body = fx["lines"]
    # 6 mở đầu / lời bình / nhãn / AD_BREAK
    from ..adapt.gates import blocking as _blocking
    from ..adapt import hard as _hard

    def lint_block(ls):
        return _blocking(_hard.lint_issues(cfg, "\n".join(ls) + "\n", bible))
    sofar = N.get("logline", "") + "\n" + "\n".join(f"Cảnh {s.get('n')}: {s.get('summary')}" for s in N.get("scenes") or [])
    final, frep, _ = SC.finalize(ctx, loc, body, sofar, lint_block)
    from ..adapt.translate import fix_scene_codes
    final, sc_fixed = fix_scene_codes(final, loc.get("scene_codes") or {}, cfg.scene_codes)
    for i, old, new in sc_fixed:
        log(f"  ⚠ dòng {i}: mã cảnh lạ [SCENE:{old}] → [SCENE:{new}]")
    write_text(st.p("script.txt"), "\n".join(final) + "\n")
    _compat(ctx, "commentary.json")
    # cổng G2: kiểm code trên bản cuối + lỗi người đọc chưa sửa (S1 chặn)
    text = read_text(st.p("script.txt"))
    F = final_checks(ctx, text, loc, bible)
    sp = [(i, l) for i, l in enumerate(text.splitlines(), 1) if l.startswith(("[DẪN]", "[NAM", "[NỮ"))]
    F += CK.trends_in_script(sp, bible, OL.trends(), __import__("datetime").date.today())
    F += [{**f, "id_in": "write/script_draft.txt (sau sửa)"} for f in R if f.get("status") != "đã_sửa" and f["severity"] in ("S1", "S2")]
    v = gates.write_verdict(st, "G2", F, [], practice=practice,
                            inputs={"flow": "sáng_tác", "outline_sha": file_sha(ctx.p("outline.json"))},
                            counts=_counts(ctx, {"fixed_lines": len(fx["ids"]), "open": frep}))
    ctx.write("verdict.json", v)
    from ..adapt import content_facts, seo_draft
    facts = content_facts(ctx, loc, text)
    _compat(ctx, "content_facts.json")
    try:
        seo_draft(ctx, facts, text)
    except Exception as e:  # noqa: BLE001 — SEO nháp lỗi không làm hỏng verdict
        log(f"  ⚠ seo_draft lỗi: {e}")
    _report(ctx, v, orep, R, fx, frep)
    if v["pass"] and not practice:
        record_used_names(loc, st.id)
        OL.record_outline(st.id, O)
        try:
            from ..project import Registry
            Registry(cfg).set(st.index, motifs=loc.get("motifs", []), title_seed=loc.get("logline", ""), flow="sáng_tác")
        except Exception:  # noqa: BLE001
            pass
    st.mark("remake", pass_=bool(v["pass"]), stage="G2", practice=practice, flow="sáng_tác")
    log(f"sáng tác xong · G2 {'ĐẠT' if v['pass'] else 'CHƯA ĐẠT'} · {len(gates.blocking(F))} lỗi chặn · {time.time() - t0:.0f}s")
    return v


def _counts(ctx: WCtx, extra: dict | None = None) -> dict:
    calls = ctx.calls()
    by: dict[str, dict] = {}
    for c in calls:
        k = c["step"].split(" ")[0]
        r = by.setdefault(k, {"calls": 0, "seconds": 0.0})
        r["calls"] += 1
        r["seconds"] = round(r["seconds"] + float(c.get("s") or 0), 1)
    return {"llm_calls": len(calls), "llm_seconds": round(sum(float(c.get("s") or 0) for c in calls), 1), "by_step": by, **(extra or {})}


def _report(ctx: WCtx, v: dict, orep: dict, R: list[dict], fx: dict, frep: dict) -> None:
    """write/report.md (+ bản chép adapt/report.md cho DUYỆT 1)."""
    st = ctx.st
    script = read_text(st.p("script.txt")).splitlines() if st.p("script.txt").exists() else []
    c = _counts(ctx)
    F = v.get("failures") or []
    L = [f"# Báo cáo sáng tác — {st.id}{' (BÀI TẬP)' if ctx.practice else ''}", "",
         f"- Cổng: **{v['stage']} · {'ĐẠT' if v['pass'] else 'CHƯA ĐẠT'}** · mã băm {str(v.get('script_sha'))[:12]}",
         f"- Dàn: write/dan.md · kiểm dàn: write/outline_check.md (code {len(orep.get('code_before') or [])} lỗi → sau sửa "
         f"{len(orep.get('code_after') or [])}; model {len(orep.get('model') or [])} lỗi → sau sửa {len(orep.get('model_after') or [])}; "
         f"{len(orep.get('rounds') or [])} vòng, dựng lại: {', '.join(orep.get('rebuilt') or []) or 'không'})"
         + (f" · **{orep['stopped']}**" if orep.get("stopped") else ""),
         f"- Lượt gọi model: **{c['llm_calls']}**, {c['llm_seconds']:.0f} s" + "".join(f" · {k} {r['calls']}" for k, r in sorted(c["by_step"].items())), ""]
    if fx:
        L += [f"- Sửa theo câu (một vòng): {len(fx.get('ids') or [])} câu" + (f" · hủy: {fx['reason']}" if fx.get("reason") else "")
              + (f" · giữ câu cũ {fx['kept_old']}" if fx.get("kept_old") else "")]
    if frep:
        L += [f"- Mở đầu / câu treo / AD_BREAK: {frep.get('ad_breaks', 0)} điểm quảng cáo, câu treo {len(frep.get('cliffs') or [])}, "
              f"làm sắc {len(frep.get('sharpened') or [])} câu, lời bình {frep.get('comment', 0)} câu"
              + (f" · cảnh báo: {'; '.join(frep['warnings'])}" if frep.get("warnings") else "")]
    if R:
        L += ["", f"## Người đọc độc lập: {sum(1 for f in R if f['severity'] in ('S1', 'S2', 'S3'))} lỗi, đã sửa "
              f"{sum(1 for f in R if f.get('status') == 'đã_sửa')}", ""]
        L += [f"- [{f['severity']}] {f['check']} dòng nháp {f['line']}{' ✓ đã sửa' if f.get('status') == 'đã_sửa' else ''}: {f['msg']}"
              + (f" — \"{f['quote'][:80]}\"" if f.get("quote") else "") for f in R if f["severity"] != "S4"]
    L += ["", "## Lỗi còn lại (cổng)", ""]
    by: dict[str, dict] = {}
    for f in F:
        by.setdefault(f.get("severity", "?"), {}).setdefault(f["check"], 0)
        by[f.get("severity", "?")][f["check"]] += 1
    L += [f"- **{s}**: " + ", ".join(f"{k} {n}" for k, n in sorted(by[s].items())) for s in ("chặn", "S1", "S2", "S3", "S4") if s in by] or ["- (không có)"]
    L += ["", "### Chặn + S1 (dòng · câu · lý do)", ""]
    for f in gates.blocking(F)[:80]:
        n = int(f.get("line") or 0)
        q = script[n - 1][:100] if 0 < n <= len(script) and not f.get("id_in") else str(f.get("quote") or "")[:100]
        L.append(f"- [{f['severity']}] {f['check']}{' dòng ' + str(n) if n else ''}{' (' + f['id_in'] + ')' if f.get('id_in') else ''}: {f['msg']}"
                 + (f" — \"{q}\"" if q else ""))
    L += ["", "### Cảnh báo S2", ""] + [f"- {f['check']}{' dòng ' + str(f['line']) if f.get('line') else ''}: {f['msg']}" for f in F
                                       if f.get("severity") == "S2"][:60]
    write_text(ctx.p("report.md"), "\n".join(L) + "\n")
    _compat(ctx, "report.md")


_ = json
