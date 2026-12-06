"""Mục 3–5 — DỊCH + VIẾT CHO TAI NGHE theo lượt, KIỂM mỗi lượt, SỬA THEO CÂU (docs/ADAPT.md).

- Lượt = 1–3 cảnh liền nhau (cảnh lấy từ bước làm sạch, `clean.load_scenes`). Một lượt model mạnh dịch ĐỦ ý từng câu và viết luôn
  để NGHE bằng MỘT giọng; mỗi dòng ghi ⟦n⟧ = câu nguồn nó dịch (kiểm phủ dòng).
- Kiểm (a) CODE `code_checks`: phủ ⟦n⟧, chữ Hán / dấu vết Trung, tên lạ, từ ngoại lai, tiền đúng bảng, số bằng chữ, câu trùng /
  gần trùng, tag + xưng hô + gia phả (lint); (b) MỘT lượt model (`check`, sonnet) gộp: thiếu/sai ý, sai người nói, chỗ nghe
  một giọng không biết ai nói, lệch bảng — lỗi theo id câu, mức S1/S2/S3.
- Sửa theo câu 1 vòng (`fix_lines`): model chỉ trả các câu có id trong danh sách lỗi; code so theo id (linefix) — đổi câu ngoài
  danh sách thì hủy lần sửa. Lỗi còn lại thành cảnh báo, không lặp tiếp.
id câu = số dòng (1-based) trong bản đang xét (lượt: trong lượt; toàn truyện: trong cả kịch bản).
"""
from __future__ import annotations

import difflib
import json
import re

from ..textnorm import syllables
from ..util import TitiError, log, nfc
from . import hard
from .clean import load_clean, load_scenes
from .common import SPEECH, Ctx, acfg, bench_thresholds, ent_keys, han_count, quote_in, speech_text, text_sha, tpl
from .linefix import LineFixError, apply_fixes

MARK = re.compile(r"\s*⟦([0-9,\-–\s]+)⟧\s*$")
LINT_RULES = {"cú_pháp", "mã_cảnh", "mã_env", "mã_sfx", "nhân_vật", "cảm_xúc", "gia_phả", "xưng_hô", "danh_xưng",
              "gọi_tên_lẻ"}
CHECK_TYPES = {"thiếu_ý", "sai_ý", "thêm_ý", "sai_người_nói", "không_rõ_ai_nói", "lệch_bảng", "sai_giới", "lệch_mức_độ", "hán_việt_khó",
               "lệch_thời_đại"}
ALWAYS_S1 = {"lệch_thời_đại"}      # lệch thời đại (cả hai chiều) = lỗi chặn S1, sửa theo câu (chủ kênh 03/12/2026 sau p004)


def code_sha() -> str:
    """Băm mã + prompt + cấu hình — CHỈ để báo cáo; KHÔNG dùng làm khóa cache (chủ kênh 02/12/2026: khóa = model + prompt + dữ liệu
    vào; sửa code kiểm thì chỉ chạy lại phần kiểm ở cổng G2 trên văn bản đã có, không sinh lại văn bản)."""
    from ..util import ROOT
    files = sorted((ROOT / "titi" / "adapt").glob("*.py")) + sorted((ROOT / "prompts").glob("adapt_*.md")) + [
        ROOT / "titi" / "lint.py", ROOT / "titi" / "kinship.py", ROOT / "config" / "adapt.yaml", ROOT / "config" / "vn_guard.yaml"]
    return text_sha("".join(f.read_text(encoding="utf-8") for f in files if f.exists()))[:16]


# ---------------- chia lượt ----------------
def plan_passes(smap: dict, sents: list[dict], end_line: int | None = None, start_line: int = 1) -> list[dict]:
    """smap: {"scenes": [{id, from, to}]}. Cảnh dài cắt theo câu; mỗi lượt ≤ max_scenes_per_pass cảnh, ~pass_chars ký tự Hán.
    start_line > 1: tập sau (bắt đầu ở cảnh đầu của tập)."""
    T = acfg()["translate"]
    lo, hi = T.get("pass_chars", [1600, 2200])
    mx = int(T.get("max_scenes_per_pass", 3))
    han = {s["n"]: han_count(s["zh"]) for s in sents}
    units = []        # (scene_id, from, to, starts_scene)
    for sc in smap["scenes"]:
        if end_line and sc["from"] > end_line:
            break
        if sc["to"] < start_line:
            continue
        a, b = max(sc["from"], start_line), min(sc["to"], end_line or sc["to"])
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
    return [{"id": k, "scenes": list(dict.fromkeys(u[0] for u in p)), "starts": [u[0] for u in p if u[3]],
             "lines": [p[0][1], p[-1][2]], "han": sum(han.get(i, 0) for i in range(p[0][1], p[-1][2] + 1))}
            for k, p in enumerate(passes, 1)]


