"""Dịch chuyển thể (remake) — docs/ADAPT.md. Luồng rút gọn 12/2026 (~50 lượt gọi model / truyện):

    from titi import adapt
    adapt.run(cfg, st, upto="G2", practice=None, scope=None)   # → verdict (dict), ghi stories/<id>/adapt/verdict.json
    adapt.gates.verdict(st) / adapt.gates.ok(st, need="G2")

1 làm sạch nguồn (cache) + chia cảnh bằng code → 2 bảng Việt hóa (G0) → 3 dịch + viết cho tai nghe theo lượt → 4 kiểm mỗi lượt
(code + MỘT lượt model) → 5 sửa theo câu 1 vòng → 6 đọc toàn truyện + sửa theo câu 1 vòng → 7 mở đầu + câu treo + Shorts →
cổng (G2): kiểm code sạch và không còn S1. Còn S1 vẫn ghi bản nháp script.txt + verdict (danh sách S1 kèm vị trí), không lặp sửa.
"""
from __future__ import annotations

import json
import re
import time

from ..util import TitiError, log, read_json, read_text, write_json, write_text
from . import gates
from .common import Ctx, acfg, file_sha, text_sha, tpl

__all__ = ["run", "gates"]

CODE_CHECKS = ("phủ_dòng", "tỉ_lệ", "lint:", "dấu_vết", "tên_lạ", "từ_ngoại", "chữ_số", "tiền", "câu_trùng", "kết_khẩu_hiệu")


def _counts(ctx: Ctx, extra: dict | None = None) -> dict:
    calls = ctx.calls()
    by: dict[str, dict] = {}
    for c in calls:
        k = c["step"].split(" ")[0]
        r = by.setdefault(k, {"calls": 0, "seconds": 0.0})
        r["calls"] += 1
        r["seconds"] = round(r["seconds"] + float(c.get("s") or 0), 1)
    return {"llm_calls": len(calls), "llm_seconds": round(sum(float(c.get("s") or 0) for c in calls), 1), "by_step": by, **(extra or {})}


def _step(ctx: Ctx, name: str, t0: float) -> None:
    """Ghi thời gian thật (đồng hồ) của từng bước vào adapt/steps.jsonl (báo cáo)."""
    with open(ctx.p("steps.jsonl"), "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"step": name, "s": round(time.time() - t0, 1), "at": time.strftime("%H:%M:%S"), "t": round(time.time(), 1)},
                            ensure_ascii=False) + "\n")


def _steps(path) -> list[dict]:
    return [json.loads(x) for x in read_text(path).splitlines() if x.strip()] if path.exists() else []


def step_key(name: str) -> str:
    """Khóa so bước giữa hai truyện: phần số đầu ("1", "1a", "3–5", "3c"…) hoặc tên ("seo_draft", "cổng…")."""
    m = re.match(r"^(\d+(?:–\d+)?[a-z]?)\s", name)
    return m[1] if m else name.split(" (")[0].split(" ·")[0]


def timing_table(steps: list[dict], base: list[dict], base_id: str) -> list[str]:
    """Bảng thời gian đồng hồ từng bước (bước con gộp theo khóa: tổng giây, số lần) so với truyện mốc (lần chạy có số giây > 1 gần
    nhất của mỗi khóa)."""
    def agg(rows):
        out: dict[str, list] = {}
        for r in rows:
            k = step_key(r["step"])
            if r.get("sub") and k in out and out[k][2]:
                out[k][0] += float(r["s"])
                out[k][1] += 1
            else:
                out[k] = [float(r["s"]), 1, bool(r.get("sub")), r["step"]]
        return out
    cur = agg(steps)
    old = agg([r for r in base if float(r.get("s") or 0) > 1])
    L = [f"| bước | lần này | {base_id or 'mốc'} |", "|---|---|---|"]
    for k, (sec, n, sub, name) in cur.items():
        b = old.get(k)
        L.append(f"| {name if n == 1 else k + ' (' + str(n) + ' việc, cộng dồn)'} | {sec:.0f} s | {f'{b[0]:.0f} s' if b else '—'} |")
    top = lambda d: sum(v[0] for v in d.values() if not v[2])
    L.append(f"| **tổng bước chính** | **{top(cur):.0f} s** | **{top(old):.0f} s** |")
    return L


def run(cfg, st, *, upto: str = "G2", practice: bool | None = None, scope=None, force_stage: str | None = None) -> dict:
    """Chạy tới cổng `upto` (G0 = bảng Việt hóa; G2 = kịch bản). scope: None | 0..1 (mốc % nguồn). Trả verdict."""
    practice = bool(st.practice) if practice is None else bool(practice)
    ctx = Ctx(cfg, st, practice=practice)
    t0 = time.time()
    if force_stage:
        _reset(ctx, force_stage)
    v = run_g0(ctx)
    if not v["pass"] or upto == "G0":
        return v
    from .clean import load_scenes
    sc = load_scenes(ctx)
    eps = ctx.read("localization.json").get("episodes") or []
    start, end = _scope_range(sc, scope, eps)
    if isinstance(scope, str) and scope.lower().startswith("ep") and len(eps) > 1:   # một tập của nguồn chia nhiều tập
        st.state["episode"] = {"n": int(scope[2:]), "total": len(eps)}
        st.save()
    v = run_script(ctx, end, partial=end < sc[-1]["to"], start_line=start)
    log(f"adapt xong {v['stage']} · {'ĐẠT' if v['pass'] else 'CHƯA ĐẠT'} · {time.time() - t0:.0f}s")
    return v


