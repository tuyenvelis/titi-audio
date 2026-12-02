"""Mục 2 — LÀM SẠCH NGUỒN: source_clean.jsonl + aliases.json.

Nguồn là bản gỡ băng (phụ đề AI Bilibili / Whisper): không dấu câu, không người nói, lẫn đồng âm.
RÚT NGẮN (chủ kênh 02/12/2026): CODE lọc trước (`clean.prefilter`: mốc thời gian, lời rao, dòng trùng, câu râu ria ngoài truyện
theo từ khóa); model rẻ KHÔNG chép lại chữ — từng khúc ~2.400 ký tự (song song, cache theo băm khúc) chỉ trả JSON số dòng: câu
= dải dòng gốc (+ "at" khi một dòng chứa hai câu) + dẫn/thoại + người nói/nghe + chỗ sửa đã khai; dòng bỏ (ngoài truyện) + lý do;
ranh giới cảnh. CODE ghép chữ câu từ dòng gốc, áp chỗ sửa, kiểm mọi dòng được dùng hoặc bỏ đúng một lần, đúng thứ tự. Tên: gom biến thể thành thực thể TRƯỚC, trên toàn văn (một lượt model "entities"); code kiểm mỗi biến thể thuộc đúng một thực thể,
câu trích căn cứ có thật. Chỗ không chắc → cờ "cần xác nhận" (không đoán).
"""
from __future__ import annotations

import re
import json


from ..util import TitiError, log, nfc, read_json, read_text
from .common import HAN, ZH_PUNCT, Ctx, acfg, text_sha, tpl


def raw_lines(ctx: Ctx) -> list[str]:
    """Dòng gốc: ưu tiên source_subtitles.json (segments) — đúng nhịp gỡ băng; không có thì source.txt."""
    st = ctx.st
    sub = read_json(st.p("source_subtitles.json"), default={}) or {}
    segs = sub.get("segments") if isinstance(sub, dict) else None
    if segs:
        return [nfc(str(s.get("text") or "")).strip() for s in segs if str(s.get("text") or "").strip()]
    if st.p("source_asr.json").exists():
        return [nfc(str(s.get("text") or "")).strip() for s in read_json(st.p("source_asr.json")) if str(s.get("text") or "").strip()]
    return [x.strip() for x in read_text(st.p("source.txt")).splitlines() if x.strip()]


def chunks(lines: list[str], size: int) -> list[tuple[int, int]]:
    """[(đầu, cuối)] chỉ số 1-based, mỗi khúc ~size ký tự, cắt ở ranh giới dòng."""
    out, a, n = [], 1, 0
    for i, s in enumerate(lines, 1):
        n += len(s)
        if n >= size:
            out.append((a, i))
            a, n = i + 1, 0
    if a <= len(lines):
        out.append((a, len(lines)))
    return out


def _norm(s: str) -> str:
    return ZH_PUNCT.sub("", nfc(s))


def prefilter(lines: list[str], C: dict | None = None) -> tuple[list[str], dict[int, str]]:
    """CODE lọc trước khi gọi model. → (dòng đã gỡ mốc thời gian ở đầu dòng, {số dòng 1-based: lý do bỏ}).
    Bỏ: dòng chỉ có mốc thời gian / số; lời rao (`prefilter.promo`, dòng ngắn ≤ promo_max_chars); câu râu ria ngoài truyện
    (`prefilter.off_story`, có cụm đó là bỏ); dòng trùng nguyên văn dòng giữ ngay trước."""
    P = (C or acfg()["clean"]).get("prefilter") or {}
    ts = re.compile(r"^\s*(\[?\d{1,2}:\d{2}(?::\d{2})?(?:[.,]\d+)?\]?\s*(-->\s*\d{1,2}:\d{2}(?::\d{2})?(?:[.,]\d+)?)?\s*)+")
    promo, off = [nfc(x) for x in P.get("promo") or []], [nfc(x) for x in P.get("off_story") or []]
    pmax = int(P.get("promo_max_chars", 30))
    out, drop, last = [], {}, None
    for n, l in enumerate(lines, 1):
        t = ts.sub("", l).strip()
        out.append(t)
        k = _norm(t)
        if not HAN.search(k):
            drop[n] = "mốc thời gian / không có chữ"
        elif any(w in k for w in off):
            drop[n] = "ngoài truyện (" + next(w for w in off if w in k) + ")"
        elif len(k) <= pmax and any(w in k for w in promo):
            drop[n] = "lời rao (" + next(w for w in promo if w in k) + ")"
        elif last is not None and k == last and len(k) >= 4:
            drop[n] = "dòng trùng dòng trước"
        if n not in drop:
            last = k
    return out, drop