# ---------------- dấu phủ ----------------
def split_raw(raw: str) -> tuple[list[str], dict[int, str]]:
    """Bản model trả → (dòng thân bài CÒN ⟦n⟧, {n: lý do gộp})."""
    body, _, mg = nfc(raw).partition("=== GỘP ===")
    merged = {}
    for l in mg.splitlines():
        m = re.match(r"\s*(\d+)\s*[:：]\s*(.+)", l)
        if m:
            merged[int(m[1])] = m[2].strip()
    lines = [l.rstrip() for l in body.strip().splitlines() if l.strip() and not l.strip().startswith("```")]
    return lines, merged


def marks_of(line: str) -> list[int]:
    m = MARK.search(line)
    if not m:
        return []
    ns = []
    for part in re.split(r"[,\s]+", m[1].replace("–", "-")):
        if "-" in part:
            x, _, y = part.partition("-")
            if x.isdigit() and y.isdigit() and int(y) >= int(x) and int(y) - int(x) < 40:
                ns += list(range(int(x), int(y) + 1))
        elif part.isdigit():
            ns.append(int(part))
    return ns


def place_beats(lines: list[str], scenes: list[dict], a: int, b: int) -> list[str]:
    """[BEAT] là CẤU TRÚC, code đặt (model không đánh số được khi một lượt bắt đầu giữa cảnh → trùng số / nhịp rỗng): bỏ mọi
    [BEAT:*] model viết, chèn [BEAT:id] trước câu đầu tiên (theo ⟦n⟧) của mỗi cảnh nguồn BẮT ĐẦU trong lượt [a, b]; lùi qua các
    dòng tag [SCENE]/[NL]/[NGẮT] ngay trước câu đó để [BEAT] (và [AD_BREAK] đặt trước nó) đứng đầu cảnh."""
    out = [l for l in lines if not l.startswith("[BEAT:")]
    pos = []
    for sc in scenes:
        if not a <= int(sc["from"]) <= b:
            continue
        i = next((k for k, l in enumerate(out) if marks_of(l) and max(marks_of(l)) >= int(sc["from"])), None)
        if i is None:
            continue
        while i > 0 and out[i - 1].startswith(("[SCENE:", "[NL:", "[NGẮT:")):   # tag đầu cảnh đi sau [BEAT]
            i -= 1
        pos.append((i, int(sc["id"])))
    for i, sid in sorted(set(pos), reverse=True):
        out.insert(i, f"[BEAT:{sid}]")
    return out


def fix_scene_codes(lines: list[str], table: dict, valid) -> tuple[list[str], list[tuple[int, str, str]]]:
    """[SCENE:x] với x ngoài config/scenes.yaml (model tự đặt, vd. p001 "rừng") → mã của cảnh nguồn đó trong bảng Việt hóa
    (`scene_codes`, theo [BEAT:n] đứng trước; [BEAT:0] / chưa có BEAT → mã cảnh đầu bảng). Trả (dòng, [(id dòng, cũ, mới)])."""
    valid = set(valid)
    first = next((v for _, v in sorted(table.items(), key=lambda kv: int(kv[0])) if v in valid), None) or sorted(valid)[0]
    cur, out, changed = None, [], []
    for i, l in enumerate(lines, 1):
        b = re.match(r"^\[BEAT:(\d+)\]", l)
        if b:
            cur = b[1]
        m = re.match(r"^\[SCENE:([^\]]+)\]\s*$", l)
        if m and m[1].strip() not in valid:
            new = table.get(cur) if table.get(cur) in valid else first
            changed.append((i, m[1], new))
            l = f"[SCENE:{new}]"
        out.append(l)
    return out, changed


def parse_lines(lines: list[str], merged: dict | None = None) -> dict:
    """Dòng có ⟦n⟧ → {text (không dấu), lines (còn dấu), cover {id: [n…]}, merged, unmarked [id]}."""
    out, cover, unmarked = [], {}, []
    for l in lines:
        clean = MARK.sub("", l).rstrip()
        out.append(clean)
        ns = marks_of(l)
        if ns:
            cover[len(out)] = ns
        elif clean.strip().startswith(SPEECH):
            unmarked.append(len(out))
    return {"text": "\n".join(out) + "\n" if out else "", "lines": list(lines), "cover": cover, "merged": dict(merged or {}),
            "unmarked": unmarked}


def parse_marked(raw: str) -> dict:
    lines, merged = split_raw(raw)
    return parse_lines(lines, merged)


