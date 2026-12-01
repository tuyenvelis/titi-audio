"""Mục 8 — KIỂM TOÀN KỊCH BẢN (G2).

CỨNG (code): lint (tag, mã, vòng lặp, câu móc, Shorts, nhắc kênh, gia phả, xưng hô, giới thiệu, SFX); dấu vết TQ / tên lạ /
từ ngoại lai / chữ số / tiền ngoài bảng; kết khẩu hiệu; "kiếp trước" dùng sai cảnh; người không có mặt mà nói; biết bí mật sớm
(LLM rẻ trích tham chiếu trên tập đóng bí mật + nguyên văn, CODE so với mốc biết trong bản đồ nguồn); thời gian nhập nhằng và
khoảng thời gian mâu thuẫn (LLM trích, code so).
MỀM (mỗi loại một lượt, chỉ đọc, model rẻ): nhân quả, động cơ, thủ tục Việt Nam, dấu vết TQ, nghe hiểu, vòng lặp, giọng AI.
Mọi phát hiện: loại, S1–S4, trích nguyên văn (code kiểm), vị trí, chuỗi bằng chứng. Gắn mã băm script (verdict).
"""
from __future__ import annotations

import re

from ..script import parse
from ..util import nfc
from . import hard
from .common import Ctx, acfg, quote_in, tpl
from .dramatize import slogan_ending
from .ledger import ent_keys, vn_ids

SPEECH = ("[DẪN]", "[NAM", "[NỮ")
PAST = ("前世", "上一世", "上辈子", "前一世", "重生前")
PAST_VN = ("kiếp trước", "đời trước", "kiếp đó", "kiếp ấy")
PHONE = ("điện thoại", "gọi", "nhắn", "tin nhắn", "loa", "video", "màn hình", "email", "zalo", "nhóm")
# Cụm chỉ thời điểm KHÔNG tự xác định (người nghe phải đoán hôm/đêm nào) — chỉ các cụm này mới bị coi là nhập nhằng; giờ cụ thể
# ("mười một giờ ba phút") hay khoảng ("tháng nào cũng") thì không.
DEICTIC = ("đêm này", "đêm đó", "đêm ấy", "hôm đó", "hôm ấy", "bữa đó", "bữa ấy", "tối đó", "tối ấy", "sáng đó", "sáng ấy",
           "chiều đó", "chiều ấy", "ngày đó", "ngày ấy", "lúc đó", "lúc ấy", "khi đó", "hồi đó", "dạo đó", "dạo ấy")
REL_DAYS = {"hôm qua": -1, "tối qua": -1, "đêm qua": -1, "hôm kia": -2, "hôm nay": 0, "tối nay": 0, "đêm nay": 0, "sáng nay": 0,
            "chiều nay": 0, "ngày mai": 1, "sáng mai": 1, "tối mai": 1}

SOFT_RULES = {
    "nhân_quả": "Chuỗi nhân quả: nguyên nhân → điều kiện → hành động → kết quả → hệ quả. Báo: thiếu điều kiện (việc xảy ra mà "
                "không có tiền đề), kết quả phủ định nguyên nhân, hệ quả bị quên, giới hạn trước đó tự biến mất (bằng chứng đã mất "
                "lại xuất hiện), cứu nguy từ trên trời rơi xuống (người/vật chưa được gieo).",
    "động_cơ": "Động cơ và tính cách: hành động quan trọng không có động cơ; nhân vật đổi thái độ đột ngột không có cú đẩy; đồng minh "
               "im lặng vô lý; nhân vật hỏi điều chính mình đã biết; một người hai vai/chức vụ mâu thuẫn.",
    "thủ_tục_vn": "Luật và thủ tục Việt Nam: so với mục CƠ CHẾ trong bối cảnh (rule, must_not). Báo việc làm sai luật/thủ tục Việt "
                  "Nam (công ty tự phong tỏa tài khoản, phạt tiền tùy ý, bắt giữ không có cơ quan có thẩm quyền, đòi bồi thường "
                  "không qua thỏa thuận/tòa…), chức danh/cơ quan không tồn tại ở Việt Nam.",
    "dấu_vết_tq": "Dấu vết Trung Quốc: chi tiết người Việt nghe là biết truyện Trung (tiền tệ, ứng dụng, thành phố, chức danh kiểu "
                  "'X tổng', 'thiếu gia/tiểu thư nhà X', 'X gia', thành ngữ dịch word-by-word, phong tục/lễ/ẩm thực Trung, cách xưng "
                  "hô lạ tai, mùa/khí hậu không hợp miền đang kể).",
    "nghe_hiểu": "Nghe có hiểu không (người nghe chỉ NGHE, không đọc): câu thoại không rõ ai nói/nói với ai; đại từ 'anh ta/cô ta/"
                 "hắn' không rõ chỉ ai; nhảy cảnh không có câu chuyển; thuật ngữ/viết tắt không giải thích; câu quá dài, nhiều "
                 "mệnh đề lồng; số liệu dồn dập khó nhớ.",
    "vòng_lặp": "Vòng lặp mở (câu hỏi treo): mỗi [LOOP_OPEN:x] đặt một câu hỏi; câu trả lời phải nằm ngay trước [LOOP_CLOSE:x]. Báo: "
                "câu hỏi được trả lời ở chỗ khác (sớm hơn hoặc muộn hơn tag đóng), tag đóng mà câu trước nó không trả lời, câu hỏi "
                "không bao giờ được trả lời, [REHOOK] không đặt trước câu móc.",
    "giọng_ai": "Giọng AI sáo rỗng: 'không phải A mà là B' vô cớ; liệt kê ba vế; ẩn dụ khuôn mẫu ('trái tim như bị bóp nghẹt', "
                "'không khí như đông cứng', 'khóe môi cong lên', 'ánh mắt sắc lạnh'); câu cảm thán trống; lời bình kiểu thuyết "
                "trình; kết bằng khẩu hiệu/bài học. Chỉ báo khi lặp lại hoặc lộ rõ.",
}