def _scope_end(scenes: list[dict], scope, episodes: list[dict] | None = None) -> int:
    return _scope_range(scenes, scope, episodes)[1]


def _scope_range(scenes: list[dict], scope, episodes: list[dict] | None = None) -> tuple[int, int]:
    """→ (câu nguồn đầu, câu nguồn cuối). scope: None = cả truyện; 0..1 = từ đầu tới cảnh chứa mốc % nguồn; "epN" = đúng tập N
    theo bảng Việt hóa (episodes: from_scene–to_scene; tập ≥ 2 dịch từ giữa truyện, cùng bảng Việt hóa)."""
    total = scenes[-1]["to"]
    if isinstance(scope, str) and scope.lower().startswith("ep"):
        n = int(scope[2:] or 0)
        ep = next((e for e in episodes or [] if int(e.get("n", 0)) == n), None)
        if ep is None:
            raise TitiError(f"--scope {scope}: bảng Việt hóa không có tập {n} (truyện không tách tập?)")
        first = next((s for s in scenes if s["id"] == int(ep["from_scene"])), None)
        last = next((s for s in scenes if s["id"] == int(ep["to_scene"])), None)
        if first is None or last is None:
            raise TitiError(f"--scope {scope}: không thấy cảnh {ep['from_scene']}–{ep['to_scene']}")
        return first["from"], last["to"]
    if isinstance(scope, (int, float)) and not isinstance(scope, bool) and 0 < scope < 1:
        cands = [s for s in scenes if s["to"] >= float(scope) * total]
        return 1, (cands[0] if cands else scenes[-1])["to"]
    return 1, total


def _reset(ctx: Ctx, stage: str) -> None:
    if stage == "G0":
        for f in ("aliases.json", "source_clean.jsonl", "scenes.json", "localization.json"):
            ctx.p(f).unlink(missing_ok=True)
    for f in ctx.p("passes").glob("*.json") if ctx.p("passes").exists() else []:
        f.unlink()
    ctx.p("script_marked.txt").unlink(missing_ok=True)       # bắt buộc sinh lại kịch bản (không đi đường kiểm lại G2)


# ---------------- G0: làm sạch + bảng Việt hóa ----------------
def run_g0(ctx: Ctx) -> dict:
    from .clean import load_scenes, raw_lines, run_clean
    from .localize import run_localize
    t0 = time.time()
    al = ctx.read("aliases.json")
    if not al or al.get("source_sha") != text_sha("\n".join(raw_lines(ctx))):
        ctx.p("localization.json").unlink(missing_ok=True)
        run_clean(ctx)
    load_scenes(ctx)
    _step(ctx, "1 làm sạch + chia cảnh", t0)
    t0 = time.time()
    v = era_gate(ctx)                       # kênh chỉ làm truyện đương thời: chặn trước lượt Việt hóa (lượt tốn nhất)
    if v is not None:
        return v
    loc = ctx.read("localization.json") if ctx.p("localization.json").exists() else run_localize(ctx)
    from .localize import add_ancient_money, apply_decisions
    from .viet import fix_house_names
    loc = apply_decisions(ctx, loc)
    before = json.dumps(loc, ensure_ascii=False, sort_keys=True)
    changed = fix_house_names(loc) + add_ancient_money(ctx, loc)        # bảng tự mâu thuẫn họ / thiếu tiền thời cổ → code sửa bảng
    if json.dumps(loc, ensure_ascii=False, sort_keys=True) != before:
        ctx.write("localization.json", loc)
        write_json(ctx.st.p("bible.json"), __import__("titi.adapt.localize", fromlist=["bible_view"]).bible_view(loc))
        for c in changed:
            log(f"  bảng Việt hóa (code): {c}")
    _step(ctx, "2 bảng Việt hóa", t0)
    return g0_verdict(ctx, loc)


def era_gate(ctx: Ctx) -> dict | None:
    """Luật kênh (chủ kênh 05/12/2026): chỉ làm truyện HIỆN ĐẠI ĐƯƠNG THỜI. Nguồn cổ đại / giả tưởng, hoặc bảng đạo cụ buộc giữ cổ
    trang → G0 chặn, không Việt hóa. Danh sách thời đại nguồn được làm: config/pipeline.yaml → rules.source_eras."""
    from .clean import load_clean
    from .era import ANCIENT, run_era
    allowed = list((ctx.cfg.pipeline.get("rules") or {}).get("source_eras") or [])
    if not allowed:
        return None
    E = run_era(ctx, load_clean(ctx), ctx.read("aliases.json"))
    src = E.get("source_era") or "?"
    if src in allowed and E["era"] != ANCIENT:
        return None
    msg = (f"nguồn thời đại '{src}', chuyển thể giữ '{E['era']}' — kênh chỉ làm truyện hiện đại đương thời "
           f"({', '.join(allowed)}); bỏ truyện này, chọn nguồn khác")
    v = gates.write_verdict(ctx.st, "G0", [{"check": "thời_đại", "severity": "chặn", "msg": msg, "line": 0}], [],
                            practice=ctx.practice, inputs={"source_era": src, "era": E["era"]}, counts=_counts(ctx, {}))
    log(f"G0 · CHƯA ĐẠT · {msg}")
    return v


