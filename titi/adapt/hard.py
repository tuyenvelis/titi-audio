"""Kiểm CỨNG (code, không tốn lượt gọi) dùng chung cho G1 và G2: chữ Hán, dấu vết Trung Quốc, tên lạ, từ Latin chưa có cách
đọc, chữ số, tiền ngoài bảng, tỉ lệ âm tiết / ký tự Hán, lint tag + gia phả + xưng hô.

Mỗi phát hiện: {"check", "severity": "chặn|S1..S4", "msg", "line" (số dòng kịch bản), "quote"}.
"""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

from ..util import ROOT, nfc, read_yaml
from .common import HAN

# âm tiết tiếng Việt hợp lệ (để nhận ra từ ngoại lai): titi/textnorm.py (dùng chung với từ điển phát âm)
from ..textnorm import is_vn_syllable  # noqa: E402,F401


_LATIN_TOKEN = re.compile(r"[A-Za-zÀ-ỹĐđ]+")


@lru_cache(maxsize=1)
def _guard() -> dict:
    return read_yaml(ROOT / "config" / "vn_guard.yaml")


@lru_cache(maxsize=1)
def base_lexicon() -> dict:
    lx = read_yaml(ROOT / "config" / "lexicon.yaml") or {}
    extra = ROOT / "config" / "adapt_lexicon.yaml"
    if extra.exists():
        lx = {**lx, **(read_yaml(extra) or {})}
    return {nfc(str(k)).lower(): v for k, v in lx.items() if isinstance(k, str)}


def foreign_words(text: str) -> list[str]:
    out = []
    for m in _LATIN_TOKEN.finditer(nfc(text)):
        w = m.group(0)
        if not is_vn_syllable(w):
            out.append(w)
    return out


def _speech_only(line: str) -> str:
    t = re.sub(r"^\[[^\]]*\]\s*", "", line)
    return re.sub(r"⟦[^⟧]*⟧", "", t).strip()


def han_traces(lines: list[tuple[int, str]]) -> list[dict]:
    out = []
    for n, l in lines:
        if HAN.search(l):
            out.append({"check": "dấu_vết_TQ", "severity": "chặn", "msg": "còn chữ Hán", "line": n, "quote": l[:80]})
    return out


def cn_traces(lines: list[tuple[int, str]]) -> list[dict]:
    G = _guard().get("cn_traces") or {}
    block = [nfc(x).lower() for x in G.get("block") or []]
    warn = [nfc(x).lower() for x in G.get("warn") or []]
    pats = [re.compile(p) for p in G.get("patterns") or []]
    out = []
    for n, l in lines:
        t = nfc(_speech_only(l))
        low = t.lower()
        for w in block:
            if re.search(rf"(?<!\w){re.escape(w)}(?!\w)", low):
                out.append({"check": "dấu_vết_TQ", "severity": "chặn", "msg": f"chi tiết Trung Quốc '{w}'", "line": n, "quote": t[:80],
                            "fix": f"bỏ từ '{w}', nói bằng cách nói Việt thường ngày cùng nghĩa, cùng mức độ"})
        for p in pats:
            m = p.search(t)
            if m:
                out.append({"check": "dấu_vết_TQ", "severity": "chặn", "msg": f"kiểu nói Trung Quốc '{m.group(0)}'", "line": n, "quote": t[:80],
                            "fix": "nói theo kiểu Việt (chức danh/xưng hô Việt), giữ nguyên ý"})
        for w in warn:
            if re.search(rf"(?<!\w){re.escape(w)}(?!\w)", low):
                out.append({"check": "dấu_vết_TQ", "severity": "S3", "msg": f"nghe như văn dịch '{w}'", "line": n, "quote": t[:80]})
    return out


def _fold(s: str) -> str:
    """Bỏ dấu tiếng Việt: "Nguyễn Khánh Ngân" → "Nguyen Khanh Ngan"."""
    d = unicodedata.normalize("NFD", nfc(s).replace("Đ", "D").replace("đ", "d"))
    return "".join(c for c in d if unicodedata.category(c) != "Mn")


def known_caps(loc: dict) -> set[str]:
    ok = set()
    for p in loc.get("persons") or []:
        ok |= set(nfc(p["name"]).split())
        ok |= set(_fold(p["name"]).split())         # tên không dấu (nội dung chuyển khoản, tên trên app): "Nguyen Khanh Ngan"
    for c in loc.get("companies") or []:
        ok |= set(nfc(c["vn"]).split())
    for p in loc.get("places") or []:
        ok |= set(re.findall(r"[^\W\d_]+", nfc(p["vn"])))
    for t in loc.get("terms") or []:
        ok |= set(re.findall(r"[^\W\d_]+", nfc(str(t.get("vn") or ""))))
    for c in (_guard().get("capital_ok") or []):
        ok |= set(nfc(c).split())
    ok |= vn_place_words()
    ok |= {w for k in base_lexicon() for w in k.split()}
    ok |= {k for k in (loc.get("lexicon") or {})}
    return {w.lower() for w in ok}


