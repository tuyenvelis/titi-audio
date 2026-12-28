"""Bước 1–3 của luồng sáng tác (docs/RULES.md §2.8): rút cốt → dàn → kiểm dàn (code + model) → sửa / dựng lại dàn tới khi thông.

Dàn model viết gọi nhân vật bằng id (p1, p2…). CODE bốc tên (config/names.yaml, như bảng Việt hóa cũ: theo thế hệ + vùng, không
tên AI hay dùng, không tên đã dùng, con theo họ bố, vợ khác họ chồng), dựng cây gia phả + bảng xưng hô (titi/kinship.py) và ghi
`adapt/localization.json` cùng khuôn bảng Việt hóa cũ → bible.json, lint, cổng, lời bình, SEO, giọng, hình chạy như trước.
"""
from __future__ import annotations

import json
import re
import time
from datetime import date

from ..kinship import TIE_KINDS, Family, _norm_kind
from ..adapt.common import acfg
from ..util import ROOT, log, nfc, read_json, read_yaml, seeded, write_json, write_text
from ..adapt.common import tpl
from ..adapt.localize import PAIR_OK, _age_first, address_problems, banned_names, both_senior, pick_name, used_names
from . import check as CK
from .rules import rules_text

OUTLINES = ROOT / "data" / "write" / "outlines.json"


# ---------------- sổ dấu dàn ----------------
def recent_outlines() -> list[dict]:
    return list((read_json(OUTLINES, default={}) or {}).get("items") or [])


def record_outline(story_id: str, O: dict) -> None:
    """Sau G2 (không phải bài tập): ghi dấu dàn để 3 truyện sau không trùng (RULES 2.1)."""
    d = read_json(OUTLINES, default={}) or {}
    items = [x for x in d.get("items") or [] if x.get("story") != story_id]
    items.append({"story": story_id, "at": date.today().isoformat(), "logline": O.get("logline", ""),
                  "signature": {k: (O.get("signature") or {}).get(k, "") for k in CK.SIGNATURE_KEYS}})
    OUTLINES.parent.mkdir(parents=True, exist_ok=True)
    write_json(OUTLINES, {"items": items})


def trends() -> list[dict]:
    return list((read_yaml(ROOT / "config" / "trends.yaml") or {}).get("trends") or [])


def live_trends(today: date) -> list[dict]:
    return [t for t in trends() if (CK._date(t.get("expires")) or date.min) >= today]


# ---------------- bước 1: rút cốt ----------------
def cot(ctx, source: str) -> dict:
    def val(d):
        for k in ("premise", "core_conflict", "source_twists", "source_ending"):
            assert str(d.get(k) or "").strip() or d.get(k), f"thiếu {k}"
    d = ctx.llm(tpl("write_cot", SOURCE=source[:60000]), role="write_cot", step="1 rút cốt", as_json=True, validate=val)
    ctx.write("cot.json", d)
    return d


# ---------------- bước 2: dàn ----------------
def _cities() -> str:
    from ..adapt.common import vn_context
    return "; ".join(c["name"] for c in vn_context().get("cities") or [])


def outline(ctx, C: dict, today: date) -> dict:
    rec = recent_outlines()[-3:]
    T = live_trends(today)
    d = ctx.llm(tpl("write_outline", RULES=rules_text("2.1", "2.2", "2.3", "2.4", "2.5", "C"), COT=json.dumps(C, ensure_ascii=False),
                    RECENT=json.dumps([{"story": r.get("story"), "logline": r.get("logline"), "signature": r.get("signature")} for r in rec],
                                      ensure_ascii=False) if rec else "(chưa có truyện sáng tác nào)",
                    TRENDS=json.dumps([{k: t.get(k) for k in ("phrase", "meaning", "fits", "context", "expires")} for t in T],
                                      ensure_ascii=False) if T else "(danh sách trống — không dùng câu trend)",
                    TODAY=today.isoformat(), CITIES=_cities(), TIE_KINDS=", ".join(TIE_KINDS),
                    SCENES=", ".join(ctx.cfg.scene_codes)),
                role="write_outline", step="2 dàn", as_json=True, validate=_val_outline)
    return d


def _val_outline(d):
    assert isinstance(d.get("persons"), list) and d["persons"], "thiếu persons"
    assert isinstance(d.get("scenes"), list) and d["scenes"], "thiếu scenes"
    assert isinstance(d.get("steps"), list) and d["steps"], "thiếu steps"


