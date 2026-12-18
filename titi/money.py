"""Sổ tiền của truyện (bible.money) — mọi khoản tiền trong truyện có nguồn, người trả, người nhận, mục đích, số dư từng người.

bible.money = {
  "people":  [{"key": "Vy", "job": "trưởng phòng thẩm định", "monthly_income": 45000000, "savings_start": 400000000,
               "wealth_reason": "(chỉ khi tiết kiệm vượt mức thu nhập cho phép: thừa kế, bán đất…)"}],
  "entries": [{"id": "M1", "beat": 4, "when": "hai năm trước", "amount": 450000000, "words": "bốn trăm năm mươi triệu",
               "from": "Vy", "to": "cửa hàng đồng hồ", "purpose": "mua đồng hồ", "basis": "vì sao có/được trả khoản này"}],
  "facts":   [{"amount": 3000000000, "words": "ba tỷ", "what": "giá trị khoản vay Vũ Gia định giải ngân", "beat": 12}]
}
- entries: tiền CHUYỂN giữa người/đơn vị (mua, bán, vay, trả nợ, đặt cọc, lương, bồi thường đã trả…), theo thứ tự thời gian.
  from/to là key nhân vật (có trong people) hoặc tên đơn vị ("ngân hàng", "bệnh viện Cần Thơ", "người mua").
- facts: số tiền được NHẮC nhưng không chuyển (giá, mức đòi bồi thường, hạn mức, khoản giải ngân của dự án…).
Code kiểm: số ↔ chữ khớp, số dư từng người không âm theo thứ tự entries, tiết kiệm ban đầu hợp thu nhập (rules.money).
Lint kiểm: mọi số tiền trong kịch bản (viết bằng chữ) phải có trong sổ.
"""
from __future__ import annotations

import re

from .util import nfc

_DIG = {"không": 0, "một": 1, "mốt": 1, "hai": 2, "ba": 3, "bốn": 4, "tư": 4, "năm": 5, "lăm": 5, "nhăm": 5, "sáu": 6,
        "bảy": 7, "tám": 8, "chín": 9}
_SCALE = {"nghìn": 10 ** 3, "ngàn": 10 ** 3, "triệu": 10 ** 6, "tỷ": 10 ** 9, "tỉ": 10 ** 9}
_NUMW = set(_DIG) | {"mười", "mươi", "chục", "trăm", "linh", "lẻ", "rưỡi", "nửa"} | set(_SCALE)
_TOK = re.compile(r"\w+")


def _below_1000(ws: list[str]) -> int | None:
    """["sáu","trăm"] → 600; ["bốn","mươi","lăm"] → 45; ["mười","hai"] → 12; ["một","trăm","linh","năm"] → 105."""
    if not ws:
        return None
    n, cur, i = 0, None, 0
    while i < len(ws):
        w = ws[i]
        if w in _DIG:
            if cur is not None:   # hai số liền nhau: "ba mươi lăm" đã xử lý ở "mươi"; ở đây coi như số lẻ cuối
                n += cur
            cur = _DIG[w]
        elif w == "trăm":
            n += (cur if cur is not None else 1) * 100
            cur = None
        elif w == "mười":
            n += 10
            cur = None
        elif w in ("mươi", "chục"):   # "năm chục ngàn" = năm mươi ngàn
            n += (cur if cur is not None else 1) * 10
            cur = None
        elif w in ("linh", "lẻ"):
            pass
        else:
            return None
        i += 1
    if cur is not None:
        n += cur
    return n


