"""CHỌN SHORTS SAU GIỌNG (chủ kênh 02/12/2026, docs/RULES.md §7) — tách khỏi kịch bản: không mốc [SHORT_*] trong script.txt, không
đọc lại giọng, không đổi script.txt, không đụng cổng G2. Một bản dùng chung YouTube Shorts + TikTok.

Vào: script.txt + voice/lines.json (file giọng từng câu, đúng độ dài thật). Ra: shorts/plan.json + shorts/plan.md (lời đọc từng
Short theo đúng thứ tự, để chủ kênh duyệt chữ trước khi dựng).

- MỘT lượt opus (`prompts/shorts_pick.md`) chọn 2–5 Short: bắt buộc 1 "mo_man" (xung đột chính bắt đầu) + 1 "cao_trao" (đối đầu
  căng nhất); mỗi Short = danh sách id câu (một đoạn liền, được bỏ nguyên câu thừa), câu kéo lên đầu (lead), câu lời giải (answer),
  câu móc làm tiêu đề, tóm tắt ai – chuyện gì – vì sao căng.
- CODE kiểm + chỉnh: id là câu có giọng, tăng dần, không chồng Short khác; lead nằm trong Short; câu lời giải phải nằm SAU câu cuối
  và không có trong Short — sai thì LÙI điểm cắt (bỏ các câu từ lời giải trở đi); tiêu đề ≤ 30 ký tự, không từ bạo lực.
  Độ dài (trần cứng `shorts.max_s` 85 s, nhắm `shorts.target_s` 30–60): quá thì theo thứ tự (a) bỏ câu thừa model đánh dấu (nguyên
  câu), (b) rút nghỉ giữa câu về `gap_min`, (c) tăng tốc đều cả Short (atempo, giữ cao độ) tối đa `max_speed` ×1,3, (d) vẫn > 85 s →
  chọn đoạn khác.
- Đọc nguội (haiku, `prompts/shorts_cold.md`, chỉ thấy lời của Short) → ai / chuyện gì / vì sao căng; một lượt haiku
  (`prompts/shorts_match.md`) so với tóm tắt theo kịch bản + kiểm tiêu đề. "Không rõ" / sai → chọn lại MỘT lần (một lượt opus cho
  mọi Short trượt); vẫn trượt: Short bắt buộc lấy bản tốt nhất + cảnh báo, Short thêm thì bỏ.
"""
from __future__ import annotations

import re

from .adapt.common import Ctx, file_sha, tpl
from .config import Config
from .project import Story
from .util import log, nfc, read_json, read_text, write_json, write_text

SPEECH = ("[DẪN]", "[NAM", "[NỮ")
TAG = re.compile(r"^\[[^\]]*\]\s*")
KINDS = ("mo_man", "cao_trao", "khac")
MUST = ("mo_man", "cao_trao")


def S(cfg: Config) -> dict:
    d = {"count": [2, 5], "target_s": [30, 60], "max_s": 85, "max_speed": 1.3, "gap_min": 0.12, "title_max": 30,
         "screen_mask": {"giết": "g.iết", "chết": "ch.ết", "chém": "ch.ém", "đâm": "đ.âm"}}
    return d | (cfg.pipeline.get("shorts") or {})


def speech(cfg: Config, st: Story) -> list[dict]:
    """Câu có giọng của TRUYỆN (bỏ lời bình cuối tập, câu nhãn, câu kết cố định): [{id, text, line, dur, file}] — id = số dòng
    script.txt."""
    script = read_text(st.p("script.txt")).splitlines()
    V = {int(l["lineno"]): l for l in read_json(st.p("voice", "lines.json"))["lines"]}
    stop = len(script) + 1
    com = [nfc(x).strip() for x in (read_json(st.p("adapt", "commentary.json"), default={}) or {}).get("lines") or []]
    label = str(cfg.channel.get("label") or "Ti Ti Audio").lower()
    for i, l in enumerate(script, 1):
        t = TAG.sub("", l).strip()
        if l.startswith(SPEECH) and ((com and nfc(t) == com[0]) or label in t.lower()):
            stop = i
            break
    out = []
    for i, l in enumerate(script[:stop - 1], 1):
        if l.startswith(SPEECH) and i in V:
            out.append({"id": i, "text": TAG.sub("", l).strip(), "line": l, "dur": float(V[i]["duration"]),
                        "file": V[i]["file"]})
    return out


def gaps(cfg: Config) -> float:
    return float(((cfg.pipeline.get("timeline") or {}).get("gaps") or {}).get("line", 0.28))


def est(seq: list[int], by: dict, gap: float, speed: float = 1.0) -> float:
    return (sum(by[i]["dur"] for i in seq) + gap * max(0, len(seq) - 1)) / speed


