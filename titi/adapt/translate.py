"""Mục 5 + 6 — DỊCH CHUYỂN THỂ THEO CẢNH (script_faithful.txt) và KIỂM NGAY SAU MỖI LƯỢT (G1).

Mỗi lượt 1–3 cảnh liền nhau (~1.200–1.500 ký tự Hán), model mạnh; đầu vào: TOÀN VĂN các cảnh đó, bảng Việt hóa (phần liên quan),
sổ trạng thái, ~400 chữ Việt cuối của lượt trước. Mỗi dòng Việt ghi ⟦n⟧ = câu nguồn nó dịch → bản đồ phủ dòng.
G1 ngay sau lượt: CỨNG (code) phủ dòng 100%, tỉ lệ âm tiết/Hán, tên/tiền/xưng hô/dấu vết TQ/từ ngoại lai/tag; TRUNG THÀNH (LLM rẻ,
chỉ đọc); QUYẾT TOÁN (LLM rẻ trích nguyên văn, code so sổ). Lệch → viết lại đúng lượt đó (tối đa translate.max_rewrites lần).
"""
from __future__ import annotations

import json
import re

from ..textnorm import syllables
from ..util import TitiError, log, nfc, read_text, write_text
from . import hard
from .clean import load_clean
from .common import Ctx, acfg, han_count, quote_in, text_sha, tpl
from .ledger import apply, ent_keys, expected, settle, summary, vn_ids

MARK = re.compile(r"\s*⟦([0-9,\-–\s]+)⟧\s*$")
FAIL_SEV = {"S1", "S2", "chặn"}


def code_sha() -> str:
    """Băm mã kiểm + cấu hình: sửa luật kiểm thì kết quả lượt cũ (lưu trong passes/) được kiểm lại (bản dịch vẫn lấy từ cache)."""
    from ..util import ROOT
    files = sorted((ROOT / "titi" / "adapt").glob("*.py")) + sorted((ROOT / "prompts").glob("adapt_*.md")) + [ROOT / "titi" / "lint.py", ROOT / "titi" / "kinship.py",
                                                               ROOT / "config" / "adapt.yaml", ROOT / "config" / "vn_guard.yaml"]
    return text_sha("".join(f.read_text(encoding="utf-8") for f in files if f.exists()))[:16]


# ---------------- chia lượt ----------------
def plan_passes(smap: dict, sents: list[dict], end_line: int | None = None) -> list[dict]:
    T = acfg()["translate"]
    lo, hi = T.get("pass_chars", [1200, 1500])
    mx = int(T.get("max_scenes_per_pass", 3))
    han = {s["n"]: han_count(s["zh"]) for s in sents}
    units = []        # (scene_id, from, to, starts_scene) — cảnh dài cắt theo câu
    for sc in smap["scenes"]:
        if end_line and sc["from"] > end_line:
            break
        a, b = sc["from"], min(sc["to"], end_line or sc["to"])
        n, start = 0, a
        for i in range(a, b + 1):
            n += han.get(i, 0)
            if n >= hi and i < b:
                units.append((sc["id"], start, i, start == a))
                start, n = i + 1, 0
        units.append((sc["id"], start, b, start == a))
    passes, cur, n = [], [], 0
    for u in units:
        h = sum(han.get(i, 0) for i in range(u[1], u[2] + 1))
        if cur and (n + h > hi or len({x[0] for x in cur}) >= mx and u[0] not in {x[0] for x in cur}) and n >= lo * 0.5:
            passes.append(cur)
            cur, n = [], 0
        cur.append(u)
        n += h
        if n >= lo:
            passes.append(cur)
            cur, n = [], 0
    if cur:
        passes.append(cur)
    out = []
    for k, p in enumerate(passes, 1):
        out.append({"id": k, "scenes": list(dict.fromkeys(u[0] for u in p)), "starts": [u[0] for u in p if u[3]],
                    "lines": [p[0][1], p[-1][2]], "han": sum(han.get(i, 0) for i in range(p[0][1], p[-1][2] + 1))})
    return out


