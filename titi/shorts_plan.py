"""CHỌN SHORTS SAU GIỌNG — SHORT LÀ MỘT KHÚC TRUYỆN LIỀN (chủ kênh 02/12/2026, docs/RULES.md §7). Tách khỏi kịch bản: không mốc
[SHORT_*], không đọc lại giọng, không đổi script.txt, không đụng cổng G2. Một bản dùng chung YouTube Shorts + TikTok.

Vào: script.txt + voice/lines.json. Ra: shorts/plan.json + shorts/plan.md (lời đọc từng Short đúng thứ tự, để duyệt chữ).

- MỘT lượt opus (`prompts/shorts_pick.md`): câu ngoài truyện (`off_story`, chỉ câu [DẪN]), câu truyện đầu tiên (`first`), và 2–5
  điểm cắt nối tiếp nhau (`end` + `answer` + tiêu đề + tóm tắt). Không cắt ghép: Short k = MỌI câu có giọng từ đầu Short (Short 1 =
  câu truyện đầu tiên; Short k = câu ngay sau câu cuối Short k-1) tới `end`, chỉ bỏ câu ngoài truyện + câu nhắc kênh/nhãn.
- CODE kiểm + chỉnh (`code_fix`, `lint_plan`): câu lời giải phải là câu NGAY SAU câu cuối (không có trong Short) — lệch thì dời
  điểm cắt về ngay trước câu lời giải; trần `shorts.max_s` (180 s) — quá thì tăng tốc đều cả Short (atempo, giữ cao độ) tối đa
  `max_speed` ×1,3, vẫn quá = lỗi; tiêu đề ≤ 30 ký tự, không từ bạo lực; 2–5 Short.
- Đọc nguội (haiku, chỉ thấy lời của Short): ai / chuyện gì / vì sao căng + so với tóm tắt theo kịch bản. Trượt (hoặc lỗi code) →
  chọn lại MỘT lần (dời điểm cắt / đổi độ dài); vẫn trượt → lấy bản tốt nhất (ít lỗi hơn) + cảnh báo, không dừng.
"""
from __future__ import annotations

import math
import re

from .adapt.common import Ctx, file_sha, tpl
from .config import Config
from .project import Story
from .util import log, nfc, read_json, read_text, write_json, write_text

SPEECH = ("[DẪN]", "[NAM", "[NỮ")
TAG = re.compile(r"^\[[^\]]*\]\s*")


def S(cfg: Config) -> dict:
    d = {"count": [2, 5], "max_s": 180, "max_speed": 1.3, "title_max": 30,
         "violent": ["giết", "chết", "chém", "đâm"]}
    return d | (cfg.pipeline.get("shorts") or {})


def speech(cfg: Config, st: Story) -> list[dict]:
    """Câu có giọng của TRUYỆN: [{id, text, line, dur, file, label}] — id = số dòng script.txt. Dừng ở câu đầu lời bình cuối tập
    (hoặc câu nhắc kênh nằm trong `shorts.tail_lines` dòng cuối = câu kết cố định); câu nhắc kênh/nhãn ở giữa: `label` = True (Short
    bỏ qua)."""
    script = read_text(st.p("script.txt")).splitlines()
    V = {int(l["lineno"]): l for l in read_json(st.p("voice", "lines.json"))["lines"]}
    stop = len(script) + 1
    com = [nfc(x).strip() for x in (read_json(st.p("adapt", "commentary.json"), default={}) or {}).get("lines") or []]
    label = str(cfg.channel.get("label") or "Ti Ti Audio").lower()
    tail = int(S(cfg).get("tail_lines", 12))
    for i, l in enumerate(script, 1):
        t = TAG.sub("", l).strip()
        if l.startswith(SPEECH) and ((com and nfc(t) == com[0]) or (label in t.lower() and i > len(script) - tail)):
            stop = i
            break
    out = []
    for i, l in enumerate(script[:stop - 1], 1):
        if l.startswith(SPEECH) and i in V:
            t = TAG.sub("", l).strip()
            out.append({"id": i, "text": t, "line": l, "dur": float(V[i]["duration"]), "file": V[i]["file"],
                        "label": label in t.lower()})
    return out