def build_sentences(data: dict, lines: list[str], a: int, b: int, skip: set[int] | None = None) -> dict:
    """Code ghép câu từ số dòng model trả + kiểm. → {ok, problems, sentences: [{raw, zh, kind, …}], drop: {n: why}}.
    Kiểm: mọi dòng a..b không thuộc `skip` (code đã lọc) nằm trong đúng một câu hoặc trong "drop"; câu đúng thứ tự; "at" có thật
    trong dòng. Chỗ sửa (`fixes`) không có nguyên văn trong câu → bỏ chỗ sửa đó + cờ (không đoán)."""
    skip = skip or set()
    items = data.get("sentences")
    assert isinstance(items, list) and items, "thiếu sentences"
    probs: list[str] = []
    drop = {}
    for d in data.get("drop") or []:
        try:
            n = int(d.get("line") if isinstance(d, dict) else d)
        except (TypeError, ValueError):
            continue
        if a <= n <= b and n not in skip:
            drop[n] = str((d.get("why") if isinstance(d, dict) else "") or "ngoài truyện")[:80]
    spans, prev = [], (a - 1, 0, a - 1)
    for it in items:
        r = it.get("raw")
        assert isinstance(r, list) and len(r) == 2, f"raw phải [đầu, cuối]: {r}"
        x, y = int(r[0]), int(r[1])
        at = nfc(str(it.get("at") or "")).strip()
        off = 0
        if at:
            off = lines[x - 1].find(at) if 1 <= x <= len(lines) else -1
            if off < 0:
                probs.append(f"\"at\" «{at}» không có trong dòng {x}")
                off = 0
        # câu sau bắt đầu SAU dòng cuối câu trước, hoặc giữa chính dòng đó (có "at", sau điểm bắt đầu câu trước)
        ok_order = x > prev[2] or (x == prev[2] and off > 0 and (x, off) > prev[:2])
        if x < a or y > b or y < x or not ok_order:
            probs.append(f"raw {r} sai thứ tự / chồng câu trước / ngoài khúc {a}–{b}")
        prev = (x, off, y)
        spans.append((x, y, off, it))
    covered: dict[int, int] = {}
    for x, y, off, _ in spans:
        for n in range(x, y + 1):
            covered[n] = covered.get(n, 0) + 1
    miss = [n for n in range(a, b + 1) if n not in skip and n not in drop and n not in covered]
    if miss:
        probs.append(f"bỏ sót dòng gốc {miss[:10]} (không thuộc câu nào, không nằm trong drop)")
    both = [n for n in drop if n in covered]
    if both:
        probs.append(f"dòng {both[:10]} vừa trong câu vừa trong drop")
    out = []
    for k, (x, y, off, it) in enumerate(spans):
        nxt = spans[k + 1] if k + 1 < len(spans) else None
        parts = []
        for n in range(x, y + 1):
            if n in skip or n in drop or not 1 <= n <= len(lines):
                continue
            t = lines[n - 1]
            lo = off if n == x else 0
            hi = nxt[2] if nxt and nxt[0] == n == y and nxt[2] > lo else len(t)
            parts.append(t[lo:hi].strip())
        body = "，".join(re.sub(r"[，,。.！!？?…\s]+$", "", p_) for p_ in parts if p_)
        end = str(it.get("end") or "。")
        end = end if end in ("。", "？", "！", "…") else "。"
        flags = [str(it["flag"])] if it.get("flag") else []
        fixes = []
        for f in it.get("fixes") or []:
            fr, to = nfc(str(f.get("from") or "")), nfc(str(f.get("to") or ""))
            if fr and fr in body:
                body = body.replace(fr, to, 1)
                fixes.append({"from": fr, "to": to, "why": str(f.get("why") or "")})
            elif fr:
                flags.append(f"chỗ sửa «{fr}→{to}» không có nguyên văn trong câu — bỏ, cần xác nhận")
        if not body:
            probs.append(f"câu raw {[x, y]} rỗng")
            continue
        out.append({**{k2: it.get(k2) for k2 in ("kind", "speaker", "listener", "conf")}, "raw": [x, y], "zh": body + end,
                    "fixes": fixes, "flag": "; ".join(flags)})
    return {"ok": not probs, "problems": probs, "sentences": out, "drop": drop}