# ---------------- bảng Việt hóa rút gọn cho một lượt ----------------
def first_lines(sents: list[dict], al: dict) -> dict[str, int]:
    out: dict[str, int] = {}
    for e in al["entities"]:
        if e["type"] != "người":
            continue
        for s in sents:
            if s.get("speaker") == e["id"] or (e["id"] != al["narrator"]["entity"] and any(v in s["zh"] for v in e["variants"])):
                out[e["id"]] = s["n"]
                break
    return out


def loc_for_pass(loc: dict, al: dict, sents: list[dict], p: dict, firsts: dict) -> tuple[str, list[str]]:
    a, b = p["lines"]
    seg = [s for s in sents if a <= s["n"] <= b]
    zh = "".join(s["zh"] for s in seg)
    ids = {s.get("speaker") for s in seg} | {s.get("listener") for s in seg}
    byent = {x["entity"]: x for x in loc["persons"]}
    rel = []
    for pe in loc["persons"]:
        if pe["entity"] in ids or pe["narrator"] or any(v in zh for v in pe["variants"]):
            rel.append(pe)
    intro_here = [pe["key"] for pe in rel if a <= firsts.get(pe["entity"], 10 ** 9) <= b]
    keys = {pe["key"] for pe in rel}
    L = ["NHÂN VẬT (key · họ tên · tên gọi · giới · tuổi · vai · tên gốc):"]
    for pe in rel:
        L.append(f"- {pe['key']} · {pe['name']} · {pe['given']} · {pe['gender']} · {pe['age']} · {pe['role_vn']} ({pe['role_short']}) · "
                 f"{'/'.join(pe['variants'][:4])}" + (" · NGƯỜI KỂ (tôi)" if pe["narrator"] else ""))
    if intro_here:
        L.append("GIỚI THIỆU Ở ĐOẠN NÀY (lần đầu xuất hiện trong truyện): " + "; ".join(
            f"{k}: \"{next(x['intro'] for x in rel if x['key'] == k)}\"" for k in intro_here))
    L.append("XƯNG HÔ (X gọi Y / X xưng) — dùng đúng, một cặp một cách:")
    for r in loc["address"]:
        if r["a"] in keys and r["b"] in keys:
            L.append(f"- {r['a']} gọi {r['b']} \"{r['a_goi_b']}\", xưng \"{r['a_xung']}\"")
    from ..kinship import Family
    F = Family.from_bible({"family": loc["family"], "characters": []})
    for x in keys:
        for y in keys:
            if x != y and F and F.relation(x, y):
                r = F.relation(x, y)
                L.append(f"- {x} gọi {y} \"{r.address}\" ({r.label})")
    cs = [c for c in loc["companies"] if any(v in zh for v in c["variants"])]
    ps = [x for x in loc["places"] if any(v in zh for v in x["variants"])]
    if cs or ps:
        L.append("CÔNG TY / ĐỊA DANH: " + "; ".join(f"{c['src']} → {c['vn']}" for c in cs + ps))
    L.append(f"TIỀN (chỉ dùng các số này; nguồn → Việt): " + "; ".join(f"{'/'.join(m['zh'][:2])} → {m['words']}" for m in loc["money"]))
    ms = [m for m in loc["mechanisms"] if any(a <= int(n) <= b for n in m.get("lines") or [])]
    for m in ms:
        L.append(f"CƠ CHẾ {m['key']}: {m.get('vn') or ''} — {m.get('rule') or m.get('new_mechanism') or ''} Truyện dùng: {m.get('how')} "
                 f"KHÔNG viết: {'; '.join(m.get('must_not') or [])}")
    ts = [t for t in loc["terms"] if t["src"] in zh]
    if ts:
        L.append("THUẬT NGỮ: " + "; ".join(f"{t['src']} → {t['vn']}" for t in ts))
    if loc.get("lexicon"):
        L.append("TỪ NGOẠI LAI được dùng: " + ", ".join(loc["lexicon"]))
    L.append("MÃ CẢNH: " + "; ".join(f"cảnh {sid}: {loc['scene_codes'].get(str(sid), 'office_open')}" for sid in p["scenes"]))
    return "\n".join(L), intro_here


