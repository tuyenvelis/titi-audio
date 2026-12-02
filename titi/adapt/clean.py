"""Mục 2 — LÀM SẠCH NGUỒN: source_clean.jsonl + aliases.json.

Nguồn là bản gỡ băng (phụ đề AI Bilibili / Whisper): không dấu câu, không người nói, lẫn đồng âm. LLM rẻ dựng câu từng khúc
~2.400 ký tự (song song, cache theo băm khúc); CODE kiểm: mọi dòng gốc được dùng đúng thứ tự, chữ dựng lại = chữ gốc trừ các
chỗ sửa đã khai (`fixes`). Tên: gom biến thể thành thực thể TRƯỚC, trên toàn văn (một lượt model "entities"); code kiểm mỗi biến thể thuộc đúng một thực thể,
câu trích căn cứ có thật. Chỗ không chắc → cờ "cần xác nhận" (không đoán).
"""
from __future__ import annotations

import difflib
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


def _numbers(s: str) -> list[str]:
    return re.findall(r"[0-9]+|[零一二两三四五六七八九十百千万亿]+", s)


def check_chunk(data: dict, lines: list[str], a: int, b: int) -> dict:
    """Code quyết: phủ đủ dòng a..b theo thứ tự; chữ dựng lại khớp chữ gốc trừ chỗ sửa đã khai. → {ok, problems, undeclared}"""
    sents = data.get("sentences")
    assert isinstance(sents, list) and sents, "thiếu sentences"
    probs, prev = [], a
    covered = set()
    for s in sents:
        r = s.get("raw")
        assert isinstance(r, list) and len(r) == 2, f"raw phải [đầu, cuối]: {r}"
        x, y = int(r[0]), int(r[1])
        if x < prev or y < x or x < a or y > b:
            probs.append(f"raw {r} sai thứ tự/ngoài khúc {a}–{b}")
        prev = x
        covered.update(range(x, y + 1))
        assert str(s.get("zh") or "").strip(), f"câu raw {r} rỗng"
    miss = [i for i in range(a, b + 1) if i not in covered]
    if miss:
        probs.append(f"bỏ sót dòng gốc {miss[:10]}")
    R = _norm("".join(lines[a - 1:b]))
    for s in sents:
        for f in s.get("fixes") or []:
            fr, to = _norm(str(f.get("from") or "")), _norm(str(f.get("to") or ""))
            if fr and fr in R:
                R = R.replace(fr, to, 1)
    Z = _norm("".join(str(s.get("zh") or "") for s in sents))
    undeclared = []
    if R != Z:
        sm = difflib.SequenceMatcher(None, R, Z, autojunk=False)
        bad = 0
        for op, i1, i2, j1, j2 in sm.get_opcodes():
            if op != "equal":
                bad += max(i2 - i1, j2 - j1)
                undeclared.append({"op": op, "raw": R[max(0, i1 - 4):i2 + 4], "zh": Z[max(0, j1 - 4):j2 + 4]})
        if bad > max(3, 0.02 * len(R)):
            probs.append(f"chữ dựng lại lệch chữ gốc {bad} ký tự (không khai trong fixes) — chỉ thêm dấu câu, sửa chữ phải khai")
        num = re.compile(r"[0-9零一二两三四五六七八九十百千万亿]")
        for u in undeclared:        # đổi con số (tiền, giờ, tuổi) mà không khai = lỗi, dù chỉ một chữ
            if num.search(u["raw"][4:-4] if len(u["raw"]) > 8 else u["raw"]) or num.search(u["zh"][4:-4] if len(u["zh"]) > 8 else u["zh"]):
                if u["op"] != "equal" and _numbers(u["raw"]) != _numbers(u["zh"]):
                    probs.append(f"đổi con số không khai: '{u['raw']}' → '{u['zh']}'")
                    break
    return {"ok": not probs, "problems": probs, "undeclared": undeclared}


def _ent_rows(ents: list[dict]) -> str:
    return "\n".join(f"{e['id']} · {e['canon']} · {'/'.join(e['variants'][:8])} · {e['gender']} · {e.get('role', '')}"
                     for e in ents if e["type"] != "không_phải_tên")