def g0_verdict(ctx: Ctx, loc: dict) -> dict:
    from ..kinship import Family
    from .localize import address_problems, banned_names, table_md
    F = []
    fam = Family.from_bible({"family": loc["family"], "characters": []})
    KR = (ctx.cfg.pipeline.get("rules") or {}).get("kinship") or {}
    for m in fam.check(KR, [p["key"] for p in loc["persons"]]) + fam.check_ties([p["key"] for p in loc["persons"]]):
        F.append({"check": "gia_phả", "severity": "chặn", "msg": m, "line": 0})
    for m in address_problems(loc.get("address") or []):
        F.append({"check": "xưng_hô", "severity": "chặn", "msg": m, "line": 0})
    from .viet import house_problems
    for m in house_problems(loc):          # họ thống nhất + đơn vị tiền (titi/adapt/viet.py)
        F.append({"check": "họ" if "họ" in m.split("—")[0] else "đơn_vị_tiền", "severity": "chặn", "msg": m, "line": 0})
    full_ban, given_ban, sur_ban = banned_names()
    for p in loc["persons"]:
        if p["name"] in full_ban or p["given"] in given_ban or p["surname"] in sur_ban:
            F.append({"check": "tên", "severity": "chặn", "msg": f"tên {p['name']} nằm trong danh sách cấm", "line": 0})
    review = loc.get("needs_review") or []   # không dừng: liệt kê ở đầu báo cáo lần duyệt 1 (adapt/report.md)
    loc_sha = file_sha(ctx.p("localization.json"))
    write_text(ctx.p("localization.md"), table_md(loc))
    v = gates.write_verdict(ctx.st, "G0", F, review, practice=ctx.practice, inputs={"localization_sha": loc_sha},
                            counts=_counts(ctx, {"needs_review": len(review)}))
    log(f"G0 · {'ĐẠT' if v['pass'] else 'CHƯA ĐẠT'} · {len(gates.blocking(F))} lỗi chặn · {len(review)} dòng cần duyệt")
    return v