def gaps(cfg: Config) -> float:
    return float(((cfg.pipeline.get("timeline") or {}).get("gaps") or {}).get("line", 0.28))


def est(seq: list[int], by: dict, gap: float, speed: float = 1.0) -> float:
    return (sum(by[i]["dur"] for i in seq) + gap * max(0, len(seq) - 1)) / speed


def order(s: dict) -> list[int]:
    """Thứ tự đọc = đúng thứ tự kịch bản (không kéo câu lên đầu, không lặp)."""
    return list(s["ids"])


def story_ids(sp: list[dict], off: set[int]) -> list[int]:
    """Câu Short được đọc: mọi câu có giọng trừ câu ngoài truyện và câu nhắc kênh/nhãn."""
    return [x["id"] for x in sp if x["id"] not in off and not x.get("label")]


def code_fix(s: dict, start: int, seq: list[int], by: dict, cfg: Config) -> tuple[dict | None, list[str], list[str]]:
    """Một Short bắt đầu ở `start` (id trong `seq` = câu Short được đọc, đúng thứ tự). → (short | None, lỗi, ghi chú)."""
    C = S(cfg)
    err, notes = [], []
    if start not in seq:
        return None, [f"điểm bắt đầu {start} không phải câu truyện có giọng"], notes
    pos = {i: k for k, i in enumerate(seq)}
    try:
        end = int(s.get("end"))
    except (TypeError, ValueError):
        return None, ["thiếu end"], notes
    if end not in pos:                                    # end rơi vào câu bỏ qua → lấy câu đọc ngay trước
        prev = [i for i in seq if i <= end]
        if not prev:
            return None, [f"end {end} không phải câu có giọng"], notes
        notes.append(f"end {end} là câu bỏ qua → câu đọc ngay trước {prev[-1]}")
        end = prev[-1]
    ans = s.get("answer")
    ans = int(ans) if str(ans or "").strip().isdigit() else None
    nxt = seq[pos[end] + 1] if pos[end] + 1 < len(seq) else None
    if ans is not None and ans in pos and ans != nxt and pos[ans] > pos[start]:
        end = seq[pos[ans] - 1]                          # câu lời giải phải ngay sau điểm cắt: dời điểm cắt về ngay trước nó
        notes.append(f"câu lời giải {ans} không ngay sau điểm cắt → dời điểm cắt về {end}")
        nxt = ans
    elif ans is None or ans not in pos:
        err.append("thiếu câu lời giải (answer) hoặc không phải câu truyện có giọng")
    if pos[end] < pos[start]:
        return None, [f"điểm cắt {end} trước điểm bắt đầu {start}"], notes
    ids = seq[pos[start]:pos[end] + 1]
    title = nfc(str(s.get("title") or "")).strip()
    if not title or len(title) > int(C["title_max"]):
        err.append(f"tiêu đề {len(title)} ký tự (≤ {C['title_max']})")
    bad = [w for w in C["violent"] if re.search(rf"(?<!\w){re.escape(w)}(?!\w)", title.lower())]
    if bad:
        err.append(f"tiêu đề có từ bạo lực {bad}")
    gap, mx = gaps(cfg), float(C["max_s"])
    raw = est(ids, by, gap)
    speed = min(float(C["max_speed"]), math.ceil(raw / mx * 1000) / 1000) if raw > mx else 1.0   # làm tròn LÊN: không lố trần
    if speed > 1:
        notes.append(f"tăng tốc đều ×{speed:.2f} để vừa {mx:.0f} s")
    dur = round(raw / speed, 1)
    if dur > mx + 0.05:
        err.append(f"dài {dur:.0f} s > trần {mx:.0f} s kể cả khi tăng tốc ×{C['max_speed']} — cắt sớm hơn")
    sh = {"ids": ids, "start": ids[0], "end": ids[-1], "answer": nxt, "title": title, "gist": str(s.get("gist") or "").strip(),
          "gap": gap, "speed": speed, "est_s": dur, "raw_s": round(raw, 1)}
    return sh, err, notes