def source_rows(sents: list[dict], p: dict, keys: dict) -> str:
    a, b = p["lines"]
    return "\n".join(f"{s['n']} · {keys.get(s['speaker'], s['speaker'] or '-')}→{keys.get(s['listener'], s['listener'] or '-')} · "
                     f"{s['kind']} · {s['zh']}" for s in sents if a <= s["n"] <= b)


# ---------------- tách dấu phủ ----------------
def parse_marked(raw: str) -> dict:
    """Bản có ⟦n⟧ → {text (không dấu), cover: {dòng_việt: [n…]}, merged: {n: lý do}, unmarked: [dòng]}"""
    body, _, mg = nfc(raw).partition("=== GỘP ===")
    merged = {}
    for l in mg.splitlines():
        m = re.match(r"\s*(\d+)\s*[:：]\s*(.+)", l)
        if m:
            merged[int(m[1])] = m[2].strip()
    out, cover, unmarked = [], {}, []
    for l in body.strip().splitlines():
        l = l.rstrip()
        if not l.strip() or l.strip().startswith("```"):
            continue
        m = MARK.search(l)
        clean = MARK.sub("", l).rstrip() if m else l
        out.append(clean)
        if m:
            ns = []
            for part in re.split(r"[,\s]+", m[1].replace("–", "-")):
                if "-" in part:
                    x, _, y = part.partition("-")
                    if x.isdigit() and y.isdigit() and int(y) >= int(x) and int(y) - int(x) < 40:
                        ns += list(range(int(x), int(y) + 1))
                elif part.isdigit():
                    ns.append(int(part))
            cover[len(out)] = ns
        elif clean.strip().startswith(("[DẪN]", "[NAM", "[NỮ")):
            unmarked.append(len(out))
    return {"text": "\n".join(out) + "\n", "cover": cover, "merged": merged, "unmarked": unmarked}


AUTOFIX_G1 = {"lời thoại", "danh xưng", "giới thiệu", "xưng hô"}


def local_autofix(ctx: Ctx, bible: dict, parsed: dict, prev_text: str) -> dict:
    """Sửa tất định (titi/autofix.py: chèn câu giới thiệu, thêm @người_nghe, danh xưng/xưng hô khi chỉ một cách đúng) trên
    phần mới của lượt — chỉ nhận khi phần trước không đổi; dấu phủ ⟦n⟧ giữ theo nội dung dòng."""
    from ..autofix import autofix
    full = (prev_text or "") + parsed["text"]
    new, log_ = autofix(ctx.cfg, bible, full, None, only=AUTOFIX_G1)
    if new == full or not new.startswith(prev_text or ""):
        return parsed
    text = new[len(prev_text or ""):]
    old_lines = parsed["text"].splitlines()
    pool: dict[str, list[list[int]]] = {}
    for i, l in enumerate(old_lines, 1):
        if i in parsed["cover"]:
            pool.setdefault(l, []).append(parsed["cover"][i])
    cover, unmarked = {}, []
    for i, l in enumerate(text.splitlines(), 1):
        if pool.get(l):
            cover[i] = pool[l].pop(0)
        elif l.startswith(("[DẪN]", "[NAM", "[NỮ")):
            unmarked.append(i)
    lost = [n for v in pool.values() for ns in v for n in ns]       # dòng bị sửa chữ: giữ phủ theo vị trí cũ
    if lost:
        cover[0] = lost
    return {**parsed, "text": text, "cover": cover, "unmarked": unmarked, "autofix": log_}


