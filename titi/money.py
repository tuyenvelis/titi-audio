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
_NUMW = set(_DIG) | {"mười", "mươi", "trăm", "linh", "lẻ", "rưỡi", "nửa"} | set(_SCALE)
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
        elif w == "mươi":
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
    total, chunk, last_scale = 0, [], None
    for w in ws:
        if w in _SCALE:
            s = _SCALE[w]
            if chunk == ["nửa"]:
                total += s // 2
            else:
                v = _below_1000(chunk) if chunk else 1
                if v is None:
                    return None
                total += v * s
            chunk, last_scale = [], s
        elif w == "rưỡi":
            if last_scale is None or chunk:
                return None
            total += last_scale // 2
        else:
            chunk.append(w)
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
        if run and (any(w in ("tỷ", "tỉ", "triệu") for w in run) or (any(w in ("nghìn", "ngàn") for w in run) and dong)):
            v = words_to_amount(" ".join(run))
            while v is None and len(run) > 1 and run[-1] not in _SCALE:
                run.pop()
                v = words_to_amount(" ".join(run))
            if v:
                out.append((" ".join(run), v))
        i = j + 1
    return out


def ledger_amounts(b: dict) -> dict[int, list[str]]:
    """Mọi số trong sổ → mô tả (để báo lỗi/gợi ý)."""
    M = (b or {}).get("money") or {}
    out: dict[int, list[str]] = {}

    def add(v, what):
        try:
            v = int(v)
        except (TypeError, ValueError):
            return
        if v > 0:
            out.setdefault(v, []).append(what)

    for p in M.get("people") or []:
        add(p.get("monthly_income"), f"thu nhập/tháng của {p.get('key')}")
        add(p.get("savings_start"), f"tiết kiệm ban đầu của {p.get('key')}")
    for e in M.get("entries") or []:
        add(e.get("amount"), f"{e.get('id', '')} {e.get('purpose', '')}".strip())
    for f in M.get("facts") or []:
        add(f.get("amount"), str(f.get("what") or "số tiền được nhắc"))
    return out


def fmt(v: int) -> str:
    from .textnorm import read_int
    return f"{v:,}".replace(",", ".") + f" đồng ({read_int(v)})"


def check(b: dict, rules: dict | None = None) -> list[str]:
    """Lỗi của sổ tiền (không gọi LLM): số ↔ chữ, người trong sổ thiếu thu nhập, số dư âm, tiết kiệm vượt thu nhập."""
    R = rules or {}
    max_months = float(R.get("max_savings_months", 36))
    M = (b or {}).get("money")
    if not isinstance(M, dict):
        return ["thiếu money (sổ tiền: people, entries, facts)"]
    chars = {c["key"] for c in b.get("characters", []) if isinstance(c, dict) and c.get("key")}
    err = []
    people = {}
    for p in M.get("people") or []:
        k = p.get("key")
        if not k:
            continue
        people[k] = p
        try:
            inc = int(p.get("monthly_income") or 0)
        except (TypeError, ValueError):
            inc = 0
        if inc <= 0:
            err.append(f"money.people '{k}' thiếu monthly_income (thu nhập mỗi tháng, số đồng)")
        try:
            sv = int(p.get("savings_start") or 0)
        except (TypeError, ValueError):
            sv = 0
        if inc > 0 and sv > inc * max_months and not str(p.get("wealth_reason") or "").strip():
            err.append(f"money.people '{k}': tiết kiệm ban đầu {fmt(sv)} > {max_months:g} tháng thu nhập ({fmt(inc)}/tháng) — "
                       "không thực tế; giảm tiết kiệm hoặc ghi wealth_reason (thừa kế, bán đất…)")
    for grp in ("entries", "facts"):
        for e in M.get(grp) or []:
            try:
                v = int(e.get("amount"))
            except (TypeError, ValueError):
                err.append(f"money.{grp} {e.get('id') or e.get('what')}: amount phải là số đồng")
                continue
            w = str(e.get("words") or "").strip()
            if w and words_to_amount(w) != v:
                err.append(f"money.{grp} {e.get('id') or e.get('what')}: chữ \"{w}\" = {words_to_amount(w)} ≠ amount {v}")
    bal = {k: int(p.get("savings_start") or 0) for k, p in people.items()}
    for e in M.get("entries") or []:
        try:
            v = int(e.get("amount"))
        except (TypeError, ValueError):
            continue
        fr, to = e.get("from"), e.get("to")
        for who in (fr, to):
            if who in chars and who not in people:
                err.append(f"money.entries {e.get('id')}: '{who}' trả/nhận tiền nhưng không có trong money.people (thu nhập, tiết kiệm)")
                people[who] = {}
                bal.setdefault(who, 0)
        if fr in bal:
            bal[fr] -= v
            if bal[fr] < 0:
                err.append(f"money.entries {e.get('id')} ({e.get('purpose', '')}): '{fr}' chi {fmt(v)} nhưng chỉ còn "
                           f"{fmt(bal[fr] + v)} — số dư âm; thêm khoản vay/nguồn tiền (entry from ngân hàng/người cho vay) "
                           "hoặc giảm số tiền")
                bal[fr] = 0
        if to in bal:
            bal[to] += v
    return err