# ---------------- bước 3: kiểm dàn ----------------
def model_check(ctx, O: dict, step: str = "3 kiểm dàn (model)") -> list[dict]:
    def val(d):
        assert isinstance(d.get("findings"), list), "findings phải là list"
    d = ctx.llm(tpl("write_outline_check", RULES=rules_text("2.3", "2.4"), OUTLINE=json.dumps(O, ensure_ascii=False)),
                role="write_check", step=step, as_json=True, validate=val)
    out = []
    for f in d.get("findings") or []:
        sev = str(f.get("severity") or "S2").upper()
        out.append({"check": f"logic:{f.get('type') or 'khác'}", "severity": "S1" if sev == "S1" else "S2",
                    "msg": str(f.get("msg") or "")[:400], "where": str(f.get("where") or ""), "fix": str(f.get("fix") or "")[:300]})
    return out


def _items(findings: list[dict]) -> str:
    return "\n".join(f"- [{f['severity']}] {f['check']} @ {f.get('where', '')}: {f['msg']}" + (f" → {f['fix']}" if f.get("fix") else "")
                     for f in findings)


def fix_outline(ctx, O: dict, findings: list[dict], today: date, rnd: int = 1) -> dict:
    T = live_trends(today)
    return ctx.llm(tpl("write_outline_fix", RULES=rules_text("2.3", "2.4"), OUTLINE=json.dumps(O, ensure_ascii=False),
                       FINDINGS=_items(findings), ROUND=str(rnd),
                       TRENDS=json.dumps([t.get("phrase") for t in T], ensure_ascii=False) if T else "(trống)"),
                   role="write_outline", step=f"3 vòng {rnd}: sửa dàn", as_json=True, validate=_val_outline)


def rebuild_outline(ctx, O: dict, findings: list[dict], from_step: int, today: date, rnd: int) -> dict:
    """Vá không được: quay về chuỗi mưu, dựng lại từ mắt xích `from_step` trở về sau (kèm sự thật, cảnh, điều biết, tiền dính theo)."""
    T = live_trends(today)
    return ctx.llm(tpl("write_outline_rebuild", RULES=rules_text("2.3", "2.4"), OUTLINE=json.dumps(O, ensure_ascii=False),
                       FINDINGS=_items(findings), FROM_STEP=str(from_step), ROUND=str(rnd),
                       TRENDS=json.dumps([t.get("phrase") for t in T], ensure_ascii=False) if T else "(trống)"),
                   role="write_outline", step=f"3 vòng {rnd}: dựng lại dàn từ bước {from_step}", as_json=True, validate=_val_outline)


def step_of(O: dict, where: str) -> int:
    """Mắt xích (số bước trong chuỗi mưu) mà một lỗi dính vào, từ chỗ lỗi `where` (steps.N / scenes.N / schemes.N / truth.NGÀY /
    knowledge.kN / money…). Không xác định được → bước 1 (dựng lại cả chuỗi)."""
    steps = sorted(O.get("steps") or [], key=lambda s: int(s.get("n") or 0))
    if not steps:
        return 1
    first = int(steps[0].get("n") or 1)

    def by_scene(n) -> int | None:
        for s in steps:
            if str(s.get("scene")) == str(n):
                return int(s.get("n") or first)
        later = [s for s in steps if str(s.get("scene") or "").isdigit() and str(n).isdigit() and int(s["scene"]) >= int(n)]
        return int(later[0].get("n") or first) if later else None
    w = str(where or "")
    m = re.match(r"\s*(\w+)[.\[\s]*([\w-]+)?", w)
    kind, arg = (m.group(1), m.group(2) or "") if m else ("", "")
    got = None
    if kind == "steps" and arg.isdigit():
        got = int(arg)
    elif kind == "scenes" and arg.isdigit():
        got = by_scene(arg)
    elif kind == "schemes" and arg.isdigit():
        S = O.get("schemes") or []
        i = int(arg)
        sc = (S[i - 1] if 0 < i <= len(S) else S[i] if i < len(S) else {}).get("scene") if S else None
        got = by_scene(sc) if sc is not None else None
    elif kind == "truth" and re.match(r"\d{4}-\d{2}-\d{2}", arg):
        for sc in sorted(O.get("scenes") or [], key=lambda x: int(x.get("n") or 0)):
            if str(sc.get("date") or "") >= arg and not sc.get("flashback"):
                got = by_scene(sc.get("n"))
                break
    elif kind == "knowledge":
        k = next((x for x in O.get("knowledge") or [] if str(x.get("id")) == arg), None)
        got = by_scene(k.get("scene")) if k else None
    return max(first, got) if got else first


