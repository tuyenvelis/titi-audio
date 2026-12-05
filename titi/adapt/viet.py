"""BA KIỂM VIỆT HÓA (chủ kênh 02/12/2026 sau p001/p002) — code, không gọi model; chạy ở bảng Việt hóa (G0), sau mỗi cảnh viết
xong (`local.py`) và ở G2 (`translate.code_checks`, `review.final_checks`):

a) HỌ THỐNG NHẤT: mỗi gia đình trong bảng có một họ. "nhà họ X", "họ X", "ông X / bà X" (X là một họ) phải là họ có trong bảng
   (người dâu / rể giữ họ riêng). G0: bảng tự mâu thuẫn (魏家 → "nhà họ Ngụy" trong khi 魏大人 → Lê Văn Chính) → CODE ánh xạ mọi
   biến thể tên nhà về đúng họ đã chọn (`fix_house_names`), còn sót → lỗi chặn G0.
b) ĐƠN VỊ TIỀN CỦA KÊNH (chủ kênh 05/12/2026): chỉ đồng, chỉ / cây vàng, đô la. Hiện đại: tiền nguồn (元/块/万) → đồng;
   cổ trang: 两 bạc / 黄金 / 锭 → chỉ / cây vàng, khoản lẻ → đồng; số do code đổi (`config/vn_context.yaml → money`). Kịch bản
   gặp đơn vị khác (lạng, lượng, nén, đĩnh, thỏi, quan, "N cây vàng" khi bảng không chốt vàng) → lỗi chặn, mọi thời đại.
c) Cụm thời cổ / Trung lọt vào truyện HIỆN ĐẠI (`vn_guard.yaml → cn_traces.modern_block`): cổng thành, lượng bạc, tướng phủ,
   đại nhân… — chỉ áp khi bảng Việt hóa là bối cảnh hiện đại (`loc.era`, mặc định "hiện_đại").
"""
from __future__ import annotations

import re
from collections import Counter
from functools import lru_cache

from ..util import ROOT, nfc, read_yaml
from .era import ANCIENT, MODERN, is_ancient

HAN1 = re.compile(r"[一-鿿]")
HOUSE_RE = re.compile(r"(?<!\w)((?i:nhà họ|họ|ông|bà))\s+([^\W\d_]+)")
NUMW = r"(?:một|hai|ba|bốn|tư|năm|lăm|sáu|bảy|tám|chín|mười|mươi|mốt|trăm|nghìn|ngàn|vạn|triệu|tỷ|vài|mấy|chục|rưỡi)"


@lru_cache(maxsize=1)
def _guard() -> dict:
    return read_yaml(ROOT / "config" / "vn_guard.yaml") or {}


@lru_cache(maxsize=1)
def all_surnames() -> frozenset[str]:
    """Mọi họ code nhận ra: họ Việt phổ biến (names.yaml) + họ chỉ có trong văn dịch + `vn_guard.yaml → family_names.extra_surnames`."""
    N = read_yaml(ROOT / "config" / "names.yaml") or {}
    s = {nfc(str(x[0] if isinstance(x, list) else x)) for x in (N.get("surnames") or {}).get("common") or []}
    s |= {nfc(str(x)) for x in N.get("banned_hanviet_calque_surnames") or []}
    s |= {nfc(str(x)) for x in (_guard().get("family_names") or {}).get("extra_surnames") or []}
    return frozenset(x for x in s if x and " " not in x)


def is_modern(loc: dict | None) -> bool:
    return str((loc or {}).get("era") or "hiện_đại") == "hiện_đại"


def _surname(p: dict) -> str:
    return nfc(str(p.get("surname") or str(p.get("name") or "").split(" ")[0]))


def story_names(loc: dict) -> tuple[set[str], set[str]]:
    """(họ có trong bảng, chữ tên gọi của nhân vật)."""
    P = loc.get("persons") or []
    return {_surname(p) for p in P if _surname(p)}, {w for p in P for w in nfc(str(p.get("given") or "")).split()}


def wrong_houses(text: str, loc: dict) -> list[tuple[re.Match, str, str]]:
    """Cụm họ sai trong một đoạn chữ → [(match, tiền tố thường, họ sai)]."""
    sur, giv = story_names(loc)
    ALL = all_surnames()
    out = []
    for m in HOUSE_RE.finditer(nfc(text)):
        pre, x = m[1].lower(), m[2]
        if not x[:1].isupper():
            continue
        if pre == "nhà họ":
            bad = x not in sur
        elif pre == "họ":
            bad = x in ALL and x not in sur
        else:
            bad = x in ALL and x not in sur and x not in giv
        if bad:
            out.append((m, pre, x))
    return out


