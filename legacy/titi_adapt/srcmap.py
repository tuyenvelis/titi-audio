"""Mục 3 — BẢN ĐỒ NGUỒN (source_map.json): cảnh, hồi, sự kiện, nhân quả, bằng chứng, sổ tiền, chuỗi đồ vật, mốc thời gian,
bảng bí mật. Để KIỂM bản dịch, không để rút gọn.

LLM rẻ trích từng khúc (song song); một lượt tổng (ngày, nhân quả, gom bí mật, hồi, cao trào). CODE ghép + kiểm: cảnh phủ hết
câu, không sự kiện mồ côi, bằng chứng có nguồn tạo, số tiền khớp chữ nguyên văn, chuỗi đồ vật; ghi cả mâu thuẫn có sẵn trong nguồn.
"""
from __future__ import annotations

import re

from ..util import TitiError, log, nfc
from .clean import load_clean
from .common import Ctx, acfg, tpl

_ZH_NUM = {"零": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}


def zh_amount(s: str) -> int | None:
    """'66万' → 660000, '20万' → 200000, '3000块' → 3000, '1.5亿' → 150000000, '八千' → 8000. Không đọc được → None."""
    s = nfc(s or "")
    m = re.search(r"(\d+(?:\.\d+)?)\s*(亿|万|千|百)?", s)
    if m:
        v = float(m[1])
        mult = {"亿": 10 ** 8, "万": 10 ** 4, "千": 10 ** 3, "百": 100}.get(m[2] or "", 1)
        if m[2] == "万" and "千万" in s:
            mult = 10 ** 7
        return int(round(v * mult))
    m = re.search(r"([零一二两三四五六七八九十百千]+)(亿|万)?", s)
    if not m:
        return None
    total, cur = 0, 0
    for ch in m[1]:
        if ch in _ZH_NUM:
            cur = _ZH_NUM[ch]
        elif ch == "十":
            total += (cur or 1) * 10
            cur = 0
        elif ch == "百":
            total += (cur or 1) * 100
            cur = 0
        elif ch == "千":
            total += (cur or 1) * 1000
            cur = 0
    total += cur
    mult = {"亿": 10 ** 8, "万": 10 ** 4}.get(m[2] or "", 1)
    return total * mult if total else None


def _ent_table(al: dict) -> str:
    return "\n".join(f"{e['id']} · {e['canon']} ({'/'.join(e['variants'][:4])}) · {e['type']} · {e['gender']} · {e.get('role', '')}"
                     for e in al["entities"] if e["type"] != "không_phải_tên")


def _line_rows(sents: list[dict]) -> str:
    return "\n".join(f"{s['n']} · {s['speaker'] or '-'}→{s['listener'] or '-'} · {s['kind']} · {s['zh']}" for s in sents)


def _chunks(sents: list[dict], size: int) -> list[list[dict]]:
    out, cur, n = [], [], 0
    for s in sents:
        cur.append(s)
        n += len(s["zh"])
        if n >= size:
            out.append(cur)
            cur, n = [], 0
    if cur:
        out.append(cur)
    return out


def _map_chunk(ctx: Ctx, al: dict, part: list[dict]) -> dict:
    a, b = part[0]["n"], part[-1]["n"]

    def val(d):
        sc = d.get("scenes")
        assert isinstance(sc, list) and sc, "thiếu scenes"
        cov = set()
        for x in sc:
            cov.update(range(int(x["from"]), int(x["to"]) + 1))
        miss = [i for i in range(a, b + 1) if i not in cov]
        assert not miss, f"cảnh không phủ câu {miss[:8]}"
        for k in ("events", "money", "items", "reveals", "evidence", "time_marks"):
            assert isinstance(d.get(k, []), list), f"{k} phải là danh sách"

    return ctx.llm(tpl("adapt_map", ENTITIES=_ent_table(al), NARRATOR=al["narrator"]["entity"], LINES=_line_rows(part),
                       FIRST=str(a), LAST=str(b)), role="check", step="G0.map", as_json=True, validate=val)