# ---------------- kịch bản: mục 3–7 ----------------
def run_script(ctx: Ctx, end_line: int, partial: bool = False, start_line: int = 1) -> dict:
    from .clean import load_scenes
    from .localize import record_used_names
    from .review import final_checks, finalize, plain, review_story
    from .translate import code_checks, fix_lines, open_findings, parse_lines, place_beats, resolve, run_translate
    from . import twostep
    t0 = time.time()
    prev = gates.last_g2(ctx.st)
    if (prev.get("stage") == "G2" and ctx.st.p("script.txt").exists() and ctx.p("script_marked.txt").exists()
            and (prev.get("inputs") or {}).get("start_line") == start_line and (prev.get("inputs") or {}).get("end_line") == end_line):
        return regate_existing(ctx, prev, end_line, partial, start_line)      # đã có kịch bản: chỉ kiểm + sửa tại chỗ, không sinh lại
    two = twostep.enabled(ctx)
    tr = twostep.run(ctx, end_line, start_line) if two else run_translate(ctx, end_line, start_line)
    _step(ctx, "3–5 dịch chuẩn + viết lại theo cảnh + kiểm + sửa" if two else "3–5 dịch + kiểm + sửa theo lượt", t0)
    loc, bible, sents, keys = tr["loc"], tr["bible"], tr["sents"], tr["keys"]
    # ghép: id câu toàn truyện; lỗi MODEL còn lại của từng lượt đổi sang id toàn truyện (lỗi code: kiểm lại trên cả truyện)
    lines, merged, M, off = [], {}, [], 0
    for r in tr["passes"]:
        w = f"lượt {r['pass']['id']} (câu nguồn {r['pass']['lines'][0]}–{r['pass']['lines'][1]})"
        for f in open_findings(r["issues"]):
            M.append({**f, "line": off + f["line"] if f.get("line") else 0, "where": w})
        merged.update({int(k): v for k, v in (r.get("merged") or {}).items()})
        lines += r["lines"]
        off += len(r["lines"])
    starts = [sc["id"] for sc in load_scenes(ctx) if start_line <= sc["from"] <= end_line]
    whole = {"lines": [start_line, end_line], "starts": starts, "han": sum(r["pass"]["han"] for r in tr["passes"])}

    def code(ls):
        return code_checks(ctx, loc, bible, whole, parse_lines(ls, merged))[0]

    def nblock(ls):
        return [f for f in code(ls) if f["severity"] == "chặn"]
    # 6: đọc toàn truyện → sửa theo câu 1 vòng
    t0 = time.time()
    R = review_story(ctx, loc, lines)
    fx = fix_lines(ctx, loc, sents, lines, R, keys, "review.fix", recheck=nblock)
    if fx["applied"]:
        M = resolve(M, fx)
        lines = place_beats(fx["lines"], load_scenes(ctx), start_line, end_line)   # [BEAT] do code đặt, bản sửa không đổi được
    R = resolve(R, fx)
    write_text(ctx.p("script_marked.txt"), "\n".join(lines) + "\n")
    _step(ctx, "6 đọc toàn truyện + sửa", t0)
    # lời bình cuối tập (hai bước): chỉ khi chạy hết truyện hoặc hết một tập
    comment = None
    if two and (not partial or (getattr(ctx.st, "state", None) or {}).get("episode")):
        from .commentary import make as make_comment
        t0 = time.time()
        comment = make_comment(ctx, loc, tr.get("sofar") or "", plain(lines))
        _step(ctx, "lời bình cuối tập", t0)
    # 7: AD_BREAK + mở đầu + câu treo + Shorts
    t0 = time.time()
    from . import hard as _hard
    from .gates import blocking as _blocking

    def lint_block(ls):
        return _blocking(_hard.lint_issues(ctx.cfg, "\n".join(ls) + "\n", bible))
    final, orep = finalize(ctx, loc, plain(lines), partial=partial, comment=(comment or {}).get("lines"), recheck=lint_block)
    if comment:
        orep["warnings"] += comment["warnings"]
    from .translate import fix_scene_codes
    final, sc_fixed = fix_scene_codes(final, loc.get("scene_codes") or {}, ctx.cfg.scene_codes)   # [SCENE] lạ → mã bảng G0
    for i, old, new in sc_fixed:
        log(f"  ⚠ dòng {i}: mã cảnh lạ [SCENE:{old}] → [SCENE:{new}] (mã của cảnh trong bảng Việt hóa)")
    text = "\n".join(final) + "\n"
    write_text(ctx.st.p("script.txt"), text)
    _step(ctx, "7 mở đầu + câu treo + Shorts", t0)
    # cổng: kiểm code cuối + lỗi model còn lại → trượt thì sửa tại chỗ ≤ 2 vòng (regate.gate), không sinh lại
    t0 = time.time()
    from .regate import gate
    carried = ([{**f, "where": f.get("where") or "", "id_in": "adapt/script_marked.txt"} for f in open_findings(M)]
               + [{**f, "where": "đọc toàn truyện", "id_in": "adapt/script_marked.txt"} for f in open_findings(R)])
    write_json(ctx.st.p("bible.json"), bible)
    v = gate(ctx, loc, bible, sents, keys, lines, final, whole, merged, carried, partial,
             inputs={"localization_sha": file_sha(ctx.p("localization.json")), "start_line": start_line, "end_line": end_line,
                     "partial": partial, "merged": {str(k): x for k, x in merged.items()}, "han": whole["han"]},
             counts=_counts(ctx, {"passes": len(tr["passes"]), "open": orep}))
    text = read_text(ctx.st.p("script.txt"))
    facts = content_facts(ctx, loc, text)
    _step(ctx, "cổng (kiểm code cuối + sửa tại chỗ)", t0)
    t0 = time.time()
    try:
        seo_draft(ctx, facts, text)
    except Exception as e:  # noqa: BLE001 — SEO nháp lỗi không làm hỏng verdict
        log(f"  ⚠ seo_draft lỗi: {e}")
    _step(ctx, "seo_draft", t0)
    report(ctx, v, tr, R, orep)
    if v["pass"] and not ctx.practice and not partial:
        record_used_names(loc, ctx.st.id)
        try:
            from ..project import Registry
            Registry(ctx.cfg).set(ctx.st.index, motifs=loc.get("motifs", []), title_seed=loc.get("logline", ""))
        except Exception:  # noqa: BLE001
            pass
    try:
        ctx.st.mark("remake", pass_=bool(v["pass"]), stage="G2", practice=ctx.practice)
    except Exception:  # noqa: BLE001
        pass
    return v


def regate_existing(ctx: Ctx, prev: dict, end_line: int, partial: bool, start_line: int) -> dict:
    """Đã có script.txt + adapt/script_marked.txt cho đúng phạm vi: KHÔNG dịch / viết lại / đọc toàn truyện / lời bình / bước 7 lại —
    chỉ chạy kiểm G2 theo luật hiện tại (gồm bảng Việt hóa đã sửa) + sửa tại chỗ ≤ 2 vòng (regate.gate). Lỗi model mang theo từ
    verdict trước; "thiếu sự kiện" chưa được lượt kiểm model xác nhận = S2 (không chặn)."""
    from .clean import load_clean, load_scenes
    from .common import ent_keys, han_count
    from .localize import bible_view
    from .regate import gate
    t0 = time.time()
    log("G2: đã có kịch bản — chỉ kiểm lại + sửa tại chỗ (không sinh lại)")
    loc = ctx.read("localization.json")
    bible, sents, keys = bible_view(loc), load_clean(ctx), ent_keys(loc)
    marked = read_text(ctx.p("script_marked.txt")).rstrip("\n").split("\n")
    script = read_text(ctx.st.p("script.txt")).rstrip("\n").split("\n")
    inp = prev.get("inputs") or {}
    merged = {int(k): x for k, x in (inp.get("merged") or {}).items()}
    if not merged:
        for d in ("faithful", "passes"):
            for f in sorted(ctx.p(d).glob("*.json")) if ctx.p(d).exists() else []:
                merged.update({int(k): x for k, x in (json.loads(read_text(f)).get("merged") or {}).items()})
    starts = [sc["id"] for sc in load_scenes(ctx) if start_line <= sc["from"] <= end_line]
    whole = {"lines": [start_line, end_line], "starts": starts,
             "han": inp.get("han") or sum(han_count(s["zh"]) for s in sents if start_line <= s["n"] <= end_line)}
    carried = []
    for f in prev.get("failures") or []:
        if f.get("id_in") != "adapt/script_marked.txt" or f.get("status") == "đã_sửa":
            continue
        g = dict(f)
        if g.get("check") == "thiếu_sự_kiện" and not g.get("confirmed"):
            g["severity"] = "S2"
        carried.append(g)
    v = gate(ctx, loc, bible, sents, keys, marked, script, whole, merged, carried, partial,
             inputs={**inp, "localization_sha": file_sha(ctx.p("localization.json")), "merged": {str(k): x for k, x in merged.items()},
                     "han": whole["han"]},
             counts=_counts(ctx, {"regate": True}))
    write_json(ctx.st.p("bible.json"), bible)
    _step(ctx, "cổng G2 (kiểm lại + sửa tại chỗ, không sinh lại)", t0)
    sha = file_sha(ctx.st.p("script.txt"))
    if (read_json(ctx.st.p("seo_draft.json"), default={}) or {}).get("script_sha") != sha:
        # kịch bản đã đổi (sửa tại chỗ / sửa theo câu, vd. đổi đơn vị tiền p001 05/12/2026) → sự kiện nội dung + SEO nháp theo bản mới,
        # không để tiêu đề / từ khóa / thumbnail dùng chữ của bản cũ
        t0 = time.time()
        text = read_text(ctx.st.p("script.txt"))
        facts = content_facts(ctx, loc, text)
        try:
            seo_draft(ctx, facts, text)
        except Exception as e:  # noqa: BLE001 — SEO nháp lỗi không làm hỏng verdict
            log(f"  ⚠ seo_draft lỗi: {e}")
        _step(ctx, "content_facts + seo_draft (kịch bản đã đổi)", t0)
    _append_report(ctx, v)
    try:
        ctx.st.mark("remake", pass_=bool(v["pass"]), stage="G2", practice=ctx.practice)
    except Exception:  # noqa: BLE001
        pass
    return v