def _speech(line: str) -> str:
    t = re.sub(r"^\[[^\]]*\]\s*", "", line)
    return re.sub(r"⟦[^⟧]*⟧", "", t).strip()


def house_issues(lines: list[tuple[int, str]], loc: dict) -> list[dict]:
    sur, _ = story_names(loc)
    hm = loc.get("house_map") or {}
    out = []
    for n, l in lines:
        t = _speech(l)
        for m, pre, x in wrong_houses(t, loc):
            to = hm.get(x)
            fix = (f"họ {x} không có trong truyện; gia đình này họ {to}" if to else f"họ trong truyện chỉ có: {', '.join(sorted(sur))}") + \
                  " — nhà / con cái theo họ bố, người dâu / rể giữ họ riêng; gọi bà / ông bằng tên hoặc chức danh nếu không chắc họ"
            out.append({"check": "họ", "severity": "chặn", "msg": f"'{m[0]}': họ {x} không có trong bảng Việt hóa", "line": n,
                        "quote": t[:80], "fix": fix})
    return out


def _money_res(loc: dict) -> list[tuple[re.Pattern, str]]:
    # luật đơn vị tiền của kênh (chủ kênh 05/12/2026): chỉ đồng, chỉ / cây vàng, đô la — lạng / lượng / nén… bị chặn ở MỌI thời đại
    # (cổ trang trước đây được nói "lạng bạc"); tiền đồng hiện đại trong cổ trang do luật thời đại bắt (era_markers.modern_only)
    U = _guard().get("money_units") or {}
    old = "|".join(map(re.escape, U.get("old_units") or ["lạng", "lượng", "nén", "đĩnh", "thỏi"]))
    R = [(re.compile(rf"(?<!\w)({old})\s+(bạc|vàng)(?!\w)"), "đơn vị tiền thời cổ"),
         (re.compile(rf"(?<!\w){NUMW}\s+(nén|đĩnh|thỏi)(?!\w)"), "đơn vị tiền thời cổ"),
         (re.compile(rf"(?<!\w){NUMW}\s+(lượng|lạng)(?=\s*([.,!?…;:”\"]|$)|\s+(?:nữa|thôi|ấy|đó|này|kia|tiền|cược)(?!\w))"),
          "đơn vị tiền thời cổ"),   # "thêm năm trăm hai mươi lạng nữa" (p001); "một lượng lớn" không bắt
         (re.compile(rf"(?<!\w){NUMW}\s+quan\s+tiền(?!\w)"), "đơn vị tiền thời cổ")]
    if "vàng" not in (loc.get("money_units") or ["đồng"]):
        R.append((re.compile(rf"(?<!\w){NUMW}\s+(cây|chỉ)\s+vàng(?!\w)"), "bảng Việt hóa không chốt đơn vị vàng"))
    return R


def money_unit_issues(lines: list[tuple[int, str]], loc: dict) -> list[dict]:
    units = loc.get("money_units") or ["đồng"]
    table = "; ".join(m["words"] for m in loc.get("money") or [])
    out = []
    for n, l in lines:
        t = _speech(l)
        low = nfc(t).lower()
        for rx, why in _money_res(loc):
            m = rx.search(low)
            if m:
                out.append({"check": "đơn_vị_tiền", "severity": "chặn", "msg": f"'{m.group(0)}': {why} — bảng chốt đơn vị "
                            f"{'/'.join(units)}", "line": n, "quote": t[:80],
                            "fix": ("nói số tiền bằng chỉ / cây vàng (khoản lẻ: đồng)" if is_ancient(loc) else
                                    "nói số tiền bằng đồng (nghìn / triệu / tỷ)") + " đúng bảng tiền" + (f": {table}" if table else "")})
                break
    return out


def modern_traces(lines: list[tuple[int, str]], loc: dict) -> list[dict]:
    """Lưới dấu vết Trung / thời cổ (vn_guard.yaml → cn_traces.modern_block) trong truyện hiện đại + luật thời đại (era_traces)."""
    out = era_traces(lines, loc)
    seen = {f["line"] for f in out}            # một câu một lỗi: câu đã lệch thời đại thì không báo trùng ở lưới dấu vết
    if is_modern(loc):
        words = [nfc(x).lower() for x in (_guard().get("cn_traces") or {}).get("modern_block") or []]
        for n, l in lines:
            if n in seen:
                continue
            t = _speech(l)
            low = nfc(t).lower()
            w = next((w for w in words if re.search(rf"(?<!\w){re.escape(w)}(?!\w)", low)), None)
            if w:
                out.append({"check": "dấu_vết_TQ", "severity": "chặn", "msg": f"cụm thời cổ / Trung trong truyện hiện đại '{w}'",
                            "line": n, "quote": t[:80], "fix": f"bỏ '{w}', nói bằng sự vật Việt Nam hiện đại cùng vai trò"})
    return out