def lint_plan(P: dict, seq: list[int], first: int, cfg: Config) -> list[str]:
    """Kiểm kiểu lint (lúc chọn + `titi qa`): 2–5 Short; Short 1 bắt đầu ở câu truyện đầu tiên; Short k bắt đầu ngay sau câu cuối
    Short k-1; mỗi Short = MỌI câu đọc liền nhau trong khoảng (không thiếu câu giữa, không lặp, không kéo lên); câu lời giải ngay
    sau câu cuối, không nằm trong Short; ≤ trần giây."""
    C = S(cfg)
    out = []
    sh = P.get("shorts") or []
    lo, hi = C["count"]
    if not lo <= len(sh) <= hi:
        out.append(f"{len(sh)} Short (cần {lo}–{hi})")
    pos = {i: k for k, i in enumerate(seq)}
    want = first
    for x in sh:
        ids = list(x.get("ids") or [])
        if not ids or any(i not in pos for i in ids):
            out.append(f"Short {x.get('k')}: có câu không phải câu truyện đọc được")
            continue
        if ids[0] != want:
            out.append(f"Short {x.get('k')}: bắt đầu ở {ids[0]}, phải là {want}"
                       + (" (câu truyện đầu tiên)" if want == first else " (ngay sau Short trước)"))
        if ids != seq[pos[ids[0]]:pos[ids[-1]] + 1]:
            out.append(f"Short {x.get('k')}: không liền — thiếu / thừa / đảo câu trong {ids[0]}–{ids[-1]}")
        if list(x.get("order") or ids) != ids:
            out.append(f"Short {x.get('k')}: thứ tự đọc khác thứ tự kịch bản (kéo câu / lặp)")
        nxt = seq[pos[ids[-1]] + 1] if pos[ids[-1]] + 1 < len(seq) else None
        if x.get("answer") != nxt or x.get("answer") in ids:
            out.append(f"Short {x.get('k')}: câu lời giải {x.get('answer')} không phải câu ngay sau câu cuối ({nxt})")
        if float(x.get("est_s") or 0) > float(C["max_s"]) + 0.05:
            out.append(f"Short {x.get('k')}: {x.get('est_s')} s > {C['max_s']} s")
        want = nxt
    return out


def _people(st: Story) -> str:
    loc = read_json(st.p("adapt", "localization.json"), default={}) or {}
    return "\n".join(f"- {p.get('name')} · {p.get('role_short')} · {p.get('gender')}" for p in loc.get("persons") or [])