def scene_lines(text: str) -> dict[int, list[tuple[int, str]]]:
    """[BEAT:n] → [(số dòng, dòng)] (n=0 là đoạn mở đầu)."""
    out: dict[int, list[tuple[int, str]]] = {}
    cur = None
    for i, l in enumerate(text.splitlines(), 1):
        m = re.match(r"^\[BEAT:(\d+)\]", l)
        if m:
            cur = int(m[1])
        if cur is not None:
            out.setdefault(cur, []).append((i, l))
    return out


def _local(ch: list[tuple[int, str]]) -> tuple[str, int]:
    """Đánh số dòng TƯƠNG ĐỐI trong khúc (1…) để khúc không đổi thì trúng cache dù khúc khác dài/ngắn đi; trả (thân, độ lệch)."""
    off = ch[0][0] - 1 if ch else 0
    return "\n".join(f"{n - off} · {l}" for n, l in ch), off


def chunk_by_beats(text: str, max_lines: int) -> list[list[tuple[int, str]]]:
    sl = scene_lines(text)
    chunks, cur = [], []
    for sid in sl:
        blk = sl[sid]
        if cur and len(cur) + len(blk) > max_lines:
            chunks.append(cur)
            cur = []
        cur += blk
    if cur:
        chunks.append(cur)
    return chunks


def context_text(loc: dict) -> str:
    L = [f"Người kể: {loc['narrator'].get('key')} ({loc['narrator']['gender']}), vùng {loc['region']}, {loc['setting_city']}."]
    L.append("Nhân vật: " + "; ".join(f"{p['key']}={p['name']} ({p['gender']}, {p['age']}, {p['role_vn']})" for p in loc["persons"]))
    L.append("Xưng hô: " + "; ".join(f"{a['a']} gọi {a['b']} '{a['a_goi_b']}' xưng '{a['a_xung']}'" for a in loc["address"]))
    L.append("Tiền: " + "; ".join(f"{m['words']} ({', '.join(m['what'][:1])})" for m in loc["money"]))
    for m in loc["mechanisms"]:
        L.append(f"CƠ CHẾ {m['key']}: {m.get('rule') or m.get('new_mechanism') or ''} KHÔNG: {'; '.join(m.get('must_not') or [])}")
    return "\n".join(L)


def soft_checks(ctx: Ctx, text: str, loc: dict) -> list[dict]:
    G = acfg()["g2"]
    chunks = chunk_by_beats(text, int(G.get("chunk_lines", 260)))
    ctxt = context_text(loc)
    jobs = [(c, i, ch) for c in G.get("soft_checks") or [] for i, ch in enumerate(chunks)]

    def one(job):
        c, i, ch = job
        body, off = _local(ch)
        d = ctx.llm(tpl("adapt_g2_soft", CHECK=c, RULES=SOFT_RULES.get(c, c), CONTEXT=ctxt, SCRIPT=body), role="check",
                    step=f"G2.soft {c}", as_json=True,
                    validate=lambda d: isinstance(d.get("findings"), list) or (_ for _ in ()).throw(AssertionError("thiếu findings")))
        plain = "\n".join(l for _, l in ch)
        out = []
        for f in d.get("findings") or []:
            sev = f.get("severity") if f.get("severity") in ("S1", "S2", "S3", "S4") else "S3"
            q = str(f.get("quote") or "")
            ok = quote_in(q, plain)
            out.append({"check": c, "severity": sev if ok else "S4", "msg": (f.get("contradiction") or "") + ("" if ok else
                        " (trích không đúng nguyên văn — không tính)"), "line": off + int(f.get("line") or 0) if f.get("line") else 0, "quote": q,
                        "chain": {k: f.get(k) for k in ("premise", "event", "contradiction", "question")}, "fix": f.get("fix") or ""})
        return out

    res = ctx.pmap(one, jobs)
    return [x for r in res for x in r]