@lru_cache(maxsize=2)
def _era_res(era: str) -> list[re.Pattern]:
    """Regex lệch thời đại, biên dịch một lần cho mỗi thời đại (gọi trên mọi câu ở mỗi cảnh + G2)."""
    M = _guard().get("era_markers") or {}
    if era == ANCIENT:
        words, pats = M.get("modern_only") or [], []
    else:
        words, pats = M.get("ancient_only") or [], M.get("ancient_patterns") or []
    return [re.compile(rf"(?<!\w){re.escape(nfc(w).lower())}(?!\w)") for w in words] + [re.compile(p) for p in pats]


def era_hits(text: str, era: str) -> list[str]:
    """Cụm LỆCH THỜI ĐẠI trong một đoạn chữ (vn_guard.yaml → era_markers): truyện hiện đại có cụm chỉ thời cổ, truyện cổ trang có
    cụm chỉ hiện đại. Chủ kênh 03/12/2026 sau p004."""
    low = nfc(str(text)).lower()
    return [m.group(0) for r in _era_res(era) for m in [r.search(low)] if m]


def era_traces(lines: list[tuple[int, str]], loc: dict) -> list[dict]:
    era = ANCIENT if is_ancient(loc) else MODERN
    other = "hiện đại" if era == ANCIENT else "thời cổ"
    out = []
    for n, l in lines:
        t = _speech(l)
        hits = era_hits(t, era)
        if hits:
            out.append({"check": "thời_đại", "severity": "chặn", "line": n, "quote": t[:80],
                        "msg": f"lệch thời đại: chi tiết {other} trong truyện {era.replace('_', ' ')} '{hits[0]}'",
                        "fix": f"bỏ '{hits[0]}', kể bằng tương đương đúng thời đại trong bảng đạo cụ (mục THỜI ĐẠI)"})
    return out


def script_issues(lines: list[tuple[int, str]], loc: dict) -> list[dict]:
    """Ba kiểm mới trên các dòng lời (id, dòng)."""
    return house_issues(lines, loc) + money_unit_issues(lines, loc) + modern_traces(lines, loc)


# ---------------- G0: bảng Việt hóa ----------------
def _loc_texts(loc: dict):
    """(đường dẫn, chuỗi, người sở hữu | None, src gốc) — các ô chữ Việt của bảng có thể chứa tên nhà."""
    for i, p in enumerate(loc.get("persons") or []):
        for k in ("role_short", "role_vn", "intro"):
            if isinstance(p.get(k), str):
                yield ("persons", i, k), p[k], p, "/".join(p.get("variants") or [])
    for i, t in enumerate(loc.get("terms") or []):
        if isinstance(t.get("vn"), str):
            yield ("terms", i, "vn"), t["vn"], None, str(t.get("src") or "")
    for sec in ("companies", "orgs", "places"):
        for i, c in enumerate(loc.get(sec) or []):
            if isinstance(c.get("vn"), str):
                yield (sec, i, "vn"), c["vn"], None, "/".join(c.get("variants") or [])


def _han_of(x: str) -> set[str]:
    """Họ Hán Việt → các chữ Hán của họ đó (`vn_guard.yaml → family_names.han`)."""
    H = (_guard().get("family_names") or {}).get("han") or {}
    return {str(c) for c, v in H.items() for y in (v if isinstance(v, list) else [v]) if nfc(str(y)) == x}


def _house(loc: dict, x: str, src: str) -> list[dict]:
    """Người thuộc nhà họ X (theo nguồn): tên gốc mở đầu bằng chữ Hán của họ X; không có trong bảng chữ → chữ Hán đầu của `src`."""
    chars = _han_of(x) or {v.strip()[0] for v in re.split(r"[/、,，\s]+", src) if v.strip() and HAN1.match(v.strip()[0])}
    return [p for p in loc.get("persons") or [] if any(v and v[0] in chars for v in p.get("variants") or [])]


def _rel(loc: dict) -> tuple[set, set, set, dict]:
    F = loc.get("family") or {}
    par = F.get("parents") or []
    wives = {str(m.get("chong")): str(m.get("vo")) for m in F.get("marriages") or []}
    for r in par:
        if r.get("bo") and r.get("me"):
            wives.setdefault(str(r["bo"]), str(r["me"]))
    return ({str(r.get("bo")) for r in par}, {str(r.get("me")) for r in par}, {str(r.get("con")) for r in par}, wives)