def _cold(ctx: Ctx, sh: dict, by: dict, k: int) -> tuple[dict, dict]:
    text = "\n".join(by[i]["text"] for i in order(sh))
    c = ctx.llm(tpl("shorts_cold", TEXT=text), role="shorts_check", step=f"shorts cold {k}", as_json=True)
    m = ctx.llm(tpl("shorts_match", GIST=sh["gist"] or "(không có)", TITLE=sh["title"], AI=str(c.get("ai")),
                    WHAT=str(c.get("chuyen_gi")), WHY=str(c.get("vi_sao_cang"))),
                role="shorts_check", step=f"shorts match {k}", as_json=True)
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
    import time
    C = S(cfg)
    ctx = Ctx(cfg, st, practice=st.practice, group="shorts")
    sp = speech(cfg, st)
    by = {x["id"]: x for x in sp}
    n_min, n_max = C["count"]
    base = dict(PEOPLE=_people(st), SCRIPT=_script_view(sp), N_MIN=str(n_min), N_MAX=str(n_max), MAX_S=str(int(C["max_s"])),
                MAX_SPEED=f"{float(C['max_speed']):.1f}".replace(".", ","), VIOLENT=", ".join(C["violent"]))

    def val(d):
        assert isinstance(d.get("shorts"), list) and d["shorts"], "thiếu shorts"
        assert str(d.get("first") or "").strip().isdigit(), "thiếu first"

    def ask(retry: str) -> dict:
        return ctx.llm(tpl("shorts_pick", RETRY=retry, **base), role="shorts", step="shorts pick" + (" r2" if retry else ""),
                       as_json=True, validate=val)

    def judge(d: dict) -> dict:
        """Dựng các Short nối tiếp từ câu truyện đầu tiên; mỗi Short kiểm code + đọc nguội."""
        off = {int(x) for x in d.get("off_story") or [] if str(x).strip().isdigit() and int(x) in by
               and by[int(x)]["line"].startswith("[DẪN]")}
        seq = story_ids(sp, off)
        first = int(d["first"])
        notes0 = []
        if first not in seq:
            later = [i for i in seq if i >= first]
            notes0.append(f"câu truyện đầu tiên {first} không đọc được → {later[0] if later else seq[0]}")
            first = later[0] if later else seq[0]
        out, start = [], first
        for k, s0 in enumerate(d["shorts"][:n_max], 1):
            if start is None:
                break
            sh, err, notes = code_fix(s0, start, seq, by, cfg)
            if sh is None:
                out.append({"k": k, "short": None, "errors": err, "notes": notes, "raw": s0})
                break
            if not err:
                c, m = _cold(ctx, sh, by, k)
                sh["cold"] = {**c, **{"khop": m.get("khop"), "title_ok": m.get("title_ok"), "ly_do": m.get("ly_do", "")}}
                err = _cold_err(c, m)
            out.append({"k": k, "short": sh, "errors": err, "notes": notes, "raw": s0})
            start = sh["answer"]
        n_err = sum(len(r["errors"]) for r in out) + (0 if len([r for r in out if r["short"]]) >= n_min else 5)
        return {"off": sorted(off), "first": first, "seq": seq, "rows": out, "n_err": n_err, "notes": notes0}

    t0 = time.time()
    v1 = judge(ask(""))
    best, warnings = v1, []
    if v1["n_err"]:
        bad = [f"- Short {r['k']} (bắt đầu {r['short']['start'] if r['short'] else '?'}, end {r['raw'].get('end')}): "
               f"{'; '.join(r['errors'])}" for r in v1["rows"] if r["errors"]]
        retry = ("LẦN TRƯỚC TRƯỢT — dời điểm cắt hoặc đổi độ dài đúng các Short này (vẫn nối tiếp từ câu truyện đầu tiên, trả lại "
                 "TOÀN BỘ danh sách):\n" + "\n".join(bad or ["- số Short dùng được ít hơn tối thiểu"]) + "\n")
        v2 = judge(ask(retry))
        best = min((v1, v2), key=lambda v: v["n_err"])
        if best["n_err"]:
            warnings.append("chọn lại một lần vẫn còn lỗi — lấy bản tốt nhất (ít lỗi hơn)")
    shorts = []
    for r in best["rows"]:
        if not r["short"]:
            warnings.append(f"Short {r['k']} hỏng hẳn: {'; '.join(r['errors'])} — dừng ở đây")
            break
        sh = r["short"]
        shorts.append({"k": r["k"], **sh, "order": order(sh), "answer_text": by[sh["answer"]]["text"] if sh.get("answer") in by else "",
                       "notes": r["notes"], "warnings": r["errors"], "files": [by[i]["file"] for i in order(sh)]})
        if r["errors"]:
            warnings.append(f"Short {r['k']}: {'; '.join(r['errors'])}")
    P = {"version": 2, **_shas(st), "script_lines": len(read_text(st.p("script.txt")).splitlines()), "first": best["first"],
         "off_story": [{"id": i, "text": by[i]["text"]} for i in best["off"]], "skipped_label": [x["id"] for x in sp if x.get("label")],
         "shorts": shorts, "warnings": warnings + best["notes"], "seconds": round(time.time() - t0, 1)}
    lint = lint_plan(P, best["seq"], best["first"], cfg)
    P["lint"] = lint
    P["warnings"] += [f"lint: {x}" for x in lint]
    st.p("shorts").mkdir(exist_ok=True)
    write_json(st.p("shorts", "plan.json"), P)
    write_text(st.p("shorts", "plan.md"), plan_md(P, by))
    for w in P["warnings"]:
        log(f"  ⚠ {w}")
    log(f"✔ shorts/plan.json · {len(shorts)} Short · {P['seconds']} s")
    return P