def check_chunk(data: dict, lines: list[str], a: int, b: int, skip: set[int] | None = None) -> dict:
    """Tương thích tên cũ: kiểm + ghép (build_sentences)."""
    return build_sentences(data, lines, a, b, skip)


def _ent_rows(ents: list[dict]) -> str:
    return "\n".join(f"{e['id']} · {e['canon']} · {'/'.join(e['variants'][:8])} · {e['gender']} · {e.get('role', '')}"
                     for e in ents if e["type"] != "không_phải_tên")


def _do_chunk(ctx: Ctx, lines: list[str], ab: tuple[int, int], ents: list[dict], nid: str, skip: set[int]) -> dict:
    a, b = ab
    C = acfg()["clean"]
    keep_before = [i for i in range(1, a) if i not in skip][-int(C.get("context_lines", 6)):]
    before = "\n".join(lines[i - 1] for i in keep_before)
    body = "\n".join(f"{i}\t{lines[i - 1]}" for i in range(a, b + 1) if i not in skip)
    if not body:
        return {"range": [a, b], "sentences": [], "drop": {}, "scene_starts": [], "names": []}
    prompt = tpl("adapt_clean", BEFORE=before or "(đầu truyện)", LINES=body, FIRST=str(min(i for i in range(a, b + 1) if i not in skip)),
                 LAST=str(b), ENTITIES=_ent_rows(ents), NARRATOR=nid)
    res = {}

    def val(d):
        r = build_sentences(d, lines, a, b, skip)
        res["chk"] = r
        assert r["ok"], "; ".join(r["problems"])

    d = ctx.llm(prompt, role="clean", step="G0.clean", as_json=True, validate=val, tries=2)
    if "chk" not in res:
        res["chk"] = build_sentences(d, lines, a, b, skip)
    ss = []
    for x in d.get("scene_starts") or []:
        try:
            ss.append(int(x))
        except (TypeError, ValueError):
            pass
    return {"range": [a, b], "sentences": res["chk"]["sentences"], "drop": res["chk"]["drop"], "problems": res["chk"]["problems"],
            "scene_starts": ss, "names": d.get("names") or []}


