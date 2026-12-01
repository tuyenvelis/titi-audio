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

# ---------------- âm tiết tiếng Việt hợp lệ (để nhận ra từ ngoại lai) ----------------
_ONSETS = ["ngh", "ng", "nh", "ch", "gh", "gi", "kh", "ph", "qu", "th", "tr", "b", "c", "d", "đ", "g", "h", "k", "l", "m", "n",
           "p", "r", "s", "t", "v", "x", ""]
_CODAS = ["ch", "ng", "nh", "c", "m", "n", "p", "t", "i", "y", "o", "u", ""]
_VOWELS = set("aăâeêioôơuưy")


def _strip_tone(s: str) -> str:
    out = []
    for ch in unicodedata.normalize("NFD", s.lower()):
        if unicodedata.combining(ch) and ch not in ("̆", "̂", "̛"):   # giữ dấu mũ/trăng/móc, bỏ dấu thanh
            continue
        out.append(ch)
    return unicodedata.normalize("NFC", "".join(out))


def is_vn_syllable(w: str) -> bool:
    s = _strip_tone(w)
    if not s or not s.isalpha():
        return False
    if any(c in s for c in "fjwz"):
        return False
    for on in _ONSETS:
        if not s.startswith(on):
            continue
        rest = s[len(on):]
        for co in _CODAS:
            if co and not rest.endswith(co):
                continue
            nuc = rest[: len(rest) - len(co)] if co else rest
            if 1 <= len(nuc) <= 3 and all(c in _VOWELS for c in nuc):
                return True
    return False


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


def known_caps(loc: dict) -> set[str]:
    ok = set()
    for p in loc.get("persons") or []:
        ok |= set(nfc(p["name"]).split())
    for c in loc.get("companies") or []:
        ok |= set(nfc(c["vn"]).split())
    for p in loc.get("places") or []:
        ok |= set(re.findall(r"[^\W\d_]+", nfc(p["vn"])))
    for t in loc.get("terms") or []:
        ok |= set(re.findall(r"[^\W\d_]+", nfc(str(t.get("vn") or ""))))
    for c in (_guard().get("capital_ok") or []):
        ok |= set(nfc(c).split())
    ok |= {w for k in base_lexicon() for w in k.split()}
    ok |= {k for k in (loc.get("lexicon") or {})}
    return {w.lower() for w in ok}


_CAL_WORDS = {"hai", "ba", "tư", "năm", "sáu", "bảy", "nhật", "giêng", "chạp", "một", "mười"}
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
            if re.search(r"(?<!\w)(thứ|chủ|tháng|mùng|Rằm|rằm)\s+$", t[: m.start()], re.I) and w.lower() in _CAL_WORDS:
                continue        # "thứ Hai", "Chủ nhật", "tháng Giêng"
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
    from ..money import find_amounts
    allowed = {int(m["vnd"]) for m in loc.get("money") or []}
    for t in loc.get("money_extra") or []:
        allowed.add(int(t))
    out = []
    for n, l in lines:
        for phrase, v in find_amounts(_speech_only(l)):
            if v not in allowed:
                out.append({"check": "tiền", "severity": "chặn", "msg": f"'{phrase}' ({v:,}) không có trong bảng tiền Việt hóa",
                            "line": n, "quote": _speech_only(l)[:80]})
    return out


def money_values(text: str) -> set[int]:
    from ..money import find_amounts
    return {v for l in text.splitlines() for _, v in find_amounts(_speech_only(l))}


LINT_RULES_G1 = {"cú_pháp", "mã_cảnh", "mã_env", "mã_sfx", "nhân_vật", "cảm_xúc", "sfx_nghĩa", "gia_phả", "xưng_hô", "danh_xưng"}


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


def numbered(text: str, start: int = 1) -> list[tuple[int, str]]:
    return [(i, l) for i, l in enumerate(text.splitlines(), start) if l.strip().startswith(("[DẪN]", "[NAM", "[NỮ"))]
