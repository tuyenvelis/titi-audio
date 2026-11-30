"""Mục 7 — NÂNG KỊCH TÍNH (script.txt), chạy trên bản đã trung thành, theo từng hồi.

ĐƯỢC: mở đầu bằng khoảnh khắc căng nhất (trích từ chính truyện) rồi quay lại; câu móc, vòng lặp mở, câu treo; gọt lặp lời; thoại
sắc; phản ứng/hành động nhỏ; [SFX]/[NGẮT]/[NL]. CẤM: đổi/thêm sự kiện, bằng chứng, nhân vật, con số, thứ tự nhân quả; kết khẩu hiệu.
Kiểm (code): cảnh giữ nguyên thứ tự, không thêm người nói, tiền giữ nguyên, câu mở đầu giống câu bản trung thành, tỉ lệ độ dài;
QUYẾT TOÁN lại — sổ sau khi nâng phải TRÙNG sổ trước khi nâng. Chấm cặp (model khác, chỉ đọc): không hay hơn rõ rệt → giữ bản
trung thành của hồi đó.
"""
from __future__ import annotations

import difflib
import re

from ..lint import estimate_times, sfx_allowed
from ..script import beat_blocks, parse
from ..textnorm import read_int, syllables
from ..util import log, nfc, write_text
from . import hard
from .common import Ctx, acfg, quote_in, tpl
from .ledger import settle

SPEECH = ("[DẪN]", "[NAM", "[NỮ")


def _speech_text(l: str) -> str:
    return re.sub(r"^\[[^\]]*\]\s*", "", l).strip()


def blocks_by_scene(text: str) -> dict[int, str]:
    out: dict[int, str] = {}
    for n, body in beat_blocks(text):
        if n is None:
            continue
        out[n] = (out.get(n, "") + "\n" + body).strip() if n in out else body.strip()
    return out


def _syl(text: str) -> int:
    return sum(syllables(_speech_text(l)) for l in text.splitlines() if l.startswith(SPEECH))


def check_act(ctx: Ctx, loc: dict, bible: dict, faithful: str, dram: str, scenes: list[int], cold: bool, last: bool,
              full_faithful: str) -> list[dict]:
    """Kiểm cứng bản nâng của một hồi so với bản trung thành của hồi đó."""
    F = []
    sc = parse(dram)
    for e in sc.errors:
        F.append({"check": "lint:cú_pháp", "severity": "chặn", "msg": f"{e.message}: {e.line[:60]}", "line": e.lineno})
    beats = [int(x) for x in re.findall(r"^\[BEAT:(\d+)\]", dram, re.M)]
    want = ([0] if cold else []) + scenes
    if beats != want:
        F.append({"check": "cảnh", "severity": "chặn", "msg": f"thứ tự cảnh [BEAT] {beats} ≠ bản trung thành {want}", "line": 0})
    fb = blocks_by_scene(dram)
    body = "\n".join(v for k, v in fb.items() if k != 0)
    keys_f = {e.key for e in parse(faithful).speech() if e.speaker != "DẪN"}
    keys_d = {e.key for e in parse(body).speech() if e.speaker != "DẪN"}
    for k in sorted(keys_d - keys_f):
        F.append({"check": "nhân_vật", "severity": "S2", "msg": f"bản nâng cho '{k}' lên tiếng mà bản trung thành của hồi không có", "line": 0})
    mf, md = hard.money_values(faithful), hard.money_values(body)
    for v in sorted(md - mf):
        F.append({"check": "tiền", "severity": "S1", "msg": f"bản nâng thêm số tiền {read_int(v)}", "line": 0})
    for v in sorted(mf - md):
        F.append({"check": "tiền", "severity": "S2", "msg": f"bản nâng làm mất số tiền {read_int(v)}", "line": 0})
    lo, hi = acfg()["dramatize"].get("ratio_vs_faithful", [0.85, 1.35])
    r = _syl(body) / max(1, _syl(faithful))
    if not lo <= r <= hi:
        F.append({"check": "tỉ_lệ", "severity": "chặn", "msg": f"bản nâng dài {r:.2f}× bản trung thành (cho phép {lo}–{hi})", "line": 0})
    if cold and 0 in fb:
        fl = [_speech_text(l) for l in full_faithful.splitlines() if l.startswith(SPEECH)]
        th = float(acfg()["dramatize"].get("cold_open_sim", 0.55))
        free = 0
        for l in fb[0].splitlines():
            if not l.startswith(SPEECH):
                continue
            t = _speech_text(l)
            best = max((difflib.SequenceMatcher(None, t, x).ratio() for x in fl), default=0)
            if best < th:
                free += 1
                if free > 3:
                    F.append({"check": "mở_đầu", "severity": "S2", "msg": "đoạn mở đầu có câu không lấy từ truyện (nghi bịa)",
                              "line": 0, "quote": t[:80]})
    lines = [(i, l) for i, l in enumerate(dram.splitlines(), 1) if l.startswith(SPEECH)]
    F += hard.han_traces(lines) + hard.cn_traces(lines) + hard.strange_names(lines, loc) + hard.latin_readings(lines, loc)
    F += hard.digits(lines) + hard.money_in_table(lines, loc)
    if last:
        F += slogan_ending(dram)
    return F