def fix_operator_lines(cfg, st, notes: dict[int, str]) -> dict:
    """SỬA THEO CÂU do người soát chỉ ra (chủ kênh 05/12/2026, Số 1): `titi fixlines <id> --line N "lý do"`. Chỉ các dòng script.txt
    trong danh sách (code so theo id — câu ngoài danh sách đổi thì hủy, như mọi bước sửa), MỘT vòng (translate.fix_lines qua
    regate.fix_round, giữ tag / người nói); câu sửa sinh lỗi chặn mới thì giữ câu cũ. Sau đó kiểm lại G2 như `titi remake`
    (regate_existing: lỗi code mới sửa tại chỗ ≤ 2 vòng) → verdict mới. Chỉ trước DUYỆT 1 (sau đó chữ đã đóng băng).
    Danh sách + kết quả ghi adapt/operator_fixes.jsonl."""
    from .clean import load_clean
    from .common import ent_keys
    from .localize import bible_view
    from .regate import fix_round
    if st.done("gate1"):
        raise TitiError("đã DUYỆT 1 — chữ đã đóng băng, không sửa theo câu được nữa")
    prev = gates.last_g2(st)
    ctx = Ctx(cfg, st, practice=bool(st.practice))
    if prev.get("stage") != "G2" or not st.p("script.txt").exists() or not ctx.p("script_marked.txt").exists():
        raise TitiError("chưa có kịch bản qua bước G2 — chạy `titi remake` trước")
    script = read_text(st.p("script.txt")).rstrip("\n").split("\n")
    bad = [n for n in notes if not (1 <= n <= len(script)) or not script[n - 1].startswith("[") or "]" not in script[n - 1]
           or script[n - 1].split("]")[0].lstrip("[").split(":")[0] not in ("DẪN", "NAM", "NỮ")]
    if bad:
        raise TitiError(f"dòng {bad} không phải câu đọc (DẪN / NAM / NỮ) trong script.txt ({len(script)} dòng)")
    if not all(str(r).strip() for r in notes.values()):
        raise TitiError("mỗi dòng cần lý do: --line N \"lý do\"")
    loc = ctx.read("localization.json")
    bible, sents, keys = bible_view(loc), load_clean(ctx), ent_keys(loc)
    marked = read_text(ctx.p("script_marked.txt")).rstrip("\n").split("\n")
    inp = prev.get("inputs") or {}
    F = [{"check": "người_soát", "severity": "chặn", "msg": str(r).strip(), "line": n, "where": "script.txt",
          "quote": script[n - 1]} for n, r in sorted(notes.items())]
    log(f"Sửa theo câu (người soát): {len(F)} câu, một vòng")
    t0 = time.time()
    marked2, script2, ids, _ = fix_round(ctx, loc, bible, sents, keys, marked, script, F, bool(inp.get("partial")), "fixlines")
    rows = []
    for n in sorted(notes):
        done = n in ids
        rows.append({"line": n, "reason": notes[n], "old": script[n - 1], "fixed": done})
        log(f"  {'✓' if done else '✘ giữ nguyên'} dòng {n}: {script[n - 1][:110]}")
    if ids:
        write_text(st.p("script.txt"), "\n".join(script2) + "\n")
        write_text(ctx.p("script_marked.txt"), "\n".join(marked2) + "\n")
        import difflib          # câu mới (một câu có thể tách thành vài dòng): in theo khối đổi
        for op, i1, i2, j1, j2 in difflib.SequenceMatcher(a=script, b=script2, autojunk=False).get_opcodes():
            if op != "equal":
                log(f"    dòng {i1 + 1}–{i2}: " + " / ".join(x[:100] for x in script2[j1:j2]))
    from datetime import datetime
    with open(ctx.p("operator_fixes.jsonl"), "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"at": datetime.now().isoformat(timespec="seconds"), "rows": rows, "seconds": round(time.time() - t0, 1)},
                            ensure_ascii=False) + "\n")
    miss = [r["line"] for r in rows if not r["fixed"]]
    if miss:
        log(f"  ⚠ {len(miss)} câu không sửa được (model không trả / câu sửa sinh lỗi chặn mới): dòng {miss}")
    v = regate_existing(ctx, gates.last_g2(st), int(inp.get("end_line") or 0), bool(inp.get("partial")), int(inp.get("start_line") or 1))
    return {"verdict": v, "fixed": ids, "missed": miss}


