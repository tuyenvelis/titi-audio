"""Chuẩn hóa chữ trước khi đưa vào TTS: số → chữ, từ điển phát âm, đếm âm tiết.

Kịch bản đã yêu cầu viết số bằng chữ, nhưng bước này vẫn bắt lỗi lọt (LLM đôi khi viết '5 tỷ', '7h30', '12/3').
"""
from __future__ import annotations

import re
import unicodedata

from .util import nfc

DIGITS = ["không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín"]
UNITS = ["", "nghìn", "triệu", "tỷ"]


def _three(n: int, full: bool) -> str:
    """Đọc nhóm 3 chữ số. full=True nghĩa là nhóm đứng sau nhóm khác (phải đọc 'không trăm', 'linh')."""
    h, t, u = n // 100, (n // 10) % 10, n % 10
    out: list[str] = []
    if h or full:
        out += [DIGITS[h], "trăm"]
    if t == 0:
        if u and (h or full):
            out.append("linh")
    elif t == 1:
        out.append("mười")
    else:
        out += [DIGITS[t], "mươi"]
    if u:
        if u == 1 and t >= 2:
            out.append("mốt")
        elif u == 4 and t >= 2:
            out.append("tư")
        elif u == 5 and t >= 1:
            out.append("lăm")
        else:
            out.append(DIGITS[u])
    return " ".join(out)


def read_int(n: int) -> str:
    if n == 0:
        return "không"
    if n < 0:
        return "âm " + read_int(-n)
    if n >= 10**12:  # nghìn tỷ trở lên: đọc phần tỷ đệ quy
        hi, lo = divmod(n, 10**9)
        s = read_int(hi) + " tỷ"
        return s + (" " + _read_below_billion(lo, True) if lo else "")
    return _read_below_billion(n, False) if n < 10**9 else _billions(n)


def _billions(n: int) -> str:
    hi, lo = divmod(n, 10**9)
    s = _read_below_billion(hi, False) + " tỷ"
    return s + (" " + _read_below_billion(lo, True) if lo else "")


def _read_below_billion(n: int, full_lead: bool) -> str:
    groups = []
    while n:
        groups.append(n % 1000)
        n //= 1000
    parts: list[str] = []
    for i in range(len(groups) - 1, -1, -1):
        g = groups[i]
        lead = i == len(groups) - 1 and not full_lead
        if g == 0:
            continue
        parts.append(_three(g, not lead))
        if UNITS[i]:
            parts.append(UNITS[i])
    return " ".join(parts)


def read_number_token(tok: str) -> str:
    """'1.500.000' → một triệu năm trăm nghìn; '3,5' → ba phẩy năm; '2015' → hai nghìn không trăm mười lăm."""
    if re.fullmatch(r"\d{1,3}(\.\d{3})+", tok):
        return read_int(int(tok.replace(".", "")))
    if re.fullmatch(r"\d+,\d+", tok):
        a, b = tok.split(",")
        dec = " ".join(DIGITS[int(c)] for c in b) if len(b) > 2 or b.startswith("0") else read_int(int(b))
        return f"{read_int(int(a))} phẩy {dec}"
    if tok.isdigit():
        if len(tok) > 1 and tok.startswith("0"):  # số điện thoại, mã
            return " ".join(DIGITS[int(c)] for c in tok)
        return read_int(int(tok))
    return tok


_PATTERNS: list[tuple[re.Pattern, object]] = [
    # 7h30, 7g30, 19:45
    (re.compile(r"\b(\d{1,2})\s*[hg:](\d{2})\b"), lambda m: f"{read_int(int(m[1]))} giờ {read_int(int(m[2]))}"),
    (re.compile(r"\b(\d{1,2})\s*[hg]\b"), lambda m: f"{read_int(int(m[1]))} giờ"),
    # 12/3/2020, 12/3
    (re.compile(r"(?:\bngày\s+)?\b(\d{1,2})/(\d{1,2})/(\d{4})\b", re.I), lambda m: f"ngày {read_int(int(m[1]))} tháng {_month(int(m[2]))} năm {read_int(int(m[3]))}"),
    (re.compile(r"\b(\d{1,2})/(\d{1,2})\b"), lambda m: f"{read_int(int(m[1]))} tháng {_month(int(m[2]))}"),
    # 50%, 3,5%
    (re.compile(r"(\d+(?:,\d+)?)\s*%"), lambda m: f"{read_number_token(m[1])} phần trăm"),
    # tiền: 500k, 2tr, 10đ, 10 VNĐ
    (re.compile(r"\b(\d+)\s*k\b", re.I), lambda m: f"{read_int(int(m[1]))} nghìn"),
    # Whisper chép "một mét hai mươi" thành "1m20" (Số 16: báo nhầm 10 câu)
    (re.compile(r"\b(\d+)m(\d{1,2})?(?!\w)"), lambda m: f"{read_int(int(m[1]))} mét" + (f" {read_int(int(m[2]))}" if m[2] else "")),
    (re.compile(r"\b(\d+(?:,\d+)?)\s*tr\b", re.I), lambda m: f"{read_number_token(m[1])} triệu"),
    (re.compile(r"(\d[\d.,]*)\s*(?:đ|vnđ|vnd)\b", re.I), lambda m: f"{read_number_token(m[1].rstrip('.,'))} đồng"),
    # số thường (có dấu chấm nghìn / phẩy thập phân)
    (re.compile(r"\d{1,3}(?:\.\d{3})+|\d+,\d+|\d+"), lambda m: read_number_token(m[0])),
]