@lru_cache(maxsize=1)
def vn_place_words() -> frozenset[str]:
    """Chữ của địa danh Việt Nam quen thuộc (config/vn_places.yaml) — viết hoa giữa câu không phải tên lạ."""
    d = read_yaml(ROOT / "config" / "vn_places.yaml") or {}
    return frozenset(w for v in d.values() if isinstance(v, list) for x in v for w in re.findall(r"[^\W\d_]+", nfc(str(x))))


_CAL_WORDS = {"hai", "ba", "tư", "năm", "sáu", "bảy", "tám", "chín", "nhật", "giêng", "chạp", "một", "mười"}
# thứ trong nhà (miền Nam con cả là Hai): "chú Ba", "anh Hai", "cô Út" — đúng / sai do lint danh_xưng xét theo cây gia phả
ORDINALS = {"cả", "hai", "ba", "tư", "năm", "sáu", "bảy", "tám", "chín", "mười", "út"}
_KIN_BEFORE = re.compile(r"(?<!\w)(anh|chị|em|chú|cô|cậu|dì|bác|thím|thiếm|mợ|dượng|ông|bà|con|thằng|bé|út|má|ba|tía|mẹ)\s+$", re.I)
_SENT_START = re.compile(r"(^|[.!?…:;\"“”(\-–—]\s*)$")


def strange_names(lines: list[tuple[int, str]], loc: dict) -> list[dict]:
    """Từ viết hoa giữa câu không phải tên/địa danh/thuật ngữ trong bảng → tên lạ (nghi tên phiên âm Hán-Việt, nhân vật bịa)."""
    ok = known_caps(loc)
    sur_ban = {nfc(x).lower() for x in (read_yaml(ROOT / "config" / "names.yaml").get("banned_hanviet_calque_surnames") or [])}
    out = []
    for n, l in lines:
        t = nfc(_speech_only(l))
        for m in re.finditer(r"[^\W\d_]+", t):
            w = m.group(0)
            if not w[:1].isupper() or w.lower() in ok:
                continue
            if _SENT_START.search(t[: m.start()]):
                if w.lower() in sur_ban and re.match(r"\s+[A-ZĐÀ-Ỹ]", t[m.end():]):
                    out.append({"check": "tên_lạ", "severity": "chặn", "msg": f"họ kiểu phiên âm Trung '{w}'", "line": n, "quote": t[:80]})
                continue
            if re.search(r"(?<!\w)(thứ|chủ|tháng|mùng|Rằm|rằm)(\s+Mười)?\s+$", t[: m.start()], re.I) and w.lower() in _CAL_WORDS:
                continue        # "thứ Hai", "Chủ nhật", "tháng Giêng", "tháng Tám", "tháng Mười Một"
            if w.lower() in ORDINALS and _KIN_BEFORE.search(t[: m.start()]):
                continue        # "chú Ba", "anh Hai" — thứ trong nhà, không phải tên
            out.append({"check": "tên_lạ", "severity": "chặn", "msg": f"'{w}' viết hoa mà không có trong bảng Việt hóa (tên/địa danh/thuật ngữ)",
                        "line": n, "quote": t[:80], "fix": "dùng tên trong bảng Việt hóa, hoặc gọi chung (bệnh viện, công ty, quán…) — "
                        "không phiên âm Hán-Việt tên Trung"})
    return out


def latin_readings(lines: list[tuple[int, str]], loc: dict) -> list[dict]:
    lx = base_lexicon()
    loc_lx = {nfc(k).lower() for k in (loc.get("lexicon") or {})}
    caps = known_caps(loc)
    out = []
    phrases = sorted((k for k in list(lx) + list(loc_lx) if not k.isalpha()), key=len, reverse=True)
    for n, l in lines:
        t = nfc(_speech_only(l))
        low = t.lower()
        for ph in phrases:          # mục nhiều chữ / có gạch nối ("check-in", "TP.HCM") khớp trước khi tách từ
            if ph in low:
                i = low.find(ph)
                while i >= 0:
                    t = t[:i] + " " * len(ph) + t[i + len(ph):]
                    low = t.lower()
                    i = low.find(ph)
        for w in foreign_words(t):
            lw = w.lower()
            if lw in lx or lw in loc_lx:
                continue
            if w[:1].isupper() and lw in caps:      # tên riêng đã có trong bảng (Vy, Zalo…)
                continue
            if w.isupper() and 2 <= len(w) <= 5 and not re.search(r"[AEIOUY]", w):   # viết tắt toàn phụ âm: textnorm tự đánh vần
                continue
            out.append({"check": "từ_ngoại_lai", "severity": "chặn", "msg": f"'{w}' không phải âm tiết Việt và chưa có cách đọc (lexicon)",
                        "line": n, "quote": t[:80]})
    return out


