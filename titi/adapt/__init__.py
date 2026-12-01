"""Dịch chuyển thể (remake mới) — docs/ADAPT.md.

    from titi import adapt
    adapt.run(cfg, st, upto="G2", practice=None, scope=None)   # → verdict (dict), ghi stories/<id>/adapt/verdict.json
    adapt.gates.verdict(st) / adapt.gates.ok(st, need="G2")

Chuỗi: G0 (làm sạch → bản đồ nguồn → bảng Việt hóa) → G1 (dịch theo cảnh + kiểm từng lượt) → nâng kịch tính → G2 (kiểm toàn
kịch bản + sửa có mục tiêu). Cổng fail là dừng. Chạy lại = đi tiếp từ chỗ dừng (cache theo mã băm).
"""
from __future__ import annotations

import json
import re
import time

from ..util import log, read_json, read_text, write_json, write_text
from . import gates
from .common import Ctx, acfg, file_sha, text_sha, tpl

__all__ = ["run", "gates"]


def _counts(ctx: Ctx, extra: dict | None = None) -> dict:
    calls = ctx.calls()
    by: dict[str, dict] = {}
    for c in calls:
        k = c["step"].split(" ")[0]
        r = by.setdefault(k, {"calls": 0, "seconds": 0.0})
        r["calls"] += 1
        r["seconds"] = round(r["seconds"] + float(c.get("s") or 0), 1)
    return {"llm_calls": len(calls), "llm_seconds": round(sum(float(c.get("s") or 0) for c in calls), 1), "by_step": by, **(extra or {})}


def run(cfg, st, *, upto: str = "G2", practice: bool | None = None, scope=None, force_stage: str | None = None) -> dict:
    """Chạy tới cổng `upto`. scope: None | 0..1 (mốc % nguồn) | "epK". Trả verdict."""
    practice = bool(st.practice) if practice is None else bool(practice)
    ctx = Ctx(cfg, st, practice=practice)
    t0 = time.time()
    if force_stage:
        _reset(ctx, force_stage)
    v = run_g0(ctx)
    if not v["pass"] or upto == "G0":
        return v
    from .clean import load_clean
    from .srcmap import scope_end
    smap = ctx.read("source_map.json")
    end = scope_end(smap, _scope(scope, ctx))
    v = run_g1(ctx, end)
    if not v["pass"] or upto == "G1":
        return v
    v = run_g2(ctx, end, load_clean(ctx))
    log(f"adapt xong {v['stage']} · {'ĐẠT' if v['pass'] else 'CHƯA ĐẠT'} · {time.time() - t0:.0f}s")
    return v


def _scope(scope, ctx: Ctx):
    if isinstance(scope, str) and scope.startswith("ep"):
        loc = ctx.read("localization.json")
        k = int(scope[2:] or 1)
        ep = next((e for e in loc.get("episodes") or [] if e["n"] == k), None)
        if ep:
            smap = ctx.read("source_map.json")
            to = next(s for s in smap["scenes"] if s["id"] == ep["to_scene"])["to"]
            return to / smap["scenes"][-1]["to"]
        return None
    return scope


def _reset(ctx: Ctx, stage: str) -> None:
    drop = {"G0": ["aliases.json", "source_clean.jsonl", "source_map.json", "localization.json"],
            "G1": ["script_faithful.txt", "faithful_map.json", "ledger.json"], "G2": ["script_dramatized.txt"]}
    order = ["G0", "G1", "G2"]
    for s in order[order.index(stage):]:
        for f in drop[s]:
            ctx.p(f).unlink(missing_ok=True)
    if stage in ("G0", "G1"):
        for f in ctx.p("passes").glob("*.json") if ctx.p("passes").exists() else []:
            f.unlink()


# ---------------- G0 ----------------
def run_g0(ctx: Ctx) -> dict:
    from .clean import run_clean, raw_lines
    from .localize import run_localize
    from .srcmap import run_map
    al = ctx.read("aliases.json")
    if not al or al.get("source_sha") != text_sha("\n".join(raw_lines(ctx))):
        for f in ("source_map.json", "localization.json"):
            ctx.p(f).unlink(missing_ok=True)
        run_clean(ctx)
    if not ctx.p("source_map.json").exists():
        ctx.p("localization.json").unlink(missing_ok=True)
        run_map(ctx)
    loc = ctx.read("localization.json") if ctx.p("localization.json").exists() else run_localize(ctx)
    return g0_verdict(ctx, loc)