def order(s: dict) -> list[int]:
    """Thứ tự đọc: câu kéo lên đầu (nếu có) rồi kể từ đầu đoạn (câu đó được lặp đúng audio)."""
    return ([s["lead"]] if s.get("lead") else []) + list(s["ids"])


def code_fix(s: dict, by: dict, ids_all: list[int], cfg: Config, taken: list[tuple[int, int]]) -> tuple[dict | None, list[str], list[str]]:
    """Kiểm + chỉnh bằng code. → (short đã chỉnh | None nếu hỏng hẳn, lỗi, ghi chú)."""
    C = S(cfg)
    err, notes = [], []
    try:
        ids = [int(x) for x in s.get("ids") or []]
    except (TypeError, ValueError):
        return None, ["ids không phải số"], notes
    if not ids or any(i not in by for i in ids):
        return None, [f"id không phải câu có giọng: {[i for i in ids if i not in by]}"], notes
    if ids != sorted(set(ids)):
        return None, ["ids không tăng dần / trùng"], notes
    kind = str(s.get("kind") or "khac")
    kind = kind if kind in KINDS else "khac"
    lead = s.get("lead")
    lead = int(lead) if str(lead or "").strip().isdigit() else None
    if lead and lead not in ids:
        notes.append(f"câu kéo lên đầu {lead} không nằm trong Short → bỏ kéo")
        lead = None
    ans = s.get("answer")
    ans = int(ans) if str(ans or "").strip().isdigit() else None
    if ans is None or ans not in by:
        err.append("thiếu câu lời giải (answer) hoặc không phải câu có giọng")
    elif ans <= ids[-1]:
        cut = [i for i in ids if i < ans]
        notes.append(f"câu lời giải {ans} nằm trong / trước điểm cắt → lùi điểm cắt về trước câu {ans} ({len(ids) - len(cut)} câu bỏ)")
        ids = cut
        if lead and lead not in ids:
            lead = None
        if not ids:
            return None, [f"lùi điểm cắt trước lời giải {ans} thì không còn câu nào"], notes
    lo, hi = ids[0], ids[-1]
    if any(not (hi < a or lo > b) for a, b in taken):
        err.append(f"chồng Short khác ({lo}–{hi})")
    title = nfc(str(s.get("title") or "")).strip()
    if not title or len(title) > int(C["title_max"]):
        err.append(f"tiêu đề {len(title)} ký tự (≤ {C['title_max']})")
    bad = [w for w in C["screen_mask"] if re.search(rf"(?<!\w){re.escape(w)}(?!\w)", title.lower())]
    if bad:
        err.append(f"tiêu đề có từ bạo lực {bad}")
    drop = [int(x) for x in s.get("drop") or [] if str(x).strip().isdigit() and int(x) in ids]
    gap, speed = gaps(cfg), 1.0
    tlo, thi = C["target_s"]
    sh = {"kind": kind, "ids": ids, "lead": lead, "answer": ans, "title": title, "gist": str(s.get("gist") or "").strip()}
    cut_n = 0
    for x in drop:                                                      # (a) bỏ nguyên câu thừa
        if est(order(sh), by, gap) <= thi:
            break
        if x in (sh["ids"][0], sh["ids"][-1], lead):
            continue
        sh["ids"] = [i for i in sh["ids"] if i != x]
        cut_n += 1
    if cut_n:
        notes.append(f"bỏ {cut_n} câu thừa")
    if est(order(sh), by, gap) > thi:                                   # (b) rút nghỉ
        gap = float(C["gap_min"])
        notes.append(f"rút nghỉ giữa câu còn {gap:.2f} s")
    raw = est(order(sh), by, gap)
    if raw > thi:                                                       # (c) tăng tốc đều, tối đa ×max_speed
        speed = round(min(float(C["max_speed"]), raw / thi), 3)
        notes.append(f"tăng tốc ×{speed:.2f}")
    dur = round(raw / speed, 1)
    if dur > float(C["max_s"]):                                         # (d) chọn đoạn khác
        err.append(f"dài {dur:.0f} s > trần {C['max_s']} s kể cả khi bỏ câu thừa + tăng tốc ×{C['max_speed']}")
    elif dur > thi:
        notes.append(f"dài {dur:.0f} s (nhắm {tlo}–{thi} s, dưới trần {C['max_s']} s)")
    elif dur < tlo:
        notes.append(f"ngắn {dur:.0f} s (< {tlo} s)")
    sh.update(gap=gap, speed=speed, est_s=dur)
    return sh, err, notes


def _people(st: Story) -> str:
    loc = read_json(st.p("adapt", "localization.json"), default={}) or {}
    return "\n".join(f"- {p.get('name')} · {p.get('role_short')} · {p.get('gender')}" for p in loc.get("persons") or [])