def run_map(ctx: Ctx) -> dict:
    al = ctx.read("aliases.json")
    sents = load_clean(ctx)
    if not sents or not al:
        raise TitiError("Chưa làm sạch nguồn (source_clean.jsonl)")
    M = acfg()["map"]
    parts = _chunks(sents, int(M.get("chunk_chars", 3500)))
    log(f"G0 · bản đồ nguồn: {len(parts)} khúc")
    res = ctx.pmap(lambda p: _map_chunk(ctx, al, p), parts)
    scenes, events, money, items, reveals, evidence, marks, contra = [], [], [], [], [], [], [], []
    for part, d in zip(parts, res):
        a, b = part[0]["n"], part[-1]["n"]
        for x in sorted(d["scenes"], key=lambda x: int(x["from"])):
            x = {**x, "from": max(a, int(x["from"])), "to": min(b, int(x["to"]))}
            if scenes and (x.get("continues_previous") and x["from"] == a) and scenes[-1]["to"] == a - 1:
                scenes[-1]["to"] = x["to"]
                scenes[-1]["present"] = list(dict.fromkeys(scenes[-1]["present"] + list(x.get("present") or [])))
                continue
            scenes.append({"from": x["from"], "to": x["to"], "present": list(x.get("present") or []), "place": x.get("place") or "",
                           "time": x.get("time") or "", "timeline": x.get("timeline") or "now", "summary": x.get("summary") or ""})
        events += d.get("events") or []
        money += d.get("money") or []
        items += d.get("items") or []
        reveals += d.get("reveals") or []
        evidence += d.get("evidence") or []
        marks += d.get("time_marks") or []
        contra += d.get("contradictions") or []
    # cảnh: đánh số, chặn chồng lấn
    fixed = []
    for s in scenes:
        if fixed and s["from"] <= fixed[-1]["to"]:
            s["from"] = fixed[-1]["to"] + 1
        if s["from"] <= s["to"]:
            fixed.append(s)
    for i, s in enumerate(fixed, 1):
        s["id"] = i
    scenes = fixed
    scene_of = {}
    for s in scenes:
        for n in range(s["from"], s["to"] + 1):
            scene_of[n] = s["id"]
    for i, e in enumerate(events, 1):
        ln = [int(x) for x in (e.get("lines") or [0, 0])][:2] or [0, 0]
        e.update({"id": f"V{i}", "lines": ln, "scene": scene_of.get(ln[0], 0), "who": list(e.get("who") or [])})
    for i, r in enumerate(reveals, 1):
        r["id"] = f"R{i}"
    g = _global(ctx, scenes, events, reveals)
    days = {int(x["scene"]): x.get("day") for x in g.get("days") or [] if str(x.get("scene", "")).isdigit() or isinstance(x.get("scene"), int)}
    for s in scenes:
        s["day"] = days.get(s["id"]) if s["timeline"] == "now" else None
    ev_ids = {e["id"] for e in events}
    causal = [c for c in g.get("causal") or [] if c.get("from") in ev_ids and c.get("to") in ev_ids and c["from"] != c["to"]]
    linked = {c["from"] for c in causal} | {c["to"] for c in causal}
    orphans = [e["id"] for e in events if e.get("timeline", "now") == "now" and e["id"] not in linked]
    acts = _acts(scenes, g.get("acts") or [], M.get("acts") or [0.25, 0.5, 0.75])
    rev_by = {r["id"]: r for r in reveals}
    secrets = []
    for i, k in enumerate(g.get("secrets") or [], 1):
        rs = [rev_by[x] for x in k.get("reveal_ids") or [] if x in rev_by]
        if not rs:
            continue
        known = []
        for r in sorted(rs, key=lambda r: int(r.get("line") or 0)):
            for w in r.get("who_learns") or []:
                if w not in [x["who"] for x in known]:
                    known.append({"who": w, "line": int(r.get("line") or 0)})
        lis = [int(r.get("line") or 0) for r in rs if r.get("listener_learns")]
        secrets.append({"id": f"K{i}", "fact": k.get("fact") or rs[0].get("fact"), "known": known,
                        "listener_learns_line": min(lis) if lis else None, "reveals": [r["id"] for r in rs]})
    problems = []
    for m in money:     # số tiền phải khớp chữ nguyên văn
        v = zh_amount(str(m.get("zh") or ""))
        m["cny_parsed"] = v
        if v is not None and m.get("cny") and abs(v - int(m["cny"])) > 0.01 * v:
            problems.append({"kind": "tiền", "line": m.get("line"), "msg": f"LLM ghi {m.get('cny')} nhưng chữ nguồn '{m.get('zh')}' = {v}"})
            m["cny"] = v
        if not m.get("cny") and v:
            m["cny"] = v
    for b in evidence:
        if not b.get("created_by"):
            problems.append({"kind": "bằng_chứng", "line": b.get("line"), "msg": f"bằng chứng '{b.get('evidence')}' không rõ ai tạo"})
    problems += _item_chain(items)
    peak = g.get("peak") or {}
    smap = {"scenes": scenes, "acts": acts, "events": events, "causal": causal, "orphans": orphans, "evidence": evidence,
            "money": money, "items": items, "time_marks": marks, "secrets": secrets, "reveals": reveals,
            "contradictions": contra, "problems": problems,
            "peak": {"scene": int(peak.get("scene") or 0), "why": peak.get("why") or ""}, "n_sentences": len(sents)}
    ctx.write("source_map.json", smap)
    log(f"  → {len(scenes)} cảnh, {len(acts)} hồi, {len(events)} sự kiện ({len(orphans)} mồ côi), {len(money)} số tiền, "
        f"{len(secrets)} bí mật, {len(problems)} vấn đề")
    return smap