def _month(m: int) -> str:
    return "tư" if m == 4 else read_int(m)


def numbers_to_words(text: str) -> str:
    for pat, rep in _PATTERNS:
        text = pat.sub(rep, text)  # type: ignore[arg-type]
    return text


# ---------------- âm tiết tiếng Việt hợp lệ (nhận ra từ ngoại lai; chặn từ điển phát âm đổi chữ Việt) ----------------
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


_WORDS = re.compile(r"[^\W\d_]+")


def is_vn_word(s: str) -> bool:
    """Mọi chữ trong `s` đều là âm tiết tiếng Việt ("ai", "anh em")."""
    ws = _WORDS.findall(nfc(s))
    return bool(ws) and all(is_vn_syllable(w) for w in ws)


def is_caps_key(k: str) -> bool:
    """Mục từ điển viết HOA toàn bộ (viết tắt: AI, OK, CEO, TP.HCM…): ≥ 2 chữ cái, chữ nào cũng hoa."""
    letters = [c for c in str(k) if c.isalpha()]
    return len(letters) >= 2 and all(c.isupper() for c in letters)


def lexicon_key(k: str) -> str:
    """Khóa từ điển phát âm do bảng Việt hóa (G0) sinh: dạng thường trùng chữ Việt ("ai", "Anh") → chỉ được dạng viết HOA toàn bộ
    ("AI"), khớp đúng hoa thường. Chủ kênh 03/12/2026 sau p004 ("AI: ây ai" làm 36 câu "ai" đọc thành "ây ai")."""
    k = nfc(str(k)).strip()
    return k.upper() if is_vn_word(k) and not is_caps_key(k) else k


