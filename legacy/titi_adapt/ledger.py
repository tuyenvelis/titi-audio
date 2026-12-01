"""Sổ trạng thái (adapt/ledger.json) và QUYẾT TOÁN.

Danh sách "việc phải có" của một đoạn = bản đồ nguồn (tiền, đồ vật, ai biết gì, nhảy thời gian) cho đúng các câu nguồn của đoạn,
đã Việt hóa (tên → key, tiền → số Việt). LLM rẻ chỉ ĐỌC kịch bản Việt và trích nguyên văn cho từng mục (tập đóng) + liệt kê thay
đổi trạng thái ngoài danh sách. CODE quyết: trích có đúng nguyên văn không; thiếu = lệch sổ; thêm tiền/đồ/bí mật/chết = lệch sổ.
Sổ chỉ được cập nhật bằng các mục nguồn đã xác nhận → sổ Việt luôn bám nguồn.
"""
from __future__ import annotations

import re

from .common import Ctx, quote_in, tpl

STATE_TYPES = ("di_chuyển", "đồ_vật", "tiền", "biết_thêm", "thương_tích", "nhảy_thời_gian", "chết")
EXTRA_BLOCK = {"tiền", "đồ_vật", "biết_thêm", "chết"}


def ent_keys(loc: dict) -> dict[str, str]:
    out = {p["entity"]: p["key"] for p in loc["persons"]}
    for c in loc.get("companies") or []:
        out[c["entity"]] = c["vn"]
    for p in loc.get("places") or []:
        out[p["entity"]] = p["vn"]
    for o in loc.get("orgs") or []:
        out.setdefault(o["entity"], o["vn"])
    return out


def vn_ids(text: str, keys: dict[str, str], money: list[dict] | None = None) -> str:
    """Mô tả từ bản đồ nguồn → tiếng Việt thuần: id thực thể → key/tên Việt; "500万" → số Việt trong bảng; bỏ chữ Hán còn sót."""
    from .srcmap import zh_amount
    s = re.sub(r"\bE\d+\b", lambda m: keys.get(m.group(0), m.group(0)), str(text or ""))
    by = {int(m["cny"]): m["words"] for m in money or []}

    def num(m):
        v = zh_amount(m.group(0))
        return by.get(int(v), "") if v else ""
    s = re.sub(r"\d+(?:\.\d+)?\s*(?:万|亿|千|元|块)+(?:元)?", num, s)
    return re.sub(r"\s{2,}", " ", re.sub(r"[\u3400-\u9fff]+", "", s)).strip()


def expected(smap: dict, loc: dict, lines: set[int], prev_day=None) -> list[dict]:
    """Việc phải có trong các câu nguồn `lines` (đã Việt hóa)."""
    keys = ent_keys(loc)
    money_by = {m["cny"]: m for m in loc.get("money") or []}
    out = []
    for m in smap.get("money") or []:
        if int(m.get("line") or 0) in lines and int(m.get("cny") or 0) in money_by:
            v = money_by[int(m["cny"])]
            who = " → ".join(x for x in (keys.get(m.get("from") or "", ""), keys.get(m.get("to") or "", "")) if x)
            if m.get("kind") not in ("chuyển", "vay", "nợ", "thu_nhập"):
                who = ""          # giá / đòi bồi thường / nhắc tới: không phải tiền chuyển tay
            what = vn_ids(m.get("what"), keys, loc.get("money"))
            out.append({"id": f"M{m['line']}_{m['cny']}", "type": "tiền", "line": int(m["line"]), "value": v["vnd"],
                        "text": f"Tiền: {v['words']} — {what}" + (f" ({who})" if who else "")})
    for i, it in enumerate(smap.get("items") or []):
        if int(it.get("line") or 0) in lines and it.get("op") not in ("có", "cho_xem"):
            fr, to = keys.get(it.get("from") or "", ""), keys.get(it.get("to") or "", "")
            out.append({"id": f"I{it['line']}_{i}", "type": "đồ_vật", "line": int(it["line"]), "item": it.get("item"), "op": it.get("op"),
                        "from": fr, "to": to, "text": f"Đồ vật: {it.get('item')} — {it.get('op')}" + (f" từ {fr}" if fr else "") + (f" sang {to}" if to else "")})
    for r in smap.get("reveals") or []:
        if int(r.get("line") or 0) in lines:
            who = ", ".join(keys.get(w, w) for w in r.get("who_learns") or [])
            out.append({"id": r["id"], "type": "biết_thêm", "line": int(r["line"]), "who": [keys.get(w, w) for w in r.get("who_learns") or []],
                        "text": f"Biết thêm: {who or 'người nghe'} biết {vn_ids(r.get('fact'), keys, loc.get('money'))}"})
    for s in smap.get("scenes") or []:
        if s["from"] in lines and s.get("timeline") == "now" and prev_day is not None and s.get("day") is not None and s["day"] != prev_day:
            out.append({"id": f"T{s['id']}", "type": "nhảy_thời_gian", "line": s["from"], "day": s["day"],
                        "text": f"Thời gian: sang cảnh {s['id']} — {s.get('time')} (ngày {s['day']})"})
        if s["from"] in lines and s.get("timeline") == "now" and s.get("day") is not None:
            prev_day = s["day"]
    return sorted(out, key=lambda x: x["line"])