def _cold(ctx: Ctx, sh: dict, by: dict) -> tuple[dict, dict]:
    text = "\n".join(by[i]["text"] for i in order(sh))
    c = ctx.llm(tpl("shorts_cold", TEXT=text), role="shorts_check", step=f"shorts cold {sh['kind']}", as_json=True)
    m = ctx.llm(tpl("shorts_match", GIST=sh["gist"] or "(không có)", TITLE=sh["title"], AI=str(c.get("ai")),
                    WHAT=str(c.get("chuyen_gi")), WHY=str(c.get("vi_sao_cang"))),
                role="shorts_check", step=f"shorts match {sh['kind']}", as_json=True)
    return c, m


def _cold_err(c: dict, m: dict) -> list[str]:
    e = []
    # cả mục là "không rõ" mới tính; "kết cục: không rõ" / chi tiết phụ chưa rõ là đúng ý Short treo (dừng trước kết quả)
    blank = [k for k in ("ai", "chuyen_gi", "vi_sao_cang") if nfc(str(c.get(k) or "")).strip().lower().startswith("không rõ")
             or not str(c.get(k) or "").strip()]
    if c.get("ro") is False or blank:
        e.append("đọc nguội: không rõ" + (f" ({', '.join(blank)})" if blank else ""))
    if m.get("khop") is False:
        e.append(f"đọc nguội hiểu sai so với kịch bản: {m.get('ly_do', '')}")
    if m.get("title_ok") is False:
        e.append(f"tiêu đề không khớp kịch bản: {m.get('ly_do', '')}")
    return e


def _script_view(sp: list[dict]) -> str:
    return "\n".join(f"{x['id']} · {x['dur']:.1f} · {x['line']}" for x in sp)


def plan(cfg: Config, st: Story) -> dict:
    C = S(cfg)
    ctx = Ctx(cfg, st, practice=st.practice, group="shorts")
    sp = speech(cfg, st)
    by = {x["id"]: x for x in sp}
    ids_all = [x["id"] for x in sp]
    n_min, n_max = C["count"]
    base = dict(PEOPLE=_people(st), SCRIPT=_script_view(sp), N_MIN=str(n_min), N_MAX=str(n_max),
                VIOLENT=", ".join(C["screen_mask"]))

    def ask(retry: str) -> list[dict]:
        d = ctx.llm(tpl("shorts_pick", RETRY=retry, **base), role="shorts", step="shorts pick" + (" r2" if retry else ""),
                    as_json=True, validate=lambda d: isinstance(d.get("shorts"), list) or (_ for _ in ()).throw(AssertionError("thiếu shorts")))
        return d["shorts"]

    def judge(cands: list[dict], taken: list) -> list[dict]:
        out = []
        for s in cands:
            sh, err, notes = code_fix(s, by, ids_all, cfg, taken)
            if sh and not err:
                c, m = _cold(ctx, sh, by)
                sh["cold"] = {**c, **{"khop": m.get("khop"), "title_ok": m.get("title_ok"), "ly_do": m.get("ly_do", "")}}
                err = _cold_err(c, m)
            out.append({"raw": s, "short": sh, "errors": err, "notes": notes})
        return out

    t0 = __import__("time").time()
    first = judge(ask(""), [])
    good, bad = [], []
    for r in first:
        rng = r["short"] and (r["short"]["ids"][0], r["short"]["ids"][-1])
        if not r["errors"] and not any(rng and not (rng[1] < a or rng[0] > b) for a, b in [(g["short"]["ids"][0], g["short"]["ids"][-1]) for g in good]):
            good.append(r)
        else:
            bad.append(r)
    have = {g["short"]["kind"] for g in good}
    need = [k for k in MUST if k not in have]
    redo = [r for r in bad if (r["short"] or {}).get("kind", r["raw"].get("kind")) in MUST] if need else []
    warnings = []
    if need:
        taken = [(g["short"]["ids"][0], g["short"]["ids"][-1]) for g in good]
        lines = [f"- {r['raw'].get('kind')}: ids {r['raw'].get('ids')} → {'; '.join(r['errors'])}" for r in bad]
        retry = ("LẦN TRƯỚC TRƯỢT (chọn lại đoạn khác hoặc sửa đúng lỗi; chỉ trả Short loại " + ", ".join(need) + "):\n"
                 + "\n".join(lines) + "\nĐoạn đã giữ (không chọn chồng): " + ", ".join(f"{a}–{b}" for a, b in taken) + "\n")
        second = judge(ask(retry), taken)
        for k in need:
            ok = next((r for r in second if r["short"] and r["short"]["kind"] == k and not r["errors"]), None)
            if ok:
                good.append(ok)
                continue
            pool = [r for r in first + second if r["short"] and r["short"]["kind"] == k
                    and not any("trần" in e or "chồng" in e for e in r["errors"])]
            if pool:
                best = min(pool, key=lambda r: len(r["errors"]))
                good.append(best)
                warnings.append(f"Short bắt buộc «{k}» vẫn trượt sau khi chọn lại — lấy bản tốt nhất: {'; '.join(best['errors'])}")
            else:
                warnings.append(f"KHÔNG có Short bắt buộc «{k}» dùng được (mọi bản quá trần / chồng đoạn)")
    dropped = [r for r in bad if r not in redo and r["raw"].get("kind") not in need]
    for r in dropped:
        warnings.append(f"bỏ Short {r['raw'].get('kind')} {r['raw'].get('ids')}: {'; '.join(r['errors'])}")
    good = sorted(good, key=lambda r: ({"mo_man": 0, "cao_trao": 1}.get(r["short"]["kind"], 2), r["short"]["ids"][0]))[:n_max]
    shorts = []
    for k, r in enumerate(good, 1):
        sh = r["short"]
        shorts.append({"k": k, **sh, "order": order(sh), "answer_text": by[sh["answer"]]["text"] if sh.get("answer") in by else "",
                       "notes": r["notes"], "warnings": r["errors"],
                       "files": [by[i]["file"] for i in order(sh)]})
    if len(shorts) < n_min:
        warnings.append(f"chỉ có {len(shorts)} Short (cần ≥ {n_min})")
    P = {"version": 1, **_shas(st), "script_lines": len(read_text(st.p("script.txt")).splitlines()), "shorts": shorts, "warnings": warnings,
         "seconds": round(__import__("time").time() - t0, 1)}
    st.p("shorts").mkdir(exist_ok=True)
    write_json(st.p("shorts", "plan.json"), P)
    write_text(st.p("shorts", "plan.md"), plan_md(P, by))
    for w in warnings:
        log(f"  ⚠ {w}")
    log(f"✔ shorts/plan.json · {len(shorts)} Short · {P['seconds']} s")
    return P