def presence(text: str, loc: dict, smap: dict, sents: list[dict]) -> list[dict]:
    keys = ent_keys(loc)
    out = []
    by_scene = {s["id"]: s for s in smap["scenes"]}
    for sid, ls in scene_lines(text).items():
        if sid == 0 or sid not in by_scene:
            continue
        sc = by_scene[sid]
        allowed = {keys.get(x) for x in sc.get("present") or []}
        allowed |= {keys.get(s["speaker"]) for s in sents if sc["from"] <= s["n"] <= sc["to"] and s.get("speaker")}
        allowed |= {keys.get(s["listener"]) for s in sents if sc["from"] <= s["n"] <= sc["to"] and s.get("listener")}
        allowed.discard(None)
        blk = "\n".join(l for _, l in ls).lower()
        remote = (any(re.search(rf"(?<!\w){re.escape(w)}(?!\w)", blk) for w in PHONE if w != "gọi")
                  or bool(re.search(r"(?<!\w)gọi (điện|cho|lại|tới|đến)(?!\w)", blk)))
        for n, l in ls:
            e = parse(l).events[:1]
            if e and e[0].is_speech and e[0].speaker != "DẪN" and e[0].key not in allowed:
                out.append({"check": "có_mặt", "severity": "S3" if remote else "S2",
                            "msg": f"'{e[0].key}' lên tiếng ở cảnh {sid} mà nguồn không cho người này có mặt/nói trong cảnh"
                                   + (" (cảnh có điện thoại/tin nhắn — xem lại)" if remote else ""), "line": n, "quote": l[:80]})
    return out


def past_life(text: str, smap: dict, sents: list[dict]) -> list[dict]:
    out = []
    by_scene = {s["id"]: s for s in smap["scenes"]}
    for sid, ls in scene_lines(text).items():
        if sid == 0 or sid not in by_scene:
            continue
        sc = by_scene[sid]
        src = "".join(s["zh"] for s in sents if sc["from"] <= s["n"] <= sc["to"])
        src_past = any(w in src for w in PAST) or sc.get("timeline") == "past_life"
        for n, l in ls:
            low = nfc(l).lower()
            if any(w in low for w in PAST_VN) and not src_past:
                out.append({"check": "mốc_thời_gian", "severity": "S2", "msg": f"\"kiếp trước\" ở cảnh {sid} nhưng cảnh nguồn không nói "
                            "chuyện kiếp trước (chuyện trước mốc tái sinh là chuyện đời này)", "line": n, "quote": l[:80]})
    return out


def knowledge(ctx: Ctx, text: str, loc: dict, smap: dict) -> list[dict]:
    """Biết bí mật sớm: LLM trích (ai, bí mật trong danh mục, nguyên văn); CODE so cảnh của câu với cảnh người đó biết trong nguồn."""
    keys = ent_keys(loc)
    secrets = smap.get("secrets") or []
    if not secrets:
        return []
    scene_of = {n: s["id"] for s in smap["scenes"] for n in range(s["from"], s["to"] + 1)}
    known_at: dict[tuple[str, str], int] = {}
    for k in secrets:
        for w in k.get("known") or []:
            kk = keys.get(w.get("who"), w.get("who"))
            known_at[(kk, k["id"])] = scene_of.get(int(w.get("line") or 0), 10 ** 6)
    cat = "\n".join(f"{k['id']} · {vn_ids(k['fact'], keys)}" for k in secrets)
    people = ", ".join(p["key"] for p in loc["persons"])
    out = []
    for ch in chunk_by_beats(text, int(acfg()["g2"].get("chunk_lines", 260))):
        body, off = _local(ch)
        d = ctx.llm(tpl("adapt_g2_knows", SECRETS=cat, PEOPLE=people, SCRIPT=body), role="check", step="G2.knows", as_json=True,
                    validate=lambda d: isinstance(d.get("knows"), list) or (_ for _ in ()).throw(AssertionError("thiếu knows")))
        line_scene = {}
        cur = None
        for n, l in ch:
            m = re.match(r"^\[BEAT:(\d+)\]", l)
            if m:
                cur = int(m[1])
            line_scene[n] = cur
        plain = "\n".join(l for _, l in ch)
        for r in d.get("knows") or []:
            who, sid, q = r.get("who"), r.get("secret"), str(r.get("quote") or "")
            if not quote_in(q, plain) or sid not in {k["id"] for k in secrets}:
                continue
            n = off + int(r.get("line") or 0)
            sc = line_scene.get(n)
            if not sc:      # đoạn mở đầu (BEAT:0) kể trước — không tính
                continue
            ka = known_at.get((who, sid))
            if ka is None:
                out.append({"check": "biết_sớm", "severity": "S3", "msg": f"'{who}' tỏ ra biết {sid} mà bản đồ nguồn không ghi người này biết (bản đồ có thể thiếu — ghi chú)",
                            "line": n, "quote": q})
            elif sc < ka:
                out.append({"check": "biết_sớm", "severity": "S1", "msg": f"'{who}' tỏ ra biết {sid} ở cảnh {sc}, nguồn: mới biết ở cảnh {ka}",
                            "line": n, "quote": q})
    return out