# ---------------- G1 cứng ----------------
def g1_hard(ctx: Ctx, loc: dict, bible: dict, p: dict, parsed: dict, prev_text: str) -> tuple[list[dict], dict]:
    a, b = p["lines"]
    text = parsed["text"]
    fail = []
    need = set(range(a, b + 1))
    covered = {n for ns in parsed["cover"].values() for n in ns}
    outside = sorted(n for n in covered if n not in need)
    merged = {n: r for n, r in parsed["merged"].items() if n in need}
    bad_merge = [n for n in merged if not ({n - 1, n + 1} & covered)]
    miss = sorted(need - covered - set(merged))
    cov = (len(need) - len(miss)) / max(1, len(need))
    if miss:
        fail.append({"check": "phủ_dòng", "severity": "chặn", "msg": f"câu nguồn chưa dịch: {miss[:30]}", "line": 0, "src_lines": miss})
    if outside:
        fail.append({"check": "phủ_dòng", "severity": "S3", "msg": f"dấu ⟦⟧ trỏ ra ngoài đoạn: {outside[:10]}", "line": 0})
    for n in bad_merge:
        fail.append({"check": "phủ_dòng", "severity": "chặn", "msg": f"câu {n} khai 'gộp vì lặp ý' nhưng câu kề không được dịch", "line": 0})
    speech = [l for l in text.splitlines() if l.startswith(("[DẪN]", "[NAM", "[NỮ"))]
    syl = sum(syllables(re.sub(r"^\[[^\]]*\]\s*", "", l)) for l in speech)
    ratio = syl / max(1, p["han"])
    lo, hi = acfg()["translate"].get("ratio", [0.9, 1.8])
    if not lo <= ratio <= hi:
        fail.append({"check": "tỉ_lệ", "severity": "chặn", "msg": f"tỉ lệ âm tiết/Hán {ratio:.2f} ngoài {lo}–{hi} "
                     f"({'thấp = tóm tắt' if ratio < lo else 'cao = độn'})", "line": 0})
    un_syl = sum(syllables(re.sub(r"^\[[^\]]*\]\s*", "", text.splitlines()[i - 1])) for i in parsed["unmarked"])
    if syl and un_syl / syl > 0.15:
        fail.append({"check": "phủ_dòng", "severity": "chặn", "msg": f"{un_syl / syl:.0%} lời không ghi câu nguồn ⟦n⟧ (nghi thêm ý)", "line": 0})
    off = len(prev_text.splitlines()) if prev_text else 0
    lines = [(off + i, l) for i, l in enumerate(text.splitlines(), 1) if l.startswith(("[DẪN]", "[NAM", "[NỮ"))]
    fail += hard.han_traces(lines) + hard.cn_traces(lines) + hard.strange_names(lines, loc) + hard.latin_readings(lines, loc)
    fail += hard.digits(lines) + hard.money_in_table(lines, loc)
    exp_money = {int(m["vnd"]) for m in loc["money"] if any(a <= int(x or 0) <= b for x in m.get("lines") or [])}
    have = hard.money_values(text)
    for v in sorted(exp_money - have):
        w = next(m["words"] for m in loc["money"] if int(m["vnd"]) == v)
        fail.append({"check": "tiền", "severity": "chặn", "msg": f"nguồn có số tiền này trong đoạn mà bản Việt không nói: {w}", "line": 0})
    full = (prev_text or "") + text
    fail += hard.lint_issues(ctx.cfg, full, bible, hard.LINT_RULES_G1, (off + 1, off + len(text.splitlines())))
    beats = [int(x) for x in re.findall(r"^\[BEAT:(\d+)\]", text, re.M)]
    if beats != p["starts"]:
        fail.append({"check": "lint:cú_pháp", "severity": "chặn", "msg": f"[BEAT] phải đúng các cảnh bắt đầu ở đoạn này {p['starts']}, "
                     f"bản dịch có {beats}", "line": 0})
    return fail, {"coverage": round(cov, 4), "ratio": round(ratio, 3), "syllables": syl, "han": p["han"], "missing": miss,
                  "merged": merged}