def _shas(st: Story) -> dict:
    return {"script_sha": file_sha(st.p("script.txt")), "voice_sha": file_sha(st.p("voice", "lines.json"))}


def ensure_plan(cfg: Config, st: Story) -> dict:
    """shorts/plan.json còn đúng script.txt + giọng thì dùng lại; không thì chọn lại (lượt model cache theo prompt)."""
    P = read_json(st.p("shorts", "plan.json"), default={}) or {}
    if P.get("shorts") and all(P.get(k) == v for k, v in _shas(st).items()):
        log(f"  shorts/plan.json còn đúng kịch bản + giọng — dùng lại ({len(P['shorts'])} Short)")
        return P
    return plan(cfg, st)


def plan_md(P: dict, by: dict) -> str:
    name = {"mo_man": "MỞ MÀN", "cao_trao": "CAO TRÀO", "khac": "THÊM"}
    L = ["# Shorts — lời đọc để duyệt (chưa dựng)", ""]
    for s in P["shorts"]:
        L += [f"## Short {s['k']} · {name.get(s['kind'], s['kind'])} · «{s['title']}» ({len(s['title'])} ký tự)", "",
              f"- Độ dài ước: **{s['est_s']} s** · tốc độ ×{s['speed']:.2f} · nghỉ giữa câu {s['gap']:.2f} s · {len(s['order'])} lượt đọc",
              f"- Câu kéo lên đầu: {s['lead'] or 'không'}" + (" (lặp lại đúng audio câu đó)" if s["lead"] else ""),
              f"- Câu lời giải (không có trong Short): dòng {s['answer']} — {s['answer_text']}"]
        c = s.get("cold") or {}
        if c:
            L += [f"- Đọc nguội: ai = {c.get('ai')} · chuyện gì = {c.get('chuyen_gi')} · vì sao căng = {c.get('vi_sao_cang')}",
                  f"  → khớp kịch bản: {c.get('khop')} · tiêu đề đúng: {c.get('title_ok')}" + (f" · {c['ly_do']}" if c.get("ly_do") else "")]
        if s.get("gist"):
            L.append(f"- Theo kịch bản: {s['gist']}")
        for n in s["notes"]:
            L.append(f"- code: {n}")
        for w in s["warnings"]:
            L.append(f"- ⚠ {w}")
        L += ["", "Lời đọc (đúng thứ tự):", ""]
        for j, i in enumerate(s["order"]):
            mark = " ⟵ kéo lên đầu" if j == 0 and s["lead"] else ""
            L.append(f"{j + 1}. [dòng {i} · {by[i]['dur']:.1f} s] {by[i]['line']}{mark}")
        L.append("")
    if P["warnings"]:
        L += ["## Cảnh báo", ""] + [f"- {w}" for w in P["warnings"]] + [""]
    return "\n".join(L)