# ---------------- tên + cây gia phả + xưng hô (khuôn bảng Việt hóa) ----------------
_ORD = {"cả": "Cả", "hai": "Hai", "ba": "Ba", "tư": "Tư", "bốn": "Tư", "năm": "Năm", "sáu": "Sáu", "bảy": "Bảy", "tám": "Tám",
        "chín": "Chín", "mười": "Mười", "út": "Út"}
_ORD_RE = re.compile(r"(?<!\w)(?:anh|chị|chú|cô|cậu|dì|bác|em|con)\s+(?:thứ\s+)?(Cả|Hai|Ba|Tư|Năm|Sáu|Bảy|Tám|Chín|Mười|Út)(?!\w)")


def thu_of(p: dict) -> str:
    """Thứ trong nhà của một nhân vật dàn: trường "thu", không có thì đọc từ vai ("chú Ba, em ruột của p2" → Ba). Thứ theo nhà
    chồng / vợ (thím Ba, mợ Hai) không phải thứ của người đó nên không đọc."""
    t = nfc(str(p.get("thu") or p.get("thứ") or "")).strip()
    if t:
        return _ORD.get(t.lower(), t)
    m = _ORD_RE.search(nfc(str(p.get("role_vn") or "")))
    return m.group(1) if m else ""


_WORD_RE = re.compile(r"[^\W\d_]+")
_SENT_END = re.compile(r"(^|[.!?…:;\"“(\-–—]\s*)$")


def cap_runs(text: str) -> list[str]:
    """Cụm chữ viết hoa liền nhau GIỮA câu ("ở Cái Bè, Tiền Giang" → Cái Bè, Tiền Giang); bỏ chữ hoa đầu câu."""
    t, out, run, end = nfc(text), [], [], -1
    for m in _WORD_RE.finditer(t):
        w = m.group(0)
        if w[0].isupper() and (run and not t[end:m.start()].strip() or not run and not _SENT_END.search(t[:m.start()])):
            run.append(w)
            end = m.end()
            continue
        if run:
            out.append(" ".join(run))
        run, end = [], -1
        if w[0].isupper() and not _SENT_END.search(t[:m.start()]):
            run, end = [w], m.end()
    if run:
        out.append(" ".join(run))
    return out


def outline_places(O: dict) -> list[dict]:
    """Địa danh của truyện cho bảng Việt hóa (kiểm "tên_lạ"): bối cảnh, nơi diễn ra từng cảnh và mọi cụm viết hoa giữa câu trong
    dàn (sự thật, cảnh, vai, nghề…). Chủ kênh 18/12/2026: địa danh không gò bó — dàn dùng nơi nào thì kịch bản được gọi nơi đó;
    địa danh quen thuộc ngoài dàn ở config/vn_places.yaml."""
    found: list[str] = []

    def add(x: str) -> None:
        x = nfc(str(x or "")).strip()
        if x and x not in found and x.lower() not in _ORD:     # "Ba", "Út" lẻ là thứ trong nhà, không phải địa danh
            found.append(x)
    add(O.get("setting_city"))
    for s in O.get("scenes") or []:
        add(s.get("place"))

    def walk(v) -> None:
        if isinstance(v, str):
            for x in cap_runs(v):
                add(x)
        elif isinstance(v, dict):
            for k, x in v.items():
                if k not in ("id", "scene_code", "severity", "root"):     # root = điển Tam Quốc gốc của mưu, không phải địa danh
                    walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)
    walk({k: O.get(k) for k in ("logline", "changes_from_source", "motifs", "persons", "truth", "scenes", "steps", "schemes")})
    return [{"entity": f"place{i}", "src": x, "variants": [x], "vn": x} for i, x in enumerate(found, 1)]