def slogan_ending(text: str) -> list[dict]:
    pats = [nfc(p).lower() for p in (acfg().get("ending") or {}).get("slogan_patterns") or []]
    sp = [l for l in text.splitlines() if l.startswith(SPEECH)]
    tail = [l for l in sp if "ti ti audio" not in l.lower()][-8:]
    out = []
    for l in tail:
        low = nfc(_speech_text(l)).lower()
        for p in pats:
            if p in low:
                out.append({"check": "kết_khẩu_hiệu", "severity": "S2", "msg": f"kết bằng khẩu hiệu/bài học ('{p}')", "line": 0,
                            "quote": _speech_text(l)[:80]})
                break
    return out


FACT_TYPES = {"sự_kiện", "bằng_chứng", "nhân_vật", "con_số", "thời_điểm", "nhân_quả", "người_nói", "ai_biết"}
ALLOWED_TYPES = {"hành_động_nhỏ", "câu_móc", "mở_đầu"}


def judge(ctx: Ctx, a: str, b: str, act: int, peak: str = "") -> dict:
    """Chấm cặp (model khác model viết, chỉ đọc). LLM xếp mỗi chỗ khác vào TẬP ĐÓNG; code quyết: chỉ loại sự thật (FACT_TYPES)
    có trích nguyên văn mới tính là đổi sự thật; loại khác ngoài tập đóng → coi như đổi sự thật (thận trọng)."""
    pk = f"CẢNH CĂNG NHẤT (đoạn mở đầu [BEAT:0] của B được phép lấy câu từ đây):\n<peak>\n{peak}\n</peak>\n" if peak else ""
    d = ctx.llm(tpl("adapt_judge", A=a, B=b, PEAK=pk), role="judge", step=f"G2.judge h{act}", as_json=True,
                validate=lambda d: (d.get("better") in ("A", "B")) or (_ for _ in ()).throw(AssertionError("better phải A|B")))
    facts, allowed = [], []
    for c in d.get("changed_facts") or []:
        if not quote_in(str(c.get("quote_b") or ""), b):
            continue
        (allowed if str(c.get("type") or "") in ALLOWED_TYPES else facts).append(c)
    return {"better": d.get("better"), "clearly": bool(d.get("clearly")), "reasons": d.get("reasons") or [], "changed_facts": facts,
            "allowed_changes": allowed}