def g1_faithful(ctx: Ctx, loc: dict, sents: list[dict], p: dict, raw_marked: str, keys: dict) -> list[dict]:
    a, b = p["lines"]
    vi = "\n".join(f"{i} · {l}" for i, l in enumerate(nfc(raw_marked).split("=== GỘP ===")[0].strip().splitlines(), 1))
    names = "; ".join(f"{'/'.join(x['variants'][:8])}→{x.get('name') or x.get('vn')}" for x in loc['persons'] + loc['companies'] + loc.get('orgs', []) + loc['places'])
    money = "; ".join(f"{'/'.join(m['zh'][:1])}→{m['words']}" for m in loc["money"])
    roles = "; ".join(f"{x['given']}: {x['role_vn']}" for x in loc["persons"])
    d = ctx.llm(tpl("adapt_faithful", LOC=f"Tên: {names}. Vai: {roles}. Tiền: {money}.", SOURCE=source_rows(sents, p, keys), VI=vi),
                role="check", step="G1.faithful", as_json=True,
                validate=lambda d: (isinstance(d.get("issues"), list) or (_ for _ in ()).throw(AssertionError("thiếu issues"))))
    out = []
    plain = re.sub(r"⟦[^⟧]*⟧", "", vi)
    for i in d.get("issues") or []:
        sev = i.get("severity") if i.get("severity") in ("S1", "S2", "S3", "S4") else "S3"
        q = str(i.get("quote_vi") or "")
        if i.get("type") != "thiếu_ý" and q and not quote_in(q, plain):
            sev, note = "S4", " (trích không đúng nguyên văn — không tính)"
        else:
            note = ""
        out.append({"check": "trung_thành", "type": i.get("type"), "severity": sev, "msg": f"{i.get('type')}: {i.get('problem')}{note}",
                    "fix": i.get("fix") or "", "line": 0, "src_lines": i.get("src_lines") or [], "quote": q,
                    "quote_src": i.get("quote_src") or ""})
    return out


# ---------------- một lượt ----------------
def _fix_note(fails: list[dict], prev_marked: str) -> str:
    rows = [f"- [{f['severity']}] {f['check']}: {f['msg']}" + (f" — \"{f['quote']}\"" if f.get("quote") else "")
            + (f" → {f['fix']}" if f.get("fix") else "") for f in fails if f["severity"] in FAIL_SEV][:40]
    return ("\nBẢN TRƯỚC BỊ LỖI — viết lại TOÀN BỘ đoạn, sửa đúng các lỗi sau, giữ nguyên phần đã đúng (kể cả mọi câu giới thiệu tên + vai và dấu ⟦n⟧):\n" + "\n".join(rows)
            + "\n<previous>\n" + prev_marked.strip() + "\n</previous>\n")


def run_pass(ctx: Ctx, loc: dict, bible: dict, al: dict, smap: dict, sents: list[dict], p: dict, firsts: dict, keys: dict,
             prev_text: str, ledger: dict) -> dict:
    T = acfg()["translate"]
    locs, intro_here = loc_for_pass(loc, al, sents, p, firsts)
    tail = (prev_text or "")[-int(T.get("tail_chars", 400)):]
    scenes = ", ".join(f"{sid} ({'bắt đầu — viết [BEAT:%d]' % sid if sid in p['starts'] else 'tiếp cảnh trước, KHÔNG viết [BEAT]'})"
                       for sid in p["scenes"])
    fx = ", ".join(sorted(__import__("titi.lint", fromlist=["sfx_allowed"]).sfx_allowed(ctx.cfg)))
    exp = expected(smap, loc, set(range(p["lines"][0], p["lines"][1] + 1)), ledger.get("day"))
    best, attempts = None, []
    note = ""
    for k in range(int(T.get("max_rewrites", 2)) + 1):
        prompt = tpl("adapt_translate", LOC=locs, LEDGER=summary(ledger), TAIL=tail or "(đầu truyện)", SCENES=scenes,
                     SOURCE=source_rows(sents, p, keys), FIX_NOTE=note, EMOTIONS=", ".join(ctx.cfg.emotions), SFX=fx)
        raw = ctx.llm(prompt, role="write", step=f"G1.write p{p['id']}" + (f" r{k}" if k else ""))
        parsed = local_autofix(ctx, bible, parse_marked(raw), prev_text)
        fails, stats = g1_hard(ctx, loc, bible, p, parsed, prev_text)
        hard_block = [f for f in fails if f["severity"] in FAIL_SEV]
        if not hard_block or k == int(T.get("max_rewrites", 2)):
            fails += g1_faithful(ctx, loc, sents, p, raw, keys)
            off = len(prev_text.splitlines()) if prev_text else 0
            sl = [(off + i, l) for i, l in enumerate(parsed["text"].splitlines(), 1) if l.startswith(("[DẪN]", "[NAM", "[NỮ"))]
            st = settle(ctx, loc, exp, sl, f"G1.settle p{p['id']}", extra_blocks=False)
            fails += st["findings"]
        else:
            st = None
        nblock = sum(1 for f in fails if f["severity"] in FAIL_SEV)
        attempts.append({"try": k, "blocking": nblock, "stats": stats, "fails": fails})
        log(f"  lượt {p['id']} (câu {p['lines'][0]}–{p['lines'][1]}, cảnh {p['scenes']}) thử {k}: tỉ lệ {stats['ratio']}, "
            f"phủ {stats['coverage']:.0%}, {nblock} lỗi chặn")
        if best is None or nblock < best["blocking"] or (nblock == best["blocking"] and st is not None and best.get("settle") is None):
            best = {"raw": raw, "parsed": parsed, "fails": fails, "stats": stats, "blocking": nblock, "settle": st, "try": k}
        if nblock == 0:
            break
        note = _fix_note(fails, raw)
    if best["settle"] is None:      # bản tốt nhất chưa qua kiểm mềm (dừng sớm) → kiểm cho đủ
        best["fails"] += g1_faithful(ctx, loc, sents, p, best["raw"], keys)
        off = len(prev_text.splitlines()) if prev_text else 0
        sl = [(off + i, l) for i, l in enumerate(best["parsed"]["text"].splitlines(), 1) if l.startswith(("[DẪN]", "[NAM", "[NỮ"))]
        best["settle"] = settle(ctx, loc, exp, sl, f"G1.settle p{p['id']}", extra_blocks=False)
        best["fails"] += best["settle"]["findings"]
        best["blocking"] = sum(1 for f in best["fails"] if f["severity"] in FAIL_SEV)
    new_ledger = apply(ledger, exp, best["settle"]["found"])
    return {"pass": p, "text": best["parsed"]["text"], "marked": best["raw"], "cover": best["parsed"]["cover"],
            "merged": best["parsed"]["merged"], "stats": best["stats"], "failures": best["fails"], "blocking": best["blocking"],
            "expected": exp, "found": best["settle"]["found"], "extra": best["settle"]["extra"], "ledger_after": new_ledger,
            "attempts": [{k: v for k, v in a.items() if k != "fails"} for a in attempts], "intro_here": intro_here, "chosen_try": best["try"]}