def _do_chunk(ctx: Ctx, lines: list[str], ab: tuple[int, int], ents: list[dict], nid: str) -> dict:
    a, b = ab
    C = acfg()["clean"]
    before = "\n".join(lines[max(0, a - 1 - int(C.get("context_lines", 6))):a - 1])
    body = "\n".join(f"{i}\t{lines[i - 1]}" for i in range(a, b + 1))
    prompt = tpl("adapt_clean", BEFORE=before or "(đầu truyện)", LINES=body, FIRST=str(a), LAST=str(b), ENTITIES=_ent_rows(ents),
                 NARRATOR=nid)
    res = {}

    def val(d):
        r = check_chunk(d, lines, a, b)
        res["chk"] = r
        assert r["ok"], "; ".join(r["problems"])

    d = ctx.llm(prompt, role="clean", step="G0.clean", as_json=True, validate=val, tries=2)
    if "chk" not in res:
        res["chk"] = check_chunk(d, lines, a, b)
    return {"range": [a, b], "data": d, "undeclared": res["chk"].get("undeclared", [])}


def run_clean(ctx: Ctx) -> dict:
    """→ adapt/source_clean.jsonl + adapt/aliases.json. Thực thể gom TRƯỚC trên toàn văn (một lượt), rồi làm sạch từng khúc
    với danh sách thực thể (người nói/nghe = id). Chạy lại: dùng cache LLM, không gọi lại khúc đã có."""
    lines = raw_lines(ctx)
    if not lines:
        raise TitiError("Nguồn rỗng")
    C = acfg()["clean"]
    ents, narrator = entities_from_raw(ctx, lines)
    nid = narrator["entity"]
    parts = chunks(lines, int(C.get("chunk_chars", 1200)))
    log(f"G0 · làm sạch: {len(lines)} dòng gỡ băng, {len(parts)} khúc, {len(ents)} thực thể")
    done = ctx.pmap(lambda ab: _do_chunk(ctx, lines, ab, ents, nid), parts)
    by_surface = {v: e["id"] for e in ents for v in e["variants"]}
    ids = {e["id"] for e in ents}
    sents, undeclared = [], []
    for ch in done:
        undeclared += [{**u, "range": ch["range"]} for u in ch["undeclared"]]
        sents += ch["data"]["sentences"]
        for nm in ch["data"].get("names") or []:      # kiểu viết lạ: gắn vào thực thể LLM chỉ ra, không thì thực thể mới + cờ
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
    raw_all = "".join(lines)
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
        out.append({"n": n, "raw": s["raw"], "zh": nfc(s["zh"]).strip(), "kind": s.get("kind") or "dẫn", "speaker": sp,
                    "listener": li, "conf": conf, "fixes": s.get("fixes") or [], "flags": flags, "low": conf < min_conf})
    ctx.p("source_clean.jsonl").write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in out) + "\n", encoding="utf-8")
    al = {"entities": ents, "narrator": narrator, "undeclared_edits": undeclared,
          "fixes": [{"n": x["n"], **f} for x in out for f in x["fixes"]], "raw_lines": len(lines),
          "source_sha": text_sha("\n".join(lines))}
    ctx.write("aliases.json", al)
    log(f"  → {len(out)} câu, {len(ents)} thực thể, {sum(1 for x in out if x['low'])} câu độ tin cậy thấp")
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
    """Cảnh = đoạn câu đã làm sạch liền nhau. Cắt trước câu DẪN mở bằng mốc thời gian / nơi chốn (config/adapt.yaml → scenes.markers)
    khi cảnh hiện tại đã đủ `min_han` ký tự Hán; cảnh vượt `max_han` thì cắt ở câu dẫn kế tiếp. → [{id, from, to, han}]"""
    S = S or acfg().get("scenes") or {}
    marks = [nfc(m) for m in S.get("markers") or []]
    head = int(S.get("marker_head", 12))
    lo, hi = int(S.get("min_han", 500)), int(S.get("max_han", 2500))
    out: list[dict] = []
    cur_from, n = None, 0
    for s in sents:
        h = len(HAN.findall(s["zh"]))
        narr = s.get("kind") != "thoại"
        if cur_from is not None and narr and ((n >= lo and any(m in s["zh"][:head] for m in marks)) or n >= hi):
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
    sha = text_sha(json.dumps([[s["n"], s["zh"], s.get("kind")] for s in sents], ensure_ascii=False) + json.dumps(acfg().get("scenes") or {}))
    d = ctx.read("scenes.json")
    if d.get("sha") != sha:
        d = {"sha": sha, "scenes": split_scenes(sents)}
        ctx.write("scenes.json", d)
    return d["scenes"]