# ---------------- bảng Việt hóa rút gọn cho một lượt ----------------
def loc_for_pass(loc: dict, sents: list[dict], p: dict, vi_only: bool = False) -> str:
    """Bảng Việt hóa rút gọn cho một lượt. vi_only: bỏ mọi chữ Hán (tên gốc, tiền / thuật ngữ nguồn) — bước viết lại (hai bước)
    không được thấy tiếng Trung."""
    a, b = p["lines"]
    seg = [s for s in sents if a <= s["n"] <= b]
    zh = "".join(s["zh"] for s in seg)
    ids = {s.get("speaker") for s in seg} | {s.get("listener") for s in seg}
    rel = [pe for pe in loc["persons"] if pe["entity"] in ids or pe["narrator"] or any(v in zh for v in pe["variants"])]
    keys = {pe["key"] for pe in rel}
    from .era import era_block
    L = [era_block(loc, vi_only=vi_only), "NHÂN VẬT (key · họ tên · tên gọi · giới · tuổi · vai · tên gốc):"]
    for pe in rel:
        L.append(f"- {pe['key']} · {pe['name']} · {pe['given']} · {pe['gender']} · {pe['age']} · {pe['role_vn']} ({pe['role_short']})"
                 + ("" if vi_only else f" · {'/'.join(pe['variants'][:4])}") + (" · NGƯỜI KỂ (tôi)" if pe["narrator"] else ""))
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
                L.append(f"- {x} gọi {y} \"{r.address}\", xưng \"{r.self_term}\" ({r.label})"
                         + (f"; lời dẫn của {x} (người kể) nhắc {y} cũng chỉ bằng \"{r.address}\" / \"{r.address} {F.persons[y]['given']}\" "
                            f"hoặc vai, không đổi sang đại từ khác" if F.pov == x else "")
                         + (f" — KHÔNG gọi \"mẹ nuôi\"/\"bố nuôi\", lời dẫn không \"bà/ông {F.persons[y]['given']}\""
                            if r.label in ("vợ của bố", "chồng của mẹ", "mẹ kế", "cha dượng") else "")
                         + (f"; nguồn đổi cách gọi từ câu nguồn {sw.get('tu_cau')}: từ câu đó gọi \"{sw['goi']}\""
                            if (sw := F.switch_of(x, y)) else ""))
    cs = [c for c in loc["companies"] if any(v in zh for v in c["variants"])]
    ps = [x for x in loc["places"] if any(v in zh for v in x["variants"])]
    if cs or ps:
        L.append("CÔNG TY / ĐỊA DANH: " + "; ".join(c["vn"] if vi_only else f"{c['src']} → {c['vn']}" for c in cs + ps))
    if vi_only:
        L.append("TIỀN (chỉ dùng các số này): " + "; ".join(m["words"] for m in loc["money"]))
    else:
        L.append("TIỀN (chỉ dùng các số này; nguồn → Việt): " + "; ".join(f"{'/'.join(m['zh'][:2])} → {m['words']}" for m in loc["money"]))
    if loc["money"]:      # luật đơn vị tiền của kênh (chủ kênh 05/12/2026)
        L.append("ĐƠN VỊ TIỀN: chỉ đồng, chỉ / cây vàng, đô la — không lạng / lượng / nén / đĩnh / quan; chữ \"bạc\" chỉ còn trong cách "
                 "nói chung (tiền bạc, vàng bạc, túi bạc, bạc đãi), khoản tiền cụ thể nói đúng số và đơn vị trong bảng")
    for m in [m for m in loc["mechanisms"] if any(a <= int(n) <= b for n in m.get("lines") or [])]:
        L.append(f"CƠ CHẾ {m['key']}: {m.get('vn') or ''} — {m.get('rule') or m.get('new_mechanism') or ''} Truyện dùng: {m.get('how')} "
                 f"KHÔNG viết: {'; '.join(m.get('must_not') or [])}")
    ts = [t for t in loc["terms"] if t["src"] in zh]
    if ts:
        L.append("THUẬT NGỮ: " + "; ".join(t["vn"] if vi_only else f"{t['src']} → {t['vn']}" for t in ts))
    if loc.get("lexicon"):
        L.append("TỪ NGOẠI LAI được dùng: " + ", ".join(loc["lexicon"]))
    L.append("MÃ CẢNH: " + "; ".join(f"cảnh {sid}: {loc['scene_codes'].get(str(sid), 'office_open')}" for sid in p["scenes"]))
    return "\n".join(L)


