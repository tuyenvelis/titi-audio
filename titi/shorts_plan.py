"""CHỌN SHORTS SAU GIỌNG — SHORT LÀ MỘT KHÚC TRUYỆN LIỀN (chủ kênh 02/12/2026, docs/RULES.md §7). Tách khỏi kịch bản: không mốc
[SHORT_*], không đọc lại giọng, không đổi script.txt, không đụng cổng G2. Một bản dùng chung YouTube Shorts + TikTok.

Vào: script.txt + voice/lines.json. Ra: shorts/plan.json + shorts/plan.md (lời đọc từng Short đúng thứ tự, để duyệt chữ).

- MỘT lượt opus (`prompts/shorts_pick.md`): câu ngoài truyện (`off_story`, chỉ câu [DẪN]), câu truyện đầu tiên (`first`), và 2–5
  Short theo thứ tự truyện, mỗi Short 1–3 phương án (`start` + `end` + `answer` + tiêu đề + tóm tắt). Không cắt ghép: Short = MỌI câu
  có giọng từ `start` tới `end`, chỉ bỏ câu ngoài truyện + câu nhắc kênh/nhãn; Short sau bắt đầu sau câu cuối Short trước.
- LUẬT HOOK (chủ kênh 06/12/2026, docs/RULES.md §7): MỘT lượt xét khúc chùng (lời dẫn liền > `shorts.slack_s`, `prompts/shorts_pace.md`)
  + MỘT lượt đọc nguội / xếp hạng mù câu mở 3 giây đầu trộn câu mở Short thắng thật của đối thủ (`prompts/shorts_hook.md`,
  `data/shorts_hooks.json`) → mỗi Short lấy phương án đạt có câu mở xếp hạng cao nhất; đủ Short đạt thì bỏ Short trượt.
- CODE kiểm + chỉnh (`code_fix`, `lint_plan`): câu lời giải phải là câu NGAY SAU câu cuối (không có trong Short) — lệch thì dời
  điểm cắt về ngay trước câu lời giải; trần `shorts.max_s` (179 s, tính cả lặng đầu/cuối) — quá thì tăng tốc đều cả Short (atempo, giữ cao độ) tối đa
  `max_speed` ×1,3, vẫn quá = lỗi; tiêu đề ≤ 30 ký tự, không từ bạo lực; 2–5 Short.
- Không đọc nguội CẢ Short (chủ kênh 05/12/2026), chỉ câu mở. Có Short không phương án nào đạt → chọn lại MỘT lần; vẫn trượt → lấy
  bản tốt nhất (ít trượt hơn) + cảnh báo, không dừng.
"""
from __future__ import annotations

import math
import re

from .adapt.common import Ctx, file_sha, text_sha, tpl
from .config import Config
from .project import Story
from .util import log, nfc, read_json, read_text, write_json, write_text

SPEECH = ("[DẪN]", "[NAM", "[NỮ")
TAG = re.compile(r"^\[[^\]]*\]\s*")


def S(cfg: Config) -> dict:
    d = {"count": [2, 5], "max_s": 179, "max_speed": 1.3, "title_max": 30,
         "violent": ["giết", "chết", "chém", "đâm"]}
    d = d | (cfg.pipeline.get("shorts") or {})
    if (cfg.pipeline.get("tts") or {}).get("raw"):
        d["max_speed"] = 1.0          # đọc thô (chủ kênh 18/12/2026): Short không tăng tốc giọng — dài quá trần thì cắt sớm hơn
    return d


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
    from .voice_scene import on
    if on(cfg):        # đọc theo khúc: mốc câu nối liền trong file khúc, nghỉ đã nằm trong tiếng (giữa khúc còn gaps.line)
        return 0.0
    return float(((cfg.pipeline.get("timeline") or {}).get("gaps") or {}).get("line", 0.28))


PRE_S, TAIL_S = 0.12, 0.25          # lặng đầu / cuối Short (kết ngang: dừng ngay sau câu cuối) — titi.shorts dựng đúng chừng này


