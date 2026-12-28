"""Mục 4 — BẢNG VIỆT HÓA (localization.json): quyết MỘT LẦN cho cả truyện, mọi bước sau chỉ tra bảng.

LLM (một lượt) đề xuất trên tập đóng: tuổi/vai/ngoại hình, cây gia phả, quan hệ xưng hô ngoài gia đình, loại công ty, thành
phố, cơ chế pháp lý (khóa config/vn_context.yaml hoặc cơ chế mới đầy đủ), thuật ngữ, từ ngoại lai, mã cảnh.
CODE quyết: tên người (config/names.yaml, không tên AI hay dùng, không tên đã dùng), tên công ty, tiền theo sức mua (giữ tương
quan), bảng xưng hô một cặp một cách (titi/kinship.py), giọng dẫn theo giới người kể, ước độ dài + tách tập, dòng "cần duyệt".
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from itertools import combinations

from ..kinship import TIE_KINDS, Family, _age_terms, _norm_kind
from ..textnorm import read_int
from ..util import ROOT, TitiError, log, nfc, read_json, read_yaml, seeded, write_json
from .clean import load_clean
from .common import Ctx, acfg, ancient_amounts, han_count, names_cfg, nice_round, tpl, vn_context, zh_amount
from .era import is_ancient

YEAR = 2026
SPM_DEFAULT = 230


# ---------------- tên ----------------
ADOPT_WORDS = __import__("re").compile(r"收养|领养|养母|养父|抱养")   # nguồn nói rõ nhận nuôi

def _used_names_path():
    return ROOT / "data" / "adapt" / "used_names.json"


def used_names(story_id: str = "", own: set[str] | None = None) -> set[str]:
    """Tên truyện KHÁC đã dùng (không bốc lại). Tên của chính truyện này (by_story[id] + bảng Việt hóa hiện có) không tính — dựng lại
    bảng của truyện đã qua G2 phải ra đúng tên cũ, không đổi tên lệch kịch bản (Số 1, 05/12/2026)."""
    d = read_json(_used_names_path(), default={}) or {}
    mine = {nfc(x) for x in (d.get("by_story") or {}).get(story_id, [])} | {nfc(x) for x in own or ()}
    return {nfc(x) for x in d.get("names", [])} - mine


def banned_names() -> tuple[set[str], set[str], set[str]]:
    N = names_cfg()
    full = {nfc(x["name"]) for x in N.get("banned_ai_names") or [] if isinstance(x, dict) and x.get("kind") == "full"}
    given = {nfc(x["name"]) for x in N.get("banned_ai_names") or [] if isinstance(x, dict) and x.get("kind") != "full"}
    sur = {nfc(x) for x in N.get("banned_hanviet_calque_surnames") or []}
    return full, given, sur


def _decade(age: int) -> str:
    y = YEAR - int(age)
    d = max(1950, min(2010, (y // 10) * 10))
    return f"{d}s"


def pick_name(gender: str, age: int, region: str, rng, taken_given: set, taken_full: set, avoid: set, *,
              surname: str | None = None, avoid_surnames: set | None = None) -> tuple[str, str, str]:
    """→ (họ tên, họ, tên gọi). Code bốc theo thế hệ + vùng; loại tên cấm, tên đã dùng, trùng tên gọi trong truyện, tên gọi trùng
    đại từ/danh xưng (vn_guard.yaml → honorifics: "Anh", "Em"…). `surname`: họ bắt buộc (con theo họ bố); `avoid_surnames`: họ
    không được bốc (vợ khác họ chồng)."""
    N = names_cfg()
    full_ban, given_ban, sur_ban = banned_names()
    g = "nữ" if gender == "nữ" else "nam"
    dec = _decade(age)
    pool = N["given"][g].get(dec) or N["given"][g]["1990s"]
    cands = list(pool.get("chung") or []) + list(pool.get(region) or [])
    from ..lint import guard
    pron = {nfc(h).lower() for h in guard().get("honorifics", [])}   # tên gọi trùng đại từ/danh xưng (Anh, Em, Chị…) → nghe lẫn
    from .hard import ORDINALS            # tên gọi KHÔNG được là số / thứ trong nhà ("Ba", "Năm", "Út") — chủ kênh 18/12/2026
    cands = [nfc(x) for x in cands if nfc(x) not in given_ban and nfc(x) not in taken_given
             and nfc(x).split()[-1].lower() not in pron and not set(nfc(x).lower().split()) & (ORDINALS | {"một", "bốn", "mốt", "lăm"})]
    rng.shuffle(cands)
    sur = [(nfc(s), float(w)) for s, w in N["surnames"]["common"] if nfc(s) not in sur_ban]
    boost = dict((nfc(s), float(w)) for s, w in (N["surnames"].get("region_boost") or {}).get(region, []))
    sur = [(s, w + boost.get(s, 0)) for s, w in sur if s not in (avoid_surnames or set())]
    if surname:
        sur = [(nfc(surname), 1.0)]
    mids = (N.get("middle_by_era") or {}).get(dec, {}).get(g) or {m: 1 for m in N["middle"][g]}
    for given in cands:
        for _ in range(20):
            s = rng.choices([x for x, _ in sur], weights=[w for _, w in sur])[0]
            mid = "" if " " in given else rng.choices(list(mids), weights=list(mids.values()))[0]
            full = " ".join(x for x in (s, mid, given) if x)
            if full in full_ban or full in taken_full or full in avoid:
                continue
            return full, s, given
    raise TitiError(f"Hết tên để bốc ({g}, {dec}, {region})")


def siblings_of(d: dict) -> list[set]:
    """Nhóm anh chị em ruột (cùng bố hoặc cùng mẹ) theo family.parents của bước Việt hóa (id thực thể)."""
    by: dict = {}
    for r in (d.get("family") or {}).get("parents") or []:
        for k in ("bo", "me"):
            if r.get(k) and r.get("con"):
                by.setdefault((k, str(r[k])), set()).add(str(r["con"]))
    groups: list[set] = []
    for g in by.values():
        for x in groups:
            if x & g:
                x |= g
                break
        else:
            groups.append(set(g))
    return [g for g in groups if len(g) >= 2]


def sibling_thu(d: dict) -> dict[str, str]:
    """Thứ (Hai, Ba…, config/kinship.yaml → order_names) cho anh chị em ruột CÙNG TUỔI — theo birth_order model khai (1 = lớn
    nhất; song sinh theo ai ra trước). Khác tuổi thì tuổi đã đủ phân lớn/nhỏ, không gán thứ."""
    from ..kinship import terms_cfg
    names = list(terms_cfg()["order_names"])
    P = {str(p.get("entity")): p for p in d.get("persons") or []}
    out = {}
    for g in siblings_of(d):
        ages = [int(P[x].get("age") or 0) for x in g if x in P]
        if len(ages) == len(set(ages)):
            continue
        for x in g:
            bo = int(P.get(x, {}).get("birth_order") or 0)
            if 0 < bo <= len(names):
                out[x] = names[bo - 1]
    return out


def company_name(kind: str, rng, taken: set) -> str:
    N = names_cfg()
    forms = (N["companies"]["kind_by_role"].get(kind) or N["companies"]["kind_by_role"]["công_ty"])
    real = {nfc(x).lower() for x in N.get("real_brands_forbid") or []}
    pre = [nfc(x) for x in N["companies"]["prefix"] if nfc(x).lower() not in real and nfc(x) not in taken]
    rng.shuffle(pre)
    x = pre[0]
    taken.add(x)
    return rng.choice(forms).replace("{X}", x)


# ---------------- tiền ----------------
def money_words(v: int) -> str:
    return read_int(int(v)) + " đồng" if v < 1000 else read_int(int(v))


def tael_count(z: str) -> int | None:
    """Số lạng của một cụm tiền nguồn cổ trang: bộ đọc tiền cổ (两 = lạng, sửa lỗi phụ đề tự động "一百两" → "120" — asr_tael)
    trước; không phải dạng tiền cổ ("120") → số thường. KHÔNG dùng zh_amount cho "百两" (coi 两 là 2 → 102; p001 05/12/2026)."""
    a = ancient_amounts(z)
    return a[0][1] if a else zh_amount(z)


def gold_words(chi: int) -> str:
    """Số chỉ vàng → lời nói: 10 chỉ = 1 cây. 52 → "năm cây hai chỉ vàng"; 100 → "mười cây vàng"; 5 → "năm chỉ vàng"."""
    cay, du = divmod(int(chi), 10)
    return " ".join(x for x in (f"{read_int(cay)} cây" if cay else "", f"{read_int(du)} chỉ" if du else "") if x) + " vàng"


def ancient_words(chi: float, M: dict, sig: int = 2) -> dict:
    """Khoản tiền cổ trang (đã đổi ra chỉ vàng) → {"chi", "coins", "words"} theo luật đơn vị tiền của kênh (chủ kênh 05/12/2026):
    từ một chỉ trở lên nói bằng chỉ / cây vàng (làm tròn `sig` chữ số có nghĩa); dưới một chỉ là khoản lẻ, nói bằng đồng
    (tiền đồng thời cổ, `money.ancient_coins_per_chi` đồng = một chỉ)."""
    if chi >= 1:
        k = max(1, int(nice_round(chi, sig)))
        return {"chi": k, "coins": 0, "words": gold_words(k)}
    coins = max(1, int(nice_round(chi * float(M.get("ancient_coins_per_chi") or 1000), sig)))
    return {"chi": 0, "coins": coins, "words": f"{read_int(coins)} đồng"}


def money_map(smap: dict, era: str = "hiện_đại") -> tuple[list[dict], list[str]]:
    """smap: {"money": [{line, zh, cny, what, kind}]} (bảng Việt hóa đã xác nhận; code kiểm chữ nguyên văn)."""
    """Mỗi con số nguồn → một con số Việt cố định = làm tròn(cny × hệ số sức mua). Kiểm tương quan mọi cặp sau làm tròn."""
    M = vn_context().get("money") or {}
    k = float(M.get("factor_vnd_per_cny") or 5000)
    L = acfg()["localize"]
    sig, tol = int(L.get("money_round_sig", 2)), float(L.get("money_ratio_tol", 0.12))
    vals: dict[int, dict] = {}
    for m in smap.get("money") or []:
        c = int(m.get("cny") or 0)
        if c <= 0:
            continue
        r = vals.setdefault(c, {"cny": c, "zh": [], "what": [], "kinds": [], "lines": []})
        r["zh"].append(m.get("zh"))
        r["what"].append(m.get("what"))
        r["kinds"].append(m.get("kind"))
        r["lines"].append(m.get("line"))
    rows = []
    if era == "cổ_trang":            # cổ trang: luật đơn vị tiền của kênh (05/12/2026) — vàng theo chỉ / cây, khoản lẻ theo đồng
        rate = (M.get("ancient_cny_per_tael") or {"bạc": 1000, "vàng": 10000})
        cpt = (M.get("ancient_chi_per_tael") or {"bạc": 1, "vàng": 10})
        for c in sorted(vals):
            metal = "vàng" if "vàng" in vals[c]["kinds"] or any("金" in (z or "") for z in vals[c]["zh"]) else "bạc"
            est = c / float(rate.get(metal, 1000))                                   # ước lượng độc lập của model (cny → lạng)
            src = [a for a in (tael_count(z) for z in vals[c]["zh"] if z) if a]     # nguồn cổ đã tính bằng lạng → giữ đúng số nguồn
            # nhiều dạng nguồn khác số (phụ đề tự động: "百两白银" / "120白银") → số gần ước lượng của model nhất
            n = min(src, key=lambda a: abs(math.log(a / est)) if est > 0 else 0) if src else est
            rows.append({**vals[c], "vnd": 0, "taels": n, **ancient_words(n * float(cpt.get(metal, 1)), M, sig)})
        for r in rows:
            r["zh"] = list(dict.fromkeys(x for x in r["zh"] if x))
            r["what"] = list(dict.fromkeys(x for x in r["what"] if x))
            r["kinds"] = list(dict.fromkeys(x for x in r["kinds"] if x))
        return rows, []
    for c in sorted(vals):
        v = nice_round(c * k, sig)
        rows.append({**vals[c], "vnd": v, "words": money_words(v)})
    problems = []
    for a, b in combinations(rows, 2):   # tương quan: tỉ số Việt / tỉ số nguồn
        ra, rb = a["vnd"] / b["vnd"], a["cny"] / b["cny"]
        if abs(ra / rb - 1) > tol:
            for r in (a, b):        # làm tròn tinh hơn cho cặp lệch
                r["vnd"] = nice_round(r["cny"] * k, sig + 1)
                r["words"] = money_words(r["vnd"])
            ra = a["vnd"] / b["vnd"]
            if abs(ra / rb - 1) > tol:
                problems.append(f"tương quan {a['cny']}:{b['cny']} lệch sau quy đổi")
    for r in rows:
        r["zh"] = list(dict.fromkeys(x for x in r["zh"] if x))
        r["what"] = list(dict.fromkeys(x for x in r["what"] if x))
        r["kinds"] = list(dict.fromkeys(x for x in r["kinds"] if x))
    return rows, problems


# ---------------- cơ chế ----------------
def find_mechanisms(sents: list[dict]) -> list[dict]:
    out = []
    for key, m in (vn_context().get("mechanisms") or {}).items():
        hits = {}
        for z in m.get("zh") or []:
            ls = [s["n"] for s in sents if z in s["zh"]]
            if ls:
                hits[z] = ls
        if hits:
            out.append({"key": key, "terms": list(hits), "lines": sorted({n for v in hits.values() for n in v})})
    return out


def find_terms(sents: list[dict]) -> list[dict]:
    """Ứng dụng / lễ trong nguồn → cách nói Việt theo vn_context (code tra trước, LLM bổ sung phần còn lại)."""
    out = []
    V = vn_context()
    for grp in ("apps", "holidays"):
        for zh, vn in (V.get(grp) or {}).items():
            ls = [s["n"] for s in sents if str(zh) in s["zh"]]
            if ls:
                out.append({"src": str(zh), "vn": vn, "lines": ls[:20], "from": grp})
    return out


# ---------------- chính ----------------
def run_localize(ctx: Ctx) -> dict:
    from .clean import load_scenes
    from .common import money_candidates
    al = ctx.read("aliases.json")
    sents = load_clean(ctx)
    if not (al and sents):
        raise TitiError("Thiếu aliases.json / source_clean.jsonl — chạy làm sạch trước")
    scenes = load_scenes(ctx)
    by_n = {s["n"]: s for s in sents}
    ents = {e["id"]: e for e in al["entities"]}
    persons = [e for e in al["entities"] if e["type"] == "người"]
    nid = al["narrator"]["entity"]
    pairs = Counter()
    for s in sents:
        a, b = s.get("speaker"), s.get("listener")
        if s["kind"] == "thoại" and a in ents and b in ents and a != b:
            pairs[tuple(sorted((a, b)))] += 1
    for p in persons:
        if p["id"] != nid and p.get("count", 0) >= 2:
            pairs[tuple(sorted((nid, p["id"])))] += 0
    mech = find_mechanisms(sents)
    terms0 = find_terms(sents)
    V = vn_context()
    S = read_yaml(ROOT / "config" / "scenes.yaml")
    ent_rows = "\n".join(f"{e['id']} · {e['canon']} ({'/'.join(e['variants'][:4])}) · {e['type']} · {e['gender']} · {e.get('role', '')} · "
                         f"{e.get('count', 0)} · {'; '.join(e.get('flags') or [])}" for e in al["entities"] if e["type"] != "không_phải_tên")
    pair_rows = "\n".join(f"{a} ↔ {b} · {c}" for (a, b), c in pairs.most_common())
    sc_rows = "\n".join(f"{s['id']} · {s['from']}–{s['to']} · {by_n[s['from']]['zh'][:40]}" for s in scenes)
    src_rows = "\n".join(f"{s['n']} · {s.get('speaker') or '-'}→{s.get('listener') or '-'} · {s['zh']}" for s in sents)
    money_rows = "\n".join(f"{m['line']} · {m['zh']} · {m['cny']}" for m in money_candidates(sents)) or "(không có)"
    mech_rows = "\n".join(f"{m['key']} · {', '.join(m['terms'])} · {m['lines'][:12]}" for m in mech) or "(không có)"
    vn_mech = "\n".join(f"{k}: {v.get('vn')}" for k, v in (V.get("mechanisms") or {}).items())
    from .era import ANCIENT, era_block, run_era, settings as era_settings
    E = run_era(ctx, sents, al)              # chọn thời đại TRƯỚC Việt hóa (chủ kênh 03/12/2026 sau p004)
    ancient = E["era"] == ANCIENT
    cities = list(era_settings().get("ancient_places") or []) if ancient else [c["name"] for c in V.get("cities") or []]
    kinds = list(names_cfg()["companies"]["kind_by_role"])
    codes = list(S["scenes"])
    person_ids = {p["id"] for p in persons}

    def val(d):
        got = {str(p.get("entity")) for p in d.get("persons") or []}
        miss = person_ids - got
        assert not miss, f"persons thiếu {sorted(miss)}"
        for p in d["persons"]:
            assert int(p.get("age") or 0) > 0, f"{p.get('entity')} thiếu age"
            assert p.get("gender") in ("nam", "nữ"), f"{p.get('entity')} gender phải nam|nữ"
            assert str(p.get("role_short") or "").strip(), f"{p.get('entity')} thiếu role_short"
        for t in d.get("ties") or []:
            for q in t.get("quan_he") or []:
                assert _norm_kind(q) in TIE_KINDS, f"quan_he '{q}' ngoài tập đóng"
        for c in d.get("companies") or []:
            assert c.get("kind") in kinds, f"kind '{c.get('kind')}' ngoài tập đóng"
        for sc in d.get("scene_codes") or []:
            assert sc.get("code") in codes, f"mã cảnh '{sc.get('code')}' ngoài tập đóng"
        assert d.get("region") in ("nam", "bac"), "region phải nam|bac"
        Pd = {str(p.get("entity")): p for p in d["persons"]}
        for g in siblings_of(d):
            same = [x for x in g if x in Pd and [y for y in g if y != x and y in Pd and int(Pd[y]["age"]) == int(Pd[x]["age"])]]
            bos = [int(Pd[x].get("birth_order") or 0) for x in same]
            assert all(b > 0 for b in bos) and len(bos) == len(set(bos)), \
                f"anh chị em ruột cùng tuổi {sorted(same)} cần birth_order khác nhau (1 = lớn nhất; song sinh theo ai ra trước)"

    log("G0 · bảng Việt hóa (một lượt model mạnh)")
    d = ctx.llm(tpl("adapt_localize", ENTITIES=ent_rows, NARRATOR=f"{nid} ({ents[nid]['canon']}, {al['narrator']['gender']})",
                    PAIRS=pair_rows or "(không có)", SCENES=sc_rows, SOURCE=src_rows, MONEY_FOUND=money_rows, MECH_FOUND=mech_rows, VN_MECH=vn_mech,
                    COMPANY_KINDS=", ".join(kinds), CITIES=" | ".join(cities), SCENE_CODES=", ".join(codes),
                    ERA_TARGET="cổ trang Việt Nam" if ancient else "Việt Nam hiện đại", ERA_BLOCK=era_block(E),
                    ERA_RULES=("Truyện CỔ TRANG: role_vn là chức danh cổ (nhà vua, hoàng tử, quan, tướng quân, quân lính, phu nhân…); "
                               "thể chế / luật / thủ tục cổ đi vào mechanisms với key \"new\" + new_mechanism mô tả cách làm thời cổ "
                               "Việt (không luật hiện đại); terms nói bằng từ cổ trang Việt; loanwords: []; tiền nguồn (两 / 银子 / 白银 / 黄金…) "
                               "chỉ khai ở money (zh nguyên văn) — KHÔNG đưa vào terms, code đổi số ra chỉ / cây vàng (khoản lẻ: "
                               "đồng); không viết lạng / lượng / nén / văn ở bất kỳ ô nào." if ancient else
                               "Truyện HIỆN ĐẠI: đạo cụ cổ của nguồn đổi đúng theo bảng đạo cụ ở trên; không giữ đạo cụ cổ trong vỏ hiện đại."),
                    ERA_LOOK="trang phục cổ truyền Việt Nam chung chung: ao giao linh, ao tu than, khan van, non la; không hanfu / Trung Quốc"
                    if ancient else "Việt Nam hiện đại",
                    ERA_PLACES="Truyện CỔ TRANG: companies = [] (không công ty / tập đoàn — tổ chức của nguồn nói bằng thuật ngữ cổ trong terms); "
                    "city chọn trong tập đóng nơi chốn cổ trang ở trên, không thành phố hiện đại." if ancient else ""),
                role="localize", step="G0.localize", as_json=True, validate=val)
    smap = {"scenes": scenes, "acts": [], "money": source_money(d.get("money") or [], by_n)}
    if ancient:
        d["companies"] = []                  # cổ trang: không công ty / tập đoàn
    loc = build(ctx, al, smap, sents, d, pairs, mech, terms0, era=E["era"])
    loc.update(era=E["era"], era_reason=E["reason"], viet_hoa=E.get("viet_hoa"), source_era=E.get("source_era", ""), props=E["props"])
    try:
        from .genre import pick
        g = pick(loc.get("motifs") or [])
        loc["genre"] = {k: g[k] for k in ("genre", "name", "path", "matched")} if g else None
    except Exception:  # noqa: BLE001 — thiếu gói thể loại không chặn
        loc["genre"] = None
    ctx.write("localization.json", loc)
    write_json(ctx.st.p("bible.json"), bible_view(loc))
    log(f"  → {len(loc['persons'])} người, {len(loc['address'])} cặp xưng hô, {len(loc['money'])} số tiền, "
        f"{len(loc['needs_review'])} dòng cần duyệt, ước {loc['estimate']['minutes']} phút")
    return loc



def source_money(rows: list[dict], by_n: dict) -> list[dict]:
    """Khoản tiền model khai: code giữ khoản có chữ nguyên văn trong đúng câu và số khớp chữ (zh_amount; tiền thời cổ: ancient_cny)."""
    from .common import money_cny as zh_amount
    out = []
    for m in rows:
        try:
            n, zh, cny = int(m.get("line") or 0), str(m.get("zh") or ""), int(m.get("cny") or 0)
        except (TypeError, ValueError):
            continue
        if n in by_n and zh and zh in by_n[n]["zh"] and cny > 0 and zh_amount(zh) == cny:
            out.append({"line": n, "zh": zh, "cny": cny, "what": str(m.get("what") or ""), "kind": str(m.get("kind") or "")})
    return out


def build(ctx: Ctx, al: dict, smap: dict, sents: list[dict], d: dict, pairs: Counter, mech: list, terms0: list,
          era: str = "hiện_đại") -> dict:
    ents = {e["id"]: e for e in al["entities"]}
    nid = al["narrator"]["entity"]
    region = d.get("region") or "nam"
    rng = seeded(ctx.st.id, "names")
    prev = ctx.read("localization.json")
    own = {x["name"] for x in prev.get("persons") or []} if isinstance(prev, dict) else set()
    avoid = set() if ctx.practice else used_names(ctx.st.id, own)
    review: list[dict] = []
    taken_g, taken_f = set(), set()
    P = []
    by_ent = {str(p["entity"]): p for p in d["persons"]}
    fam_d = d.get("family") or {}
    father = {str(r["con"]): str(r["bo"]) for r in fam_d.get("parents") or [] if r.get("con") and r.get("bo")}
    spouse = {}
    for m in fam_d.get("marriages") or []:
        if m.get("chong") and m.get("vo"):
            spouse[str(m["chong"])], spouse[str(m["vo"])] = str(m["vo"]), str(m["chong"])

    def depth(ent: str, seen=()) -> int:            # số đời tổ tiên theo dòng bố → bốc tên bố trước con
        f = father.get(ent)
        return 0 if not f or f in seen else 1 + depth(f, (*seen, ent))
    order = sorted(by_ent.values(), key=lambda p: (depth(str(p["entity"])), -ents.get(str(p["entity"]), {}).get("count", 0)))
    keys = set()
    sur_of: dict[str, str] = {}
    for p in order:
        e = ents.get(str(p["entity"]))
        if not e:
            continue
        age, g = int(p["age"]), p["gender"]
        ent = str(p["entity"])
        # luật gia phả: con theo họ bố; vợ giữ họ khai sinh, khác họ chồng (kinship.Family.check)
        full, sur, given = pick_name(g, age, region, rng, taken_g, taken_f, avoid, surname=sur_of.get(father.get(ent, "")),
                                     avoid_surnames={sur_of[spouse[ent]]} if spouse.get(ent) in sur_of else None)
        sur_of[ent] = sur
        taken_g.add(given)
        taken_f.add(full)
        key = given.replace(" ", "_")
        if age >= 50:
            key = ("ông_" if g == "nam" else "bà_") + key
        while key in keys:
            key = sur + "_" + key
        keys.add(key)
        row = {"entity": e["id"], "key": key, "name": full, "surname": sur, "given": given, "gender": g, "gender_src": e["gender"],
               "age": age, "role_vn": p.get("role_vn") or "", "role_short": nfc(str(p.get("role_short") or "")).strip(),
               "appearance": p.get("appearance") or "", "src": e["canon"], "variants": e["variants"],
               "narrator": e["id"] == nid}
        P.append(row)
        if e["gender"] in ("nam", "nữ") and g != e["gender"]:
            review.append({"kind": "đổi_giới", "msg": f"{e['canon']} ({e['gender']} → {g}): {p.get('gender_reason') or 'không ghi lý do'}",
                           "src_lines": []})
    pk = {p["entity"]: p["key"] for p in P}
    # cây gia phả + quan hệ ngoài gia đình (code tính xưng hô)
    thu = sibling_thu(d)                         # anh chị em ruột cùng tuổi: thứ theo birth_order
    fam = {"vung": region, "goi_bo_me": "ba/má" if region == "nam" else "bố/mẹ",
           "goc_nhin": f"ngôi thứ nhất:{pk.get(nid, '')}" if nid in pk else "ngôi thứ ba",
           "persons": [{"key": p["key"], "ho_ten": p["name"], "gioi": p["gender"], "tuoi": p["age"], "ho_khai_sinh": p["surname"],
                        **({"thu": thu[p["entity"]]} if p["entity"] in thu else {})} for p in P],
           "parents": [{"con": pk.get(r.get("con")), "bo": pk.get(r.get("bo")), "me": pk.get(r.get("me"))}
                       for r in (d.get("family") or {}).get("parents") or [] if pk.get(r.get("con"))],
           "marriages": [{"chong": pk.get(m.get("chong")), "vo": pk.get(m.get("vo")), "ly_do": m.get("ly_do") or ""}
                         for m in (d.get("family") or {}).get("marriages") or [] if pk.get(m.get("chong")) and pk.get(m.get("vo"))],
           "ties": []}
    src_zh = "".join(str(s.get("zh") or "") for s in sents)
    for r in (d.get("family") or {}).get("nhan_nuoi") or []:   # mẹ/bố nuôi: chỉ khi nguồn NÓI RÕ nhận nuôi (chủ kênh 06/12/2026)
        c, ad = pk.get(r.get("con")), [pk.get(a) for a in r.get("nguoi_nuoi") or [] if pk.get(a)]
        if not (c and ad):
            continue
        if not ADOPT_WORDS.search(src_zh):
            review.append({"kind": "xưng_hô", "msg": f"bỏ quan hệ nhận nuôi {c} ← {', '.join(ad)}: nguồn không có 收养/领养/养母/养父",
                           "src_lines": []})
            continue
        fam.setdefault("nhan_nuoi", []).append({"con": c, "nguoi_nuoi": ad, "can_cu": str(r.get("can_cu") or "")})
    for s in (d.get("family") or {}).get("doi_goi") or []:      # đổi cách gọi theo nguồn (阿姨 → 妈) từ đúng một câu
        x, y = pk.get(s.get("x")), pk.get(s.get("y"))
        if x and y and str(s.get("goi") or "").strip():
            fam.setdefault("doi_goi", []).append({"x": x, "y": y, "goi": nfc(str(s["goi"])).strip(), "tu_cau": s.get("tu_cau")})
    raw_ties = [t for t in d.get("ties") or [] if pk.get(t.get("a")) and pk.get(t.get("b"))]
    F0 = Family.from_bible({"family": fam, "characters": []})
    for t in [t for t in raw_ties if F0.relation(pk[t["a"]], pk[t["b"]])]:   # họ hàng (cả mẹ kế / con riêng): CÂY quyết xưng hô,
        raw_ties.remove(t)                                                     # không thêm cặp thứ hai (Số 1: dì/con lẫn cô/cháu)
        review.append({"kind": "xưng_hô", "msg": f"bỏ quan hệ ngoài gia đình {pk[t['a']]}–{pk[t['b']]}: là họ hàng trong cây "
                       f"({F0.relation(pk[t['a']], pk[t['b']]).label}) — xưng hô theo cây", "src_lines": []})
    fam["ties"] = [{"a": pk[t["a"]], "b": pk[t["b"]], "quan_he": [_norm_kind(q) for q in t.get("quan_he") or ["lạ"]],
                    **({"tre_con": True} if t.get("tre_con") is True else {})} for t in raw_ties]
    F = Family.from_bible({"family": fam, "characters": []})
    for r in fam.get("nhan_nuoi") or []:     # con có máu mủ với vợ/chồng người nuôi (con riêng, con ngoài giá thú) → không thành nuôi
        for a in r["nguoi_nuoi"]:
            if F.blood_tie(r["con"], a):
                review.append({"kind": "xưng_hô", "msg": f"bỏ quan hệ nhận nuôi {r['con']} ← {a}: có máu mủ (con của vợ/chồng {a}) — "
                               f"gọi theo cây ({(F.relation(r['con'], a) or type('', (), {'label': '?'})).label})", "src_lines": []})
    address = []
    for t, ft in zip(raw_ties, fam["ties"]):     # một cặp một cách, ĐỐI XỨNG: code chọn cặp (x gọi y, y gọi x) hợp lệ, ưu tiên theo tuổi
        x, y = ft["a"], ft["b"]
        rx, ry = F.address(x, y), F.address(y, x)
        if not rx or not ry:
            continue
        cx = _age_first(F, x, y, list(rx["calls"]))
        cy = _age_first(F, y, x, list(ry["calls"]))
        want = (nfc(str(t.get("a_goi_b") or "")).strip().lower(), nfc(str(t.get("b_goi_a") or "")).strip().lower())
        cands = [(p, q) for p in cx for q in cy if (p, q) in PAIR_OK]
        pick = want if want in cands else (cands[0] if cands else None)
        if pick is None:
            review.append({"kind": "xưng_hô", "msg": f"{x}–{y}: không có cặp xưng hô đối xứng trong tập hợp lệ ({cx} / {cy})", "src_lines": []})
            pick = (cx[0] if cx else "", cy[0] if cy else "")
        for (u, v, r, c, q, gk, xk) in ((x, y, rx, pick[0], pick[1], "a_goi_b", "a_xung"), (y, x, ry, pick[1], pick[0], "b_goi_a", "b_xung")):
            me = list(r["self"])
            if "tôi" in me and (set(r["kinds"]) & {"đối_đầu", "lạ"} or both_senior(c, q)):
                s = "tôi"                       # đối đầu / người lạ: xưng "tôi"
            else:                               # còn lại: xưng = điều người kia gọi mình (anh↔em, chú↔cháu)
                s = q if q in me else ("tôi" if "tôi" in me else (me[0] if me else ""))
            ft[gk], ft[xk] = c, s
            address.append({"a": u, "b": v, "kinds": r["kinds"], "a_goi_b": c, "a_xung": s, "narr": r.get("narr") or []})
    # cặp có thoại thiếu khai → cần duyệt (code không tự đoán quan hệ)
    for (x, y), n in pairs.items():
        kx, ky = pk.get(x), pk.get(y)
        if not kx or not ky:
            continue
        if not F.relation(kx, ky) and not any({t["a"], t["b"]} == {kx, ky} for t in fam["ties"]):
            review.append({"kind": "xưng_hô_thiếu", "msg": f"cặp {kx}–{ky} có {n} câu thoại nhưng chưa có quan hệ xưng hô", "src_lines": []})
    for pr in F.check({}, [p["key"] for p in P]) if hasattr(F, "check") else []:
        review.append({"kind": "gia_phả", "msg": pr, "src_lines": []})
    # công ty, địa danh
    taken_c: set = set()
    crng = seeded(ctx.st.id, "companies")
    companies = []
    for c in d.get("companies") or []:
        e = ents.get(str(c.get("entity")))
        if e and e["type"] == "công_ty":     # phòng ban / tổ chức (tổ_chức) đi theo terms, không bốc tên công ty
            companies.append({"entity": e["id"], "src": e["canon"], "variants": e["variants"], "kind": c["kind"],
                              "vn": company_name(c["kind"], crng, taken_c)})
    term_src = " ".join(str(t.get("src") or "") for t in (d.get("terms") or []) + terms0)
    for e in al["entities"]:
        if e["type"] == "công_ty" and era == "cổ_trang":
            review.append({"kind": "thời_đại", "msg": f"cổ trang: '{e['canon']}' không thành công ty — nói bằng thuật ngữ cổ (terms)",
                           "src_lines": []})
        elif e["type"] == "công_ty" and e["id"] not in {c["entity"] for c in companies}:
            companies.append({"entity": e["id"], "src": e["canon"], "variants": e["variants"], "kind": "công_ty",
                              "vn": company_name("công_ty", crng, taken_c)})
            review.append({"kind": "cần_xác_nhận", "msg": f"công ty {e['canon']} chưa được xếp loại — mặc định 'công_ty'", "src_lines": []})
        elif e["type"] == "tổ_chức" and not any(v in term_src for v in e["variants"]):
            review.append({"kind": "cần_xác_nhận", "msg": f"tổ chức/phòng ban {e['canon']} chưa có cách nói Việt trong terms", "src_lines": []})
    from .era import settings as era_settings
    cities = (set(era_settings().get("ancient_places") or []) if era == "cổ_trang" else
              {c["name"] for c in vn_context().get("cities") or []})
    places = []
    for p in d.get("places") or []:
        e = ents.get(str(p.get("entity")))
        if not e or e["type"] != "địa_danh":
            continue
        city = p.get("city") or ""
        if city not in cities:
            review.append({"kind": "cần_xác_nhận", "msg": f"địa danh {e['canon']} → '{city}' ngoài danh sách thành phố", "src_lines": []})
        places.append({"entity": e["id"], "src": e["canon"], "variants": e["variants"], "vn": city})
    # cơ chế
    mechs = []
    known = vn_context().get("mechanisms") or {}

    for m in d.get("mechanisms") or []:
        k = m.get("key")
        row = {"key": k, "src_terms": m.get("src_terms") or [], "lines": m.get("lines") or [], "how": m.get("how") or ""}
        if k in known:
            row.update({"vn": known[k].get("vn"), "rule": known[k].get("rule"), "must_not": known[k].get("must_not") or [],
                        "law": known[k].get("law"), "source": known[k].get("source"), "verified": bool(known[k].get("verified"))})
            if not known[k].get("verified"):
                review.append({"kind": "luật_chưa_kiểm", "msg": f"cơ chế {k} trong vn_context chưa xác minh đủ ({known[k].get('note', '')[:120]})",
                               "src_lines": row["lines"][:20]})
        else:
            row["new_mechanism"] = m.get("new_mechanism") or ""
            review.append({"kind": "đổi_cơ_chế", "msg": f"cơ chế mới (không có tương đương sẵn): {row['new_mechanism'][:300]}",
                           "src_lines": row["lines"]})
        mechs.append(row)
    for m in mech:
        if m["key"] not in {x["key"] for x in mechs}:
            review.append({"kind": "cần_xác_nhận", "msg": f"nguồn có thuật ngữ {', '.join(m['terms'])} ({m['key']}) mà bảng Việt hóa không xử lý",
                           "src_lines": m["lines"][:20]})

    money, mprobs = money_map(smap, era)
    for x in mprobs:
        review.append({"kind": "tiền", "msg": x, "src_lines": []})
    terms = terms0 + [t for t in d.get("terms") or [] if t.get("src") not in {x["src"] for x in terms0}]
    orgs = []       # tổ chức / phòng ban: cách nói Việt lấy từ terms (không bốc tên công ty)
    for e in al["entities"]:
        if e["type"] == "tổ_chức":
            t_ = next((t for t in terms if any(v and v in str(t.get("src") or "") for v in e["variants"])), None)
            if t_:
                orgs.append({"entity": e["id"], "src": e["canon"], "variants": e["variants"], "vn": t_["vn"]})
    from ..textnorm import lexicon_key       # khóa trùng chữ Việt ("ai") → chỉ dạng HOA toàn bộ ("AI"), khớp đúng hoa thường
    lex = {lexicon_key(w.get("word")): nfc(str(w.get("reading"))).strip() for w in d.get("loanwords") or [] if w.get("word") and w.get("reading")}
    scene_codes = {int(x["scene"]): x["code"] for x in d.get("scene_codes") or [] if str(x.get("scene", "")).isdigit() or isinstance(x.get("scene"), int)}
    for s in smap["scenes"]:
        scene_codes.setdefault(s["id"], "office_open")
    # cờ "cần xác nhận" từ làm sạch + gom tên
    for e in al["entities"]:
        for f in e.get("flags") or []:
            review.append({"kind": "cần_xác_nhận", "msg": f"{e['canon']}: {f}", "src_lines": []})
    flagged = [s for s in sents if s.get("low") or any("chưa rõ người nói" in f for f in s.get("flags") or [])]
    for s in flagged[:15]:
        review.append({"kind": "cần_xác_nhận", "msg": f"câu {s['n']}: {'; '.join(s['flags']) or 'độ tin cậy thấp'} — {s['zh'][:60]}",
                       "src_lines": [s["n"]]})
    if len(flagged) > 15:
        review.append({"kind": "cần_xác_nhận", "msg": f"… và {len(flagged) - 15} câu nữa độ tin cậy thấp / chưa rõ người nói "
                       f"(adapt/source_clean.jsonl, trường low/flags)", "src_lines": [s["n"] for s in flagged[15:]]})
    if al["narrator"].get("gender") not in ("nam", "nữ"):
        review.append({"kind": "cần_xác_nhận", "msg": "giới tính người kể chưa rõ", "src_lines": []})
    # ước độ dài + tách tập
    est = estimate(ctx, sents)
    eps = episodes(smap, est)
    if len(eps) > 1:
        review.append({"kind": "tách_tập", "msg": f"ước {est['minutes']} phút > {acfg()['localize']['max_minutes']} — đề xuất {len(eps)} tập: "
                       + "; ".join(f"tập {e['n']}: cảnh {e['from_scene']}–{e['to_scene']} (~{e['minutes']} phút)" for e in eps),
                       "src_lines": []})
    narr = next((p for p in P if p["narrator"]), None)
    loc = {"version": 1, "region": region, "setting_city": d.get("setting_city") or "", "logline": d.get("logline") or "",
           "motifs": d.get("motifs") or [],
           "narrator": {"gender": (narr or {}).get("gender") or al["narrator"].get("gender") or "nữ", "key": (narr or {}).get("key", "")},
           "pov": "ngôi thứ nhất" if narr else "ngôi thứ ba",
           "persons": P, "family": fam, "address": address, "companies": companies, "places": places, "mechanisms": mechs,
           "money_factor": float((vn_context().get("money") or {}).get("factor_vnd_per_cny") or 5000), "money": money,
           "money_units": ["vàng", "đồng"] if era == "cổ_trang" else ["đồng"],
           "orgs": orgs, "terms": terms, "lexicon": lex, "scene_codes": {str(k): v for k, v in sorted(scene_codes.items())},
           "estimate": est, "episodes": eps, "needs_review": review}
    return loc


# Cặp gọi nhau hợp lệ (X gọi Y, Y gọi X) — xưng hô ngoài gia đình phải ĐỐI XỨNG (anh↔em, chú↔cháu…). "bà/ông – cô": người lớn
# tuổi và cô gái trẻ ở thế đối đầu / xã giao (chủ kênh 03/12/2026 sau p004, thay vì ép "bà/ông – cháu" nghe hiền).
PAIR_OK = {("bà", "cô"), ("cô", "bà"), ("ông", "cô"), ("cô", "ông"), ("anh", "em"), ("em", "anh"), ("chị", "em"), ("em", "chị"), ("chú", "cháu"), ("cháu", "chú"), ("bác", "cháu"),
           ("cháu", "bác"), ("cô", "cháu"), ("cháu", "cô"), ("ông", "cháu"), ("cháu", "ông"), ("bà", "cháu"), ("cháu", "bà"),
           ("cô", "em"), ("em", "cô"), ("anh", "anh"), ("chị", "chị"), ("anh", "chị"), ("chị", "anh"), ("anh", "cô"), ("cô", "anh"),
           ("ông", "ông"), ("bà", "bà"), ("cô", "cô"), ("ông", "bà"), ("bà", "ông"), ("anh", "cậu"), ("cậu", "anh"), ("em", "em"),
           ("cậu", "cháu"), ("cháu", "cậu"),      # cậu ruột (anh / em trai của mẹ, cả cậu của vợ) — p005
           ("ông", "anh"), ("anh", "ông"), ("bà", "anh"), ("anh", "bà"),   # người lớn tuổi ↔ thanh niên đối đầu / xã giao —
                                                  # cùng luật "bà/ông – cô" ở trên, phía nam (Số 2: Thành 28 ↔ ông Thắng 50)
           ("mày", "mày")}                        # trẻ con đối đầu (tie tre_con) — Số 1
SELF_FOR = {"mày": "tao"}    # gọi người kia "mày" thì xưng "tao"


def both_senior(x: str, y: str) -> bool:
    """Hai bên gọi nhau bằng tiếng bề trên / ngang hàng ("anh" ↔ "chị"): không ai xưng lại tiếng đó được — "Lương này anh chưa làm ra"
    nói với người mình gọi "chị" (Số 13) nghe ngược → cả hai xưng "tôi"."""
    return {x, y} <= {"anh", "chị", "ông", "bà"}


def _age_first(F, x: str, y: str, calls: list[str]) -> list[str]:
    ac, _ = _age_terms(F, x, y)        # theo tuổi đứng trước: 29 gọi 52 là "chú", không "anh"
    return sorted(calls, key=lambda w: (w not in ac, calls.index(w)))


def address_problems(address: list[dict]) -> list[str]:
    """Kiểm cứng G0: mỗi cặp hai chiều phải là cặp gọi nhau hợp lệ; X xưng = điều Y gọi X (hoặc "tôi")."""
    by = {(r["a"], r["b"]): r for r in address}
    out = []
    for (a, b), r in by.items():
        o = by.get((b, a))
        if not o or a > b:
            continue
        if (r["a_goi_b"], o["a_goi_b"]) not in PAIR_OK:
            out.append(f"{a} gọi {b} \"{r['a_goi_b']}\" nhưng {b} gọi {a} \"{o['a_goi_b']}\" — xưng hô không đối xứng")
        for u, v, x, y in ((a, b, r, o), (b, a, o, r)):
            if x["a_xung"] not in (y["a_goi_b"], "tôi", SELF_FOR.get(x["a_goi_b"])):
                out.append(f"{u} xưng \"{x['a_xung']}\" với {v} nhưng {v} gọi {u} là \"{y['a_goi_b']}\"")
    return out


def estimate(ctx: Ctx, sents: list[dict]) -> dict:
    han = sum(han_count(s["zh"]) for s in sents)
    L = acfg()["localize"]
    syl = int(han * float(L.get("est_syllables_per_han", 1.25)))
    spm = float(ctx.cfg.pipeline["tts"].get("syllables_per_minute", SPM_DEFAULT))
    minutes = round(syl / spm * 1.12, 1)     # + khoảng nghỉ giữa câu/cảnh ~12%
    return {"han": han, "syllables": syl, "minutes": minutes, "spm": spm}


def add_ancient_money(ctx: Ctx, loc: dict) -> list[str]:
    """Tiền thời cổ trong nguồn (两 bạc / 黄金 / 锭) mà bảng tiền chưa có → CODE thêm (số đổi bằng code, không cần model xác nhận:
    cụm có kim loại / 两 là tiền chắc chắn), tính lại cả bảng để giữ tương quan. Chốt `money_units` = ["đồng"] (một đơn vị)."""
    from .common import money_candidates
    have = {(int(n), z) for m in loc.get("money") or [] for n, z in zip(m.get("lines") or [], m.get("zh") or [])}
    have_lines = {int(n) for m in loc.get("money") or [] for n in m.get("lines") or []}
    new = [c for c in money_candidates(load_clean(ctx)) if c.get("ancient") and c["line"] not in have_lines
           and (c["line"], c["zh"]) not in have]
    ancient = is_ancient(loc)
    if ancient and "lạng" in (loc.get("money_units") or []):   # bảng cũ (trước luật 05/12/2026) → đơn vị mới
        loc["money_units"] = ["vàng", "đồng"]
    loc.setdefault("money_units", ["vàng", "đồng"] if ancient else ["đồng"])
    if not new:
        return []
    flat = [{"line": n, "zh": (m.get("zh") or [""])[min(i, len(m.get("zh") or [""]) - 1)], "cny": m["cny"],
             "what": (m.get("what") or [""])[0], "kind": (m.get("kinds") or [""])[0]}
            for m in loc.get("money") or [] for i, n in enumerate(m.get("lines") or [])]
    flat += [{"line": c["line"], "zh": c["zh"], "cny": c["cny"], "what": f"tiền {c['ancient']} thời cổ", "kind": c["ancient"]} for c in new]
    loc["money"], probs = money_map({"money": flat}, loc.get("era") or "hiện_đại")
    for x in probs:
        loc.setdefault("needs_review", []).append({"kind": "tiền", "msg": x, "src_lines": []})
    if ancient:
        return [f"câu {c['line']} {c['zh']} → chỉ / cây vàng (luật đơn vị tiền của kênh)" for c in new]
    return [f"câu {c['line']} {c['zh']} → {money_words(nice_round(c['cny'] * loc.get('money_factor', 5000), 2))}" for c in new]


def apply_decisions(ctx: Ctx, loc: dict) -> dict:
    """Quyết định của chủ kênh cho truyện này (adapt/decisions.json, chủ kênh ghi; agent không tự ghi):
    {"genders": {"<tên gốc>": "nam|nữ"}, "episode_ends_raw": [<dòng gỡ băng cuối mỗi tập trừ tập cuối>], "by", "at"}.
    Áp vào bảng Việt hóa: đổi giới tính, tách tập theo ranh giới dòng gỡ băng (không phụ thuộc cách đánh số cảnh); dòng "cần duyệt"
    tương ứng chuyển thành "đã quyết". Không có file → giữ nguyên."""
    D = ctx.read("decisions.json")
    if not D:
        return loc
    before = json.dumps(loc, ensure_ascii=False, sort_keys=True)
    done = []
    for src, g in (D.get("genders") or {}).items():
        for p in loc["persons"]:
            if p.get("src") == src or src in (p.get("variants") or []):
                p["gender"] = g
                done.append(f"{src}: giới tính {g}")
        loc["needs_review"] = [r for r in loc.get("needs_review") or []
                               if not (str(r.get("msg", "")).startswith(f"{src}:") and "giới tính" in str(r.get("msg", "")))]
    ends = [int(x) for x in D.get("episode_ends_raw") or []]
    if ends:
        from .clean import load_clean, load_scenes
        by = {s["n"]: s for s in load_clean(ctx)}
        scenes = load_scenes(ctx)
        cut = [next((sc["id"] for sc in scenes if by[sc["to"]]["raw"][1] == e), None) for e in ends]
        if None in cut:
            raise TitiError(f"decisions.json: ranh giới tập {ends} không trùng ranh giới cảnh nào (dòng gỡ băng cuối cảnh)")
        old = {int(e["to_scene"]): e.get("minutes") for e in loc.get("episodes") or []}
        bounds = [0] + cut + [scenes[-1]["id"]]
        loc["episodes"] = [{"n": k, "from_scene": bounds[k - 1] + 1, "to_scene": bounds[k], "minutes": old.get(bounds[k])}
                           for k in range(1, len(bounds))]
        loc["needs_review"] = [r for r in loc.get("needs_review") or [] if r.get("kind") != "tách_tập"]
        done.append("tách tập: " + "; ".join(f"tập {e['n']}: cảnh {e['from_scene']}–{e['to_scene']}" for e in loc["episodes"]))
    loc["decisions"] = {"by": D.get("by", "chủ kênh"), "at": D.get("at", ""), "applied": done}
    if json.dumps(loc, ensure_ascii=False, sort_keys=True) != before:
        ctx.write("localization.json", loc)
        log("  quyết định chủ kênh (adapt/decisions.json): " + " · ".join(done))
    return loc


def episodes(smap: dict, est: dict) -> list[dict]:
    """Vượt max_minutes → cắt tại mốc hồi gần điểm chia đều nhất."""
    mx = float(acfg()["localize"].get("max_minutes", 75))
    total = est["minutes"]
    k = int(total // mx) + (1 if total % mx else 0) if total > mx else 1
    n_sent = smap["scenes"][-1]["to"]
    if k <= 1:
        return [{"n": 1, "from_scene": 1, "to_scene": smap["scenes"][-1]["id"], "minutes": total}]
    by = {s["id"]: s for s in smap["scenes"]}
    act_ends = [a["to_scene"] for a in smap["acts"]][:-1]
    cuts = []
    for i in range(1, k):
        tgt = n_sent * i / k
        cand = min(act_ends or [s["id"] for s in smap["scenes"]], key=lambda sid: abs(by[sid]["to"] - tgt))
        cuts.append(cand)
    cuts = sorted(set(cuts))
    out, start = [], 1
    for j, c in enumerate(cuts + [smap["scenes"][-1]["id"]], 1):
        frac = (by[c]["to"] - by[start]["from"] + 1) / n_sent
        out.append({"n": j, "from_scene": start, "to_scene": c, "minutes": round(total * frac, 1)})
        start = c + 1
    return out


def era_md(loc: dict) -> list[str]:
    """Mục THỜI ĐẠI của bảng Việt hóa (chủ kênh 03/12/2026 sau p004): thời đại code chọn + lý do + bảng đạo cụ → tương đương."""
    if not loc.get("props"):
        return []
    era = loc.get("era") or "hiện_đại"
    L = ["## Thời đại", "", f"- **{'CỔ TRANG VIỆT' if era == 'cổ_trang' else 'HIỆN ĐẠI VIỆT NAM'}** — {loc.get('era_reason', '')}",
         f"- Nguồn: {loc.get('source_era') or '?'} · điểm Việt hóa bước tìm nguồn: {loc.get('viet_hoa') if loc.get('viet_hoa') is not None else '(không có)'}",
         "", "| Loại | Đạo cụ nguồn | Then chốt | Tương đương hiện đại VN | Cổ trang Việt | Dùng | Lý do |",
         "|---|---|---|---|---|---|---|"]
    for x in loc["props"]:
        L.append(f"| {x.get('kind')} | {x.get('src')} | {'có' if x.get('then_chot') else ''} | {x.get('hien_dai')} | {x.get('co_trang')} | "
                 f"{x.get('vn') or '(bỏ)'} | {x.get('ly_do', '')} |")
    return L + [""]


def bible_view(loc: dict) -> dict:
    """bible.json dạng cũ (cho tts/thumb/lint): characters + family. Không có beats/parts (remake mới không dùng)."""
    chars = [{"key": p["key"], "name": p["name"], "age": p["age"], "gender": p["gender"], "role": p["role_vn"],
              "role_short": p["role_short"], "appearance": p["appearance"],
              "archetype": ""} for p in loc["persons"]]
    return {"source": "adapt", "logline": loc.get("logline", ""), "motif_tags": loc.get("motifs", []), "characters": chars,
            "family": loc["family"], "era": loc.get("era") or "hiện_đại"}


def record_used_names(loc: dict, story_id: str = "") -> None:
    """Sau G2 (không phải practice): ghi tên đã dùng để truyện sau không bốc lại (kèm by_story: tên của từng truyện)."""
    p = _used_names_path()
    d = read_json(p, default={}) or {}
    mine = [x["name"] for x in loc["persons"]]
    names = list(dict.fromkeys((d.get("names") or []) + mine))
    by = dict(d.get("by_story") or {})
    if story_id:
        by[story_id] = list(dict.fromkeys(by.get(story_id, []) + mine))
    write_json(p, {"names": names, "by_story": by})


def table_md(loc: dict) -> str:
    """Bảng Việt hóa đọc được (cho báo cáo / chủ kênh)."""
    L = [f"# Bảng Việt hóa\n", f"- Vùng: {loc['region']} · thành phố: {loc['setting_city']} · ngôi kể: {loc['pov']} · "
         f"giọng dẫn: {loc['narrator']['gender']}", f"- Ước độ dài: {loc['estimate']['minutes']} phút "
         f"({loc['estimate']['han']} ký tự Hán → ~{loc['estimate']['syllables']} âm tiết)", "", *era_md(loc), "## Nhân vật", "",
         "| Gốc | Việt | key | giới | tuổi | vai |", "|---|---|---|---|---|---|"]
    for p in loc["persons"]:
        g = p["gender"] + ("" if p["gender"] == p["gender_src"] or p["gender_src"] == "?" else f" (gốc {p['gender_src']})")
        L.append(f"| {p['src']} ({'/'.join(p['variants'][1:4])}) | {p['name']} | {p['key']} | {g} | {p['age']} | {p['role_vn']} |")
    L += ["", "## Công ty / địa danh", ""]
    L += [f"- {c['src']} → {c['vn']}" for c in loc["companies"]] + [f"- {p['src']} → {p['vn']}" for p in loc["places"]]
    L += ["", "## Xưng hô (một cặp một cách)", ""]
    L += [f"- {a['a']} gọi {a['b']} \"{a['a_goi_b']}\", xưng \"{a['a_xung']}\" ({', '.join(a['kinds'])})" for a in loc["address"]]
    L += ["", f"## Tiền (sức mua, hệ số {loc['money_factor']:.0f} đ/tệ — không theo tỷ giá)", ""]
    L += [f"- {', '.join(m['zh'])} ({m['cny']:,} tệ; {', '.join(m['what'][:2])}) → {m['words']}" for m in loc["money"]]
    L += ["", "## Cơ chế pháp lý", ""]
    L += [f"- {m['key']}: {m.get('vn') or m.get('new_mechanism', '')[:120]} — {m['how'][:200]}" for m in loc["mechanisms"]]
    L += ["", "## Thuật ngữ", ""] + [f"- {t['src']} → {t['vn']}" for t in loc["terms"]]
    L += ["", "## Từ ngoại lai (cách đọc)", ""] + [f"- {k}: {v}" for k, v in loc["lexicon"].items()]
    L += ["", "## Tập", ""] + [f"- Tập {e['n']}: cảnh {e['from_scene']}–{e['to_scene']} (~{e['minutes']} phút)" for e in loc["episodes"]]
    L += ["", f"## Cần duyệt ({len(loc['needs_review'])})", ""]
    L += [f"- [{r['kind']}] {r['msg']}" for r in loc["needs_review"]]
    return "\n".join(L) + "\n"