def loc_brief(loc: dict) -> str:
    """Tóm tắt bảng cho các lượt kiểm / đọc: tên, vai, xưng hô, tiền."""
    names = "; ".join(f"{x['key']} = {x['name']} ({x['role_vn']}, {x['gender']}, {x['age']} tuổi{', NGƯỜI KỂ' if x['narrator'] else ''}; gốc "
                      f"{'/'.join(x['variants'][:3])})" for x in loc["persons"])
    other = "; ".join(f"{'/'.join(x['variants'][:2])} → {x['vn']}" for x in loc["companies"] + loc.get("orgs", []) + loc["places"])
    addr = "; ".join(f"{r['a']} gọi {r['b']} \"{r['a_goi_b']}\", xưng \"{r['a_xung']}\"" for r in loc["address"])
    money = "; ".join(f"{'/'.join(m['zh'][:1])} → {m['words']}" for m in loc["money"])
    from .era import era_block
    return (f"{era_block(loc)}\nNhân vật: {names}.\nCông ty/địa danh: {other or '(không)'}.\nXưng hô: {addr}.\n"
            f"Tiền: {money or '(không)'}.")


def source_rows(sents: list[dict], a: int, b: int, keys: dict) -> str:
    return "\n".join(f"{s['n']} · {keys.get(s['speaker'], s['speaker'] or '-')}→{keys.get(s['listener'], s['listener'] or '-')} · "
                     f"{s['kind']} · {s['zh']}" for s in sents if a <= s["n"] <= b)


def style_notes() -> str:
    """Nhịp câu / tỉ lệ thoại / cách báo người nói — lấy từ data/style/benchmark.json (không số cứng trong prompt)."""
    T = bench_thresholds()
    out = []
    s, s75 = T.get("sentence_syl_median") or {}, T.get("sentence_syl_p75") or {}
    if s and s75:
        out.append(f"Độ dài câu ở các truyện audio thắng: trung vị khoảng {s.get('target'):g} âm tiết, ba phần tư số câu không quá "
                   f"{s75.get('max'):g} âm tiết.")
    d = T.get("dialogue_share_sent") or {}
    if d:
        out.append(f"Lời thoại chiếm khoảng {d.get('min', 0):.0%}–{d.get('max', 0):.0%} số câu (theo nguồn, không ép).")
    at = T.get("attribution") or {}
    if at.get("truoc"):
        out.append(f"Ở truyện thắng, khoảng {at['truoc'].get('target', 0):.0%} câu thoại có lời dẫn nêu người nói NGAY TRƯỚC; phần còn lại "
                   f"rõ nhờ gọi tên/xưng hô hoặc ngữ cảnh; hầu như không đặt \"… anh ta nói\" SAU câu thoại.")
    return "\n".join(f"- {x}" for x in out) or "- (chưa có benchmark)"


def genre_text(loc: dict) -> str:
    g = loc.get("genre") or {}
    if not g.get("path"):
        return "(không có gói thể loại khớp motif)"
    from ..util import ROOT
    p = ROOT / g["path"]
    t = p.read_text(encoding="utf-8") if p.exists() else ""
    t = re.sub(r"<!--.*?-->", "", t, flags=re.S).strip()
    return f"Gói thể loại: {g.get('name')}\n{t}" if t else "(không có gói thể loại khớp motif)"


# ---------------- 4a: kiểm bằng CODE ----------------
def near_dups(lines: list[tuple[int, str]], th: float, min_syl: int, window: int = 80, src_same=None) -> list[dict]:
    """Câu lời trùng / gần trùng: trùng y hệt so cả phần đang xét; gần trùng so với `window` câu lời trước đó. src_same(n, m) → True
    khi câu NGUỒN của hai dòng cũng trùng / gần trùng (hồi tưởng, nhắc lại) → không phải lỗi (chủ kênh 02/12/2026 sau p002)."""
    out, seen, exact = [], [], {}
    for n, l in lines:
        t = re.sub(r"[^\w\s]", "", nfc(speech_text(l)).lower()).strip()
        if syllables(t) < min_syl:
            continue
        hit = (exact[t], 1.0) if t in exact else None
        if hit is None:
            for m, u in seen[-window:][::-1]:
                sm = difflib.SequenceMatcher(None, t, u)
                if sm.quick_ratio() >= th and sm.ratio() >= th:
                    hit = (m, sm.ratio())
                    break
        if hit and src_same and src_same(n, hit[0]):
            hit = None
        if hit:
            out.append({"check": "câu_trùng", "severity": "chặn", "msg": f"trùng / gần trùng câu {hit[0]} ({hit[1]:.0%})", "line": n,
                        "quote": speech_text(l)[:80]})
        exact.setdefault(t, n)
        seen.append((n, t))
    return out


def _src_same(ctx: Ctx, cover: dict, th: float):
    """→ hàm (id dòng, id dòng) → câu nguồn của hai dòng trùng / gần trùng (≥ th)."""
    try:
        zh = {s["n"]: s["zh"] for s in load_clean(ctx)}
    except Exception:  # noqa: BLE001 — chưa có nguồn đã làm sạch (test): không miễn
        return None

    def src(i):
        return re.sub(r"[^\w]", "", "".join(zh.get(n, "") for n in cover.get(i) or []))

    def same(a, b):
        x, y = src(a), src(b)
        return bool(x and y) and (x == y or difflib.SequenceMatcher(None, x, y).ratio() >= th)
    return same