def to_loc(ctx, O: dict) -> tuple[dict, list[dict]]:
    """Dàn → bảng (khuôn adapt/localization.json). CODE bốc tên. → (loc, lỗi gia phả / xưng hô)."""
    region = "bac" if str(O.get("region") or "").lower().startswith("b") else "nam"
    rng = seeded(ctx.st.id, "names")
    prev = read_json(ctx.st.p("adapt", "localization.json"), default={}) or {}
    own = {x["name"] for x in prev.get("persons") or []}
    avoid = set() if ctx.practice else used_names(ctx.st.id, own)
    persons = [p for p in O.get("persons") or [] if p.get("id")]
    fam_d = O.get("family") or {}
    father = {str(r["con"]): str(r["bo"]) for r in fam_d.get("parents") or [] if r.get("con") and r.get("bo")}
    spouse = {}
    for m in fam_d.get("marriages") or []:
        if m.get("chong") and m.get("vo"):
            spouse[str(m["chong"])], spouse[str(m["vo"])] = str(m["vo"]), str(m["chong"])

    def depth(e: str, seen=()) -> int:
        f = father.get(e)
        return 0 if not f or f in seen else 1 + depth(f, (*seen, e))
    def heirs(e: str, seen=()) -> list[str]:
        kids = [c for c, f in father.items() if f == e and c not in seen]
        return kids + [x for c in kids for x in heirs(c, (*seen, e, *kids))]
    order = sorted(persons, key=lambda p: (depth(str(p["id"])), not p.get("narrator")))
    taken_g, taken_f, keys, sur_of, P = set(), set(), set(), {}, []
    old = {x.get("entity"): x for x in prev.get("persons") or []}
    for p in order:
        e, g, age = str(p["id"]), ("nữ" if p.get("gender") == "nữ" else "nam"), int(p.get("age") or 30)
        o = old.get(e)
        sp = spouse.get(e, "")                # họ người phối ngẫu: đã bốc, bị ép theo cha họ, hoặc tên cũ sẽ giữ
        sp_sur = {x for x in (sur_of.get(sp), sur_of.get(father.get(sp, "")), (old.get(sp) or {}).get("surname")) if x} if sp else set()
        for c in heirs(e):                    # con mang họ này: tránh luôn họ dâu / rể (bốc trước cha chồng thì hai vợ chồng trùng họ,
            cs = spouse.get(c, "")            # model dựng lại dàn mấy vòng cũng không sửa được — Số 11, 28/12/2026)
            sp_sur |= {x for x in (sur_of.get(cs), sur_of.get(father.get(cs, ""))) if x}
        if (o and o.get("gender") == g and (not father.get(e) or sur_of.get(father[e]) in (None, o.get("surname")))
                and o.get("surname") not in sp_sur):   # tên cũ trùng họ vợ / chồng → bốc lại (model không sửa được)
            full, sur, given = o["name"], o["surname"], o["given"]            # dựng lại bảng: giữ tên đã bốc
        else:
            full, sur, given = pick_name(g, age, region, rng, taken_g, taken_f, avoid, surname=sur_of.get(father.get(e, "")),
                                         avoid_surnames=sp_sur or None)
        sur_of[e] = sur
        taken_g.add(given)
        taken_f.add(full)
        key = given.replace(" ", "_")
        if age >= 50:
            key = ("ông_" if g == "nam" else "bà_") + key
        while key in keys:
            key = sur + "_" + key
        keys.add(key)
        P.append({"entity": e, "key": key, "name": full, "surname": sur, "given": given, "gender": g, "gender_src": g, "age": age,
                  "thu": thu_of(p),
                  "role_vn": nfc(str(p.get("role_vn") or "")), "role_short": nfc(str(p.get("role_short") or "")).strip(),
                  "appearance": nfc(str(p.get("appearance") or "")), "job": nfc(str(p.get("job") or "")), "src": e, "variants": [e],
                  "narrator": bool(p.get("narrator"))})
    pk = {p["entity"]: p["key"] for p in P}
    narr = next((p for p in P if p["narrator"]), None)
    third = str(O.get("pov") or "") == "ngôi thứ ba"
    fam = {"vung": region, "goi_bo_me": "ba/má" if region == "nam" else "bố/mẹ",
           "goc_nhin": f"ngôi thứ nhất:{narr['key']}" if narr and not third else "ngôi thứ ba",
           "persons": [{"key": p["key"], "ho_ten": p["name"], "gioi": p["gender"], "tuoi": p["age"], "ho_khai_sinh": p["surname"],
                        **({"thu": p["thu"]} if p["thu"] else {})} for p in P],
           "parents": [{"con": pk.get(str(r.get("con"))), "bo": pk.get(str(r.get("bo"))), "me": pk.get(str(r.get("me")))}
                       for r in fam_d.get("parents") or [] if pk.get(str(r.get("con")))],
           "marriages": [{"chong": pk.get(str(m.get("chong"))), "vo": pk.get(str(m.get("vo"))), "ly_do": m.get("ly_do") or ""}
                         for m in fam_d.get("marriages") or [] if pk.get(str(m.get("chong"))) and pk.get(str(m.get("vo")))],
           "ties": []}
    for r in fam_d.get("nhan_nuoi") or []:
        c, ad = pk.get(str(r.get("con"))), [pk.get(str(a)) for a in r.get("nguoi_nuoi") or [] if pk.get(str(a))]
        if c and ad:
            fam.setdefault("nhan_nuoi", []).append({"con": c, "nguoi_nuoi": ad, "can_cu": str(r.get("can_cu") or "")})
    raw = [t for t in O.get("ties") or [] if pk.get(str(t.get("a"))) and pk.get(str(t.get("b")))]
    F0 = Family.from_bible({"family": fam, "characters": []})
    F_err: list[dict] = []
    keep = []
    for t in raw:
        a, b = pk[str(t["a"])], pk[str(t["b"])]
        if F0.relation(a, b):                      # họ hàng: cây quyết xưng hô, không thêm cặp thứ hai
            continue
        keep.append(t)
    fam["ties"] = [{"a": pk[str(t["a"])], "b": pk[str(t["b"])], "quan_he": [_norm_kind(q) for q in t.get("quan_he") or ["lạ"]],
                    **({"tre_con": True} if t.get("tre_con") is True else {})} for t in keep]
    F = Family.from_bible({"family": fam, "characters": []})
    address = []
    for t, ft in zip(keep, fam["ties"]):
        x, y = ft["a"], ft["b"]
        rx, ry = F.address(x, y), F.address(y, x)
        if not rx or not ry:
            continue
        cx, cy = _age_first(F, x, y, list(rx["calls"])), _age_first(F, y, x, list(ry["calls"]))
        want = (nfc(str(t.get("a_goi_b") or "")).strip().lower(), nfc(str(t.get("b_goi_a") or "")).strip().lower())
        cands = [(u, v) for u in cx for v in cy if (u, v) in PAIR_OK]
        pick = want if want in cands else (cands[0] if cands else None)
        if pick is None:
            F_err.append(CK._f("xưng_hô", f"{x}–{y}: không có cặp xưng hô đối xứng hợp lệ ({cx} / {cy})", "ties"))
            pick = (cx[0] if cx else "", cy[0] if cy else "")
        for (u, v, r, c, q, gk, xk) in ((x, y, rx, pick[0], pick[1], "a_goi_b", "a_xung"), (y, x, ry, pick[1], pick[0], "b_goi_a", "b_xung")):
            me = list(r["self"])
            s = "tôi" if "tôi" in me and (set(r["kinds"]) & {"đối_đầu", "lạ"} or both_senior(c, q)) else (q if q in me else ("tôi" if "tôi" in me else (me[0] if me else "")))
            ft[gk], ft[xk] = c, s
            address.append({"a": u, "b": v, "kinds": r["kinds"], "a_goi_b": c, "a_xung": s, "narr": r.get("narr") or []})
    KR = (ctx.cfg.pipeline.get("rules") or {}).get("kinship") or {}
    for m in F.check(KR, [p["key"] for p in P]) + F.check_ties([p["key"] for p in P]):
        F_err.append(CK._f("gia_phả", m, "family"))
    for m in address_problems(address):
        F_err.append(CK._f("xưng_hô", m, "ties"))
    # cặp cùng có mặt một cảnh mà không có quan hệ (họ hàng hoặc ties) → model chưa khai xưng hô
    for s in O.get("scenes") or []:
        pres = [pk[str(x)] for x in s.get("present") or [] if pk.get(str(x))]
        for i, a in enumerate(pres):
            for b in pres[i + 1:]:
                if not F.relation(a, b) and not any({t["a"], t["b"]} == {a, b} for t in fam["ties"]):
                    F_err.append(CK._f("xưng_hô", f"{a}–{b} cùng ở cảnh {s.get('n')} nhưng chưa khai quan hệ (ties)", "ties", "S2"))
    full_ban, given_ban, sur_ban = banned_names()
    for p in P:
        if p["name"] in full_ban or p["given"] in given_ban or p["surname"] in sur_ban:
            F_err.append(CK._f("tên", f"tên {p['name']} nằm trong danh sách cấm", "persons"))
    seen = set()
    F_err = [f for f in F_err if not (f["msg"] in seen or seen.add(f["msg"]))]
    money = []
    for m in O.get("money") or []:
        unit = nfc(str(m.get("unit") or "đồng")).lower()
        try:
            v = int(round(float(m.get("value"))))
        except (TypeError, ValueError):
            continue
        row = {"id": m.get("id"), "what": [nfc(str(m.get("what") or ""))], "words": nfc(str(m.get("words") or "")), "unit": unit,
               "calc": m.get("calc"), "zh": [], "lines": [], "cny": 0}
        if unit == "đồng":
            row["vnd"] = v
        elif unit in ("chỉ", "cây"):
            row["chi"] = v * (10 if unit == "cây" else 1)
        money.append(row)
    city = nfc(str(O.get("setting_city") or ""))
    loc = {"version": 1, "flow": "sáng_tác", "region": region, "setting_city": city, "logline": nfc(str(O.get("logline") or "")),
           "motifs": list(O.get("motifs") or []), "era": "hiện_đại",
           "narrator": {"gender": (narr or {}).get("gender") or "nữ", "key": (narr or {}).get("key", "")},
           "pov": "ngôi thứ ba" if third or not narr else "ngôi thứ nhất",
           "persons": P, "family": fam, "address": address,
           "companies": [{"entity": f"c{i}", "src": c, "variants": [c], "kind": "công_ty", "vn": nfc(str(c))}
                         for i, c in enumerate(O.get("companies") or [], 1)],
           "places": outline_places(O),
           "mechanisms": [], "money_factor": 1.0, "money": money, "money_units": ["đồng"], "orgs": [], "terms": [],
           "lexicon": {str(k): str(v) for k, v in (O.get("lexicon") or {}).items()},
           "scene_codes": {str(s.get("n")): s.get("scene_code") or "office_open" for s in O.get("scenes") or []},
           "estimate": {"minutes": 0, "han": 0, "syllables": 0}, "episodes": [], "needs_review": [], "keys": pk}
    return loc, F_err