def _append_report(ctx: Ctx, v: dict) -> None:
    from .regate import lines_report
    script = read_text(ctx.st.p("script.txt")).splitlines()
    L = ["", f"## Kiểm lại G2 + sửa tại chỗ ({v['at']})", "",
         f"- Kết quả: **{'ĐẠT' if v['pass'] else 'CHƯA ĐẠT'}**" + (f" — {v['note']}" if v.get("note") else ""), ""]
    L += [f"- vòng {h['round']}: lỗi chặn {h['blocking_before']} → {h['blocking_after']}, sửa câu {h['fixed_lines']}"
          for h in (v.get("counts") or {}).get("fix_rounds") or []]
    left = lines_report(v["failures"], script)
    if left:
        L += ["", "Lỗi chặn còn lại (dòng · câu · lý do):", ""] + [f"- {x}" for x in left]
    old = read_text(ctx.p("report.md")) if ctx.p("report.md").exists() else ""
    write_text(ctx.p("report.md"), old + "\n".join(L) + "\n")


def _sev_count(F: list[dict]) -> dict:
    out: dict[str, int] = {}
    for f in F:
        out[f.get("severity", "?")] = out.get(f.get("severity", "?"), 0) + 1
    return out


# ---------------- facts / seo / báo cáo ----------------
def content_facts(ctx: Ctx, loc: dict, text: str) -> dict:
    """adapt/content_facts.json — người/quan hệ/motif/địa danh/tiền CÓ trong script (seo.plan + thumbnail chỉ dùng các mục này)."""
    from ..lint import mentions, name_index
    from .localize import bible_view
    b = bible_view(loc)
    idx = name_index(b)
    present = set()
    for l in text.splitlines():
        m = re.match(r"^\[(?:NAM|NỮ):([^|\]@]+)", l)
        if m:
            present.add(m[1].strip())
        for _, _, k in mentions(re.sub(r"^\[[^\]]*\]\s*", "", l), idx):
            present.add(k)
    chars = [{k: p[k] for k in ("key", "name", "role_short", "gender", "age", "appearance")} for p in loc["persons"] if p["key"] in present]
    rels = [{"a": a["a"], "b": a["b"], "label": ", ".join(a["kinds"])} for a in loc["address"] if a["a"] in present and a["b"] in present]
    low = text.lower()
    money = [{"words": m["words"], "what": (m["what"] or [""])[0]} for m in loc["money"] if m["words"] in low]
    places = [x["vn"] for x in loc["places"] if x["vn"] and x["vn"].split(",")[0].lower() in low]
    opening = []
    for l in text.splitlines():
        if l.startswith("[BEAT:1]"):
            break
        if l.startswith(("[DẪN]", "[NAM", "[NỮ")):
            opening.append(re.sub(r"^\[[^\]]*\]\s*", "", l))
    from .era import era_text
    facts = {"era": era_text(loc), "logline": loc.get("logline", ""), "characters": chars, "relations": rels, "motifs": loc.get("motifs", []),
             "genre": (loc.get("genre") or {}).get("genre"), "places": places,
             "companies": [c["vn"] for c in loc["companies"] if c["vn"].lower() in low], "money": money,
             "peak_moment": {"scene": 0, "why": " ".join(opening)[:400]}, "episodes": loc.get("episodes", []),
             "script_sha": file_sha(ctx.st.p("script.txt"))}
    write_json(ctx.p("content_facts.json"), facts)
    return facts


def seo_draft(ctx: Ctx, facts: dict, text: str) -> dict:
    """stories/<id>/seo_draft.json (seo.plan đọc) — một lượt rẻ từ kịch bản cuối + content_facts."""
    from .review import scene_lines
    ch = ctx.cfg.channel
    beats = []
    for sid, ls in scene_lines(text).items():
        first = next((re.sub(r"^\[[^\]]*\]\s*", "", l) for _, l in ls if l.startswith(("[DẪN]", "[NAM", "[NỮ"))), "")
        beats.append(f"{sid} · {first[:90]}")
    d = ctx.llm(tpl("adapt_seo", CHANNEL=ch.get("name", "Ti Ti Audio"), FACTS=json.dumps(facts, ensure_ascii=False)[:6000],
                    BEATS="\n".join(beats)),
                role="seo", step="seo", as_json=True,
                validate=lambda d: bool(str(d.get("keyword") or "").strip()) or (_ for _ in ()).throw(AssertionError("thiếu keyword")))
    d["script_sha"] = file_sha(ctx.st.p("script.txt"))
    write_json(ctx.st.p("seo_draft.json"), d)
    return d


