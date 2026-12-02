"""Chuẩn hóa chữ trước khi đưa vào TTS: số → chữ, từ điển phát âm, đếm âm tiết.

Kịch bản đã yêu cầu viết số bằng chữ, nhưng bước này vẫn bắt lỗi lọt (LLM đôi khi viết '5 tỷ', '7h30', '12/3').
"""
from __future__ import annotations

import re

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


def apply_lexicon(text: str, lexicon: dict[str, str]) -> str:
    """Thay theo từ điển phát âm (khớp cả từ, không phân biệt hoa thường). Mục dài thay trước, một lượt duy nhất
    (chữ đã thay không bị mục khác thay tiếp)."""
    if not lexicon:
        return text
    keys = sorted((k for k in lexicon if str(k).strip()), key=len, reverse=True)
    low = {k.lower(): lexicon[k] for k in reversed(keys)}
    pat = re.compile(r"(?<!\w)(?:" + "|".join(re.escape(k) for k in keys) + r")(?!\w)", re.IGNORECASE)
    return pat.sub(lambda m: str(low.get(m[0].lower(), m[0])), text)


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
    """Chữ gửi VieNeu: từ điển phát âm (từ mượn/viết tắt → cách đọc Việt) → đánh vần viết tắt còn lại → số thành chữ.
    Chỉ dùng cho TTS/ASR; chữ kịch bản hiển thị (phụ đề, SEO, hình) giữ nguyên."""
    t = nfc(text)
    t = t.replace("…", "...").replace("“", '"').replace("”", '"').replace("–", ", ").replace("—", ", ")
    if lexicon:
        t = apply_lexicon(t, lexicon)
    t = spell_abbreviations(t)
    t = numbers_to_words(t)
    t = re.sub(r"\s+", " ", t).strip()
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