def code_checks(ctx: Ctx, loc: dict, bible: dict, p: dict, parsed: dict, prev_text: str = "") -> tuple[list[dict], dict]:
    """Kiểm code một phần kịch bản (một lượt hoặc cả truyện). `line` trong phát hiện = id câu TRONG phần này (0 = không định vị)."""
    T = acfg()["translate"]
    a, b = p["lines"]
    text = parsed["text"]
    tl = text.splitlines()
    fail = []
    need = set(range(a, b + 1))
    covered = {n for ns in parsed["cover"].values() for n in ns}
    merged = {n: r for n, r in parsed["merged"].items() if n in need}
    miss = sorted(need - covered - set(merged))
    anchor = {}
    for i, ns in sorted(parsed["cover"].items()):
        for n in ns:
            anchor.setdefault(n, i)
    for n in miss:
        prev = max((x for x in anchor if x < n), default=None)
        fail.append({"check": "phủ_dòng", "severity": "chặn", "msg": f"câu nguồn {n} chưa dịch", "line": anchor.get(prev, 0) if prev else 0,
                     "src_lines": [n]})
    outside = sorted(n for n in covered if n not in need)
    if outside:
        fail.append({"check": "phủ_dòng", "severity": "S3", "msg": f"dấu ⟦⟧ trỏ ra ngoài đoạn: {outside[:10]}", "line": 0})
    for n in merged:
        if not ({n - 1, n + 1} & covered):
            fail.append({"check": "phủ_dòng", "severity": "chặn", "msg": f"câu {n} khai 'gộp vì lặp ý' nhưng câu kề không được dịch", "line": 0})
    speech = [(i, l) for i, l in enumerate(tl, 1) if l.startswith(SPEECH)]
    syl = sum(syllables(speech_text(l)) for _, l in speech)
    han = p.get("han") or 0
    ratio = syl / max(1, han)
    lo, hi = T.get("ratio_warn", [0.9, 1.8])
    if han and not lo <= ratio <= hi:
        fail.append({"check": "tỉ_lệ", "severity": "S3", "msg": f"tỉ lệ âm tiết/Hán {ratio:.2f} ngoài {lo}–{hi}", "line": 0})
    un_syl = sum(syllables(speech_text(tl[i - 1])) for i in parsed["unmarked"])
    if syl and un_syl / syl > float(T.get("unmarked_max", 0.15)):
        fail.append({"check": "phủ_dòng", "severity": "chặn", "msg": f"{un_syl / syl:.0%} lời không ghi câu nguồn ⟦n⟧ (nghi thêm ý)", "line": 0})
    fail += hard.han_traces(speech) + hard.cn_traces(speech) + hard.strange_names(speech, loc) + hard.latin_readings(speech, loc)
    fail += hard.digits(speech) + hard.money_in_table(speech, loc)
    from .viet import script_issues
    fail += script_issues(speech, loc)          # họ thống nhất, đơn vị tiền, cụm thời cổ trong truyện hiện đại
    have, low = hard.money_values(text), nfc(text).lower()
    gold = {v for l in text.splitlines() for _, v in hard.gold_amounts(hard._speech_only(l))}
    for m in loc["money"]:
        src = [int(x or 0) for x in m.get("lines") or []]
        said = (int(m["vnd"]) in have if int(m.get("vnd") or 0) else
                int(m["chi"]) in gold if int(m.get("chi") or 0) else nfc(str(m.get("words") or "")).lower() in low)  # cổ trang: chỉ / cây vàng
        if not said and any(a <= x <= b for x in src):
            n = min(x for x in src if a <= x <= b)
            fail.append({"check": "tiền", "severity": "chặn", "msg": f"nguồn câu {n} có số tiền mà bản Việt không nói: {m['words']}",
                         "line": anchor.get(n, 0), "src_lines": [n]})
    fail += near_dups(speech, float(T.get("near_dup", 0.88)), int(T.get("near_dup_min_syl", 6)), int(T.get("near_dup_window", 80)),
                      src_same=_src_same(ctx, parsed["cover"], float(T.get("near_dup", 0.88))))
    off = len(prev_text.splitlines()) if prev_text else 0
    for f in hard.lint_issues(ctx.cfg, (prev_text or "") + text, bible, LINT_RULES, (off + 1, off + len(tl))):
        fail.append({**f, "line": (f["line"] - off) if f.get("line") else 0})
    beats = [int(x) for x in re.findall(r"^\[BEAT:(\d+)\]", text, re.M) if x != "0"]
    if beats != p["starts"]:
        fail.append({"check": "lint:cú_pháp", "severity": "chặn", "msg": f"[BEAT] phải đúng các cảnh bắt đầu ở đoạn này {p['starts']}, "
                     f"bản viết có {beats}", "line": 0})
    return fail, {"coverage": round((len(need) - len(miss)) / max(1, len(need)), 4), "ratio": round(ratio, 3), "syllables": syl,
                  "han": han, "missing": miss, "merged": merged}