def g0_verdict(ctx: Ctx, loc: dict) -> dict:
    from ..kinship import Family
    from .localize import banned_names, table_md
    smap = ctx.read("source_map.json")
    F = []
    fam = Family.from_bible({"family": loc["family"], "characters": []})
    KR = (ctx.cfg.pipeline.get("rules") or {}).get("kinship") or {}
    for m in fam.check(KR, [p["key"] for p in loc["persons"]]) + fam.check_ties([p["key"] for p in loc["persons"]]):
        F.append({"check": "gia_phả", "severity": "chặn", "msg": m, "line": 0})
    from .localize import address_problems
    for m in address_problems(loc.get("address") or []):
        F.append({"check": "xưng_hô", "severity": "chặn", "msg": m, "line": 0})
    full_ban, given_ban, sur_ban = banned_names()
    for p in loc["persons"]:
        if p["name"] in full_ban or p["given"] in given_ban or p["surname"] in sur_ban:
            F.append({"check": "tên", "severity": "chặn", "msg": f"tên {p['name']} nằm trong danh sách cấm", "line": 0})
    for pr in smap.get("problems") or []:
        F.append({"check": f"nguồn:{pr['kind']}", "severity": "S4", "msg": f"(mâu thuẫn có sẵn/trích sai ở nguồn) câu {pr.get('line')}: {pr['msg']}",
                  "line": 0})
    for o in smap.get("orphans") or []:
        F.append({"check": "nguồn:mồ_côi", "severity": "S4", "msg": f"sự kiện {o} không nối nhân quả (bản đồ nguồn)", "line": 0})
    review = loc.get("needs_review") or []
    L = acfg()["localize"]
    gate_on = L.get("plan_gate_practice", False) if ctx.practice else L.get("plan_gate", True)
    loc_sha = file_sha(ctx.p("localization.json"))
    if review and gate_on and not gates.plan_approved(ctx.st, loc_sha):
        F.append({"check": "cần_duyệt", "severity": "chặn", "msg": f"bảng Việt hóa có {len(review)} dòng cần duyệt — xem adapt/localization.md, "
                  "duyệt bằng `titi approve <id> plan` (TTY)", "line": 0})
    write_text(ctx.p("localization.md"), table_md(loc))
    v = gates.write_verdict(ctx.st, "G0", F, review, practice=ctx.practice, inputs={"localization_sha": loc_sha},
                            counts=_counts(ctx, {"needs_review": len(review)}))
    log(f"G0 · {'ĐẠT' if v['pass'] else 'CHƯA ĐẠT'} · {len(gates.blocking(F))} lỗi chặn · {len(review)} dòng cần duyệt")
    return v


# ---------------- G1 ----------------
def run_g1(ctx: Ctx, end_line: int | None) -> dict:
    from .translate import run_translate
    tr = run_translate(ctx, end_line)
    F = []
    for r in tr["passes"]:
        for f in r["failures"]:
            F.append({**f, "where": f"lượt {r['pass']['id']} (câu nguồn {r['pass']['lines'][0]}–{r['pass']['lines'][1]})"})
    han = sum(r["pass"]["han"] for r in tr["passes"])
    syl = sum(r["stats"]["syllables"] for r in tr["passes"])
    need = sum(r["pass"]["lines"][1] - r["pass"]["lines"][0] + 1 for r in tr["passes"])
    miss = sum(len(r["stats"].get("missing") or []) for r in tr["passes"])
    smap = ctx.read("source_map.json")
    v = gates.write_verdict(ctx.st, "G1", F, ctx.read("localization.json").get("needs_review") or [], practice=ctx.practice,
                            inputs={"localization_sha": file_sha(ctx.p("localization.json")), "end_line": end_line,
                                    "scope_total": smap["scenes"][-1]["to"]},
                            counts=_counts(ctx, {"coverage": round((need - miss) / max(1, need), 4), "ratio": round(syl / max(1, han), 3),
                                                 "han": han, "syllables": syl, "passes": len(tr["passes"])}))
    log(f"G1 · {'ĐẠT' if v['pass'] else 'CHƯA ĐẠT'} · {len(gates.blocking(F))} lỗi chặn · phủ {v['counts']['coverage']:.1%} · "
        f"tỉ lệ {v['counts']['ratio']}")
    if not v["pass"]:          # cổng dừng ở G1: vẫn ghi báo cáo để biết dừng vì đâu
        report(ctx, v, tr, {"acts": []}, [])
    return v