def est(seq: list[int], by: dict, gap: float, speed: float = 1.0) -> float:
    """Độ dài Short như khi dựng: lặng đầu + câu + nghỉ giữa câu + lặng cuối (thiếu lặng thì Short 4 Số 1 ra 180,3 s > trần)."""
    return (PRE_S + sum(by[i]["dur"] for i in seq) + gap * max(0, len(seq) - 1) + TAIL_S) / speed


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
    """Kiểm kiểu lint (lúc chọn + `titi qa`): 2–5 Short; Short 1 không bắt đầu trước câu truyện đầu tiên; Short k không bắt đầu
    trước câu lời giải của Short k-1 (được bỏ qua đoạn giữa để mở bằng câu xung đột — chủ kênh 06/12/2026); mỗi Short = MỌI câu đọc liền nhau trong khoảng (không thiếu câu giữa, không lặp, không kéo lên); câu lời giải ngay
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
        if want is None or pos[ids[0]] < pos.get(want, 0):
            out.append(f"Short {x.get('k')}: bắt đầu ở {ids[0]}, trước {want}"
                       + (" (câu truyện đầu tiên)" if want == first else " (chồng lên Short trước)"))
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


def _script_view(sp: list[dict], R: dict | None = None) -> str:
    """id · giây · dòng; câu đạt LUẬT CỨNG câu mở (code kiểm, như lúc chọn) có dấu ★ — model chỉ được mở Short ở câu ★."""
    by = {x["id"]: x for x in sp}
    ids = [x["id"] for x in sp]
    ok = {i for k, i in enumerate(ids) if R is not None and not open_problems(ids[k:k + 2], by, R)}
    return "\n".join(f"{'★ ' if x['id'] in ok else ''}{x['id']} · {x['dur']:.1f} · {x['line']}" for x in sp)


HOOK_S = 3.0          # "3 giây đầu": câu đầu, thêm câu thứ hai nếu câu đầu ngắn hơn chừng này


def opening(ids: list[int], by: dict) -> list[int]:
    """Câu người lướt nghe trong ~3 giây đầu Short (đọc nguội chỉ thấy chừng này)."""
    return ids[:2] if len(ids) > 1 and by[ids[0]]["dur"] < HOOK_S else ids[:1]


def _hit(text: str, words) -> tuple[int, str]:
    """(vị trí, cụm) sớm nhất của một từ/cụm trong `words` (trọn từ, không phân biệt hoa thường); không có → (-1, "")."""
    t = nfc(text).lower()
    ps = [(m.start(), m.group()) for w in words if str(w).strip()
          for m in [re.search(rf"(?<!\w){re.escape(nfc(str(w)).lower())}(?!\w)", t)] if m]
    return min(ps, key=lambda x: (x[0], -len(x[1]))) if ps else (-1, "")


def _find(text: str, words) -> int:
    return _hit(text, words)[0]


PLAN_V = 5   # 5: đánh dấu ★ câu đạt luật mở, vai + thứ, xung đột gia đình (18/12/2026); 4: luật cứng câu mở siết (tên trần không đủ, cấm thoại mở — 06/12/2026) → kế hoạch cũ chọn lại


_ORDW = "Cả|Hai|Ba|Tư|Năm|Sáu|Bảy|Tám|Chín|Mười|Út"
KIN_ORD_CASE = re.compile(rf"(?<!\w)(?i:anh|chị|chú|thím|cô|cậu|mợ|dì|bác|em|con|ông|bà)\s+(?:{_ORDW})(?!\w)")


def open_problems(ids: list[int], by: dict, R: dict) -> list[str]:
    """LUẬT CỨNG câu mở Short (chủ kênh 06/12/2026, bài học Số 1; `shorts.open_rules`) — code kiểm, rỗng = đạt:
    - câu đầu có chủ thể gọi rõ VAI (vợ tôi, mẹ vợ…) — tên trần (Hằng, Trung) KHÔNG đủ: người nghe nguội không biết là ai
      (Số 2, 06/12/2026); không đại từ (nó, hắn, bà ấy…) khi chưa ai được nhắc trước nó;
    - không ẩn dụ / so sánh ("cả căn nhà như nổ tung");
    - KHÔNG mở bằng câu thoại (Số 2: thoại có chữ vai vẫn không rõ ai nói với ai — «Chồng cô mất sớm…») — câu mở là lời dẫn;
    - 3 giây đầu có hành động / xung đột cụ thể."""
    x = by[ids[0]]
    t = x["text"]
    rp, out = _find(t, R.get("roles") or []), []
    m = KIN_ORD_CASE.search(nfc(t))                      # vai + thứ trong nhà (anh Hai, chú Ba, thím Ba, cô Út) = gọi rõ vai
    if m and (rp < 0 or m.start() < rp):
        rp = m.start()
    pp, pw = _hit(t, R.get("pronouns") or [])
    if x["line"].startswith(("[NAM", "[NỮ")):
        out.append("mở bằng câu thoại (người nghe chưa biết ai nói với ai)")
    if rp < 0:
        out.append("câu đầu không gọi rõ vai ai (tên trần không đủ)")
    if pp >= 0 and (rp < 0 or rp > pp):
        out.append(f"mở bằng đại từ «{pw}» khi chưa ai được nhắc")
    plain = nfc(t).lower()
    for w in R.get("not_metaphor") or []:
        plain = re.sub(rf"(?<!\w){re.escape(nfc(str(w)).lower())}(?!\w)", " ", plain)
    if _find(plain, R.get("metaphor") or []) >= 0:
        out.append("câu đầu là ẩn dụ / so sánh (cần biết chuyện mới hiểu)")
    head = " ".join(by[i]["text"] for i in opening(ids, by))
    if _find(head, [*(R.get("action") or []), "bị"]) < 0:
        out.append("3 giây đầu chưa có hành động / xung đột cụ thể")
    return out


def fix_open(c: dict, start: int, seq: list[int], by: dict, cfg: Config, R: dict):
    """Câu mở trượt luật cứng → dời điểm bắt đầu tới câu đạt GẦN NHẤT phía sau (giữ điểm cắt). → (short, lỗi, ghi chú)."""
    sh, err, notes = code_fix(c, start, seq, by, cfg)
    if not sh:
        return sh, err, notes
    why = open_problems(sh["ids"], by, R)
    if not why:
        return sh, err, notes
    for k, i in enumerate(sh["ids"][1:], 1):
        if not open_problems(sh["ids"][k:], by, R):
            sh2, err2, notes2 = code_fix(c, i, seq, by, cfg)
            return sh2, err2, notes + notes2 + [f"câu mở dòng {start} trượt luật cứng ({'; '.join(why)}) → dời tới dòng {i}"]
    return sh, err + [f"không câu nào trong đoạn đạt luật cứng câu mở (dòng {start}: {'; '.join(why)})"], notes


def slack_runs(ids: list[int], by: dict, gap: float, slack_s: float) -> list[list[int]]:
    """Khúc lời dẫn liền (không thoại) dài hơn `slack_s` giây — ứng viên khúc chùng, model xét có sự việc mới không."""
    runs, cur = [], []
    for i in [*ids, None]:
        if i is not None and by[i]["line"].startswith("[DẪN]"):
            cur.append(i)
            continue
        if cur and sum(by[j]["dur"] for j in cur) + gap * (len(cur) - 1) > slack_s:
            runs.append(cur)
        cur = []
    return runs


def _num(x) -> int | None:
    return int(x) if str(x if x is not None else "").strip().isdigit() else None


def _winners() -> list[str]:
    """Câu mở của Short THẮNG thật của kênh đối thủ (data/shorts_hooks.json) — trộn vào xếp hạng mù như cách chấm tiêu đề."""
    from .util import ROOT
    d = read_json(ROOT / "data" / "shorts_hooks.json", default={}) or {}
    return [nfc(str(h["text"])).strip() for h in d.get("hooks") or [] if str(h.get("text") or "").strip()]


def _hook_judge(ctx, C: dict, texts: dict[str, str], seed: str) -> tuple[dict, list[str]]:
    """MỘT lượt: đọc nguội (chỉ câu mở) + xếp hạng mù trộn câu mở Short thắng thật. → ({key: {tiep, hieu, vi_sao, rank, of,
    above_winners, winners}}, cảnh báo)."""
    import random

    from . import resilience
    wins = _winners()[: int(C.get("hook_winners", 10))]
    pool = list(texts.items()) + [(f"w{i}", t) for i, t in enumerate(wins, 1)]
    random.Random(text_sha(seed + "shorts_hook")).shuffle(pool)
    alias = {f"h{i}": k for i, (k, _) in enumerate(pool, 1)}          # id mù: model không biết câu nào của kênh
    need = set(alias)

    def val(x):
        assert need <= {str(r.get("id")) for r in x.get("items") or []}, "items thiếu id"
        assert need <= {str(r) for r in x.get("order") or []}, "order thiếu id"
    res = resilience.optional("shorts.hook (đọc nguội + xếp hạng mù câu mở)", lambda: ctx.llm(
        tpl("shorts_hook", HOOKS="\n".join(f"{h} · {t}" for h, (_, t) in zip(alias, pool))), role="judge",
        model=C.get("judge_model"), step="shorts.hook", as_json=True, validate=val))
    if not res:
        return {}, ["chưa chấm được câu mở (model lỗi mãi) — chọn theo thứ tự model đề xuất"]
    items = {str(r.get("id")): r for r in res["items"]}
    order_ = list(dict.fromkeys(alias[str(h)] for h in res["order"] if str(h) in alias))
    pos = {k: n + 1 for n, k in enumerate(order_)}
    out = {}
    for h, k in alias.items():
        if k.startswith("w"):
            continue
        r = items.get(h) or {}
        rk = pos.get(k, len(pool))
        out[k] = {"text": texts[k], "tiep": bool(r.get("tiep")), "hieu": bool(r.get("hieu")), "vi_sao": str(r.get("vi_sao") or ""),
                  "rank": rk, "of": len(pool), "winners": len(wins),
                  "above_winners": sum(1 for w, p in pos.items() if w.startswith("w") and p > rk)}
    return out, []


def _pace_judge(ctx, C: dict, runs: dict[str, dict]) -> tuple[dict, list[str]]:
    """MỘT lượt: mỗi khúc lời dẫn liền > slack_s có sự việc mới không (chùng → loại phương án đó)."""
    from . import resilience
    if not runs:
        return {}, []
    need = set(runs)

    def val(x):
        assert need <= {str(r.get("id")) for r in x.get("runs") or []}, "runs thiếu id"
    body = "\n\n".join(f"{k} ({r['s']:.0f} s)\n  [trước] {r['before']}\n" + "\n".join(f"  {t}" for t in r["texts"])
                       for k, r in runs.items())
    res = resilience.optional("shorts.pace (khúc chùng)", lambda: ctx.llm(
        tpl("shorts_pace", RUNS=body, SLACK_S=f"{float(C.get('slack_s', 15)):g}"), role="judge", model=C.get("judge_model"),
        step="shorts.pace", as_json=True, validate=val))
    if not res:
        return {}, ["chưa xét được khúc chùng (model lỗi mãi) — không loại phương án nào vì chùng"]
    return {str(r.get("id")): {"chung": bool(r.get("chung")), "vi_sao": str(r.get("vi_sao") or "")} for r in res["runs"]}, []


def _candidates(d: dict, sp: list[dict], by: dict, cfg: Config, n_max: int) -> dict:
    """Bước code: câu ngoài truyện, câu truyện đầu tiên, mỗi Short 1–3 phương án đã code_fix (chưa xét thứ tự giữa các Short)."""
    off = {int(x) for x in d.get("off_story") or [] if str(x).strip().isdigit() and int(x) in by
           and by[int(x)]["line"].startswith("[DẪN]")}
    seq = story_ids(sp, off)
    first, notes0 = int(d["first"]), []
    if first not in seq:
        later = [i for i in seq if i >= first]
        notes0.append(f"câu truyện đầu tiên {first} không đọc được → {later[0] if later else seq[0]}")
        first = later[0] if later else seq[0]
    slots, follow = [], first
    for s0 in d["shorts"][:n_max]:
        cs = []
        for c in [c for c in (s0.get("candidates") or [s0]) if isinstance(c, dict)][:3]:
            s1 = _num(c.get("start"))           # không ghi start (kiểu cũ) = ngay sau Short trước
            start = follow if s1 is None else first if s1 < first else next((i for i in seq if i >= s1), None)
            if start is None:
                cs.append({"raw": c, "short": None, "errors": [f"start {s1} sau hết truyện"], "notes": []})
                continue
            sh, err, notes = fix_open(c, start, seq, by, cfg, S(cfg).get("open_rules") or {})
            if s1 is not None and start != s1:
                notes.append(f"start {s1} không đọc được / trước câu truyện đầu tiên → {start}")
            cs.append({"raw": c, "short": sh, "errors": err, "notes": notes})
        slots.append(cs)
        follow = next((c["short"]["answer"] for c in cs if c["short"] and c["short"]["answer"] is not None), follow)
    return {"off": sorted(off), "first": first, "seq": seq, "slots": slots, "notes": notes0}


def _select(v: dict, by: dict, gap: float, hook_of: dict, pace_of: dict, n_min: int) -> dict:
    """Mỗi Short: phương án đạt (code + không chồng Short trước + không khúc chùng + câu mở đủ hiểu) có câu mở xếp hạng cao nhất;
    không có phương án đạt → phương án ít lỗi nhất (ghi lỗi)."""
    pos = {i: k for k, i in enumerate(v["seq"])}
    rows, want, bad = [], pos[v["first"]], 0
    for k, cs in enumerate(v["slots"], 1):
        for c in cs:
            c["reject"] = list(c["errors"])
            if not c["short"]:
                continue
            sh = c["short"]
            c["hook"] = hook_of.get(c["open"])
            c["slack"] = [{"from": r[0], "to": r[-1], "s": round(sum(by[j]["dur"] for j in r) + gap * (len(r) - 1), 1),
                           **(pace_of.get(r) or {"chung": None, "vi_sao": "chưa xét"})} for r in c["runs"]]
            if pos[sh["start"]] < want:
                c["reject"].append(f"bắt đầu {sh['start']} chồng lên Short trước")
            c["reject"] += [f"khúc chùng dòng {x['from']}–{x['to']} ({x['s']:.0f} s): {x['vi_sao']}" for x in c["slack"] if x["chung"]]
            if c["hook"] and not c["hook"]["hieu"]:
                c["reject"].append(f"câu mở không đủ hiểu khi nghe nguội: {c['hook']['vi_sao']}")
        live = [c for c in cs if c["short"] and pos[c["short"]["start"]] >= want]
        if not live:
            rows.append({"k": k, "short": None, "errors": [r for c in cs for r in c["reject"]] or ["không có phương án"], "notes": [],
                         "alts": cs})
            bad += 1
            break
        best = min(live, key=lambda c: (len(c["reject"]), (c.get("hook") or {}).get("rank", 999)))
        bad += bool(best["reject"])
        rows.append({"k": k, "short": best["short"], "errors": best["reject"], "notes": best["notes"], "hook": best.get("hook"),
                     "slack": best.get("slack", []), "alts": [c for c in cs if c is not best]})
        nxt = best["short"]["answer"]
        if nxt is None or nxt not in pos:
            break
        want = pos[nxt]
    bad += 0 if len([r for r in rows if r["short"]]) >= n_min else 5
    return {**v, "rows": rows, "bad": bad}


def _alt_md(c: dict) -> str:
    sh, h = c.get("short") or {}, c.get("hook") or {}
    return (f"dòng {sh.get('start', c['raw'].get('start'))}–{sh.get('end', c['raw'].get('end'))}"
            + (f" · câu mở hạng {h['rank']}/{h['of']}" if h else "") + (f" — loại: {'; '.join(c['reject'])}" if c.get("reject") else ""))


def plan(cfg: Config, st: Story, name: str = "plan") -> dict:
    """Chọn Short theo luật hook (chủ kênh 06/12/2026): model đề xuất 1–3 phương án mỗi Short → code kiểm (liền, trần, lời giải
    ngay sau) → MỘT lượt xét khúc chùng (lời dẫn liền > slack_s) + MỘT lượt đọc nguội / xếp hạng mù câu mở (trộn câu mở Short thắng
    thật) → mỗi Short lấy phương án đạt có câu mở xếp hạng cao nhất. Có Short không phương án nào đạt → chọn lại MỘT lần."""
    import time
    C = S(cfg)
    ctx = Ctx(cfg, st, practice=st.practice, group="shorts")
    sp = speech(cfg, st)
    by = {x["id"]: x for x in sp}
    n_min, n_max = C["count"]
    gap, slack_s = gaps(cfg), float(C.get("slack_s", 15))
    base = dict(PEOPLE=_people(st), SCRIPT=_script_view(sp, C.get("open_rules") or {}), N_MIN=str(n_min), N_MAX=str(n_max), MAX_S=str(int(C["max_s"])),
                MAX_SPEED=f"{float(C['max_speed']):.1f}".replace(".", ","), VIOLENT=", ".join(C["violent"]))

    def val(d):
        assert isinstance(d.get("shorts"), list) and d["shorts"], "thiếu shorts"
        assert str(d.get("first") or "").strip().isdigit(), "thiếu first"

    def ask(retry: str) -> dict:
        return ctx.llm(tpl("shorts_pick", RETRY=retry, **base), role="shorts", step="shorts pick" + (" r2" if retry else ""),
                       as_json=True, validate=val)

    def run(d: dict) -> dict:
        v = _candidates(d, sp, by, cfg, n_max)
        pos = {i: k for k, i in enumerate(v["seq"])}
        runs, opens = {}, {}
        for c in (c for cs in v["slots"] for c in cs if c["short"]):
            c["runs"] = [tuple(r) for r in slack_runs(c["short"]["ids"], by, gap, slack_s)]
            runs.update({r: None for r in c["runs"]})
            c["open"] = tuple(opening(c["short"]["ids"], by))
            opens.setdefault(c["open"], " ".join(by[i]["text"] for i in c["open"]))
        rk = {f"r{n}": r for n, r in enumerate(runs, 1)}
        pace, w1 = _pace_judge(ctx, C, {k: {"s": sum(by[j]["dur"] for j in r) + gap * (len(r) - 1), "texts": [by[j]["text"] for j in r],
                                             "before": by[v["seq"][pos[r[0]] - 1]]["text"] if pos[r[0]] else "(đầu truyện)"}
                                        for k, r in rk.items()})
        ok_ = {f"o{n}": o for n, o in enumerate(opens, 1)}
        hook, w2 = _hook_judge(ctx, C, {k: opens[o] for k, o in ok_.items()}, st.id)
        out = _select(v, by, gap, {o: hook.get(k) for k, o in ok_.items()}, {r: pace.get(k) for k, r in rk.items()}, n_min)
        out["warns"] = w1 + w2
        out["unjudged"] = bool(rk and not pace) + bool(ok_ and not hook)     # chưa chấm được thì không được coi là "ít lỗi hơn"
        return out

    t0 = time.time()
    v1 = run(ask(""))
    best, warnings = v1, []
    if v1["bad"]:
        bad = [f"- Short {r['k']}: " + "; ".join(r["errors"] or ["—"]) for r in v1["rows"] if r["errors"] or not r["short"]]
        retry = ("LẦN TRƯỚC TRƯỢT — đổi phương án đúng các Short này (câu mở xung đột khác / đoạn khác không chùng / điểm cắt khác), "
                 "trả lại TOÀN BỘ danh sách:\n" + "\n".join(bad or ["- số Short dùng được ít hơn tối thiểu"]) + "\n")
        v2 = run(ask(retry))
        best = min((v1, v2), key=lambda v: (v["unjudged"], v["bad"]))
        if best["bad"]:
            warnings.append("chọn lại một lần vẫn còn Short trượt luật — lấy bản tốt nhất (ít trượt hơn)")
    shorts = []
    clean = sum(1 for r in best["rows"] if r["short"] and not r["errors"])
    for r in best["rows"]:
        if not r["short"]:
            warnings.append(f"Short {r['k']} hỏng hẳn: {'; '.join(r['errors'])} — dừng ở đây")
            break
        if r["errors"] and clean >= n_min:        # đủ Short đạt luật thì bỏ Short trượt, không lấp chỗ
            warnings.append(f"bỏ Short {r['k']} «{r['short']['title']}» (trượt: {'; '.join(r['errors'])}) — đã đủ {clean} Short đạt")
            continue
        sh = r["short"]
        shorts.append({"k": len(shorts) + 1, **sh, "order": order(sh), "answer_text": by[sh["answer"]]["text"] if sh.get("answer") in by else "",
                       "notes": r["notes"], "warnings": r["errors"], "files": [by[i]["file"] for i in order(sh)],
                       "hook": r.get("hook"), "slack": r.get("slack", []), "alts": [_alt_md(c) for c in r.get("alts", [])]})
        if r["errors"]:
            warnings.append(f"Short {r['k']}: {'; '.join(r['errors'])}")
    P = {"version": PLAN_V, **_shas(st), "script_lines": len(read_text(st.p("script.txt")).splitlines()), "first": best["first"],
         "off_story": [{"id": i, "text": by[i]["text"]} for i in best["off"]], "skipped_label": [x["id"] for x in sp if x.get("label")],
         "shorts": shorts, "warnings": warnings + best["notes"] + best["warns"], "seconds": round(time.time() - t0, 1)}
    lint = lint_plan(P, best["seq"], best["first"], cfg)
    P["lint"] = lint
    P["warnings"] += [f"lint: {x}" for x in lint]
    st.p("shorts").mkdir(exist_ok=True)
    write_json(st.p("shorts", f"{name}.json"), P)
    write_text(st.p("shorts", f"{name}.md"), plan_md(P, by))
    for s in shorts:
        h = s.get("hook") or {}
        log(f"  Short {s['k']} «{s['title']}» dòng {s['start']}–{s['end']} · {s['est_s']} s"
            + (f" · câu mở hạng {h['rank']}/{h['of']} (trên {h['above_winners']}/{h['winners']} Short thắng)" if h else ""))
    for w in P["warnings"]:
        log(f"  ⚠ {w}")
    log(f"✔ shorts/{name}.json · {len(shorts)} Short · {P['seconds']} s")
    return P


def _shas(st: Story) -> dict:
    """Kế hoạch Short (điểm cắt do model chọn theo mạch truyện) chỉ phụ thuộc CHỮ kịch bản. Độ dài câu đổi (đọc lại câu nghi lỗi)
    → `retime` tính lại tốc độ theo trần; vượt trần kể cả ở tốc độ tối đa mới chọn lại (chủ kênh 05/12/2026)."""
    return {"script_sha": file_sha(st.p("script.txt"))}


def lint_saved(cfg: Config, st: Story) -> list[str]:
    """`titi qa`: kiểm lại shorts/plan.json đã lưu theo luật khúc liền (bản cũ version < 2 = lỗi: phải chọn lại)."""
    P = read_json(st.p("shorts", "plan.json"), default={}) or {}
    if P.get("version") not in (2, 3, PLAN_V):
        return ["shorts/plan.json theo luật cũ (cắt ghép) — chạy lại `titi shorts`"]
    sp = speech(cfg, st)
    seq = story_ids(sp, {int(x["id"]) for x in P.get("off_story") or []})
    return lint_plan(P, seq, int(P.get("first") or (seq[0] if seq else 0)), cfg)


def ensure_plan(cfg: Config, st: Story) -> dict:
    """shorts/plan.json (bản khúc liền, version PLAN_V) còn đúng script.txt thì dùng lại điểm cắt (tính lại tốc độ); không thì chọn lại."""
    P = read_json(st.p("shorts", "plan.json"), default={}) or {}
    if P.get("version") == PLAN_V and P.get("shorts") and P.get("script_sha") == _shas(st)["script_sha"]:
        if retime(cfg, st, P):
            log(f"  shorts/plan.json còn đúng kịch bản — dùng lại điểm cắt ({len(P['shorts'])} Short)")
            return P
    return plan(cfg, st)


def retime(cfg: Config, st: Story, P: dict) -> bool:
    """Giữ điểm cắt đã chọn, tính lại tốc độ / độ dài theo trần hiện hành (đổi `shorts.max_s` không cần chọn lại bằng model).
    Có Short vượt trần kể cả ở tốc độ tối đa → False (chọn lại)."""
    C = S(cfg)
    by = {x["id"]: x for x in speech(cfg, st)}
    mx, top, changed = float(C["max_s"]), float(C["max_speed"]), False
    for s in P["shorts"]:
        raw = est(s["order"], by, float(s["gap"]))
        speed = min(top, math.ceil(raw / mx * 1000) / 1000) if raw > mx else 1.0
        dur = round(raw / speed, 1)
        if dur > mx + 0.05:
            return False
        if (speed, dur) != (s["speed"], s["est_s"]):
            log(f"  Short {s['k']}: tính lại theo trần {mx:.0f} s → ×{speed:.3f}, {dur} s (trước ×{s['speed']}, {s['est_s']} s)")
            s.update(speed=speed, est_s=dur, raw_s=round(raw, 1))
            changed = True
    if changed:
        write_json(st.p("shorts", "plan.json"), P)
        write_text(st.p("shorts", "plan.md"), plan_md(P, by))
    return True


def plan_md(P: dict, by: dict) -> str:
    L = ["# Shorts — lời đọc để duyệt (chưa dựng)", "",
         "Mỗi Short là một khúc truyện liền, đúng thứ tự kịch bản, mở bằng câu xung đột (luật hook 06/12/2026); Short sau bắt đầu "
         "sau câu cuối Short trước.", ""]
    if P.get("off_story"):
        L += ["Bỏ qua (ngoài truyện): " + "; ".join(f"dòng {x['id']} «{x['text']}»" for x in P["off_story"]), ""]
    for s in P["shorts"]:
        L += [f"## Short {s['k']} · «{s['title']}» ({len(s['title'])} ký tự)", "",
              f"- Dòng {s['start']}–{s['end']} · {len(s['order'])} câu · thời lượng **{s['est_s']} s** (gốc {s['raw_s']} s) · "
              f"tốc độ ×{s['speed']:.2f} · nghỉ giữa câu {s['gap']:.2f} s",
              f"- Câu cuối: dòng {s['end']} — {by[s['end']]['text']}",
              f"- Câu lời giải (ngay sau, KHÔNG có trong Short): dòng {s['answer']} — {s['answer_text']}"]
        if s.get("gist"):
            L.append(f"- Theo kịch bản: {s['gist']}")
        h = s.get("hook")
        if h:
            L.append(f"- Câu mở (3 giây đầu): «{h['text']}» — xếp hạng mù {h['rank']}/{h['of']}, trên {h['above_winners']}/"
                     f"{h['winners']} câu mở Short thắng của đối thủ · đọc nguội: {'muốn nghe tiếp' if h['tiep'] else 'không muốn nghe tiếp'}"
                     f", {'hiểu' if h['hieu'] else 'KHÔNG hiểu'} — {h['vi_sao']}")
        for x in s.get("slack") or []:
            L.append(f"- Lời dẫn liền dòng {x['from']}–{x['to']} ({x['s']:.0f} s): {'CHÙNG' if x['chung'] else 'có sự việc mới'} — {x['vi_sao']}")
        for a in s.get("alts") or []:
            L.append(f"- Phương án khác: {a}")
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