def words_to_amount(text: str) -> int | None:
    """Số tiền viết bằng chữ → số đồng. "hai tỷ ba" = 2.300.000.000; "một tỷ bảy trăm triệu"; "sáu trăm triệu";
    "hai tỷ rưỡi"; "nửa tỷ"; "ba trăm năm mươi nghìn". Không đọc được → None."""
    ws = [w.lower() for w in _TOK.findall(nfc(text))]
    ws = [w for w in ws if w != "đồng"]
    if not ws or not any(w in _SCALE for w in ws):
        return None
    terms: list[tuple[int, int]] = []    # (số đồng, đơn vị) đã đọc; đơn vị LỚN hơn đến sau thì nhân cả cụm nhỏ trước nó:
    chunk, last_scale = [], None         # "một ngàn hai trăm bốn mươi tỷ" = (1.000 + 240) × 1 tỷ, không phải 1.000 + 240 tỷ
    for w in ws:
        if w in _SCALE:
            s = _SCALE[w]
            if chunk == ["nửa"]:
                terms.append((s // 2, s))
            else:
                v = _below_1000(chunk) if chunk else 1
                if v is None:
                    return None
                small = sum(x for x, sc in terms if sc < s)
                if small:
                    terms = [(x, sc) for x, sc in terms if sc >= s]
                    v = small + (v if chunk else 0)
                terms.append((v * s, s))
            chunk, last_scale = [], s
        elif w == "rưỡi":
            if last_scale is None or chunk:
                return None
            terms.append((last_scale // 2, last_scale))
        else:
            chunk.append(w)
    total = sum(x for x, _ in terms)
    if chunk:   # phần đuôi không có đơn vị sau một đơn vị: "hai tỷ ba" = 2 tỷ 300 triệu; "một triệu hai trăm" = 1,2 triệu
        v = _below_1000(chunk)
        if v is None or last_scale is None:
            return None
        if v < 10 and len(chunk) == 1:
            total += v * last_scale // 10
        elif v < 100:
            total += v * last_scale // 100
        else:
            total += v * last_scale // 1000
    return total or None


_NOT_TAIL = {"ngoái", "nay", "sau", "trước", "tháng", "tuổi", "năm", "giờ", "phút", "ngày", "người", "lần", "tuần", "đêm", "căn",
             "cái", "chiếc", "hôm", "nữa"}
_WORD = re.compile(r"[^\W\d_]+")


def find_amounts(text: str) -> list[tuple[str, int]]:
    """Các số tiền (viết bằng chữ) trong câu → [(cụm chữ, số đồng)]. Cụm = chuỗi chữ số liền nhau (không qua dấu câu) có
    "tỷ"/"triệu", hoặc "nghìn/ngàn" + "đồng" (tránh "hàng nghìn người"). Đuôi một chữ số sau đơn vị mà theo sau là
    "ngoái/nay/tháng/tuổi…" thì không tính ("ba trăm triệu năm ngoái")."""
    t = nfc(text)
    toks = [(m.group(0), m.start(), m.end()) for m in _WORD.finditer(t)]
    out, i = [], 0
    while i < len(toks):
        if toks[i][0].lower() not in _NUMW:
            i += 1
            continue
        j = i
        while j + 1 < len(toks) and toks[j + 1][0].lower() in _NUMW and not t[toks[j][2]:toks[j + 1][1]].strip():
            j += 1
        run = [w.lower() for w, _, _ in toks[i:j + 1]]
        nxt = toks[j + 1][0].lower() if j + 1 < len(toks) and not t[toks[j][2]:toks[j + 1][1]].strip() else ""
        dong = nxt == "đồng"
        while run and run[-1] not in _SCALE and run[-1] != "rưỡi" and nxt in _NOT_TAIL:
            nxt = run.pop()
        while run and run[0] not in _DIG and run[0] not in ("mười", "nửa"):
            run.pop(0)
        for k in range(len(run) - 2, 0, -1):    # "một năm một tỷ" / "hai năm ba trăm triệu": "năm" giữa hai chữ số là NĂM (thời
            if run[k] == "năm" and run[k - 1] in _DIG and run[k + 1] in _DIG and run[k - 1] != "không":   # gian), tiền là phần sau
                run = run[k + 1:]
                break
        if run and (any(w in ("tỷ", "tỉ", "triệu") for w in run) or (any(w in ("nghìn", "ngàn") for w in run) and dong)):
            v = words_to_amount(" ".join(run))
            while v is None and len(run) > 1 and run[-1] not in _SCALE:
                run.pop()
                v = words_to_amount(" ".join(run))
            if v:
                out.append((" ".join(run), v))
        i = j + 1
    return out