# ---------------- G2 ----------------
def run_g2(ctx: Ctx, end_line: int | None, sents: list[dict]) -> dict:
    from .dramatize import blocks_by_scene, finalize, run_dramatize
    from .g2 import context_text, run_checks, scene_of_line
    from .localize import bible_view, record_used_names
    from .translate import run_translate
    loc, smap = ctx.read("localization.json"), ctx.read("source_map.json")
    bible = bible_view(loc)
    tr = run_translate(ctx, end_line)      # cache: không gọi lại
    G = acfg()["g2"]
    drm = run_dramatize(ctx, tr, smap, loc, bible, end_line) if acfg()["dramatize"].get("enabled", True) else \
        {"acts": [], "text": tr["text"], "partial": end_line is not None and end_line < smap["scenes"][-1]["to"]}
    partial = drm["partial"]
    text = finalize(ctx, drm["text"], partial)
    fb = blocks_by_scene(tr["text"])
    rounds = []
    fs = set(G.get("fail_severities") or ["S1", "S2", "chặn"])
    best = None
    for rnd in range(int(G.get("max_fix_rounds", 3)) + 1):
        from ..autofix import autofix      # sửa tất định trước khi kiểm (giới thiệu, @người nghe, vòng lặp mồ côi, Shorts, nhắc kênh…)
        text, fixlog = autofix(ctx.cfg, bible, text, None if ctx.practice else ctx.st.index)
        if fixlog:
            log("  autofix: " + "; ".join(fixlog))
        write_text(ctx.st.p("script.txt"), text)
        res = run_checks(ctx, text, loc, smap, sents, bible, partial)
        F = res["failures"]
        s12 = sum(1 for f in F if f["severity"] in ("S1", "S2"))
        nb = sum(1 for f in F if f["severity"] in fs)
        rounds.append({"round": rnd, "blocking": nb, "s1s2": s12, "by_check": _by_check(F)})
        log(f"G2 · vòng {rnd}: {nb} lỗi chặn (S1/S2 {s12})")
        if best is None or nb <= best["nb"]:
            best = {"nb": nb, "text": text, "F": F, "round": rnd}
        if nb == 0 or rnd == int(G.get("max_fix_rounds", 3)):
            break
        if rnd >= int(G.get("stall_rounds", 2)) and rounds[-1]["s1s2"] >= rounds[-1 - int(G.get("stall_rounds", 2))]["s1s2"] > 0:
            F.append({"check": "dừng_sửa", "severity": "chặn", "msg": f"sau {G.get('stall_rounds', 2)} vòng sửa S1/S2 không giảm — lỗi nằm ở bảng "
                      "Việt hóa (localization.json), sửa bảng rồi chạy lại", "line": 0})
            best = {"nb": nb + 1, "text": text, "F": F, "round": rnd}
            break
        text = _fix_round(ctx, text, F, fb, loc, fs, context_text(loc), scene_of_line)
    text, F = best["text"], best["F"]
    write_text(ctx.st.p("script.txt"), text)
    write_json(ctx.p("g2_rounds.json"), rounds)
    write_json(ctx.st.p("bible.json"), bible)
    facts = content_facts(ctx, loc, smap, text)
    v = gates.write_verdict(ctx.st, "G2", F, loc.get("needs_review") or [], practice=ctx.practice,
                            inputs={"localization_sha": file_sha(ctx.p("localization.json")), "faithful_sha": file_sha(ctx.p("script_faithful.txt")),
                                    "end_line": end_line, "partial": partial},
                            counts=_counts(ctx, {**read_json(ctx.p("verdict.json"), default={}).get("counts", {}),
                                                 "g2_rounds": len(rounds), "acts": [{k: a[k] for k in ("act", "chosen", "syl_faithful", "syl_dramatized")}
                                                                                    for a in drm["acts"]]}))
    try:
        seo_draft(ctx, facts, text)
    except Exception as e:  # noqa: BLE001 — SEO nháp lỗi không làm hỏng verdict
        log(f"  ⚠ seo_draft lỗi: {e}")
    report(ctx, v, tr, drm, rounds)
    if v["pass"] and not ctx.practice and not partial:
        record_used_names(loc)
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


def _by_check(F: list[dict]) -> dict:
    out: dict[str, dict] = {}
    for f in F:
        r = out.setdefault(f["check"], {})
        r[f["severity"]] = r.get(f["severity"], 0) + 1
    return out