def run_dramatize(ctx: Ctx, tr: dict, smap: dict, loc: dict, bible: dict, end_line: int | None) -> dict:
    """→ {acts: [...], text}. Ghi adapt/acts/act_K.json + adapt/script_dramatized.txt (chưa có AD_BREAK/nhãn)."""
    faithful = tr["text"]
    fb = blocks_by_scene(faithful)
    D = acfg()["dramatize"]
    acts = [a for a in smap["acts"] if a["from_scene"] in fb]
    peak = smap.get("peak", {}).get("scene")
    if peak not in fb:
        peak = max(fb, key=lambda k: _syl(fb[k])) if fb else None
    exp_by_scene = _expected_found(tr, smap)
    people = "; ".join(f"{p['key']} ({p['name']}, {p['role_short']})" for p in loc["persons"])
    fx = ", ".join(sorted(sfx_allowed(ctx.cfg)))
    out, texts = [], []
    partial = end_line is not None and end_line < smap["scenes"][-1]["to"]
    for i, a in enumerate(acts, 1):
        scenes = [s for s in range(a["from_scene"], a["to_scene"] + 1) if s in fb]
        if not scenes:
            continue
        f_act = "\n".join(fb[s] for s in scenes) + "\n"
        cold = i == 1 and peak is not None
        last = (i == len(acts)) and not partial
        open_rule = ("Mở đầu hồi này bằng [BEAT:0] + [SCENE:mã cảnh của cảnh căng nhất] + 4–8 câu lấy GẦN NGUYÊN VĂN từ cảnh căng nhất "
                     "dưới đây (không thêm sự thật nào), đặt câu hỏi treo lớn rồi [LOOP_OPEN:L0]; sau đó một câu chuyển kiểu \"Mọi "
                     "chuyện bắt đầu từ…\" rồi vào [BEAT] đầu tiên." if cold else "Không viết đoạn mở đầu riêng; vào thẳng cảnh.")
        extra = ""
        if last:
            extra = ("- Hồi cuối: gọi lại khoảnh khắc mở đầu, đóng vòng lớn bằng [LOOP_CLOSE:L0] ngay sau câu trả lời cuối cùng; kết bằng một "
                     "hành động cụ thể hoặc hình ảnh im lặng, rồi MỘT câu [DẪN] hỏi người nghe để bình luận. Không bài học.\n")
        cold_txt = (f"CẢNH CĂNG NHẤT (chỉ để lấy câu cho đoạn mở đầu):\n<peak>\n{fb[peak]}\n</peak>\n" if cold else "")
        note, best = "", None
        for k in range(int(D.get("max_rewrites", 1)) + 1):
            prompt = tpl("adapt_dramatize", OPEN_RULE=open_rule, SFX=fx, LOOP_PREFIX=f"L{i}", SHORT_K=str(i), EXTRA_RULES=extra,
                         EMOTIONS=", ".join(ctx.cfg.emotions), PEOPLE=people, COLD_OPEN=cold_txt, ACT=str(i), FAITHFUL=f_act,
                         START_HINT="[BEAT:0]" if cold else f"[BEAT:{scenes[0]}]") + note
            raw = ctx.llm(prompt, role="write", step=f"G2.dramatize h{i}" + (f" r{k}" if k else ""))
            dram = "\n".join(l.rstrip() for l in nfc(raw).strip().splitlines() if l.strip() and not l.startswith("```")) + "\n"
            dram = re.sub(r"\s*⟦[^⟧]*⟧", "", dram)
            fails = check_act(ctx, loc, bible, f_act, dram, scenes, cold, last, faithful)
            exp = [e for s in scenes for e in exp_by_scene.get(s, [])]
            body = "\n".join(v for kk, v in blocks_by_scene(dram).items() if kk != 0)
            sl = [(n, l) for n, l in enumerate(body.splitlines(), 1) if l.startswith(("[DẪN]", "[NAM", "[NỮ"))]
            st = settle(ctx, loc, exp, sl, f"G2.settle h{i}")
            base_extra = {(x.get("type"), x.get("who")) for x in tr.get("extras_by_scene", {}).get("all", [])}
            for f in st["findings"]:
                if "thêm ngoài nguồn" in f["msg"]:
                    if any(t in f["msg"] for t, _ in base_extra):
                        continue
                f["msg"] = "sổ sau khi nâng khác sổ trước khi nâng: " + f["msg"]
                fails.append(f)
            nb = sum(1 for f in fails if f["severity"] in ("S1", "S2", "chặn"))
            if best is None or nb < best["blocking"]:
                best = {"text": dram, "fails": fails, "blocking": nb, "try": k}
            log(f"  hồi {i} (cảnh {scenes[0]}–{scenes[-1]}) nâng thử {k}: {nb} lỗi chặn")
            if nb == 0:
                break
            note = "\nBẢN NÂNG TRƯỚC BỊ LỖI — viết lại, sửa đúng các lỗi:\n" + "\n".join(
                f"- [{f['severity']}] {f['check']}: {f['msg']}" + (f" — \"{f.get('quote')}\"" if f.get("quote") else "")
                for f in fails if f["severity"] in ("S1", "S2", "chặn"))[:4000] + "\n"
        jd = judge(ctx, f_act, best["text"], i, fb[peak] if cold else "") if best["blocking"] == 0 else {"better": "A", "clearly": False,
                                                                               "reasons": ["bản nâng còn lỗi chặn"], "changed_facts": []}
        for c in jd["changed_facts"]:
            best["fails"].append({"check": "chấm_cặp", "severity": "S2", "msg": f"bản nâng đổi sự thật: {c.get('what')}",
                                  "line": 0, "quote": c.get("quote_b", "")})
        use_b = best["blocking"] == 0 and jd["better"] == "B" and jd["clearly"] and not jd["changed_facts"]
        chosen = best["text"] if use_b else f_act
        texts.append(chosen)
        rec = {"act": i, "scenes": scenes, "chosen": "nâng" if use_b else "trung_thành", "judge": jd, "faithful": f_act,
               "dramatized": best["text"], "failures": best["fails"], "blocking": best["blocking"],
               "syl_faithful": _syl(f_act), "syl_dramatized": _syl(best["text"])}
        ctx.write(f"acts/act_{i:02d}.json", rec)
        out.append(rec)
        log(f"  hồi {i}: chọn bản {rec['chosen']} ({'; '.join(jd['reasons'][:2])})")
    text = "".join(t if t.endswith("\n") else t + "\n" for t in texts)
    write_text(ctx.p("script_dramatized.txt"), text)
    return {"acts": out, "text": text, "partial": partial}