def times(ctx: Ctx, text: str, loc: dict) -> list[dict]:
    """Thời gian: cụm nhập nhằng ("đêm này/đêm đó" không rõ hôm nào) → S2; cụm tương đối mà số ngày LLM quy về trái nghĩa cụm → S3;
    cùng chủ đề khoảng thời gian mà số khác nhau (ba năm / năm năm) → S2."""
    people = ", ".join(p["key"] for p in loc["persons"])
    topics: dict[str, list[tuple[str, int, str]]] = {}
    out = []
    for ch in chunk_by_beats(text, int(acfg()["g2"].get("chunk_lines", 260))):
        body, off = _local(ch)
        d = ctx.llm(tpl("adapt_g2_times", PEOPLE=people, TOPICS=", ".join(topics) or "(chưa có)", SCRIPT=body), role="check",
                    step="G2.times", as_json=True,
                    validate=lambda d: isinstance(d.get("times"), list) or (_ for _ in ()).throw(AssertionError("thiếu times")))
        plain = "\n".join(l for _, l in ch)
        for r in d.get("times") or []:
            q, ph = str(r.get("quote") or ""), nfc(str(r.get("phrase") or "")).lower()
            if not quote_in(q, plain):
                continue
            n = off + int(r.get("line") or 0)
            if r.get("ambiguous") and any(re.search(rf"(?<!\w){d}(?!\w)", ph) for d in DEICTIC):
                out.append({"check": "thời_gian", "severity": "S2", "msg": f"\"{ph}\" nhập nhằng — người nghe không biết chỉ hôm/đêm nào "
                            f"({r.get('refers_to')})", "line": n, "quote": q})
            if ph in REL_DAYS and r.get("offset_days") is not None and int(r["offset_days"]) != REL_DAYS[ph]:
                out.append({"check": "thời_gian", "severity": "S3", "msg": f"\"{ph}\" nhưng việc được nói tới ({r.get('refers_to')}) "
                            f"cách {r['offset_days']} ngày", "line": n, "quote": q})
            tp, du = str(r.get("topic") or "").strip(), str(r.get("duration") or "").strip()
            if tp and du:
                topics.setdefault(tp, []).append((du, n, q))
    for tp, xs in topics.items():
        vals = {d for d, _, _ in xs}
        if len(vals) > 1:
            out.append({"check": "thời_gian", "severity": "S2", "msg": f"khoảng thời gian mâu thuẫn cho \"{tp}\": {', '.join(sorted(vals))}",
                        "line": xs[-1][1], "quote": xs[-1][2]})
    return out


def run_checks(ctx: Ctx, text: str, loc: dict, smap: dict, sents: list[dict], bible: dict, partial: bool, soft: bool = True) -> dict:
    F = []
    rep = hard.lint_issues(ctx.cfg, text, bible, None, None, index=None if ctx.st.practice else ctx.st.index)
    for f in rep:
        if partial and ("L0 mở mà không đóng" in f["msg"] or f["check"] in ("lint:kết",)):
            f["severity"] = "S4"
        F.append(f)
    lines = [(i, l) for i, l in enumerate(text.splitlines(), 1) if l.startswith(SPEECH)]
    F += hard.han_traces(lines) + hard.cn_traces(lines) + hard.strange_names(lines, loc) + hard.latin_readings(lines, loc)
    F += hard.digits(lines) + hard.money_in_table(lines, loc)
    if not partial:
        F += slogan_ending(text)
    F += past_life(text, smap, sents) + presence(text, loc, smap, sents)
    F += knowledge(ctx, text, loc, smap) + times(ctx, text, loc)
    if soft:
        F += soft_checks(ctx, text, loc)
    return {"failures": F}


def scene_of_line(text: str, n: int) -> int | None:
    cur = None
    for i, l in enumerate(text.splitlines(), 1):
        m = re.match(r"^\[BEAT:(\d+)\]", l)
        if m:
            cur = int(m[1])
        if i >= n:
            return cur
    return cur