def _shas(st: Story) -> dict:
    return {"script_sha": file_sha(st.p("script.txt")), "voice_sha": file_sha(st.p("voice", "lines.json"))}


def lint_saved(cfg: Config, st: Story) -> list[str]:
    """`titi qa`: kiểm lại shorts/plan.json đã lưu theo luật khúc liền (bản cũ version < 2 = lỗi: phải chọn lại)."""
    P = read_json(st.p("shorts", "plan.json"), default={}) or {}
    if P.get("version") != 2:
        return ["shorts/plan.json theo luật cũ (cắt ghép) — chạy lại `titi shorts`"]
    sp = speech(cfg, st)
    seq = story_ids(sp, {int(x["id"]) for x in P.get("off_story") or []})
    return lint_plan(P, seq, int(P.get("first") or (seq[0] if seq else 0)), cfg)


def ensure_plan(cfg: Config, st: Story) -> dict:
    """shorts/plan.json (bản khúc liền, version 2) còn đúng script.txt + giọng thì dùng lại; không thì chọn lại."""
    P = read_json(st.p("shorts", "plan.json"), default={}) or {}
    if P.get("version") == 2 and P.get("shorts") and all(P.get(k) == v for k, v in _shas(st).items()):
        log(f"  shorts/plan.json còn đúng kịch bản + giọng — dùng lại ({len(P['shorts'])} Short)")
        return P
    return plan(cfg, st)


def plan_md(P: dict, by: dict) -> str:
    L = ["# Shorts — lời đọc để duyệt (chưa dựng)", "",
         "Mỗi Short là một khúc truyện liền, đúng thứ tự kịch bản; Short sau bắt đầu ngay sau câu cuối Short trước.", ""]
    if P.get("off_story"):
        L += ["Bỏ qua (ngoài truyện): " + "; ".join(f"dòng {x['id']} «{x['text']}»" for x in P["off_story"]), ""]
    for s in P["shorts"]:
        L += [f"## Short {s['k']} · «{s['title']}» ({len(s['title'])} ký tự)", "",
              f"- Dòng {s['start']}–{s['end']} · {len(s['order'])} câu · thời lượng **{s['est_s']} s** (gốc {s['raw_s']} s) · "
              f"tốc độ ×{s['speed']:.2f} · nghỉ giữa câu {s['gap']:.2f} s",
              f"- Câu cuối: dòng {s['end']} — {by[s['end']]['text']}",
              f"- Câu lời giải (ngay sau, KHÔNG có trong Short): dòng {s['answer']} — {s['answer_text']}"]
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
        L += ["", "Lời đọc (nguyên văn, đúng thứ tự):", ""]
        for j, i in enumerate(s["order"]):
            L.append(f"{j + 1}. [dòng {i} · {by[i]['dur']:.1f} s] {by[i]['text']}")
        L.append("")
    if P["warnings"]:
        L += ["## Cảnh báo", ""] + [f"- {w}" for w in P["warnings"]] + [""]
    return "\n".join(L)