def run_clean(ctx: Ctx) -> dict:
    """→ adapt/source_clean.jsonl + adapt/aliases.json. Thực thể gom TRƯỚC trên toàn văn (một lượt), rồi làm sạch từng khúc
    với danh sách thực thể (người nói/nghe = id). Chạy lại: dùng cache LLM, không gọi lại khúc đã có."""
    import time
    lines0 = raw_lines(ctx)
    if not lines0:
        raise TitiError("Nguồn rỗng")
    C = acfg()["clean"]
    t0 = time.time()
    lines, pre = prefilter(lines0, C)
    ctx.substep("1a lọc nguồn bằng code", t0, f"bỏ {len(pre)} dòng")
    log(f"G0 · lọc code: bỏ {len(pre)}/{len(lines)} dòng (mốc thời gian, lời rao, trùng, ngoài truyện)")
    t0 = time.time()
    ents, narrator = entities_from_raw(ctx, [l for n, l in enumerate(lines, 1) if n not in pre])
    ctx.substep("1b gom thực thể", t0)
    nid = narrator["entity"]
    parts = chunks(lines, int(C.get("chunk_chars", 1200)))
    log(f"G0 · làm sạch: {len(lines)} dòng gỡ băng, {len(parts)} khúc, {len(ents)} thực thể")
    t0 = time.time()
    done = ctx.pmap(lambda ab: _do_chunk(ctx, lines, ab, ents, nid, set(pre)), parts)
    ctx.substep("1c làm sạch (model trả số dòng)", t0, f"{len(parts)} khúc")
    by_surface = {v: e["id"] for e in ents for v in e["variants"]}
    ids = {e["id"] for e in ents}
    sents, problems, starts = [], [], set()
    dropped = [{"line": n, "text": lines0[n - 1], "why": w, "by": "code"} for n, w in sorted(pre.items())]
    for ch in done:
        problems += [{"range": ch["range"], "msg": m} for m in ch.get("problems") or []]
        sents += ch["sentences"]
        starts |= set(ch.get("scene_starts") or [])
        dropped += [{"line": n, "text": lines0[n - 1], "why": w, "by": "model"} for n, w in sorted(ch["drop"].items())]
        for nm in ch.get("names") or []:      # kiểu viết lạ: gắn vào thực thể LLM chỉ ra, không thì thực thể mới + cờ
            sf = nfc(str(nm.get("surface") or "")).strip()
            if not sf or sf in by_surface:
                continue
            eid = str(nm.get("entity") or "")
            e = next((x for x in ents if x["id"] == eid), None)
            if e:
                e["variants"].append(sf)
                e["flags"].append(f"kiểu viết '{sf}' gắn thêm khi làm sạch — cần xác nhận")
            else:
                e = {"id": f"E{len(ents) + 1}", "canon": sf, "type": nm.get("type") or "người", "gender": "?", "variants": [sf],
                     "role": nm.get("hint") or "", "evidence": "", "evidence_ok": False, "conf": 0.4, "meaning": "", "count": 0,
                     "flags": ["tên chỉ thấy khi làm sạch — cần xác nhận"]}
                ents.append(e)
                ids.add(e["id"])
            by_surface[sf] = e["id"]
    min_conf = float(C.get("min_conf", 0.6))
    raw_all = "".join(lines0)
    for e in ents:
        e["count"] = sum(raw_all.count(v) for v in e["variants"])

    def resolve(x) -> str:
        x = nfc(str(x or "")).strip()
        if x in ids or x in ("", "?"):
            return x
        if x == "旁白":
            return ""
        if x in ("众人", "大家"):
            return "ALL"
        if x == "我":
            return nid
        return by_surface.get(x, "?")

    out = []
    for n, s in enumerate(sents, 1):
        flags = [str(s["flag"])] if s.get("flag") else []
        conf = float(s.get("conf") or 0)
        sp, li = resolve(s.get("speaker")), resolve(s.get("listener"))
        if s.get("kind") == "thoại" and sp in ("", "?"):
            flags.append("thoại chưa rõ người nói")
        row = {"n": n, "raw": s["raw"], "zh": nfc(s["zh"]).strip(), "kind": s.get("kind") or "dẫn", "speaker": sp,
               "listener": li, "conf": conf, "fixes": s.get("fixes") or [], "flags": flags, "low": conf < min_conf}
        if starts and (n == 1 or s["raw"][0] in starts and sents[n - 2]["raw"][0] != s["raw"][0]):
            row["scene_start"] = True          # ranh giới cảnh model trả (code áp ở split_scenes)
        out.append(row)
    ctx.p("source_clean.jsonl").write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in out) + "\n", encoding="utf-8")
    dropped.sort(key=lambda x: x["line"])
    al = {"entities": ents, "narrator": narrator, "dropped": dropped, "clean_problems": problems,
          "fixes": [{"n": x["n"], **f} for x in out for f in x["fixes"]], "raw_lines": len(lines),
          "source_sha": text_sha("\n".join(lines0))}
    ctx.write("aliases.json", al)
    log(f"  → {len(out)} câu, {len(ents)} thực thể, {sum(1 for x in out if x['low'])} câu độ tin cậy thấp, bỏ {len(dropped)} dòng "
        f"({sum(1 for x in dropped if x['by'] == 'model')} do model: ngoài truyện)")
    return al