def split_review(loc: dict) -> tuple[list[dict], list[dict]]:
    """"Cần duyệt" → (quyết định cho chủ kênh, chi tiết kỹ thuật). Quyết định: kind trong report.decision_kinds (tách tập, đổi giới
    tính/vai, cơ chế thay thế) + tên/giới tính chưa chắc của NHÂN VẬT CHÍNH (người kể + report.main_chars nhân vật đầu bảng)."""
    Rp = acfg().get("report") or {}
    kinds = set(Rp.get("decision_kinds") or ["tách_tập", "đổi_giới", "đổi_vai", "đổi_cơ_chế"])
    persons = loc.get("persons") or []
    main = [p for p in persons if p.get("narrator")] + [p for p in persons if not p.get("narrator")][: int(Rp.get("main_chars", 3))]
    names = {str(v) for p in main for v in [p.get("src")] + list(p.get("variants") or []) if v}
    dec, tech = [], []
    for r in loc.get("needs_review") or []:
        msg = str(r.get("msg") or "")
        is_main_name = r.get("kind") == "cần_xác_nhận" and any(msg.startswith(f"{n}:") for n in names) \
            and any(w in msg for w in ("giới tính", "gom tên", "tên"))
        (dec if r.get("kind") in kinds or is_main_name or msg.startswith("giới tính người kể") else tech).append(r)
    return dec, tech