def balances(b: dict) -> list[dict]:
    """Số dư từng người sau mỗi entry (cho money.md)."""
    M = (b or {}).get("money") or {}
    bal = {p["key"]: int(p.get("savings_start") or 0) for p in M.get("people") or [] if p.get("key")}
    rows = []
    for e in M.get("entries") or []:
        try:
            v = int(e.get("amount"))
        except (TypeError, ValueError):
            continue
        if e.get("from") in bal:
            bal[e["from"]] -= v
        if e.get("to") in bal:
            bal[e["to"]] += v
        rows.append({**e, "after": dict(bal)})
    return rows


def fill_words(b: dict) -> None:
    """Điền 'words' (cách đọc chuẩn) cho khoản nào thiếu — R2 dùng đúng chữ này."""
    from .textnorm import read_int
    M = (b or {}).get("money") or {}
    for grp in ("entries", "facts"):
        for e in M.get(grp) or []:
            try:
                v = int(e.get("amount"))
            except (TypeError, ValueError):
                continue
            if not str(e.get("words") or "").strip():
                e["words"] = read_int(v)


def money_md(b: dict, rules: dict | None = None) -> str:
    """Sổ tiền đọc ở DUYỆT 1."""
    M = (b or {}).get("money") or {}
    out = ["# Sổ tiền (bible.money)", "", "## Người", "", "| Ai | Nghề | Thu nhập/tháng | Tiết kiệm ban đầu | Ghi chú |", "|---|---|---|---|---|"]
    for p in M.get("people") or []:
        out.append(f"| {p.get('key')} | {p.get('job', '')} | {fmt(int(p.get('monthly_income') or 0))} | "
                   f"{fmt(int(p.get('savings_start') or 0))} | {p.get('wealth_reason') or p.get('note') or ''} |")
    out += ["", "## Dòng tiền (theo thời gian)", "", "| # | Nhịp | Khi | Số tiền | Từ → Đến | Mục đích | Cơ sở | Số dư sau |",
            "|---|---|---|---|---|---|---|---|"]
    for e in balances(b):
        after = ", ".join(f"{k}: {v / 1e6:,.0f} tr" for k, v in e["after"].items())
        out.append(f"| {e.get('id', '')} | {e.get('beat', '')} | {e.get('when', '')} | {fmt(int(e['amount']))} | {e.get('from')} → {e.get('to')} | "
                   f"{e.get('purpose', '')} | {e.get('basis', '')} | {after} |")
    out += ["", "## Số tiền được nhắc (không chuyển)", "", "| Số tiền | Là gì | Nhịp |", "|---|---|---|"]
    for f in M.get("facts") or []:
        out.append(f"| {fmt(int(f.get('amount') or 0))} | {f.get('what', '')} | {f.get('beat', '')} |")
    errs = check(b, rules)
    out += ["", "## Kiểm sổ", ""] + ([f"- ⛔ {e}" for e in errs] or ["- Đạt"])
    return "\n".join(out) + "\n"