def _shouting(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    return bool(letters) and sum(c.isupper() for c in letters) / len(letters) > 0.8


def apply_lexicon(text: str, lexicon: dict[str, str]) -> str:
    """Thay theo từ điển phát âm, khớp cả từ, mục dài thay trước, một lượt duy nhất (chữ đã thay không bị mục khác thay tiếp).
    - Mục viết HOA toàn bộ (viết tắt: AI, OK, CEO…) chỉ khớp ĐÚNG hoa thường ("AI" ≠ "ai", "Ai").
    - Mục còn lại khớp không phân biệt hoa thường, nhưng KHÔNG BAO GIỜ thay một chữ là âm tiết tiếng Việt (ai, anh, em…).
    - Câu viết hoa toàn bộ (chữ hét): không thay chữ có dạng thường là âm tiết Việt ("AI CŨNG BIẾT" giữ nguyên).
    Chủ kênh 03/12/2026 sau p004."""
    if not lexicon:
        return text
    keys = sorted((str(k) for k in lexicon if str(k).strip()), key=len, reverse=True)
    exact = {k: str(lexicon[k]) for k in keys if is_caps_key(k)}
    loose = {k.lower(): str(lexicon[k]) for k in reversed(keys) if not is_caps_key(k)}
    shout = _shouting(text)
    pat = re.compile(r"(?<!\w)(?:" + "|".join(re.escape(k) for k in keys) + r")(?!\w)", re.IGNORECASE)

    def rep(m: re.Match) -> str:
        s = m[0]
        if s in exact:
            return s if shout and is_vn_word(s) else exact[s]
        v = loose.get(s.lower())
        return s if v is None or is_vn_word(s) else v
    return pat.sub(rep, text)


def changed_vn_words(text: str, norm: str) -> list[str]:
    """Chữ tiếng Việt (âm tiết Việt, không viết HOA toàn bộ) của `text` bị đổi / mất / chèn thêm chữ đứng trước trong chữ gửi engine TTS
    `norm` — dấu hiệu từ điển phát âm đổi nhầm chữ Việt ("ai cũng" → "ây ai cũng"). Số, viết tắt, từ ngoại lai được phép đổi."""
    import difflib
    a = re.findall(r"\w+", nfc(text))
    b = [w.lower() for w in re.findall(r"\w+", nfc(norm))]
    vn = lambda w: is_vn_syllable(w) and not is_caps_key(w)   # noqa: E731
    out = []
    for op, i1, i2, _, _ in difflib.SequenceMatcher(None, [w.lower() for w in a], b, autojunk=False).get_opcodes():
        if op in ("replace", "delete"):
            out += [w for w in a[i1:i2] if vn(w)]
        elif op == "insert" and i1 < len(a) and vn(a[i1]):     # chữ chèn ngay trước một chữ Việt: "ai" → "ây ai"
            out.append(a[i1])
    return out


# Tên chữ cái kiểu đọc viết tắt tiếng Việt ("HCM" → hát xê em, "TV" → tê vê).
LETTERS = {"A": "a", "B": "bê", "C": "xê", "D": "dê", "Đ": "đê", "E": "e", "F": "ép", "G": "giê", "H": "hát", "I": "i",
           "J": "giây", "K": "ca", "L": "e lờ", "M": "em", "N": "en", "O": "ô", "P": "pê", "Q": "quy", "R": "e rờ",
           "S": "ét", "T": "tê", "U": "u", "V": "vê", "W": "vê kép", "X": "ích", "Y": "i", "Z": "dét"}
# Viết tắt toàn phụ âm (không thể là tiếng Việt): 2–5 chữ in hoa, không nguyên âm. Viết tắt có nguyên âm (CEO, KPI,
# ATM…) có thể trùng chữ Việt viết hoa (AI = "ai", ANH…) nên phải khai trong config/lexicon.yaml.
_ABBR = re.compile(r"(?<![\w-])([BCDĐFGHJKLMNPQRSTVWXZ]{2,5})(?![\w-])")


def spell_abbreviations(text: str) -> str:
    """Đánh vần viết tắt toàn phụ âm. Bỏ qua câu viết hoa toàn bộ (chữ hét)."""
    letters = [c for c in text if c.isalpha()]
    if letters and sum(c.isupper() for c in letters) / len(letters) > 0.8:
        return text
    return _ABBR.sub(lambda m: " ".join(LETTERS[c] for c in m[1]), text)


def normalize_for_tts(text: str, lexicon: dict[str, str] | None = None) -> str:
    """Chữ gửi engine TTS: từ điển phát âm (từ mượn/viết tắt → cách đọc Việt) → đánh vần viết tắt còn lại → số thành chữ.
    Chỉ dùng cho TTS/ASR; chữ kịch bản hiển thị (phụ đề, SEO, hình) giữ nguyên."""
    t = nfc(text)
    t = t.replace("…", "...").replace("“", '"').replace("”", '"').replace("–", ", ").replace("—", ", ")
    if lexicon:
        t = apply_lexicon(t, lexicon)
    t = spell_abbreviations(t)
    t = numbers_to_words(t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def tts_punct(text: str) -> str:
    """Chữ đưa engine (chủ kênh 27/12/2026): chỉ còn chữ + `. , ? ! ...`. Dấu `:` `;` ngắt như dấu phẩy; ngoặc kép, ngoặc đơn,
    gạch nối, gạch ngang và ký hiệu khác bỏ (gạch nối giữa chữ → dấu cách)."""
    t = nfc(text).replace("…", "...")
    t = re.sub(r"\s*[:;()\[\]–—]\s*", ", ", t)          # : ; ngoặc đơn, gạch ngang → ngắt như dấu phẩy
    t = re.sub(r"(?<=\w)[-‐‑](?=\w)", " ", t)
    t = re.sub(r"[^\w\s.,?!]", " ", t)
    t = re.sub(r"\s+([.,?!])", r"\1", t)
    t = re.sub(r",(\s*,)+", ",", t)
    t = re.sub(r"([.?!])\s*,", r"\1", t)
    t = re.sub(r"\s+", " ", t).strip(" ,")
    return t


_WORD = re.compile(r"[^\W\d_]+", re.UNICODE)


def sentence_case(text: str, names: list[str] = ()) -> str:
    """Viết thường kiểu câu (chủ kênh 02/12/2026, chữ trên Shorts): chỉ viết hoa chữ đầu câu (đầu chuỗi, sau . ! ? kết câu, chữ
    đầu trong ngoặc kép mở) và tên riêng (`names`, giữ đúng cách viết trong bảng Việt hóa)."""
    ws = text.split()
    out, start = [], True
    for w in ws:
        lw = w.lower()
        m = re.match(r"^([\'\"“‘(]*)(.*)$", lw)
        if (start or m[1]) and m[2]:
            lw = m[1] + m[2][0].upper() + m[2][1:]
        out.append(lw)
        start = bool(re.search(r"[.!?…]['\"”’)]*$", w))
    s = " ".join(out)
    for nm in sorted({n for n in names if n and n.strip()}, key=len, reverse=True):
        s = re.sub(rf"(?<!\w){re.escape(nm.lower())}(?!\w)", nm, s, flags=re.IGNORECASE)
    return s


def syllables(text: str) -> int:
    """Tiếng Việt: mỗi tiếng là một âm tiết; số đếm theo cách đọc."""
    return len(_WORD.findall(numbers_to_words(nfc(text))))


def plain(text: str) -> str:
    """Dạng so khớp cho ASR: thường, bỏ dấu câu, số → chữ."""
    t = numbers_to_words(nfc(text)).lower()
    t = re.sub(r"[^\w\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()