def _family_surname(loc: dict, x: str, src: str) -> str | None:
    """Họ sai X → họ gia đình: người thuộc nhà họ X (chữ Hán của họ) → họ chung nhiều nhất, người làm bố nặng hơn."""
    fathers, _, _, _ = _rel(loc)
    c = Counter()
    for p in _house(loc, x, src):
        c[_surname(p)] += 3 if p.get("key") in fathers else 1
    return c.most_common(1)[0][0] if c else None


def _referent(loc: dict, pre: str, x: str, src: str, owner: dict | None) -> dict | None:
    """"ông X" = người cha của nhà họ X; "bà X" = vợ ông ấy (dâu giữ họ riêng), không có thì người mẹ thuộc nhà họ X."""
    fathers, mothers, kids, wives = _rel(loc)
    P = {p.get("key"): p for p in loc.get("persons") or []}
    H = _house(loc, x, src)
    men = [p for p in H if p.get("gender") == "nam" and p.get("key") in fathers] or \
          [p for p in H if p.get("gender") == "nam" and p.get("key") not in kids]
    if pre == "ông":
        hit = men
    else:
        hit = [P[wives[m["key"]]] for m in men if wives.get(m["key"]) in P] or \
              [p for p in H if p.get("gender") == "nữ" and p.get("key") in mothers]
    if len(hit) == 1:
        return hit[0]
    want = "nam" if pre == "ông" else "nữ"
    return owner if owner and owner.get("gender") == want and owner.get("key") not in kids else None


def fix_house_names(loc: dict) -> list[str]:
    """Ánh xạ mọi biến thể tên nhà sai về đúng họ gia đình (sửa tại chỗ `loc`, ghi `loc.house_map`). → các thay đổi đã làm."""
    hm: dict[str, str] = dict(loc.get("house_map") or {})
    for _, text, owner, src in _loc_texts(loc):          # lượt 1: học ánh xạ họ sai → họ gia đình
        for _, _, x in wrong_houses(text, loc):
            if x not in hm:
                s = _family_surname(loc, x, src)
                if s:
                    hm[x] = s
    done = []
    for path, text, owner, src in list(_loc_texts(loc)):
        new = text
        for m, pre, x in sorted(wrong_houses(text, loc), key=lambda t: -t[0].start()):
            s = hm.get(x)
            if not s:
                continue
            if pre in ("nhà họ", "họ"):
                rep = f"{m[1]} {s}"
            else:                                         # gọi một người → gọi bằng tên người đó
                who = _referent(loc, pre, x, src, owner)
                rep = f"{m[1]} {nfc(str(who.get('given')))}" if who and who.get("given") else f"{m[1]} {s}"
            new = new[:m.start()] + rep + new[m.end():]
        if new != text:
            sec, i, k = path
            loc[sec][i][k] = new
            done.append(f"{text} → {new}")
    if hm:
        loc["house_map"] = hm
    return done


def house_problems(loc: dict) -> list[str]:
    """Lỗi chặn G0: con không theo họ bố; còn cụm họ sai trong bảng."""
    out = []
    P = {p.get("key"): p for p in loc.get("persons") or []}
    fam = {x.get("key"): x for x in (loc.get("family") or {}).get("persons") or []}

    def sur(k):
        return nfc(str((fam.get(k) or {}).get("ho_khai_sinh") or "")) or (_surname(P[k]) if k in P else "")
    for r in (loc.get("family") or {}).get("parents") or []:
        c, b = r.get("con"), r.get("bo")
        if c and b and sur(c) and sur(b) and sur(c) != sur(b):
            out.append(f"{c} họ {sur(c)} nhưng bố ({b}) họ {sur(b)} — con theo họ bố")
    for _, text, _, _ in _loc_texts(loc):
        for m, _, x in wrong_houses(text, loc):
            out.append(f"bảng Việt hóa: '{m[0]}' — họ {x} không thuộc nhân vật nào, chưa ánh xạ được về họ gia đình")
    for m in loc.get("money") or []:
        for rx, why in _money_res(loc):
            if rx.search(nfc(str(m.get("words") or "")).lower()):
                out.append(f"bảng tiền: '{m.get('words')}' — {why}")
    for t in loc.get("terms") or []:
        for rx, why in _money_res(loc):
            if rx.search(nfc(str(t.get("vn") or "")).lower()):
                out.append(f"thuật ngữ {t.get('src')} → '{t.get('vn')}' — {why}")
    return out