# ---------------- 4b: MỘT lượt model kiểm gộp ----------------
def numbered_vi(lines: list[str]) -> str:
    return "\n".join(f"{i} · {l}" for i, l in enumerate(lines, 1))


def model_check(ctx: Ctx, loc: dict, sents: list[dict], p: dict, lines: list[str], keys: dict, step: str) -> list[dict]:
    n = len(lines)

    def val(d):
        assert isinstance(d.get("issues"), list), "thiếu issues"
    d = ctx.llm(tpl("adapt_check", LOC=loc_brief(loc), SOURCE=source_rows(sents, p["lines"][0], p["lines"][1], keys), VI=numbered_vi(lines)),
                role="check", step=step, as_json=True, validate=val)
    out = []
    for i in d.get("issues") or []:
        try:
            lid = int(i.get("id") or 0)
        except (TypeError, ValueError):
            lid = 0
        typ = str(i.get("type") or "")
        sev = i.get("severity") if i.get("severity") in ("S1", "S2", "S3") else "S3"
        if typ in ALWAYS_S1:
            sev = "S1"
        q = str(i.get("quote") or "")
        note = ""
        if not 1 <= lid <= n or typ not in CHECK_TYPES:
            sev, note = "S4", " (id/loại ngoài tập đóng — không tính)"
        elif q and typ != "thiếu_ý" and not quote_in(q, re.sub(r"⟦[^⟧]*⟧", "", lines[lid - 1])):
            sev, note = "S4", " (trích không đúng nguyên văn câu đó — không tính)"
        out.append({"check": f"kiểm:{typ}", "severity": sev, "msg": f"{typ}: {i.get('problem')}{note}", "fix": str(i.get("fix") or ""),
                    "line": lid if 1 <= lid <= n else 0, "quote": q, "src_lines": i.get("src_lines") or []})
    return out