def report(ctx: Ctx, v: dict, tr: dict, R: list, orep: dict) -> None:
    """adapt/report.md (+ family.md): lượt gọi + giây từng bước, lỗi còn lại theo mức/loại kèm vị trí."""
    loc = ctx.read("localization.json")
    from ..kinship import family_md
    from ..textnorm import syllables
    from .common import speech_text
    from .localize import bible_view
    calls = _counts(ctx)
    text = read_text(ctx.st.p("script.txt")) if ctx.st.p("script.txt").exists() else ""
    syl = sum(syllables(speech_text(l)) for l in text.splitlines() if l.startswith(("[DẪN]", "[NAM", "[NỮ")))
    spm = float(ctx.cfg.pipeline["tts"].get("syllables_per_minute", 230))
    han = sum(r["pass"]["han"] for r in tr["passes"])
    allst = _steps(ctx.p("steps.jsonl"))
    steps = [s for s in allst if float(s.get("t") or 0) >= ctx.t0 - 1] or allst[-8:]          # lần chạy này
    base_id = str((acfg().get("report") or {}).get("baseline") or "")
    base = _steps(ctx.cfg.stories / base_id / "adapt" / "steps.jsonl") if base_id and base_id != ctx.st.id else []
    F = v["failures"]
    L = [f"# Báo cáo chuyển thể — {ctx.st.id}{' (BÀI TẬP)' if ctx.practice else ''}", "",
         f"- Cổng: **{v['stage']} · {'ĐẠT' if v['pass'] else 'CHƯA ĐẠT (bản nháp)'}** · mã băm script {v['script_sha'][:12]}",
         f"- Phạm vi: câu nguồn {v['inputs'].get('start_line', 1)}–{v['inputs'].get('end_line')}" + (" (một phần)" if v["inputs"].get("partial") else ""),
         f"- Nguồn {han} ký tự Hán → {syl} âm tiết (tỉ lệ {syl / max(1, han):.2f}, ~{syl / spm:.0f} phút ở {spm:.0f} âm tiết/phút)",
         f"- Mở đầu {orep.get('open', 0)} câu · {orep.get('ad_breaks', 0)} điểm quảng cáo · câu treo {len(orep.get('cliffs') or [])} · "
         "Shorts: chọn sau giọng (titi shorts)" + (f" · cảnh báo: {'; '.join(orep['warnings'])}" if orep.get("warnings") else ""),
         f"- Gói thể loại: {(loc.get('genre') or {}).get('name') or '(không)'}", "",
         "## Lượt gọi model và thời gian", "", f"- Tổng: **{calls['llm_calls']} lượt**, {calls['llm_seconds']:.0f} giây gọi model", ""]
    L += [f"- {k}: {r['calls']} lượt, {r['seconds']:.0f} s" for k, r in sorted(calls["by_step"].items())]
    L += ["", "Thời gian đồng hồ từng bước + bước con (lần chạy này; bước con chạy song song nên cộng dồn có thể lớn hơn bước cha):", ""]
    L += timing_table(steps, base, base_id)
    L += ["", "## Lượt dịch", "", "| lượt | câu nguồn | cảnh | Hán | âm tiết | phủ | lỗi code trước → sau | lỗi model | sửa câu |",
          "|---|---|---|---|---|---|---|---|---|"]
    for r in tr["passes"]:
        p, s = r["pass"], r["stats"]
        nb0 = sum(1 for f in r["code_before"] if f["severity"] == "chặn")
        nb1 = sum(1 for f in r["code"] if f["severity"] == "chặn")
        nm = sum(1 for f in r["issues"] if f["severity"] in ("S1", "S2", "S3"))
        L.append(f"| {p['id']} | {p['lines'][0]}–{p['lines'][1]} | {','.join(map(str, p['scenes']))} | {p['han']} | {s['syllables']} | "
                 f"{s['coverage']:.0%} | {nb0} → {nb1} | {nm} | {len(r['fix']['ids'])}{'' if r['fix']['applied'] or not r['fix']['reason'] else ' (hủy: ' + r['fix']['reason'][:60] + ')'} |")
    if tr.get("faithful"):          # chuyển thể hai bước: bảng trên = lượt kiểm bước 2 (viết lại); bước 1 + kiểm riêng bước 2 ở đây
        L += ["", "## Hai bước", "", "Bước 1 — dịch chuẩn (stories/<id>/script_faithful.txt, không đọc thành audio):", "",
              "| lượt | câu nguồn | phủ | lỗi code trước → sau | lỗi model | sửa câu |", "|---|---|---|---|---|---|"]
        for r in tr["faithful"]:
            p, s = r["pass"], r["stats"]
            L.append(f"| {p['id']} | {p['lines'][0]}–{p['lines'][1]} | {s['coverage']:.0%} | "
                     f"{sum(1 for f in r['code_before'] if f['severity'] == 'chặn')} → {sum(1 for f in r['code'] if f['severity'] == 'chặn')} | "
                     f"{sum(1 for f in r['issues'] if f['severity'] in ('S1', 'S2', 'S3'))} | {len(r['fix']['ids'])} |")
        L += ["", "Bước 2 — viết lại theo cảnh, kiểm (a) đủ sự kiện (b) không quá giống bản dịch chuẩn:", ""]
        L += [f"- kiểm {r['pass']['id']} (cảnh {', '.join(map(str, r['pass']['scenes']))}): sự kiện thiếu {r['stats'].get('events_missing', 0)}"
              f"/{r['stats'].get('events', 0)} · câu gần như chép {r['stats'].get('copy_share', 0):.0%} · thoại nguồn → bản viết: "
              + ", ".join(f"cảnh {d['scene']} {d['src']:.0%}→{d['rew']:.0%}" for d in r["stats"].get("dialogue") or [])
              + f" · thoại thành kể còn {r['stats'].get('dialogue_lost', 0)}" for r in tr["passes"]]
        al = ctx.read("aliases.json")
        if al.get("dropped"):
            L += ["", f"Làm sạch: bỏ {len(al['dropped'])} dòng nguồn ({sum(1 for x in al['dropped'] if x['by'] == 'model')} ngoài truyện do model): "
                  + "; ".join(f"{x['line']} «{x['text'][:24]}» {x['why']}" for x in al["dropped"][:12])]
        cm = ctx.read("commentary.json")
        if cm:
            L += ["", f"Lời bình cuối tập: {len(cm.get('lines') or [])} câu" + (f", bỏ {len(cm.get('dropped') or [])} câu" if cm.get("dropped") else "")
                  + (f" — {'; '.join(cm['warnings'])}" if cm.get("warnings") else "") + " (adapt/commentary.json)"]
    L += ["", f"Đọc toàn truyện: {sum(1 for f in R if f['severity'] in ('S1', 'S2', 'S3'))} lỗi, đã sửa "
          f"{sum(1 for f in R if f.get('status') == 'đã_sửa')}", "", "## Lỗi còn lại theo mức", ""]
    by: dict[str, dict] = {}
    for f in F:
        if f.get("status") == "đã_sửa":
            continue
        by.setdefault(f["severity"], {}).setdefault(f["check"], 0)
        by[f["severity"]][f["check"]] += 1
    for s in ("chặn", "S1", "S2", "S3", "S4"):
        if s in by:
            L.append(f"- **{s}**: " + ", ".join(f"{k} {n}" for k, n in sorted(by[s].items())))
    L += ["", "### Chặn + S1 (vị trí)", ""]
    L += [f"- [{f['severity']}] {f['check']} — {f.get('where', '')}{' dòng ' + str(f['line']) if f.get('line') else ''}: {f['msg']}"
          + (f" — \"{str(f.get('quote', ''))[:80]}\"" if f.get("quote") else "") for f in gates.blocking(F)[:80]]
    L += ["", "### S2 (cảnh báo)", ""]
    L += [f"- {f['check']} — {f.get('where', '')}{' dòng ' + str(f['line']) if f.get('line') else ''}: {f['msg']}" for f in F
          if f["severity"] == "S2"][:60]
    dec, tech = split_review(loc)
    L[2:2] = ["## Cần anh quyết", ""] + ([f"- [{r['kind']}] {r['msg']}" for r in dec] or ["- (không có)"]) + \
        ["", f"Chi tiết kỹ thuật ({len(tech)} dòng: câu gỡ băng chưa chắc, người nói phụ, thuật ngữ, cơ chế chưa tra đủ…): adapt/review_tech.md", ""]
    write_text(ctx.p("review_tech.md"), "# Chi tiết kỹ thuật cần xem (không phải quyết định)\n\n" + "\n".join(f"- [{r['kind']}] {r['msg']}" for r in tech) + "\n")
    L += ["", "## Bảng xưng hô", ""] + [f"- {a['a']} gọi {a['b']} \"{a['a_goi_b']}\", xưng \"{a['a_xung']}\"" for a in loc["address"]]
    L += ["", "## Gia phả", "", family_md(bible_view(loc))]
    md = "\n".join(L) + "\n"
    write_text(ctx.p("report.md"), md)
    write_text(ctx.st.p("family.md"), family_md(bible_view(loc)))