def _fix_round(ctx: Ctx, text: str, F: list[dict], fb: dict, loc: dict, fs: set, ctxt: str, scene_of_line) -> str:
    """Chỉ viết lại các cảnh có lỗi chặn (theo số dòng); lỗi không định vị được thì bỏ qua vòng này."""
    from .dramatize import blocks_by_scene
    by_scene: dict[int, list[dict]] = {}
    for f in F:
        if f["severity"] not in fs or not f.get("line"):
            continue
        sid = scene_of_line(text, int(f["line"]))
        if sid is not None:
            by_scene.setdefault(sid, []).append(f)
    if not by_scene:
        return text
    cur = blocks_by_scene(text)

    def one(sid):
        errs = "\n".join(f"- [{f['severity']}] {f['check']}: {f['msg']}" + (f" — \"{f['quote']}\"" if f.get("quote") else "")
                         + (f" → {f['fix']}" if f.get("fix") else "") for f in by_scene[sid])
        out = ctx.llm(tpl("adapt_fix", ERRORS=errs, CONTEXT=ctxt, FAITHFUL=fb.get(sid, "(đoạn mở đầu — lấy từ cảnh khác)"),
                          SCENE=cur[sid]), role="write", step=f"G2.fix c{sid}")
        new = "\n".join(l.rstrip() for l in out.strip().splitlines() if l.strip() and not l.startswith("```"))
        return sid, new if new.startswith(f"[BEAT:{sid}]") else cur[sid]

    for sid, new in ctx.pmap(one, sorted(by_scene)):
        cur[sid] = new
    lines = text.splitlines()
    pre = []
    for l in lines:
        if l.startswith("[BEAT:"):
            break
        pre.append(l)
    body = "\n".join(cur[k] for k in cur)
    return ("\n".join(pre) + "\n" if pre else "") + body + "\n"


# ---------------- facts / seo / báo cáo ----------------
def content_facts(ctx: Ctx, loc: dict, smap: dict, text: str) -> dict:
    """adapt/content_facts.json — người/quan hệ/motif/địa danh/tiền CÓ trong kịch bản (seo.plan + thumbnail chỉ được dùng các mục này)."""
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
    peak = smap.get("peak") or {}
    facts = {"logline": loc.get("logline", ""), "characters": chars, "relations": rels, "motifs": loc.get("motifs", []),
             "places": places, "companies": [c["vn"] for c in loc["companies"] if c["vn"].lower() in low], "money": money,
             "peak_moment": {"scene": peak.get("scene"), "why": peak.get("why", "")}, "episodes": loc.get("episodes", []),
             "script_sha": file_sha(ctx.st.p("script.txt"))}
    write_json(ctx.p("content_facts.json"), facts)
    return facts


def seo_draft(ctx: Ctx, facts: dict, text: str) -> dict:
    """stories/<id>/seo_draft.json (seo.plan đọc) — một lượt rẻ từ kịch bản cuối + content_facts."""
    from .g2 import scene_lines
    ch = ctx.cfg.channel
    fmt = ch.get("label_format") or ch.get("title", {}).get("label_format") or "| Ti Ti Audio Số {n}"
    label_fmt = fmt.replace("{n}", "Bài Tập" if ctx.st.practice else str(ctx.st.index))
    beats = []
    for sid, ls in scene_lines(text).items():
        first = next((re.sub(r"^\[[^\]]*\]\s*", "", l) for _, l in ls if l.startswith(("[DẪN]", "[NAM", "[NỮ"))), "")
        beats.append(f"{sid} · {first[:90]}")
    shorts = []
    for m in re.finditer(r"^\[SHORT_START:(\w+)\]\s*\n(.+)$", text, re.M):
        shorts.append(f"{m[1]} · {re.sub(r'^\[[^\]]*\]\s*', '', m[2])[:90]}")
    d = ctx.llm(tpl("adapt_seo", CHANNEL=ch.get("name", "Ti Ti Audio"), FACTS=json.dumps(facts, ensure_ascii=False)[:6000],
                    BEATS="\n".join(beats), SHORTS="\n".join(shorts) or "(không có)", LABEL_FORMAT=label_fmt,
                    TITLE_REFS=_title_refs(ctx, facts)),
                role="check", step="G2.seo", as_json=True,
                validate=lambda d: (len(d.get("title_options") or []) == 4) or (_ for _ in ()).throw(AssertionError("cần đúng 4 title_options")))
    d["script_sha"] = file_sha(ctx.st.p("script.txt"))
    write_json(ctx.st.p("seo_draft.json"), d)
    return d


def _title_refs(ctx: Ctx, facts: dict) -> str:
    """{{TITLE_REFS}}: tiêu đề vượt trội gần nhất của đối thủ (titi iq rivals) — chỉ tham chiếu cấu trúc."""
    try:
        from ..iq.refs import title_refs
        return title_refs(ctx.cfg, [str(m) for m in facts.get("motifs") or []])
    except Exception:  # noqa: BLE001
        return "(chưa có dữ liệu đối thủ)"


