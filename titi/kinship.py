"""Cây gia phả → quan hệ + danh xưng (config/kinship.yaml). LLM chỉ khai cây (bible.family); code tính xưng hô.

bible.family = {
  "persons":   [{"key": "Lan", "ho_ten": "Nguyễn Ngọc Lan", "gioi": "nữ", "tuoi": 27 | "nam_sinh": 1999,
                 "ho_khai_sinh": "Nguyễn", "thu": "Hai"}],
  "parents":   [{"con": "Lan", "bo": "ông_Phúc", "me": "bà_Hồng"}],     # bo/me có thể trống nếu không biết
  "marriages": [{"chong": "Khang", "vo": "Lan", "ly_do": "…"}],        # ly_do: bắt buộc khi chênh > rules.kinship.spouse_max_gap
  "siblings":  [["Hùng", "Lan"]],   # tùy chọn: anh chị em ruột khi không khai bố mẹ
  "vung": "nam" | "bac", "goi_bo_me": "ba/má" | "bố/mẹ", "goc_nhin": "ngôi thứ ba" | "ngôi thứ nhất:<key>",
  "quan_he_kep": [["A", "Y"]]       # tùy chọn: khai báo Y vừa nội vừa ngoại của A là có chủ ý
}
Biến thể tuổi (characters[].variant_of) dùng chung người trong cây với nhân vật gốc.
`titi kinship <id>` → stories/<id>/family.md (cây ASCII + bảng xưng hô) để xem ở DUYỆT 1.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from functools import lru_cache

from .util import ROOT, nfc, read_yaml


@lru_cache(maxsize=1)
def terms_cfg() -> dict:
    return read_yaml(ROOT / "config" / "kinship.yaml")


def _sex(v) -> str:
    s = nfc(str(v or "")).lower()
    return "nữ" if s.startswith(("nữ", "nu", "f", "w")) else "nam"


# ---------------- xưng hô ngoài gia đình (family.ties) ----------------
# family.ties = [{"a": "Vy", "b": "Khang", "quan_he": ["đồng_nghiệp"]},
#                {"a": "Khải_Minh", "b": "Vy", "quan_he": ["cấp_trên", "người_yêu", "đối_đầu"]},
#                {"a": "Vy", "b": "Hạnh", "quan_he": ["lạ"], "a_goi_b": ["chị"], "a_xung": ["em"]}]   # a_goi_b/a_xung/b_goi_a/b_xung: ghi đè
# quan_he (một hoặc nhiều — nhiều = các giai đoạn/ngữ cảnh khác nhau, lint cho phép hợp các bộ):
#   thân            bạn thân/người nhà không ruột thịt: theo tuổi (anh/chị ↔ em; hơn ≥ 18 tuổi: chú/cô ↔ cháu)
#   đồng_nghiệp     đồng nghiệp ngang cấp/đồng minh ở công sở: theo tuổi, KHÔNG xưng "tôi"
#   cấp_trên        a là cấp trên của b (b → a tự suy là cấp_dưới): như theo tuổi + được xưng "tôi" (họp, văn bản)
#   người_yêu       người yêu/vợ chồng sắp cưới: nam "anh" ↔ nữ "em"
#   đối_đầu         đối địch/trang trọng lạnh lùng: xưng "tôi", gọi "anh"/"cô" (hơn ≥ 18 tuổi: "ông"/"bà")
#   lạ              người lạ/khách/đối tác, lịch sự: theo tuổi + được xưng "tôi"
TIE_KINDS = ("thân", "đồng_nghiệp", "cấp_trên", "cấp_dưới", "người_yêu", "đối_đầu", "lạ")
ADDRESS_WORDS = ("tôi", "tao", "tớ", "mày", "em", "anh", "chị", "cô", "cậu", "chú", "bác", "ông", "bà", "cháu")
ELDER_GAP, OLD_GAP = 18, 40


def _norm_kind(k) -> str:
    s = nfc(str(k or "")).strip().lower().replace(" ", "_")
    alias = {"đồng_nghiệp_thân": "đồng_nghiệp", "bạn": "thân", "bạn_bè": "thân", "sếp": "cấp_trên", "cấp_trên_của": "cấp_trên",
             "nhân_viên": "cấp_dưới", "vợ_chồng": "người_yêu", "hôn_phu": "người_yêu", "hôn_thê": "người_yêu", "thù": "đối_đầu",
             "đối_thủ": "đối_đầu", "trang_trọng": "đối_đầu", "khách": "lạ", "đối_tác": "lạ"}
    return alias.get(s, s)


def _ties(self) -> dict:
    """(a, b) → {"kinds": [...], "calls": [...]|None, "self": [...]|None} theo hướng a nói với b."""
    out: dict = {}
    for t in self.raw_ties:
        a, b = self.key(str(t.get("a") or "")), self.key(str(t.get("b") or ""))
        if not a or not b:
            continue
        ks = t.get("quan_he") or t.get("kinds") or []
        ks = [_norm_kind(k) for k in (ks if isinstance(ks, list) else [ks])]
        inv = [{"cấp_trên": "cấp_dưới", "cấp_dưới": "cấp_trên"}.get(k, k) for k in ks]

        def lst(v):
            if not v:
                return None
            return [nfc(str(x)).strip().lower() for x in (v if isinstance(v, list) else str(v).split("/")) if str(x).strip()]

        out.setdefault((a, b), {"kinds": [], "calls": None, "self": None})["kinds"] += ks
        out.setdefault((b, a), {"kinds": [], "calls": None, "self": None})["kinds"] += inv
        if t.get("tre_con"):            # hai đứa trẻ (< 12 tuổi lúc có thoại): đối đầu thì "mày/tao"
            out[(a, b)]["kid"] = out[(b, a)]["kid"] = True
        if lst(t.get("a_goi_b")):
            out[(a, b)]["calls"] = lst(t.get("a_goi_b"))
        if lst(t.get("a_xung")):
            out[(a, b)]["self"] = lst(t.get("a_xung"))
        if lst(t.get("b_goi_a")):
            out[(b, a)]["calls"] = lst(t.get("b_goi_a"))
        if lst(t.get("b_xung")):
            out[(b, a)]["self"] = lst(t.get("b_xung"))
    return out


def _age_terms(self, x: str, y: str) -> tuple[set, set]:
    """X gọi Y / X xưng theo tuổi (ngoài gia đình)."""
    P = self.persons
    ax, ay = P.get(x, {}).get("age"), P.get(y, {}).get("age")
    my, mx = self.male(y), self.male(x)
    if ax is None or ay is None:
        return {"anh" if my else "chị", "em"}, {"em", "anh" if mx else "chị"}
    g = ay - ax
    if g >= OLD_GAP:
        return {"ông" if my else "bà"}, {"cháu"}
    if g >= ELDER_GAP:
        return ({"chú", "bác"} if my else {"cô"}), {"cháu"}
    if g > 0:
        return {"anh" if my else "chị"}, {"em"}
    if g == 0:
        return {"anh" if my else "chị", "em"}, {"em", "anh" if mx else "chị"}
    if -g >= OLD_GAP:
        return {"cháu"}, {"ông" if mx else "bà"}
    if -g >= ELDER_GAP:
        return {"cháu"}, ({"chú", "bác"} if mx else {"cô"})
    return {"em"}, {"anh" if mx else "chị"}


def _address(self, x: str, y: str) -> dict | None:
    """Xưng hô X → Y khi KHÔNG là họ hàng trong cây, theo family.ties. None = chưa khai.
    → {"kinds", "calls": [X gọi Y], "self": [X xưng], "narr": [đại từ lời dẫn của X (ngôi thứ nhất) nhắc Y]}"""
    x, y = self.key(x), self.key(y)
    t = self.tie_map.get((x, y))
    if not t or x == y:
        return None
    calls, me = set(), set()
    ac, am = _age_terms(self, x, y)
    P = self.persons
    ax, ay = P.get(x, {}).get("age"), P.get(y, {}).get("age")
    gap = (ay - ax) if ax is not None and ay is not None else 0
    my = self.male(y)
    for k in t["kinds"] or ["thân"]:
        if k in ("thân", "đồng_nghiệp"):
            calls |= ac
            me |= am
        elif k == "lạ":
            calls |= ac
            me |= am | {"tôi"}
        elif k == "cấp_trên":
            calls |= ac | ({"cô"} if not my else set())
            me |= am | {"tôi"}
        elif k == "cấp_dưới":
            calls |= ac | ({"anh" if my else "chị"} if gap > -ELDER_GAP else set())
            me |= am | {"tôi"}
        elif k == "người_yêu":
            if self.male(x) != my:
                calls |= {"em"} if my is False else {"anh"}
                me |= {"anh"} if self.male(x) else {"em"}
            else:
                calls |= ac
                me |= am
        elif k == "đối_đầu" and t.get("kid"):     # trẻ con gây gổ: "mày/tao", không "anh/cô – tôi" kiểu người lớn
            calls |= {"mày"}
            me |= {"tao"}
        elif k == "đối_đầu":
            me |= {"tôi"}
            if gap >= ELDER_GAP:
                calls |= {"ông"} if my else {"bà"}
            elif my:
                calls |= {"anh"}
            else:
                calls |= {"cô"} | ({"chị"} if gap > 5 else set())
    if t.get("calls"):
        calls = set(t["calls"])
    if t.get("self"):
        me = set(t["self"])
    narr = set()
    for c in calls:
        if c == "em" or c == "cháu":
            narr |= {"cậu" if my else "cô", "em", "nó"}
        elif c in ("anh", "chị", "cô", "cậu", "ông", "bà", "chú", "bác"):
            narr.add(c)
    if "đối_đầu" in t["kinds"]:
        narr |= {"nó"} if t.get("kid") else ({"hắn", "gã"} if my else set())
    order = list(ADDRESS_WORDS)
    srt = lambda s: sorted(s, key=lambda w: order.index(w) if w in order else 99)   # noqa: E731
    n_order = ["cậu", "cô", "anh", "chị", "ông", "bà", "chú", "bác", "em", "nó", "hắn", "gã"]
    narr_s = sorted(narr, key=lambda w: n_order.index(w) if w in n_order else 99)
    return {"kinds": list(dict.fromkeys(t["kinds"])), "calls": srt(calls), "self": srt(me), "narr": narr_s}


def _check_ties(self, chars: list | None = None, speakers: list | None = None) -> list[str]:
    """Lỗi khai xưng hô ngoài gia đình: key lạ, quan_he lạ, người kể ngôi thứ nhất chưa khai quan hệ với nhân vật ngoài họ hàng."""
    err = []
    for t in self.raw_ties:
        for side in ("a", "b"):
            k = self.key(str(t.get(side) or ""))
            if k not in self.persons:
                err.append(f"family.ties: '{t.get(side)}' không có trong family.persons")
        ks = t.get("quan_he") or []
        for q in (ks if isinstance(ks, list) else [ks]):
            if _norm_kind(q) not in TIE_KINDS:
                err.append(f"family.ties {t.get('a')}–{t.get('b')}: quan_he '{q}' không hợp lệ ({', '.join(TIE_KINDS)})")
    if self.pov and self.pov in self.persons:
        for c in chars or []:
            c = self.key(c)
            if c == self.pov or c not in self.persons or self.relation(self.pov, c):
                continue
            if (self.pov, c) not in self.tie_map:
                err.append(f"family.ties: thiếu quan hệ xưng hô giữa người kể '{self.pov}' và '{c}' (quan_he: {', '.join(TIE_KINDS)})")
    return err


def _ties_text(self, keys: list[str] | None = None) -> str:
    ks = [self.key(k) for k in (keys or list(self.persons))]
    ks = [k for k in dict.fromkeys(ks) if k in self.persons]
    rows = []
    for i, x in enumerate(ks):
        for y in ks[i + 1:]:
            if self.relation(x, y):
                continue
            a, b = self.address(x, y), self.address(y, x)
            if not a or not b:
                continue
            s = (f"- {x} ↔ {y} ({', '.join(a['kinds'])}): {x} gọi {y} \"{'/'.join(a['calls'])}\", xưng \"{'/'.join(a['self'])}\"; "
                 f"{y} gọi {x} \"{'/'.join(b['calls'])}\", xưng \"{'/'.join(b['self'])}\"")
            for p, q, r in ((x, y, a), (y, x, b)):
                if self.pov == p and r["narr"]:
                    s += (f"; lời dẫn (ngôi thứ nhất, {p}) nhắc {q}: tên \"{self.persons[q]['given']}\" hoặc "
                          + "/".join(f"\"{n} ấy\"" if n not in ("hắn", "gã", "nó") else f"\"{n}\"" for n in r["narr"]))
            rows.append(s)
    return "\n".join(rows)



@dataclass
class Rel:
    label: str          # quan hệ: "bác trai", "mẹ chồng", "anh họ (con chú bác)"…
    address: str        # X gọi Y là gì
    self_term: str = "" # X xưng gì với Y
    side: str = ""      # nội | ngoại | nhà chồng | nhà vợ | ruột | ""
    gen: int = 0        # thế hệ của Y so với X (+1 bề trên, −1 bề dưới)


@dataclass
class Family:
    persons: dict = field(default_factory=dict)
    father: dict = field(default_factory=dict)
    mother: dict = field(default_factory=dict)
    spouses: dict = field(default_factory=dict)
    marriages: list = field(default_factory=list)
    region: str = "nam"
    parents_word: tuple = ("ba", "má")
    pov: str = ""                  # key người kể ngôi thứ nhất, "" = ngôi thứ ba
    double: set = field(default_factory=set)
    alias: dict = field(default_factory=dict)   # key biến thể → key trong cây
    errors: list = field(default_factory=list)  # lỗi cấu trúc khi dựng
    raw_ties: list = field(default_factory=list)   # family.ties (xưng hô ngoài gia đình)
    adopt: dict = field(default_factory=dict)      # con → {người nhận nuôi} (family.nhan_nuoi — chỉ khi nguồn nói rõ, không máu mủ)
    switches: list = field(default_factory=list)   # family.doi_goi: [{x, y, goi, tu_cau}] — đổi cách gọi theo nguồn từ một câu
    tie_map: dict = field(default_factory=dict)    # (a, b) → {kinds, calls, self}

    address = _address
    check_ties = _check_ties
    ties_text = _ties_text

    # ---------- dựng ----------
    @classmethod
    def from_bible(cls, b: dict) -> "Family | None":
        fam = (b or {}).get("family")
        if not isinstance(fam, dict):
            return None
        T = terms_cfg()
        f = cls()
        f.region = "bac" if str(fam.get("vung", "nam")).lower().startswith("b") else "nam"
        pw = str(fam.get("goi_bo_me") or T["regions"][f.region]["parents"])
        f.parents_word = tuple(x.strip() for x in pw.split("/"))[:2] if "/" in pw else ("ba", "má")
        g = str(fam.get("goc_nhin") or "")
        f.pov = g.split(":", 1)[1].strip() if g.startswith("ngôi thứ nhất") and ":" in g else ""
        for p in fam.get("persons") or []:
            if not isinstance(p, dict) or not p.get("key"):
                continue
            k = p["key"]
            if k in f.persons:
                f.errors.append(f"'{k}' khai hai lần trong family.persons")
            name = nfc(str(p.get("ho_ten") or p.get("họ_tên") or p.get("name") or k.replace("_", " ")))
            ho = p.get("ho_khai_sinh") or p.get("họ_khai_sinh") or name.split()[0]
            w = name.split()
            given = " ".join(w[-2:]) if len(w) >= 3 and w[-1].lower() in _PRONOUN_LIKE else w[-1]   # "Minh Anh", không phải "Anh"
            f.persons[k] = {"key": k, "name": name, "given": given, "sex": _sex(p.get("gioi") or p.get("giới")),
                            "age": _age(p), "surname": nfc(str(ho)), "thu": nfc(str(p.get("thu") or p.get("thứ") or "")).strip(),
                            "ly_do_ho": p.get("ly_do_ho") or ""}
        for c in (b.get("characters") or []):
            if isinstance(c, dict) and c.get("variant_of"):
                f.alias[c["key"]] = c["variant_of"]
        for r in fam.get("parents") or []:
            c = r.get("con")
            for role, d, want in (("bo", f.father, "nam"), ("me", f.mother, "nữ")):
                v = r.get(role) or r.get({"bo": "bố", "me": "mẹ"}[role])
                if not v:
                    continue
                if c in d and d[c] != v:
                    f.errors.append(f"'{c}' có hai {'bố' if role == 'bo' else 'mẹ'} ({d[c]}, {v})")
                d[c] = v
                if v in f.persons and f.persons[v]["sex"] != want:
                    f.errors.append(f"'{v}' là {'bố' if role == 'bo' else 'mẹ'} của '{c}' nhưng giới tính ghi {f.persons[v]['sex']}")
        for m in fam.get("marriages") or []:
            h, w = m.get("chong") or m.get("chồng"), m.get("vo") or m.get("vợ")
            if h and w:
                f.spouses.setdefault(h, set()).add(w)
                f.spouses.setdefault(w, set()).add(h)
                f.marriages.append({"h": h, "w": w, "ly_do": m.get("ly_do") or m.get("lý_do") or ""})
        for grp in fam.get("siblings") or []:   # anh chị em không khai bố mẹ: gắn bố mẹ ảo chung
            grp = [k for k in grp if k in f.persons]
            if len(grp) < 2:
                continue
            fa = next((f.father[k] for k in grp if k in f.father), None) or f"_bo_{grp[0]}"
            mo = next((f.mother[k] for k in grp if k in f.mother), None) or f"_me_{grp[0]}"
            for k in grp:
                f.father.setdefault(k, fa)
                f.mother.setdefault(k, mo)
        for pair in fam.get("quan_he_kep") or []:
            if len(pair) == 2:
                f.double.add((pair[0], pair[1]))
        for r in fam.get("nhan_nuoi") or []:   # mẹ nuôi / bố nuôi (chủ kênh 06/12/2026): con có máu mủ với vợ/chồng người nuôi → bỏ
            c = r.get("con") if isinstance(r, dict) else None
            for a in (r.get("nguoi_nuoi") or []) if c else []:
                if a in f.persons and c in f.persons and not f.blood_tie(c, a):
                    f.adopt.setdefault(c, set()).add(a)
        f.switches = [s for s in fam.get("doi_goi") or [] if isinstance(s, dict) and s.get("x") and s.get("y") and s.get("goi")]
        f.raw_ties = [t for t in fam.get("ties") or [] if isinstance(t, dict)]
        f.tie_map = _ties(f)
        return f

    def key(self, k: str) -> str:
        return self.alias.get(k, k)

    # ---------- quan hệ cơ bản ----------
    def blood_tie(self, child: str, adult: str) -> bool:
        """adult là bố/mẹ ruột của child, hoặc vợ/chồng của bố/mẹ ruột (vợ của bố, mẹ kế…) → KHÔNG thành bố/mẹ nuôi."""
        ps = [p for p in (self.father.get(child), self.mother.get(child)) if p]
        return adult in ps or any(adult in self.spouses.get(p, ()) for p in ps)

    def outside_marriage(self, child: str, parent: str) -> bool:
        """child là con ngoài giá thú của parent: người còn lại sinh ra child có trong cây nhưng KHÔNG là vợ/chồng của parent."""
        other = [p for p in (self.father.get(child), self.mother.get(child)) if p and p != parent]
        return bool(other) and other[0] in self.persons and other[0] not in self.spouses.get(parent, ())

    def parents(self, k):
        return [p for p in (self.father.get(k), self.mother.get(k)) if p]

    def children(self, k):
        return [c for c in set(self.father) | set(self.mother) if k in self.parents(c)]

    def siblings(self, k):
        ps = set(self.parents(k))
        if not ps:
            return []
        return [o for o in self.persons if o != k and set(self.parents(o)) & ps]

    def older(self, a, b) -> bool:
        """a lớn hơn b? (tuổi; không có tuổi thì theo thứ)."""
        A, B = self.persons.get(a, {}), self.persons.get(b, {})
        if A.get("age") is not None and B.get("age") is not None and A["age"] != B["age"]:
            return A["age"] > B["age"]
        oa, ob = self.order_index(A.get("thu", "")), self.order_index(B.get("thu", ""))
        if oa is not None and ob is not None:
            return oa < ob
        return False

    @staticmethod
    def order_index(thu: str):
        T = terms_cfg()
        if thu in T["order_names"]:
            return T["order_names"].index(thu)
        if thu == T.get("youngest", "Út"):
            return 99
        return None

    def male(self, k) -> bool:
        return self.persons.get(k, {}).get("sex", "nam") == "nam"

    def ancestors(self, k, seen=None) -> set:
        seen = set() if seen is None else seen
        for p in self.parents(k):
            if p not in seen:
                seen.add(p)
                self.ancestors(p, seen)
        return seen

    # ---------- danh xưng ----------
    def relation(self, x: str, y: str) -> Rel | None:
        """Y là gì của X, X gọi Y là gì. None = không phải họ hàng trong cây."""
        x, y = self.key(x), self.key(y)
        if x == y or x not in self.persons or y not in self.persons:
            return None
        r = self._adopted(x, y) or self._blood(x, y) or self._inlaw(x, y)
        if r and not r.self_term:
            r.self_term = self._self_term(x, y, r)
        return r

    def calls(self, x: str, y: str, term: str) -> bool:
        """X gọi Y bằng danh xưng `term` có đúng bảng không (cùng phép so với lint: "bác trai" ~ "bác", thím ~ thiếm)."""
        r = self.relation(x, y)
        if not r:
            return False
        t = nfc(term).lower()
        if t.startswith(("ông ", "bà ")):
            return r.label == t
        norm = lambda w: "thím" if w in ("thím", "thiếm") else w   # noqa: E731
        return norm(r.address) == norm(t.split()[0])

    def _adopted(self, x, y) -> Rel | None:
        bo, ma = self._parent_words()
        if y in self.adopt.get(x, ()):
            return Rel("bố nuôi" if self.male(y) else "mẹ nuôi", bo if self.male(y) else ma, "con", "nuôi", 1)
        if x in self.adopt.get(y, ()):
            return Rel("con nuôi", "con", bo if self.male(x) else ma, "nuôi", -1)
        return None

    def switch_of(self, x: str, y: str) -> dict | None:
        """Mốc đổi cách gọi X → Y theo nguồn (vd 阿姨 → 妈: "dì" → "mẹ" từ câu nguồn N), không có → None."""
        x, y = self.key(x), self.key(y)
        return next((s for s in self.switches if self.key(s["x"]) == x and self.key(s["y"]) == y), None)

    def _parent_words(self):
        return self.parents_word if len(self.parents_word) == 2 else ("ba", "má")

    def _blood(self, x, y) -> Rel | None:
        bo, ma = self._parent_words()
        T = terms_cfg()
        thim = T["regions"][self.region]["thim"]
        B, M = self.father.get(x), self.mother.get(x)
        if y == B:
            return Rel("bố", bo, "con", "ruột", 1)
        if y == M:
            return Rel("mẹ", ma, "con", "ruột", 1)
        if x in self.parents(y):
            return Rel("con trai" if self.male(y) else "con gái", "con", bo if self.male(x) else ma, "ruột", -1)
        if y in self.siblings(x):
            old = self.older(y, x)
            lab = ("anh trai" if self.male(y) else "chị gái") if old else ("em trai" if self.male(y) else "em gái")
            if set(self.parents(x)) != set(self.parents(y)):    # cùng cha khác mẹ / cùng mẹ khác cha: gọi như ruột
                lab += " (cùng cha khác mẹ)" if B and B == self.father.get(y) else " (cùng mẹ khác cha)"
            return Rel(lab, lab.split()[0], "", "ruột", 0)
        for side, P in (("nội", B), ("ngoại", M)):
            if not P:
                continue
            if y in self.parents(P):
                w = "ông" if self.male(y) else "bà"
                return Rel(f"{w} {side}", w, "cháu", side, 2)
            if P in self.parents(y):
                continue
            if y in self.siblings(P):
                if self.region == "bac" and self.older(y, P):   # miền Bắc: anh/chị của bố lẫn mẹ đều là "bác"
                    lab = "bác trai" if self.male(y) else "bác gái"
                elif side == "nội":
                    if self.male(y):
                        lab = "bác trai" if self.older(y, P) else "chú"
                    else:
                        lab = "cô"
                else:
                    lab = "cậu" if self.male(y) else "dì"
                return Rel(lab, lab.split()[0], "cháu", side, 1)
            for s in self.spouses.get(y, ()):   # vợ/chồng của anh chị em bố/mẹ
                if s in self.siblings(P):
                    if self.region == "bac" and self.older(s, P):
                        lab = "bác trai" if self.male(y) else "bác gái"
                    elif side == "nội":
                        if self.male(s):
                            lab = "bác gái" if self.older(s, P) else thim
                        else:
                            lab = "dượng"
                    else:
                        lab = "mợ" if self.male(s) else "dượng"
                    return Rel(lab, lab.split()[0], "cháu", side, 1)
            for u in self.siblings(P):          # anh chị em họ
                if y in self.children(u):
                    old = self.older(y, x)
                    base = ("anh" if self.male(y) else "chị") if old else "em"
                    kind = "con chú bác" if (side == "nội" and self.male(u)) else ("con cô" if side == "nội" else
                                                                                    "con cậu" if self.male(u) else "con dì")
                    return Rel(f"{base} họ ({kind})", base, "", side, 0)
        # bề dưới: cháu
        for p in self.parents(y):
            if x in self.parents(p):
                return Rel("cháu nội" if p in self.father.values() and self.father.get(y) == p else "cháu ngoại", "cháu",
                           "ông" if self.male(x) else "bà", "ruột", -2)
            if x in self.siblings(p):
                return Rel("cháu", "cháu", "", "", -1)
            if any(x in self.spouses.get(s, ()) for s in self.siblings(p)):
                return Rel("cháu", "cháu", "", "", -1)
        return None

    def _inlaw(self, x, y) -> Rel | None:
        T = terms_cfg()
        bo, ma = self._parent_words()
        if y in self.spouses.get(x, ()):
            return Rel("chồng" if self.male(y) else "vợ", "anh" if self.male(y) else "em",
                       "em" if self.male(y) else "anh", "", 0)
        step = T.get("step_parents") or {"mother": "dì", "father": "dượng"}
        for P in self.parents(x):               # mẹ kế / cha dượng: vợ/chồng của bố/mẹ, không phải bố/mẹ ruột
            if y in self.spouses.get(P, ()) and y not in self.parents(x):
                w = step["father"] if self.male(y) else step["mother"]
                if self.outside_marriage(x, P):   # x là con ngoài giá thú của P: "vợ của bố" (không phải mẹ kế / mẹ nuôi)
                    return Rel(f"{'chồng' if self.male(y) else 'vợ'} của {'bố' if self.male(P) else 'mẹ'}", w, "con", "", 1)
                return Rel("cha dượng" if self.male(y) else "mẹ kế", w, "con", "", 1)
        for sp in self.spouses.get(x, ()):      # con riêng / con ngoài giá thú của vợ/chồng
            if sp in self.parents(y) and x not in self.parents(y):
                who = "vợ" if self.male(x) else "chồng"
                lab = f"con ngoài giá thú của {who}" if self.outside_marriage(y, sp) else f"con riêng của {who}"
                return Rel(lab, "con", step["father"] if self.male(x) else step["mother"], "", -1)
        for s in self.spouses.get(x, ()):
            side = "nhà chồng" if self.male(s) else "nhà vợ"
            suffix = "chồng" if self.male(s) else "vợ"
            if y in self.parents(s):
                return Rel(f"{'bố' if self.male(y) else 'mẹ'} {suffix}", bo if self.male(y) else ma, "con", side, 1)
            if y in self.siblings(s):
                old = self.older(y, s)
                base = ("anh" if self.male(y) else "chị") if old else "em"
                sr = self._blood(s, y)
                return Rel(f"{base} {suffix}", sr.address if sr else base, "", side, 0)
            sr = self._blood(s, y)
            if sr:   # họ hàng bên kia: gọi theo cách người bạn đời gọi
                return Rel(f"{sr.label} ({side})", sr.address, sr.self_term or "", side, sr.gen)
        for c in self.children(x):              # con dâu / con rể
            if y in self.spouses.get(c, ()):
                return Rel("con dâu" if not self.male(y) else "con rể", "con", bo if self.male(x) else ma, "", -1)
        for sib in self.siblings(x):            # chị dâu, em dâu, anh rể, em rể
            if y in self.spouses.get(sib, ()):
                old = self.older(sib, x)
                if self.male(sib):
                    lab = "chị dâu" if old else "em dâu"
                else:
                    lab = "anh rể" if old else "em rể"
                return Rel(lab, lab.split()[0], "", "", 0)
        for sx in self.spouses.get(x, ()):      # chị em dâu: vợ của hai anh em ruột
            for sy in self.spouses.get(y, ()):
                if sy in self.siblings(sx) and not self.male(x) and not self.male(y):
                    base = "chị" if self.older(sy, sx) else "em"
                    return Rel(f"{base} (chị em dâu)", base, "", "", 0)
        for c in self.children(x):              # thông gia / sui gia
            for sp in self.spouses.get(c, ()):
                if y in self.parents(sp):
                    w = T["regions"][self.region]["in_law_parents"]
                    base = "anh" if self.male(y) else "chị"
                    return Rel(w, f"{base} {'sui' if w == 'sui gia' else 'thông gia'}", "", "", 0)
        return None

    def _self_term(self, x, y, r: Rel) -> str:
        if r.gen >= 1:
            return "con" if r.label.startswith(("bố", "mẹ")) else "cháu"
        if r.gen <= -1:
            back = self._blood(y, x) or self._inlaw(y, x)
            return back.address if back else ("ông" if self.male(x) else "bà")
        return "em" if self.older(y, x) else ("anh" if self.male(x) else "chị")

    # ---------- kiểm cây ----------
    def check(self, rules: dict | None = None, chars: list | None = None) -> list[str]:
        """Lỗi chặn của cây: cấu trúc, họ, tuổi, thứ, nội-ngoại kép, nhân vật ngoài cây."""
        R = rules or {}
        pmin, gmin, smax = int(R.get("parent_min_gap", 16)), int(R.get("grandparent_min_gap", 36)), int(R.get("spouse_max_gap", 15))
        err = list(self.errors)
        for k in list(self.father) + list(self.mother):
            for p in self.parents(k):
                if not p.startswith("_") and p not in self.persons:
                    err.append(f"'{p}' (bố/mẹ của '{k}') không có trong family.persons")
        for c in chars or []:   # nhân vật ngoài cây (biến thể tuổi tính theo nhân vật gốc)
            if self.key(c) not in self.persons:
                err.append(f"nhân vật '{c}' không có trong cây gia phả (family.persons)")
        for k in self.persons:
            if k in self.ancestors(k):
                err.append(f"'{k}' là tổ tiên của chính mình")
        if any("tổ tiên của chính mình" in e for e in err):
            return list(dict.fromkeys(err))   # cây vòng: các phép tính họ hàng phía sau không có nghĩa
        P = self.persons
        for c in P:
            fa = self.father.get(c)
            if fa in P and P[c]["surname"] != P[fa]["surname"] and not P[c].get("ly_do_ho"):
                err.append(f"'{c}' họ {P[c]['surname']} khác họ bố '{fa}' ({P[fa]['surname']}) — con theo họ bố (ghi ly_do_ho nếu có lý do)")
            for p in self.parents(c):
                if p in P and _gap(P[p], P[c]) is not None and _gap(P[p], P[c]) < pmin:
                    err.append(f"'{p}' chỉ hơn con '{c}' {_gap(P[p], P[c])} tuổi (cần ≥ {pmin})")
                for g in self.parents(p):
                    if g in P and _gap(P[g], P[c]) is not None and _gap(P[g], P[c]) < gmin:
                        err.append(f"'{g}' chỉ hơn cháu '{c}' {_gap(P[g], P[c])} tuổi (cần ≥ {gmin})")
        for m in self.marriages:
            h, w = m["h"], m["w"]
            if h in P and w in P:
                if P[h]["surname"] == P[w]["surname"]:
                    err.append(f"vợ '{w}' cùng họ {P[w]['surname']} với chồng '{h}' — người nữ lấy chồng giữ họ khai sinh, "
                               "kiểm tra ho_khai_sinh (mẹ chồng không mang họ nhà chồng)")
                g = _gap(P[h], P[w])
                if g is not None and abs(g) > smax and not m["ly_do"]:
                    err.append(f"vợ chồng '{h}'–'{w}' chênh {abs(g)} tuổi (> {smax}) mà không ghi ly_do")
            for k in (h, w):
                if k not in P:
                    err.append(f"'{k}' (hôn nhân) không có trong family.persons")
        # thứ nhất quán trong một nhà
        seen = set()
        for k in P:
            grp = tuple(sorted({k, *self.siblings(k)}))
            if len(grp) < 2 or grp in seen:
                continue
            seen.add(grp)
            thus = [(P[s]["thu"], s) for s in grp if P[s]["thu"]]
            names = [t for t, _ in thus if t != terms_cfg().get("youngest", "Út")]
            if len(names) != len(set(names)):
                err.append(f"thứ trùng trong nhà {', '.join(grp)}: {', '.join(f'{s}={t}' for t, s in thus)}")
            # thứ bậc anh/chị/em phải xác định được: cùng tuổi (hoặc thiếu tuổi) mà không có thứ → cả hai xưng "em"
            for i, s1 in enumerate(grp):
                for s2 in grp[i + 1:]:
                    if not self.older(s1, s2) and not self.older(s2, s1):
                        a1, a2 = P[s1]["age"], P[s2]["age"]
                        why = f"cùng {a1} tuổi" if a1 is not None and a1 == a2 else "thiếu tuổi"
                        err.append(f"anh chị em ruột '{s1}' và '{s2}' không rõ ai lớn hơn ({why}, thiếu thứ) — khai 'thu' cho cả hai "
                                   "(Hai = con cả, Ba, Tư…, không trùng thứ người khác trong nhà) hoặc tuổi/năm sinh khác nhau, để xưng "
                                   "anh/chị/em đúng")
            for t1, s1 in thus:
                for t2, s2 in thus:
                    i1, i2 = self.order_index(t1), self.order_index(t2)
                    a1, a2 = P[s1]["age"], P[s2]["age"]
                    if i1 is not None and i2 is not None and a1 is not None and a2 is not None and i1 < i2 and a1 < a2:
                        err.append(f"thứ không khớp tuổi: '{s1}' ({t1}, {a1} tuổi) nhỏ hơn '{s2}' ({t2}, {a2} tuổi)")
        # nội và ngoại cùng lúc
        for a in P:
            B, M = self.father.get(a), self.mother.get(a)
            if not (B and M):
                continue
            pat = self._side_set(B) - {a}
            mat = self._side_set(M) - {a}
            for y in sorted(pat & mat):
                if y in P and (a, y) not in self.double and (y, a) not in self.double:
                    err.append(f"'{y}' vừa là họ nội vừa là họ ngoại của '{a}' (khai quan_he_kep nếu có chủ ý)")
        return list(dict.fromkeys(err))

    def _side_set(self, p) -> set:
        """Họ hàng ruột phía p: tổ tiên của p, anh chị em của p và các tổ tiên, con cháu của họ."""
        roots = {p} | self.ancestors(p)
        out = set(roots)
        for r in list(roots):
            for s in self.siblings(r):
                out.add(s)
                out |= self._descendants(s)
        return out

    def _descendants(self, k, seen: set | None = None) -> set:
        seen = set() if seen is None else seen
        for c in self.children(k):
            if c not in seen:
                seen.add(c)
                self._descendants(c, seen)
        return seen

    # ---------- tra tên / thứ ----------
    def by_given(self, name: str) -> list[str]:
        name = nfc(name)
        return [k for k, p in self.persons.items() if p["given"] == name or p["given"].split()[0] == name or k == name
                or name in [w for w in k.replace("_", " ").split() if w[:1].isupper()]]

    # ---------- bảng ----------
    def table(self, keys: list[str] | None = None) -> list[dict]:
        ks = [self.key(k) for k in (keys or list(self.persons))]
        ks = [k for k in dict.fromkeys(ks) if k in self.persons]
        rows = []
        for x in ks:
            for y in ks:
                r = self.relation(x, y)
                if r:
                    back = self.relation(y, x)
                    rows.append({"x": x, "y": y, "label": r.label, "x_calls_y": r.address, "x_self": r.self_term,
                                 "y_calls_x": back.address if back else "", "side": r.side})
        return rows

    def ascii_tree(self) -> str:
        P = self.persons
        roots = [k for k in P if not any(p in P for p in self.parents(k))
                 and not any(s in P and any(q in P for q in self.parents(s)) for s in self.spouses.get(k, ()))]
        lines, done = [], set()

        def label(k):
            p = P.get(k, {})
            sp = [s for s in self.spouses.get(k, ()) if s in P]
            age = f", {p['age']}t" if p.get("age") is not None else ""
            thu = f", thứ {p['thu']}" if p.get("thu") else ""
            s = f"{p.get('name', k)} [{k}] ({p.get('sex', '')}{age}{thu})"
            for q in sp:
                done.add(q)
                qa = P[q]
                s += f" ═ {qa['name']} [{q}] ({qa['sex']}{', ' + str(qa['age']) + 't' if qa.get('age') is not None else ''})"
            return s

        def walk(k, prefix, last, root=False):
            branch = "" if root else prefix + ("└─ " if last else "├─ ")
            if k in done:   # đã hiện ở nhà khác (là vợ/chồng của ai đó)
                sp = ", ".join(P[s]["name"] for s in self.spouses.get(k, ()) if s in P)
                lines.append(f"{branch}{P[k]['name']} [{k}] → xem nhánh {sp or 'trên'}")
                return
            done.add(k)
            lines.append(branch + label(k))
            kids = sorted({c for c in self.children(k)} | {c for s in self.spouses.get(k, ()) for c in self.children(s)},
                          key=lambda c: -(P.get(c, {}).get("age") or 0))
            kids = [c for c in kids if c in P]
            for i, c in enumerate(kids):
                walk(c, prefix if root else prefix + ("   " if last else "│  "), i == len(kids) - 1)

        for r in sorted(roots, key=lambda k: -(P[k].get("age") or 0)):
            if r not in done:
                walk(r, "", True, root=True)
                lines.append("")
        for k in P:   # sót (quan hệ chỉ qua anh chị em ảo)
            if k not in done:
                lines.append(label(k))
        return "\n".join(lines).rstrip()


_PRONOUN_LIKE = {"anh", "em", "chị", "cô", "bé", "con", "út"}





def _age(p: dict):
    for k in ("tuoi", "tuổi", "age"):
        if p.get(k) not in (None, ""):
            try:
                return int(p[k])
            except (TypeError, ValueError):
                pass
    for k in ("nam_sinh", "năm_sinh", "birth_year"):
        if p.get(k):
            try:
                return date.today().year - int(p[k])
            except (TypeError, ValueError):
                pass
    return None


def _gap(older: dict, younger: dict):
    if older.get("age") is None or younger.get("age") is None:
        return None
    return older["age"] - younger["age"]


def family_md(b: dict, title: str = "") -> str:
    f = Family.from_bible(b)
    if f is None:
        return "# Cây gia phả\n\n(bible chưa có family)\n"
    from .config import load
    errs = f.check((load().pipeline.get("rules") or {}).get("kinship") or {},
                   [c["key"] for c in b.get("characters", []) if isinstance(c, dict)])
    pov = f"ngôi thứ nhất: {f.pov}" if f.pov else "ngôi thứ ba"
    out = [f"# Cây gia phả{' — ' + title if title else ''}", "",
           f"Vùng xưng hô: **{f.region}** · gọi bố mẹ: **{'/'.join(f.parents_word)}** · góc nhìn kể: **{pov}**", "",
           "```", f.ascii_tree(), "```", "", "## Bảng xưng hô (code tính từ cây — R2/lint/R3 dùng đúng bảng này)", "",
           "| X | Y | Y là … của X | X gọi Y | X xưng | Y gọi X | Bên |", "|---|---|---|---|---|---|---|"]
    for r in f.table():
        out.append(f"| {r['x']} | {r['y']} | {r['label']} | {r['x_calls_y']} | {r['x_self']} | {r['y_calls_x']} | {r['side']} |")
    out += ["", "## Nhận nuôi / đổi cách gọi theo nguồn", ""]
    out += [f"- {c} là con nuôi của {', '.join(sorted(a))} (nguồn nói rõ nhận nuôi)" for c, a in f.adopt.items()] or \
        ["- Không có quan hệ nhận nuôi — không gọi \"mẹ nuôi\"/\"bố nuôi\""]
    out += [f"- {s['x']} đổi cách gọi {s['y']} thành \"{s['goi']}\" từ câu nguồn {s.get('tu_cau', '?')}" for s in f.switches] or \
        ["- Không có mốc đổi cách gọi — giữ một cách gọi suốt truyện"]
    tt = f.ties_text()
    if tt:
        out += ["", "## Xưng hô ngoài gia đình (family.ties — code tính theo tuổi + quan hệ; lint chặn khi lệch)", "", tt]
    errs = errs + f.check_ties([c["key"] for c in b.get("characters", []) if isinstance(c, dict) and not c.get("variant_of")])
    out += ["", "## Kiểm cây", ""] + ([f"- ⛔ {e}" for e in errs] or ["- Đạt"])
    return "\n".join(out) + "\n"