def _expected_found(tr: dict, smap: dict) -> dict[int, list[dict]]:
    """Mục sổ nguồn đã xác nhận ở bản trung thành, xếp theo cảnh nguồn (để quyết toán lại bản nâng)."""
    scene_of = {n: s["id"] for s in smap["scenes"] for n in range(s["from"], s["to"] + 1)}
    out: dict[int, list[dict]] = {}
    for r in tr["passes"]:
        found = set(r.get("found") or {})
        for e in r.get("expected") or []:
            if e["id"] in found:
                out.setdefault(scene_of.get(e["line"], r["pass"]["scenes"][0]), []).append(e)
    tr.setdefault("extras_by_scene", {})["all"] = [x for r in tr["passes"] for x in r.get("extra") or []]
    return out


# ---------------- hoàn thiện: AD_BREAK, câu nhắc kênh, câu nhãn ----------------
def finalize(ctx: Ctx, text: str, partial: bool) -> str:
    cfg, st = ctx.cfg, ctx.st
    G = acfg()["g2"]
    label = cfg.channel["label"]
    lines = [l for l in text.splitlines() if l.strip() and l.strip() != "[AD_BREAK]"]
    lines = [l for l in lines if not (l.startswith("[DẪN]") and label.lower() in l.lower())]
    sc = parse("\n".join(lines) + "\n")
    times = estimate_times(sc, cfg.pipeline["tts"]["syllables_per_minute"], cfg.pipeline["timeline"]["gaps"])
    total = times[-1]
    every = float(G.get("ad_break_every_min", 9)) * 60
    # vị trí: dòng [BEAT:n] (n>0) — chọn gần các mốc k×every nhất, cách nhau ≥ rules.ad_break_min_gap_min
    beat_idx = []
    ev_i = 0
    for i, l in enumerate(lines):
        if l.startswith("[BEAT:") and not l.startswith("[BEAT:0]"):
            beat_idx.append((i, times[_event_index(sc, i, lines)]))
        ev_i += 1
    gap_min = float(cfg.pipeline["rules"].get("ad_break_min_gap_min", 6)) * 60
    picks, k = [], 1
    while k * every < total - 120 and beat_idx:
        tgt = k * every
        i, t = min(beat_idx, key=lambda x: abs(x[1] - tgt))
        if (not picks or t - picks[-1][1] >= gap_min) and t > 60:
            picks.append((i, t))
        k += 1
    after_min = float(cfg.pipeline["rules"].get("channel_mention_after_min", 8)) * 60
    ins: dict[int, list[str]] = {}
    mention_done = False
    for i, t in picks:
        add = ["[AD_BREAK]"]
        if not mention_done and t >= after_min:
            add.append(f"[DẪN] Bạn đang nghe {label}.")
            mention_done = True
        ins[i] = add
    out = []
    for i, l in enumerate(lines):
        out += ins.get(i, [])
        out.append(l)
    if st.practice:
        out.append(f"[DẪN] Đây là {label}, bài tập luyện chuyển thể.")
    else:
        out.append(f"[DẪN] Đây là {label}, truyện số {read_int(st.index)}.")
    return "\n".join(out) + "\n"


def _event_index(sc, line_i: int, lines: list[str]) -> int:
    """Chỉ số sự kiện (trong parse) của dòng thứ line_i (bỏ dòng trống/chú thích — ở đây mọi dòng đều là sự kiện)."""
    return min(line_i, len(sc.events) - 1) if sc.events else 0