# ---------------- 5: sửa theo câu, 1 vòng ----------------
def fix_lines(ctx: Ctx, loc: dict, sents: list[dict], lines: list[str], findings: list[dict], keys: dict, step: str,
              recheck=None, role: str = "write") -> dict:
    """Sửa đúng các câu có lỗi (id). recheck(lines) → danh sách lỗi code chặn (có "line"): câu nào sau khi sửa sinh lỗi chặn
    MỚI (loại lỗi chưa có ở câu đó trước khi sửa) thì trả riêng câu đó về bản cũ; tổng lỗi vẫn tăng thì hủy cả lần sửa.
    → {lines, applied: bool, ids: [...], reason, where}"""
    sev = set(acfg()["translate"].get("fix_severities") or ["chặn", "S1", "S2", "S3"])
    by: dict[int, list[dict]] = {}
    for f in findings:
        if f.get("severity") in sev and f.get("line") and 1 <= int(f["line"]) <= len(lines):
            by.setdefault(int(f["line"]), []).append(f)
    if not by:
        return {"lines": lines, "applied": False, "ids": [], "reason": "không có lỗi định vị được", "where": None}
    # lời gọi tên đứng một mình: được xóa dòng đó, gộp vào câu ngay sau của CÙNG người nói (câu đó vào danh sách sửa)
    may_delete: set[int] = set()
    for lid in [k for k, fs in by.items() if any(f["check"] == "lint:gọi_tên_lẻ" for f in fs)]:
        tag = lines[lid - 1].split("|")[0].split("]")[0]
        j = next((j for j in range(lid + 1, min(len(lines), lid + 3) + 1) if lines[j - 1].startswith(tag)), None)
        if j:
            may_delete.add(lid)
            by.setdefault(j, []).append({"check": "lint:gọi_tên_lẻ", "severity": "chặn", "line": j,
                                         "msg": f"nhận lời gọi từ ID {lid} vào đầu câu này (một dòng, gộp cả dấu ⟦⟧)"})
    src = {s["n"]: s for s in sents}
    items = []
    for lid in sorted(by):
        ns = sorted({n for f in by[lid] for n in f.get("src_lines") or []} | set(marks_of(lines[lid - 1])))
        ctxl = "\n".join(f"   {j} · {lines[j - 1]}" for j in range(max(1, lid - 2), min(len(lines), lid + 2) + 1) if j != lid)
        errs = "\n".join(f"   - [{f['severity']}] {f['msg']}" + (f" → {f['fix']}" if f.get("fix") else "") for f in by[lid])
        srcs = "\n".join(f"   nguồn {n} · {keys.get(src[n]['speaker'], src[n]['speaker'] or '-')}→"
                         f"{keys.get(src[n]['listener'], src[n]['listener'] or '-')} · {src[n]['zh']}" for n in ns if n in src)
        items.append(f"ID {lid}: {lines[lid - 1]}\n  LỖI:\n{errs}\n  NGUỒN:\n{srcs or '   (không có)'}\n  NGỮ CẢNH:\n{ctxl}")

    def val(d):
        assert isinstance(d.get("lines"), dict), "thiếu lines"
    d = ctx.llm(tpl("adapt_fixline", PEOPLE=loc_brief(loc), ITEMS="\n\n".join(items), EMOTIONS=", ".join(ctx.cfg.emotions)),
                role=role, step=step, as_json=True, validate=val)
    fixes = {}
    for k, v in (d.get("lines") or {}).items():
        if str(k).strip().isdigit() and (str(v).strip() or int(str(k).strip()) in may_delete):
            fixes[int(k)] = nfc(str(v)).strip()
    fixes = {k: v for k, v in fixes.items() if not 1 <= k <= len(lines) or v != lines[k - 1]}   # câu trả lại y nguyên = không đổi
    try:
        new, where = apply_fixes(lines, fixes, set(by), may_delete)
    except LineFixError as e:
        log(f"  ⚠ {step}: {e}")
        return {"lines": lines, "applied": False, "ids": [], "reason": str(e), "where": None}
    if recheck is not None:
        f0, f1 = recheck(lines), recheck(new)
        bad = [k for k in fixes if 1 <= k <= len(lines) and
               {f["check"] for f in f1 if f.get("line") in where.get(k, [])} - {f["check"] for f in f0 if f.get("line") == k}]
        if bad:
            log(f"  ⚠ {step}: {len(bad)} câu sửa xong sinh lỗi chặn mới ({bad}) — giữ bản cũ của riêng các câu đó")
            fixes = {k: v for k, v in fixes.items() if k not in bad}
            try:
                new, where = apply_fixes(lines, fixes, set(by), may_delete)
            except LineFixError as e:
                return {"lines": lines, "applied": False, "ids": [], "reason": str(e), "where": None}
            f1 = recheck(new)
        if len(f1) > len(f0):
            log(f"  ⚠ {step}: bản sửa làm tăng lỗi code ({len(f0)} → {len(f1)}) — hủy lần sửa")
            return {"lines": lines, "applied": False, "ids": [], "reason": f"lỗi code tăng {len(f0)} → {len(f1)}", "where": None}
    return {"lines": new, "applied": True, "ids": sorted(fixes), "reason": "", "where": where}


def resolve(findings: list[dict], fix: dict) -> list[dict]:
    """Phát hiện của MODEL trên câu đã được sửa → trạng thái đã_sửa (không còn tính); còn lại giữ nguyên. Id theo bản mới."""
    done = set(fix.get("ids") or [])
    where = fix.get("where") or {}
    out = []
    for f in findings:
        g = dict(f)
        if f.get("line") and int(f["line"]) in done:
            g["status"] = "đã_sửa"
        if where and f.get("line"):
            g["line"] = (where.get(int(f["line"])) or [f["line"]])[0]
        out.append(g)
    return out


def open_findings(F: list[dict]) -> list[dict]:
    return [f for f in F if f.get("status") != "đã_sửa"]


# ---------------- một lượt ----------------
def write_pass(ctx: Ctx, loc: dict, sents: list[dict], p: dict, keys: dict, prev_text: str) -> str:
    T = acfg()["translate"]
    tail = (prev_text or "")[-int(T.get("tail_chars", 400)):]
    scenes = ", ".join(f"{sid} ({'bắt đầu — viết [BEAT:%d]' % sid if sid in p['starts'] else 'tiếp cảnh trước, KHÔNG viết [BEAT]'})"
                       for sid in p["scenes"])
    head = "(đầu truyện)" if p["lines"][0] == 1 else "(đầu tập mới — các cảnh trước đã kể ở tập trước)"
    prompt = tpl("adapt_translate", LOC=loc_for_pass(loc, sents, p), TAIL=tail or head, SCENES=scenes,
                 SOURCE=source_rows(sents, p["lines"][0], p["lines"][1], keys), EMOTIONS=", ".join(ctx.cfg.emotions),
                 STYLE=style_notes(), GENRE=genre_text(loc))
    return ctx.llm(prompt, role="write", step=f"write p{p['id']}")