def digits(lines: list[tuple[int, str]]) -> list[dict]:
    return [{"check": "chữ_số", "severity": "chặn", "msg": "số phải viết bằng chữ", "line": n, "quote": _speech_only(l)[:80]}
            for n, l in lines if re.search(r"\d", _speech_only(l))]


def money_in_table(lines: list[tuple[int, str]], loc: dict) -> list[dict]:
    from .era import is_ancient
    if is_ancient(loc):
        return gold_in_table(lines, loc)
    from ..money import find_amounts
    allowed = {int(m["vnd"]) for m in loc.get("money") or [] if m.get("vnd") is not None}   # khoản vàng (chỉ / cây) không có vnd
    for t in loc.get("money_extra") or []:
        allowed.add(int(t))
    out = []
    for n, l in lines:
        for phrase, v in find_amounts(_speech_only(l)):
            if v not in allowed:
                out.append({"check": "tiền", "severity": "chặn", "msg": f"'{phrase}' ({v:,}) không có trong bảng tiền Việt hóa",
                            "line": n, "quote": _speech_only(l)[:80]})
    return out


GOLD_RE = re.compile(r"(?<!\w)((?:(?:một|mốt|hai|ba|bốn|tư|năm|lăm|sáu|bảy|tám|chín|mười|mươi|trăm|nghìn|ngàn|vạn|linh|lẻ)\s+)+)"
                     r"(cây|chỉ)(?:\s+((?:(?:một|hai|ba|bốn|năm|sáu|bảy|tám|chín)\s+))chỉ)?\s+vàng(?!\w)")


def _num_words(s: str) -> int | None:
    from ..money import _below_1000
    total, chunk = 0, []
    for w in s.split():
        if w in ("nghìn", "ngàn", "vạn"):
            v = _below_1000(chunk) if chunk else 1
            if v is None:
                return None
            total, chunk = total + v * (1000 if w != "vạn" else 10000), []
        else:
            chunk.append(w)
    if chunk:
        v = _below_1000(chunk)
        if v is None:
            return None
        total += v
    return total or None


def gold_amounts(text: str) -> list[tuple[str, int]]:
    """Cụm vàng trong câu → [(cụm, số chỉ)]: "mười cây vàng" → 100; "năm cây hai chỉ vàng" → 52; "năm chỉ vàng" → 5."""
    out = []
    for m in GOLD_RE.finditer(nfc(text).lower()):
        n = _num_words(m[1])
        if n is None:
            continue
        chi = n * 10 if m[2] == "cây" else n
        if m[3]:
            chi += _num_words(m[3]) or 0
        out.append((m[0].strip(), chi))
    return out


def gold_in_table(lines: list[tuple[int, str]], loc: dict) -> list[dict]:
    """Cổ trang (luật đơn vị tiền 05/12/2026): số chỉ / cây vàng nói ra phải có trong bảng tiền (như số đồng ở truyện hiện đại)."""
    allowed = {int(m.get("chi") or 0) for m in loc.get("money") or []} - {0}
    allowed |= {int(t) for t in loc.get("money_extra_chi") or []}
    out = []
    for n, l in lines:
        for phrase, v in gold_amounts(_speech_only(l)):
            if v not in allowed:
                out.append({"check": "tiền", "severity": "chặn", "msg": f"'{phrase}' ({v} chỉ) không có trong bảng tiền Việt hóa",
                            "line": n, "quote": _speech_only(l)[:80]})
    return out


def money_values(text: str) -> set[int]:
    from ..money import find_amounts
    return {v for l in text.splitlines() for _, v in find_amounts(_speech_only(l))}


def lint_issues(cfg, text: str, bible: dict, rules: set[str] | None = None, line_range: tuple[int, int] | None = None,
                index: int | None = None) -> list[dict]:
    """Lint cũ (tag, mã, gia phả, xưng hô, SFX…) → phát hiện; chỉ lỗi (error) mới chặn."""
    from ..lint import lint
    from ..script import parse
    rep = lint(parse(text), cfg, bible, index=index)
    out = []
    for i in rep.issues:
        if rules is not None and i.rule not in rules:
            continue
        if line_range and not (i.lineno and line_range[0] <= i.lineno <= line_range[1]):
            continue
        out.append({"check": f"lint:{i.rule}", "severity": "chặn" if i.level == "error" else "S4", "msg": i.message, "line": i.lineno,
                    "quote": ""})
    return out