def _global(ctx: Ctx, scenes, events, reveals) -> dict:
    sc = "\n".join(f"{s['id']} · {s['from']}–{s['to']} · {s['time']} · {s['timeline']} · {s['summary']}" for s in scenes)
    ev = "\n".join(f"{e['id']} · cảnh {e['scene']} · {e.get('timeline', 'now')} · {e.get('what', '')}" for e in events)
    rv = "\n".join(f"{r['id']} · câu {r.get('line')} · {', '.join(r.get('who_learns') or [])} · {r.get('fact', '')}" for r in reveals)

    def val(d):
        assert isinstance(d.get("days"), list) and isinstance(d.get("causal"), list), "thiếu days/causal"
        assert isinstance(d.get("acts"), list) and d["acts"], "thiếu acts"

    return ctx.llm(tpl("adapt_map_global", SCENES=sc, EVENTS=ev, REVEALS=rv or "(không có)"), role="check",
                   step="G0.map_global", as_json=True, validate=val)


def _acts(scenes: list[dict], proposed: list[dict], marks: list[float]) -> list[dict]:
    """Hồi: dùng ranh giới LLM đề xuất (bám cảnh có thật); hỏng thì cắt ở cảnh gần mốc % nhất. Mỗi hồi có pct theo câu."""
    total = scenes[-1]["to"]
    ids = [s["id"] for s in scenes]
    ends = sorted({int(a.get("to_scene") or 0) for a in proposed if int(a.get("to_scene") or 0) in ids})
    if len(ends) < 2:
        ends = []
        for m in marks:
            tgt = m * total
            best = min(scenes, key=lambda s: abs(s["to"] - tgt))
            ends.append(best["id"])
        ends = sorted(set(ends))
    if not ends or ends[-1] != ids[-1]:
        ends.append(ids[-1])
    titles = {int(a.get("to_scene") or 0): a.get("title") or "" for a in proposed}
    out, start = [], ids[0]
    by = {s["id"]: s for s in scenes}
    for i, e in enumerate(ends, 1):
        out.append({"id": i, "from_scene": start, "to_scene": e, "title": titles.get(e, ""),
                    "pct": [round(100 * (by[start]["from"] - 1) / total, 1), round(100 * by[e]["to"] / total, 1)]})
        start = e + 1
    return out


def _item_chain(items: list[dict]) -> list[dict]:
    """Đồ vật chuyển tay: 'đưa' từ X thì X phải đang giữ (theo các dòng trước) — lệch = mâu thuẫn CÓ SẴN trong nguồn (ghi lại)."""
    hold: dict[str, str] = {}
    out = []
    for it in sorted(items, key=lambda x: int(x.get("line") or 0)):
        name, op = str(it.get("item") or ""), it.get("op")
        fr, to = it.get("from") or "", it.get("to") or ""
        if op in ("đưa", "bán", "nhận") and fr and name in hold and hold[name] != fr:
            out.append({"kind": "đồ_vật", "line": it.get("line"), "msg": f"'{name}' đưa từ {fr} nhưng trước đó {hold[name]} đang giữ"})
        if op in ("có", "nhận", "đưa", "bán") and to:
            hold[name] = to
        elif op == "có" and fr:
            hold[name] = fr
        elif op in ("mất", "hủy"):
            hold.pop(name, None)
    return out


def scope_end(smap: dict, scope) -> int:
    """Câu nguồn cuối cùng trong phạm vi: None = cả truyện; số 0..1 = tới mốc % (bám cuối cảnh); 'epK' = theo tập."""
    total = smap["scenes"][-1]["to"]
    if scope is None:
        return total
    if isinstance(scope, (int, float)):
        tgt = float(scope) * total
        cands = [s for s in smap["scenes"] if s["to"] >= tgt]
        return (cands[0] if cands else smap["scenes"][-1])["to"]
    return total