def named(O: dict, pk: dict[str, str]) -> dict:
    """Dàn với id → key nhân vật (đưa cho bước viết; key = tên gọi trong tag thoại)."""
    s = json.dumps(O, ensure_ascii=False)
    for e in sorted(pk, key=len, reverse=True):
        s = re.sub(rf'(?<![\w]){re.escape(e)}(?![\w])', pk[e], s)
    return json.loads(s)


def dan_md(O: dict, loc: dict) -> str:
    """write/dan.md — dàn đọc được (tên đã bốc)."""
    pk = loc.get("keys") or {}
    N = named(O, pk)
    by = {p["key"]: p for p in loc["persons"]}
    L = [f"# Dàn — {N.get('title_idea', '')}", "", f"- Logline: {N.get('logline', '')}",
         f"- Bối cảnh: {loc.get('setting_city', '')} · vùng {loc['region']} · ngôi kể: {loc['pov']} · mở truyện ngày {N.get('today', '')}",
         f"- Đổi so với nguồn: {'; '.join(N.get('changes_from_source') or [])}", "", "## Nhân vật", "",
         "| key | họ tên | tuổi | giới | vai | nghề | muốn | sợ | biết lúc mở | không biết | không ai cản thì |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for p in N.get("persons") or []:
        k = p.get("id")
        q = by.get(k, {})
        L.append(f"| {k} | {q.get('name', '')} | {p.get('age')} | {p.get('gender')} | {p.get('role_vn', '')} | {p.get('job', '')} | "
                 f"{p.get('wants', '')} | {p.get('fears', '')} | {p.get('knows', '')} | {p.get('not_knows', '')} | {p.get('if_unstopped', '')} |")
    L += ["", "## Hồ sơ sự thật", ""] + [f"- {t.get('t')} · {', '.join(map(str, t.get('who') or []))}: {t.get('what')}"
                                       + ("" if t.get("narrator_sees") else " (người kể không thấy)") for t in N.get("truth") or []]
    L += ["", "## Tiền (bấm máy)", ""] + [f"- {m.get('id')} {m.get('what')}: {m.get('calc')} = {m.get('value'):,} {m.get('unit', 'đồng')} "
                                       f"(«{m.get('words', '')}»)" if isinstance(m.get("value"), (int, float)) else f"- {m}" for m in N.get("money") or []]
    L += ["", "## Ai biết gì", ""] + [f"- {k.get('id')}: {k.get('who')} biết «{k.get('fact')}» ở cảnh {k.get('scene')} ({k.get('how')}"
                                    + (f", từ {k.get('from')}" if k.get("from") else "") + ")" for k in N.get("knowledge") or []]
    L += ["", "## Chuỗi bước", ""]
    for s in N.get("steps") or []:
        L.append(f"{s.get('n')}. (cảnh {s.get('scene')}) {s.get('actor')} — biết: {', '.join(map(str, s.get('knows') or [])) or '—'} · "
                 f"làm: {s.get('action')} · đối thủ: {s.get('opponent_reaction')} · kết quả: {s.get('result')}")
    L += ["", "## Mưu", "", "| nước | gốc | câu nhân vật nói | người nghe dùng được | giá | cảnh |", "|---|---|---|---|---|---|"]
    L += [f"| {m.get('move')} | {m.get('root')} | {m.get('line')} | {m.get('usable')} | {m.get('cost')} | {m.get('scene')} |" for m in N.get("schemes") or []]
    L += ["", "## Kiểm hấp dẫn", ""] + [f"- {k}: {v}" for k, v in (N.get("appeal") or {}).items()]
    L += ["", "## Cảnh", ""]
    for s in N.get("scenes") or []:
        L.append(f"{s.get('n')}. {s.get('date')} · {s.get('place')} [{s.get('scene_code')}] · có mặt: {', '.join(map(str, s.get('present') or []))}"
                 f"{' · HỒI TƯỞNG' if s.get('flashback') else ''} · {s.get('beat', '')}\n   {s.get('summary')}"
                 + (f"\n   Muốn: {s.get('muon', '')} · Cản: {s.get('can', '')}" if s.get("muon") else "")
                 + "".join(f"\n   - {x}" for x in s.get("nuoc") or [])
                 + (f"\n   Lật: {s.get('lat', '')} · Câu chốt: «{s.get('cau_chot', '')}»" if s.get("lat") else ""))
    L += ["", "## Dấu dàn", ""] + [f"- {CK.SIGNATURE_LABEL[k]}: {(N.get('signature') or {}).get(k, '')}" for k in CK.SIGNATURE_KEYS]
    if N.get("trends"):
        L += ["", "## Câu trend", ""] + [f"- «{t.get('phrase')}» — {t.get('speaker')}, cảnh {t.get('scene')}" for t in N["trends"]]
    return "\n".join(L) + "\n"


def _fl(F: list[dict]) -> list[str]:
    return [f"- [{f['severity']}] {f['check']} @ {f.get('where', '')}: {f['msg']}" for f in F]


def check_md(rep: dict) -> str:
    L = ["# Kiểm dàn", "", f"## Lần đầu — code {len(rep.get('code_before') or [])} lỗi · model {len(rep.get('model') or [])} lỗi", "",
         "### Code", ""] + _fl(rep.get("code_before") or []) + ["", "### Model — logic", ""] + _fl(rep.get("model") or []) + [""]
    for r in rep.get("rounds") or []:
        how = "sửa" if r["kind"] == "sửa" else f"dựng lại từ bước {r['from_step']}"
        L += [f"## Vòng {r['n']} — {how} · lỗi chặn + S1: {r['before']} → {r['after']} · {r['seconds']:.0f}s · {r['calls']} lượt gọi", ""]
        if r.get("why"):
            L += [f"Lý do: {r['why']}", ""]
        L += ["### Code", ""] + _fl(r.get("code") or []) + ["", "### Model — logic", ""] + _fl(r.get("model") or []) + [""]
    if rep.get("stopped"):
        L += [f"**Dừng: {rep['stopped']}**", ""]
    L.append(f"Kết quả: **{'ĐẠT' if rep.get('pass') else 'CHƯA ĐẠT'}** (đạt khi hết lỗi chặn code và S1 logic)")
    return "\n".join(L) + "\n"


def blocking(code: list[dict], model: list[dict]) -> list[dict]:
    return [f for f in code if f["severity"] == "chặn"] + [f for f in model if f["severity"] == "S1"]


def outline_blocking(rep: dict) -> list[dict]:
    """Lỗi chặn của dàn cuối: lỗi chặn code + S1 logic của lượt kiểm cuối."""
    return blocking(rep.get("code_after") or [], rep.get("model_after") or [])


def _key(f: dict) -> tuple:
    """Nhận ra cùng một lỗi qua hai vòng: lỗi code theo nội dung; lỗi model (lời mỗi lượt khác) theo loại + chỗ."""
    return (f["check"], f.get("where", ""), f["msg"]) if not f["check"].startswith("logic:") else (f["check"], f.get("where", ""))


def loop_cap_s() -> float:
    """Trần an toàn của vòng sửa dàn (CLAUDE.md VẬN HÀNH 4): 2 × ước tính, tối thiểu 15 phút."""
    L = acfg().get("write_outline_loop") or {}
    est = float(L.get("round_minutes", 6)) * float(L.get("est_rounds", 3))
    return max(15.0, 2 * est) * 60


def run_outline(ctx, source: str) -> tuple[dict, dict, dict]:
    """Bước 1–3 (cache theo prompt). → (dàn cuối, loc, báo cáo kiểm dàn).

    Vòng 1 sửa theo mọi lỗi lần đầu; các vòng sau chỉ đưa lỗi còn lại (chặn code + S1 model). Sau mỗi vòng kiểm lại CẢ dàn bằng
    code lẫn model. Một lỗi còn nguyên sau một vòng, hoặc vòng không làm giảm tổng lỗi chặn + S1 → vòng sau DỰNG LẠI chuỗi mưu từ
    mắt xích dính lỗi (sớm nhất) trở về sau. Lặp tới khi hết lỗi chặn + S1 (G0 đạt) hoặc chạm trần thời gian → dừng, pass False
    (RULES 2.8 bước 3, CEO 17/12/2026)."""
    today = date.today()
    C = ctx.read("cot.json") or cot(ctx, source)
    O = ctx.read("outline_v1.json")         # dàn đã dựng thì giữ (như cốt): sửa luật / prompt không dựng lại dàn từ đầu;
    if not O:                               # muốn dựng lại dàn từ cốt thì xóa write/outline_v1.json
        O = outline(ctx, C, today)
        ctx.write("outline_v1.json", O)
    rec = [r for r in recent_outlines() if r.get("story") != ctx.st.id]

    def check(O, step):
        loc, fam_err = to_loc(ctx, O)
        code = CK.code_checks(O, recent=rec, trends=trends(), today=today) + fam_err
        return loc, code, model_check(ctx, O, step=step)
    loc, code, M = check(O, "3 kiểm dàn (model)")
    log(f"  kiểm dàn lần đầu: code {len(code)} lỗi · model {len(M)} lỗi ({sum(1 for f in M if f['severity'] == 'S1')} S1)")
    rep = {"code_before": code, "model": M, "rounds": [], "fixed": False}
    cap, t_start = loop_cap_s(), time.time()
    B = blocking(code, M)
    todo = code + M                        # vòng 1: sửa mọi lỗi lần đầu (cả S2); sau đó chỉ lỗi chặn + S1 còn lại
    stuck, rnd, rebuilt = [], 0, []
    while todo:
        if time.time() - t_start > cap:
            rep["stopped"] = (f"chạm trần {cap / 60:.0f} phút (CLAUDE.md VẬN HÀNH 4) sau {rnd} vòng; còn {len(B)} lỗi chặn + S1; "
                              f"đã dựng lại: {', '.join(rebuilt) or 'chưa'}")
            log(f"  ✘ {rep['stopped']}")
            break
        rnd += 1
        ctx.outline_rounds = rnd
        ctx.set_passes(0, 0, rnd)                       # trần lượt gọi nới theo số vòng (budget.write.per_outline_round)
        n0, t0 = len(ctx.calls()), time.time()
        if stuck:
            frm = min(step_of(O, f.get("where", "")) for f in stuck)
            kind, why = "dựng lại", "; ".join(sorted({f"{f['check']} @ {f.get('where', '')}" for f in stuck}))[:400]
            log(f"  ▶ vòng {rnd}: DỰNG LẠI chuỗi mưu từ bước {frm} (vá không được: {why}) · trước {len(B)} lỗi chặn + S1")
            O = rebuild_outline(ctx, O, todo, frm, today, rnd)
            rebuilt.append(f"vòng {rnd} từ bước {frm}")
        else:
            frm, kind, why = 0, "sửa", ""
            log(f"  ▶ vòng {rnd}: sửa dàn theo {len(todo)} lỗi · trước {len(B)} lỗi chặn + S1")
            O = fix_outline(ctx, O, todo, today, rnd)
        loc, code, M = check(O, f"3 vòng {rnd}: kiểm lại dàn (model)")
        B2 = blocking(code, M)
        prev = {_key(f) for f in B}
        same = [f for f in B2 if _key(f) in prev]
        stuck = same or (B2 if B and len(B2) >= len(B) else [])
        r = {"n": rnd, "kind": kind, "from_step": frm, "why": why, "before": len(B), "after": len(B2), "code": code, "model": M,
             "seconds": round(time.time() - t0, 1), "calls": len(ctx.calls()) - n0}
        rep["rounds"].append(r)
        rep["fixed"] = True
        log(f"  ◀ vòng {rnd} ({kind}): lỗi chặn + S1 {len(B)} → {len(B2)} · code {len(code)} · model {len(M)} "
            f"({sum(1 for f in M if f['severity'] == 'S1')} S1) · {r['seconds']:.0f}s · {r['calls']} lượt gọi")
        write_text(ctx.p("outline_check.md"), check_md({**rep, "code_after": code, "model_after": M}))
        B, todo = B2, B2
    rep["code_after"], rep["model_after"] = code, M
    rep["rebuilt"] = rebuilt
    rep["pass"] = not outline_blocking(rep)
    ctx.write("outline.json", O)
    ctx.write("outline_check.json", rep)
    write_text(ctx.p("dan.md"), dan_md(O, loc))
    write_text(ctx.p("outline_check.md"), check_md(rep))
    return O, loc, rep