def run_translate(ctx: Ctx, end_line: int | None = None) -> dict:
    """Dịch lần lượt từng lượt (tuần tự: cần đuôi lượt trước + sổ). Đã có kết quả cùng mã băm đầu vào → dùng lại."""
    loc, smap, al = ctx.read("localization.json"), ctx.read("source_map.json"), ctx.read("aliases.json")
    sents = load_clean(ctx)
    if not loc:
        raise TitiError("Chưa có localization.json")
    from .localize import bible_view
    bible = bible_view(loc)
    passes = plan_passes(smap, sents, end_line)
    firsts = first_lines(sents, al)
    keys = ent_keys(loc)
    loc_sha = text_sha(json.dumps(loc, ensure_ascii=False, sort_keys=True))
    log(f"G1 · dịch theo cảnh: {len(passes)} lượt (tới câu {end_line or sents[-1]['n']})")
    prev_text, ledger, results = "", {"day": 0}, []
    (ctx.p("passes")).mkdir(exist_ok=True)
    for p in passes:
        key = text_sha(f"{loc_sha}|{json.dumps(p)}|{text_sha(prev_text)}|{code_sha()}")
        f = ctx.p("passes", f"pass_{p['id']:02d}.json")
        old = ctx.read(f"passes/pass_{p['id']:02d}.json") if f.exists() else {}
        if old.get("key") == key:
            r = old
        else:
            r = run_pass(ctx, loc, bible, al, smap, sents, p, firsts, keys, prev_text, ledger)
            r["key"] = key
            ctx.write(f"passes/pass_{p['id']:02d}.json", r)
        results.append(r)
        prev_text += r["text"]
        ledger = r["ledger_after"]
    write_text(ctx.p("script_faithful.txt"), prev_text)
    ctx.write("ledger.json", ledger)
    fmap = {"passes": [{"id": r["pass"]["id"], "lines": r["pass"]["lines"], "scenes": r["pass"]["scenes"], "stats": r["stats"],
                        "blocking": r["blocking"]} for r in results]}
    ctx.write("faithful_map.json", fmap)
    return {"passes": results, "text": prev_text, "ledger": ledger}


_ = (read_text, vn_ids)