def report(ctx: Ctx, v: dict, tr: dict, drm: dict, rounds: list) -> None:
    loc = ctx.read("localization.json")
    from ..kinship import family_md
    from .localize import bible_view
    calls = _counts(ctx)
    han = sum(r["pass"]["han"] for r in tr["passes"])
    syl_f = sum(r["stats"]["syllables"] for r in tr["passes"])
    from .dramatize import _syl
    syl_d = _syl(read_text(ctx.st.p("script.txt"))) if v["stage"] == "G2" and ctx.st.p("script.txt").exists() else 0
    spm = float(ctx.cfg.pipeline["tts"].get("syllables_per_minute", 230))
    L = [f"# Báo cáo chuyển thể — {ctx.st.id}{' (BÀI TẬP)' if ctx.practice else ''}", "",
         f"- Cổng: **{v['stage']} · {'ĐẠT' if v['pass'] else 'CHƯA ĐẠT'}** · mã băm script {v['script_sha'][:12]}",
         f"- Phạm vi: câu nguồn tới {v['inputs'].get('end_line')} / {ctx.read('source_map.json')['scenes'][-1]['to']}"
         + (" (một phần)" if v["inputs"].get("partial") else ""),
         f"- Nguồn {han} ký tự Hán → bản trung thành {syl_f} âm tiết (tỉ lệ {syl_f / max(1, han):.2f}) → bản cuối {syl_d} âm tiết "
         f"(~{syl_d / spm:.0f} phút ở {spm:.0f} âm tiết/phút)",
         f"- Phủ dòng: {sum(len(r['stats'].get('missing') or []) for r in tr['passes'])} câu nguồn chưa dịch / "
         f"{sum(r['pass']['lines'][1] - r['pass']['lines'][0] + 1 for r in tr['passes'])}", "", "## Lượt dịch", "",
         "| lượt | câu nguồn | cảnh | Hán | âm tiết | tỉ lệ | phủ | lỗi chặn | thử |", "|---|---|---|---|---|---|---|---|---|"]
    for r in tr["passes"]:
        p, s = r["pass"], r["stats"]
        L.append(f"| {p['id']} | {p['lines'][0]}–{p['lines'][1]} | {','.join(map(str, p['scenes']))} | {p['han']} | {s['syllables']} | "
                 f"{s['ratio']} | {s['coverage']:.0%} | {r['blocking']} | {len(r.get('attempts') or [])} |")
    L += ["", "## Hồi (bản nâng)", ""]
    for a in drm["acts"]:
        L.append(f"- Hồi {a['act']} (cảnh {a['scenes'][0]}–{a['scenes'][-1]}): chọn **{a['chosen']}**, {a['syl_faithful']} → "
                 f"{a['syl_dramatized']} âm tiết; chấm cặp: {a['judge'].get('better')} ({'; '.join(a['judge'].get('reasons') or [])[:200]})")
    L += ["", "## Lỗi còn lại theo loại", ""]
    by = _by_check(v["failures"])
    for k, r in sorted(by.items()):
        L.append(f"- {k}: " + ", ".join(f"{s} {n}" for s, n in sorted(r.items())))
    L += ["", "### Lỗi chặn", ""]
    L += [f"- [{f['severity']}] {f['check']}" + (f" ({f['where']})" if f.get('where') else '') + f": {f['msg']}" + (f" — \"{f.get('quote', '')[:80]}\"" if f.get("quote") else "")
          + (f" (dòng {f['line']})" if f.get("line") else "") for f in gates.blocking(v["failures"])[:80]]
    L += ["", "## Vòng sửa G2", ""] + [f"- vòng {r['round']}: {r['blocking']} lỗi chặn, S1/S2 {r['s1s2']}" for r in rounds]
    L += ["", f"## Cần duyệt ({len(loc.get('needs_review') or [])})", ""] + [f"- [{r['kind']}] {r['msg']}" for r in loc.get("needs_review") or []]
    L += ["", "## Bảng xưng hô", ""] + [f"- {a['a']} gọi {a['b']} \"{a['a_goi_b']}\", xưng \"{a['a_xung']}\"" for a in loc["address"]]
    L += ["", "## Gia phả", "", family_md(bible_view(loc))]
    L += ["", "## Lượt gọi LLM và thời gian", "", f"- Tổng: {calls['llm_calls']} lượt, {calls['llm_seconds']:.0f} giây gọi LLM", ""]
    L += [f"- {k}: {r['calls']} lượt, {r['seconds']:.0f} s" for k, r in sorted(calls["by_step"].items())]
    md = "\n".join(L) + "\n"
    write_text(ctx.p("report.md"), md)
    write_text(ctx.st.p("remake", "report.md"), md)
    write_text(ctx.st.p("family.md"), family_md(bible_view(loc)))