def entities_from_raw(ctx: Ctx, lines: list[str]) -> tuple[list[dict], dict]:
    """Gom thực thể trên TOÀN VĂN gỡ băng (một lượt; model 'entities'). Code kiểm: kiểu viết có thật trong nguồn, mỗi kiểu viết
    thuộc đúng một thực thể, câu trích căn cứ đúng nguyên văn; không đạt → cờ cần xác nhận."""
    raw = " / ".join(lines)
    flat = _norm(raw)

    def val(d):
        assert isinstance(d.get("entities"), list) and d["entities"], "thiếu entities"
        seen = {}
        for e in d["entities"]:
            for v in [e.get("canon")] + list(e.get("variants") or []):
                v = nfc(str(v or "")).strip()
                if v and v in seen and seen[v] != e.get("id"):
                    raise AssertionError(f"'{v}' thuộc hai thực thể {seen[v]} và {e.get('id')}")
                if v:
                    seen[v] = e.get("id")
        assert (d.get("narrator") or {}).get("entity") in {e.get("id") for e in d["entities"]}, "narrator.entity phải là id có trong entities"

    d = ctx.llm(tpl("adapt_entities", TEXT=raw), role="entities", step="G0.entities", as_json=True, validate=val)
    min_conf = float(acfg()["clean"].get("min_conf", 0.6))
    ents = []
    for e in d["entities"]:
        variants = list(dict.fromkeys(nfc(str(v)).strip() for v in [e.get("canon"), *(e.get("variants") or [])] if v))
        real = [v for v in variants if v in raw]
        ev = str(e.get("evidence") or "")
        ent = {"id": str(e.get("id")), "canon": nfc(str(e.get("canon") or variants[0])), "type": e.get("type") or "người",
               "gender": e.get("gender") if e.get("gender") in ("nam", "nữ") else "?", "variants": real or variants,
               "role": e.get("role") or "", "evidence": ev, "evidence_ok": bool(ev) and _norm(ev) in flat,
               "conf": float(e.get("conf") or 0), "meaning": e.get("meaning") or "", "count": 0, "flags": []}
        if set(variants) - set(real):
            ent["flags"].append(f"kiểu viết không có trong nguồn (bỏ): {', '.join(sorted(set(variants) - set(real)))}")
        if ent["type"] == "người" and ent["gender"] == "?":
            ent["flags"].append("cần xác nhận giới tính")
        if ev and not ent["evidence_ok"]:
            ent["flags"].append("câu trích căn cứ không có nguyên văn trong nguồn")
        if ent["conf"] < min_conf:
            ent["flags"].append(f"gom tên độ tin cậy {ent['conf']:.2f}")
        ents.append(ent)
    nar = d["narrator"]
    ev = str(nar.get("evidence") or "")
    narrator = {"entity": str(nar["entity"]), "gender": nar.get("gender") if nar.get("gender") in ("nam", "nữ") else "?",
                "evidence": ev, "evidence_ok": bool(ev) and _norm(ev) in flat, "conf": float(nar.get("conf") or 0)}
    for e in ents:
        if e["id"] == narrator["entity"]:
            e["narrator"] = True
            if e["gender"] == "?":
                e["gender"] = narrator["gender"]
            if not narrator["evidence_ok"]:
                e["flags"].append("giới tính người kể: câu trích căn cứ không đúng nguyên văn — cần xác nhận")
    return ents, narrator


def load_clean(ctx: Ctx) -> list[dict]:
    f = ctx.p("source_clean.jsonl")
    if not f.exists():
        return []
    return [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines() if x.strip()]


# ---------------- chia cảnh (lấy từ bước làm sạch, không gọi model) ----------------
def split_scenes(sents: list[dict], S: dict | None = None) -> list[dict]:
    """Cảnh = đoạn câu đã làm sạch liền nhau. Cắt trước câu mà bước làm sạch đánh dấu `scene_start` (ranh giới model trả) — không có
    thì câu DẪN mở bằng mốc thời gian / nơi chốn (config/adapt.yaml → scenes.markers) — khi cảnh hiện tại đã đủ `min_han` ký tự Hán;
    cảnh vượt `max_han` thì cắt ở câu dẫn kế tiếp. → [{id, from, to, han}]"""
    S = S or acfg().get("scenes") or {}
    marks = [nfc(m) for m in S.get("markers") or []]
    head = int(S.get("marker_head", 12))
    lo, hi = int(S.get("min_han", 500)), int(S.get("max_han", 2500))
    out: list[dict] = []
    cur_from, n = None, 0
    use_model = any(s.get("scene_start") for s in sents[1:])
    for s in sents:
        h = len(HAN.findall(s["zh"]))
        narr = s.get("kind") != "thoại"
        mark = s.get("scene_start") if use_model else (narr and any(m in s["zh"][:head] for m in marks))
        if cur_from is not None and ((n >= lo and mark) or (narr and n >= hi)):
            out.append({"id": len(out) + 1, "from": cur_from, "to": s["n"] - 1, "han": n})
            cur_from, n = None, 0
        if cur_from is None:
            cur_from = s["n"]
        n += h
    if cur_from is not None:
        if out and n < lo // 3:            # đuôi quá ngắn: gộp vào cảnh trước
            out[-1]["to"], out[-1]["han"] = sents[-1]["n"], out[-1]["han"] + n
        else:
            out.append({"id": len(out) + 1, "from": cur_from, "to": sents[-1]["n"], "han": n})
    return out


def load_scenes(ctx: Ctx) -> list[dict]:
    """adapt/scenes.json (dựng lại khi source_clean.jsonl đổi)."""
    sents = load_clean(ctx)
    sha = text_sha(json.dumps([[s["n"], s["zh"], s.get("kind"), bool(s.get("scene_start"))] for s in sents], ensure_ascii=False)
                   + json.dumps(acfg().get("scenes") or {}))
    d = ctx.read("scenes.json")
    if d.get("sha") != sha:
        d = {"sha": sha, "scenes": split_scenes(sents)}
        ctx.write("scenes.json", d)
    return d["scenes"]