def check_and_fix(ctx: Ctx, loc: dict, bible: dict, sents: list[dict], p: dict, keys: dict, raw: str, prev_text: str,
                  scenes: list[dict] | None = None, tag: str = "", fix_role: str = "write", model: bool = True) -> dict:
    """tag: tiền tố tên bước (hai bước: "f" = bước 1 dịch chuẩn); fix_role: vai model của lượt sửa theo câu; model=False: chỉ kiểm
    code (bước 1 hai bước — lỗi nghĩa do lượt kiểm nhóm ở bước 2 bắt trên kịch bản cuối)."""
    lines, merged = split_raw(raw)
    if scenes:
        lines = place_beats(lines, scenes, p["lines"][0], p["lines"][1])

    def code(ls):
        return code_checks(ctx, loc, bible, p, parse_lines(ls, merged), prev_text)

    def nblock(ls):
        return [f for f in code(ls)[0] if f["severity"] == "chặn"]
    c0, _ = code(lines)
    m0 = model_check(ctx, loc, sents, p, lines, keys, f"{tag}check p{p['id']}") if model else []
    fx = fix_lines(ctx, loc, sents, lines, c0 + m0, keys, f"{tag}fix p{p['id']}", recheck=nblock, role=fix_role)
    lines2 = place_beats(fx["lines"], scenes, p["lines"][0], p["lines"][1]) if scenes else fx["lines"]   # bản sửa không được đổi [BEAT]
    c1, stats = code(lines2)
    issues = resolve(m0, fx)
    parsed = parse_lines(lines2, merged)
    nb = sum(1 for f in c1 if f["severity"] == "chặn")
    log(f"  {'dịch chuẩn ' if tag else ''}lượt {p['id']} (câu {p['lines'][0]}–{p['lines'][1]}): code {sum(1 for f in c0 if f['severity'] == 'chặn')} → {nb} lỗi chặn; "
        f"model {sum(1 for f in m0 if f['severity'] in ('S1', 'S2', 'S3'))} lỗi, sửa {len(fx['ids'])} câu"
        + ("" if fx["applied"] or not (c0 or m0) else f" (không sửa: {fx['reason']})"))
    return {"pass": p, "raw": raw, "lines": lines2, "merged": merged, "text": parsed["text"], "cover": parsed["cover"], "stats": stats,
            "code_before": c0, "code": c1, "issues": issues, "fix": {k: fx[k] for k in ("applied", "ids", "reason")}}


def run_translate(ctx: Ctx, end_line: int | None = None, start_line: int = 1) -> dict:
    """Viết tuần tự (cần đuôi lượt trước) rồi kiểm + sửa song song. Kết quả từng lượt lưu adapt/passes/ (khóa băm đầu vào)."""
    loc, al = ctx.read("localization.json"), ctx.read("aliases.json")
    sents = load_clean(ctx)
    if not loc:
        raise TitiError("Chưa có localization.json")
    from .localize import bible_view
    bible = bible_view(loc)
    scenes = load_scenes(ctx)
    passes = plan_passes({"scenes": scenes}, sents, end_line, start_line)
    ctx.set_passes(len(passes))
    keys = ent_keys(loc)
    loc_sha = text_sha(json.dumps(loc, ensure_ascii=False, sort_keys=True))
    log(f"Dịch + viết cho tai nghe: {len(passes)} lượt (câu {start_line}–{end_line or sents[-1]['n']})")
    ctx.p("passes").mkdir(exist_ok=True)
    raws, prevs, prev_text = [], [], ""
    from .local import check_fix
    recs = []
    for p in passes:
        raw = write_pass(ctx, loc, sents, p, keys, prev_text)
        ls, mg = split_raw(raw)          # kiểm code cuốn chiếu ngay sau lượt, trước khi viết lượt sau (local.py)
        ls2, rec = check_fix(ctx, loc, bible, sents, ls, keys, f"passfix p{p['id']}")
        recs.append({**rec, "pass": p["id"]})
        ctx.write("scene_checks.json", recs)
        if ls2 != ls:
            gop = ("\n=== GỘP ===\n" + "\n".join(f"{n}: {r}" for n, r in mg.items())) if mg else ""
            raw = "\n".join(ls2) + gop + "\n"
        raws.append(raw)
        prevs.append(prev_text)
        prev_text += parse_marked(raw)["text"]

    def one(k):
        p, raw = passes[k], raws[k]
        key = text_sha(f"{loc_sha}|{json.dumps(p)}|{text_sha(raw)}|{text_sha(prevs[k])}")   # theo dữ liệu vào, KHÔNG mã băm code
        old = ctx.read(f"passes/pass_{p['id']:02d}.json")
        if old.get("key") == key:
            return old
        r = check_and_fix(ctx, loc, bible, sents, p, keys, raw, prevs[k], scenes)
        r["key"] = key
        ctx.write(f"passes/pass_{p['id']:02d}.json", r)
        return r
    results = ctx.pmap(one, list(range(len(passes))))
    _ = al
    return {"passes": results, "sents": sents, "loc": loc, "bible": bible, "keys": keys}