def settle(ctx: Ctx, loc: dict, exp: list[dict], script_lines: list[tuple[int, str]], step: str, extra_blocks: bool = True) -> dict:
    """→ {"found": {id: quote}, "missing": [{id, text, why}], "extra": [...], "findings": [...]}"""
    if not script_lines:
        return {"found": {}, "missing": [], "extra": [], "findings": []}
    body = "\n".join(f"{n} · {l}" for n, l in script_lines)
    text = "\n".join(l for _, l in script_lines)
    people = ", ".join(f"{p['key']} · {p['name']}" for p in loc["persons"])
    if not exp:
        exp_txt = "(không có mục nào)"
    else:
        exp_txt = "\n".join(f"{e['id']} · {e['text']}" for e in exp)

    def val(d):
        assert isinstance(d.get("items", []), list) and isinstance(d.get("extra", []), list), "items/extra phải là danh sách"

    d = ctx.llm(tpl("adapt_settle", EXPECTED=exp_txt, PEOPLE=people, SCRIPT=body), role="check", step=step, as_json=True, validate=val)
    got = {str(x.get("id")): x for x in d.get("items") or []}
    found, missing, findings = {}, [], []
    for e in exp:
        x = got.get(e["id"])
        q = str((x or {}).get("quote") or "")
        if x and x.get("found") and quote_in(q, text):
            found[e["id"]] = q
        elif x and x.get("found"):     # trích không đúng nguyên văn → không tính là có
            missing.append({**e, "why": "trích dẫn không khớp nguyên văn"})
        else:
            missing.append({**e, "why": str((x or {}).get("why") or "không thấy")})
    for m in missing:
        transfer = m["type"] == "đồ_vật" and m.get("op") in ("đưa", "nhận", "bán") and m.get("from") and m.get("to")
        sev = "S2" if m["type"] in ("tiền", "biết_thêm") or transfer else "S3"   # đồ vật: chỉ chuyển tay rõ hai đầu mới chặn
        findings.append({"check": "sổ", "severity": sev, "msg": f"thiếu/sai so với nguồn: {m['text']} ({m['why']})", "line": 0,
                         "src_line": m["line"], "quote": ""})
    extra = []
    for x in d.get("extra") or []:
        q = str(x.get("quote") or "")
        if x.get("type") not in STATE_TYPES or not quote_in(q, text):
            continue
        extra.append(x)
        sev = "S2" if extra_blocks and x["type"] in EXTRA_BLOCK else "S3"
        findings.append({"check": "sổ", "severity": sev, "msg": f"thêm ngoài nguồn ({x['type']}): {x.get('what', '')}", "line": 0, "quote": q})
    return {"found": found, "missing": [m["id"] for m in missing], "extra": extra, "findings": findings}


def apply(ledger: dict, exp: list[dict], found: dict) -> dict:
    """Áp các mục nguồn ĐÃ xác nhận vào sổ (code; LLM không ghi sổ)."""
    L = {"day": ledger.get("day"), "holders": dict(ledger.get("holders") or {}), "knows": {k: list(v) for k, v in (ledger.get("knows") or {}).items()},
         "money": list(ledger.get("money") or []), "done": list(ledger.get("done") or [])}
    for e in exp:
        if e["id"] not in found:
            continue
        L["done"].append(e["id"])
        if e["type"] == "đồ_vật":
            if e.get("op") in ("đưa", "nhận", "bán") and e.get("to"):
                L["holders"][e["item"]] = e["to"]
            elif e.get("op") in ("mất", "hủy"):
                L["holders"].pop(e["item"], None)
        elif e["type"] == "biết_thêm":
            for w in e.get("who") or ["người_nghe"]:
                L["knows"].setdefault(w, []).append(e["text"].split(" biết ", 1)[-1][:120])
        elif e["type"] == "tiền":
            L["money"].append(e["text"])
        elif e["type"] == "nhảy_thời_gian":
            L["day"] = e["day"]
    return L


def summary(L: dict) -> str:
    if not L:
        return "(đầu truyện)"
    rows = [f"- Ngày hiện tại (tính từ cảnh mở đầu): {L.get('day')}"]
    if L.get("holders"):
        rows.append("- Ai đang giữ đồ: " + "; ".join(f"{k}: {v}" for k, v in L["holders"].items()))
    for w, fs in (L.get("knows") or {}).items():
        rows.append(f"- {w} đã biết: " + "; ".join(fs[-8:]))
    if L.get("money"):
        rows.append("- Tiền đã nhắc: " + "; ".join(L["money"][-10:]))
    return "\n".join(rows)
