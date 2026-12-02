"""Mục 6–7 — ĐỌC TOÀN TRUYỆN + sửa theo câu; MỞ ĐẦU + CÂU TREO + SHORTS; kiểm code cuối (docs/ADAPT.md).

- Đọc toàn truyện: 1 lượt model mạnh (2 lượt khi kịch bản dài hơn review.max_chars, cắt ở ranh giới cảnh) → lỗi mạch theo id câu
  (thời gian / tiền / ai biết gì / lặp ý / lộ trước / nhân vật không rõ) → sửa theo câu 1 vòng (translate.fix_lines).
- Mở đầu + câu treo: CODE đặt [AD_BREAK] ở ranh giới cảnh ([BEAT:n]) gần mỗi open.ad_break_every_min phút; MỘT lượt model:
  mặc định LÀM SẮC vài câu đầu của chính truyện tại chỗ (thay theo id, không thêm tình tiết, KHÔNG chèn đoạn mở đầu riêng); chỉ
  khi phút đầu không có câu móc VÀ đã có toàn truyện mới trích một đoạn từ cảnh sau hồi 1 làm mở đầu ([BEAT:0]); sửa đúng câu ngay
  trước mỗi [AD_BREAK] thành câu treo; chọn đoạn Shorts. Chèn / thay theo id câu (linefix) — không viết lại hồi.
  Kiểm code: câu mở đầu giống ≥ open.dup_ratio một câu trong open.dup_window_min phút ngay sau → lỗi chặn.
"""
from __future__ import annotations

import re

from ..util import ROOT, log, nfc, read_yaml
from . import hard
from .common import SPEECH, Ctx, acfg, bench_thresholds, quote_in, speech_text, tpl
from .linefix import LineFixError, apply_fixes, insert_lines
from .translate import MARK, fix_lines, loc_brief

REVIEW_TYPES = {"thời_gian", "tiền", "ai_biết", "lặp_ý", "lộ_trước", "nhân_vật_không_rõ", "mâu_thuẫn_khác"}


def plain(lines: list[str]) -> list[str]:
    return [MARK.sub("", l).rstrip() for l in lines]


def _numbered(lines: list[str], a: int = 1) -> str:
    return "\n".join(f"{i} · {l}" for i, l in enumerate(lines, a))


def _halves(lines: list[str], max_chars: int) -> list[tuple[int, int]]:
    """[(id đầu, id cuối)] — cả truyện, hoặc 2 nửa cắt ở dòng [BEAT:n] gần giữa nhất."""
    if sum(len(l) + 8 for l in lines) <= max_chars:
        return [(1, len(lines))]
    beats = [i for i, l in enumerate(lines, 1) if l.startswith("[BEAT:")] or [len(lines) // 2]
    mid = min(beats, key=lambda i: abs(i - len(lines) / 2))
    return [(1, mid - 1), (mid, len(lines))]


# ---------------- 6: đọc toàn truyện ----------------
def review_story(ctx: Ctx, loc: dict, lines: list[str]) -> list[dict]:
    pl = plain(lines)
    out = []
    for k, (a, b) in enumerate(_halves(pl, int((acfg().get("review") or {}).get("max_chars", 140000))), 1):
        def val(d):
            assert isinstance(d.get("issues"), list), "thiếu issues"
        d = ctx.llm(tpl("adapt_review", LOC=loc_brief(loc), SCRIPT=_numbered(pl[a - 1:b], a)), role="review", step=f"review r{k}",
                    as_json=True, validate=val)
        for i in d.get("issues") or []:
            try:
                lid = int(i.get("id") or 0)
            except (TypeError, ValueError):
                lid = 0
            typ = str(i.get("type") or "")
            sev = i.get("severity") if i.get("severity") in ("S1", "S2", "S3") else "S3"
            q = str(i.get("quote") or "")
            note = ""
            if not a <= lid <= b or typ not in REVIEW_TYPES:
                sev, note = "S4", " (id/loại ngoài tập đóng — không tính)"
            elif q and not quote_in(q, pl[lid - 1]):
                sev, note = "S4", " (trích không đúng nguyên văn câu đó — không tính)"
            out.append({"check": f"đọc:{typ}", "severity": sev, "msg": f"{typ}: {i.get('problem')}{note}", "fix": str(i.get("fix") or ""),
                        "line": lid if a <= lid <= b else 0, "other": i.get("other_id"), "quote": q})
    return out


# ---------------- 7: AD_BREAK + mở đầu + câu treo + Shorts ----------------
def line_times(cfg, lines: list[str]) -> list[float]:
    """Giây ước tính lúc bắt đầu mỗi dòng (theo tts.syllables_per_minute)."""
    from ..lint import estimate_times
    from ..script import parse
    sc = parse("\n".join(lines) + "\n")
    ts = estimate_times(sc, cfg.pipeline["tts"]["syllables_per_minute"], cfg.pipeline["timeline"]["gaps"])
    by = {e.lineno: ts[i] for i, e in enumerate(sc.events)}
    out, last = [], 0.0
    for i in range(1, len(lines) + 1):
        last = by.get(i, last)
        out.append(last)
    return out


def ad_break_points(cfg, lines: list[str]) -> list[int]:
    """id các dòng [BEAT:n] (n>0) sẽ có [AD_BREAK] chèn ngay trước — gần mốc k × every phút, cách nhau ≥ rules.ad_break_min_gap_min."""
    O = acfg().get("open") or {}
    every = float(O.get("ad_break_every_min", 9)) * 60
    ts = line_times(cfg, lines)
    total = ts[-1] if ts else 0
    beats = [(i, ts[i - 1]) for i, l in enumerate(lines, 1) if l.startswith("[BEAT:") and not l.startswith("[BEAT:0]")]
    gap = float(cfg.pipeline["rules"].get("ad_break_min_gap_min", 6)) * 60
    picks, k = [], 1
    while k * every < total - 120 and beats:
        i, t = min(beats, key=lambda x: abs(x[1] - k * every))
        if (not picks or t - picks[-1][1] >= gap) and t > 60 and i not in [p[0] for p in picks]:
            picks.append((i, t))
        k += 1
    return [i for i, _ in picks]


def cliff_ids(lines: list[str], points: list[int]) -> list[int]:
    out = []
    for p in points:
        j = next((j for j in range(p - 1, 0, -1) if lines[j - 1].startswith(SPEECH)), None)
        if j:
            out.append(j)
    return out


def _hook_n() -> str:
    h = bench_thresholds().get("hook_sentences") or {}
    return f"{int(h['min'])}–{int(round(h['max']))}" if h else "khoảng mười lăm đến hai mươi"


def _scene_code_at(lines: list[str], lid: int) -> str:
    for j in range(min(lid, len(lines)), 0, -1):
        m = re.match(r"^\[SCENE:([^\]]+)\]", lines[j - 1])
        if m:
            return m[1]
    return "office_open"


def _new_blocks(recheck, old: list[str], new: list[str], fixes: dict, where: dict) -> set[int]:
    """id câu được thay mà bản thay làm PHÁT SINH lỗi chặn đo bằng code (lỗi chưa có ở câu cũ)."""
    if not recheck or not fixes:
        return set()
    before = {f.get("line") for f in recheck(old)}
    after = {f.get("line") for f in recheck(new)}
    return {k for k in fixes if any(x in after for x in where[k]) and k not in before}


def finalize(ctx: Ctx, loc: dict, body: list[str], partial: bool = False, comment: list[str] | None = None,
             recheck=None) -> tuple[list[str], dict]:
    """body (không ⟦n⟧) → kịch bản cuối. comment: lời bình cuối tập (commentary.make), chèn sau truyện, trước câu nhãn + câu kết.
    recheck(lines) → lỗi chặn đo bằng code (line = id dòng): câu làm sắc / câu treo nào làm phát sinh lỗi chặn mới thì giữ câu cũ
    (như mọi bước sửa theo câu; chủ kênh 02/12/2026 sau p002 — câu treo "Em chưa biết…" lọt cổng xưng hô).
    → (dòng, báo cáo {points, cliffs, open, shorts, warnings})."""
    cfg, st = ctx.cfg, ctx.st
    O = acfg().get("open") or {}
    label = cfg.channel["label"]
    closing = str(cfg.channel.get("closing") or "").strip()
    body = [l for l in body if l.strip() and l.strip() != "[AD_BREAK]" and not (l.startswith("[DẪN]") and label.lower() in l.lower())
            and not (closing and l.strip() == f"[DẪN] {closing}")]
    points = ad_break_points(cfg, body)
    cids = cliff_ids(body, points)
    lo, hi = O.get("short_lines", [6, 18])
    rep = {"ad_breaks": len(points), "cliffs": [], "open": 0, "sharpened": [], "has_hook": None, "shorts": [], "warnings": []}
    sharpen = [i for i, l in enumerate(body, 1) if l.startswith(SPEECH)][: int(O.get("sharpen_lines", 6))]
    ts0 = line_times(cfg, body)
    min_id = next((i for i, t in enumerate(ts0, 1) if t >= float(O.get("excerpt_min_frac", 0.25)) * (ts0[-1] if ts0 else 0)), len(body))
    fallback = "" if partial else (
        f"   ĐOẠN TRÍCH (chỉ khi has_hook = false): trích {_hook_n()} câu gần nguyên văn từ MỘT cảnh có mọi id ≥ {min_id} (sau hồi 1) —\n"
        "   khoảnh khắc căng nhất, dừng ở chỗ treo, rồi một câu dẫn đưa người nghe quay về đầu chuyện; không lộ kết cục. Mỗi câu ghi\n"
        "   \"ids\" = id dòng truyện mà câu đó lấy ý (câu dẫn quay về: ids rỗng). has_hook = true thì \"open\": {\"lines\": []}.\n")

    def val(d):
        assert isinstance(d.get("open") or {}, dict) and isinstance((d.get("open") or {}).get("lines", []), list), "open.lines phải là list"
        assert isinstance(d.get("sharpen") or {}, dict), "sharpen phải là object"
        assert isinstance(d.get("cliffs", {}), dict), "cliffs phải là object"
    d = ctx.llm(tpl("adapt_open", LOC=loc_brief(loc), SCRIPT=_numbered(body), SHARPEN_IDS=", ".join(map(str, sharpen)),
                    OPEN_FALLBACK=fallback, CLIFF_IDS=", ".join(map(str, cids)) or "(không có)",
                    SHORTS=str(O.get("shorts", 2)), SHORT_LINES=f"{lo}–{hi}"), role="open", step="open", as_json=True, validate=val)
    rep["has_hook"] = d.get("has_hook")
    # làm sắc mở đầu tại chỗ + câu treo: thay đúng các câu được phép (id), câu khác giữ nguyên
    fixes, allowed = {}, set(cids) | set(sharpen)
    for src_key in ("sharpen", "cliffs"):
        for k, v in (d.get(src_key) or {}).items():
            if str(k).strip().isdigit() and str(v).strip() and int(k) in (sharpen if src_key == "sharpen" else cids):
                if nfc(str(v)).strip() != body[int(k) - 1]:
                    fixes[int(k)] = nfc(str(v)).strip()
    where = {i: [i] for i in range(1, len(body) + 1)}
    try:
        new, where = apply_fixes(body, fixes, allowed)
        bad = [x for k in fixes for x in where[k] if not new[x - 1].startswith(SPEECH)]
        if bad:
            raise LineFixError(f"câu sửa không đúng tag lời (dòng {bad})")
        worse = _new_blocks(recheck, body, new, fixes, where)
        if worse:
            rep["warnings"].append(f"giữ câu cũ ở {sorted(worse)}: bản làm sắc / câu treo sinh lỗi chặn đo bằng code")
            fixes = {k: v for k, v in fixes.items() if k not in worse}
            new, where = apply_fixes(body, fixes, allowed)
        body = new
        rep["cliffs"] = sorted(k for k in fixes if k in cids)
        rep["sharpened"] = sorted(k for k in fixes if k in sharpen)
    except LineFixError as e:
        rep["warnings"].append(f"làm sắc mở đầu / câu treo bị hủy: {e}")
        where = {i: [i] for i in range(1, len(body) + 1)}
    first = {i: v[0] for i, v in where.items()}
    last = {i: v[-1] for i, v in where.items()}
    ins: dict[int, list[str]] = {}
    pre: dict[int, list[str]] = {}       # SHORT_END phải đứng trước AD_BREAK / SHORT_START ở cùng vị trí
    # Shorts
    taken: list[tuple[int, int]] = []
    for k, s in enumerate(d.get("shorts") or [], 1):
        try:
            a, b = int(s.get("from")), int(s.get("to"))
        except (TypeError, ValueError, AttributeError):
            continue
        if not (a in first and b in last and a <= b):
            rep["warnings"].append(f"Shorts {s} ngoài phạm vi")
            continue
        A, B = first[a], last[b]
        nsp = sum(1 for l in body[A - 1:B] if l.startswith(SPEECH))
        if not lo <= nsp <= hi + 2 or any(not (B < x or A > y) for x, y in taken) or any(A < first[p] <= B for p in points):
            rep["warnings"].append(f"Shorts {a}–{b} bị bỏ ({nsp} câu / chồng đoạn khác / qua điểm quảng cáo)")
            continue
        n = len(taken) + 1
        taken.append((A, B))
        ins.setdefault(A, []).append(f"[SHORT_START:{n}]")
        pre.setdefault(B + 1, []).append(f"[SHORT_END:{n}]")
        rep["shorts"].append([a, b])
    # AD_BREAK + câu nhắc kênh (sau AD_BREAK đầu tiên ≥ rules.channel_mention_after_min)
    ts = line_times(cfg, body)
    after = float(cfg.pipeline["rules"].get("channel_mention_after_min", 8)) * 60
    mention = False
    for p in points:
        P = first[p]
        add = ["[AD_BREAK]"]
        if not mention and ts[P - 1] >= after:
            add.append(f"[DẪN] Bạn đang nghe {label}.")
            mention = True
        ins[P] = add + ins.get(P, [])
    # đoạn trích mở đầu (trước truyện) — CHỈ khi phút đầu không có câu móc và đã có toàn truyện; ids phải ở sau hồi 1
    op = (d.get("open") or {}) if (not partial and d.get("has_hook") is False) else {}
    ol, ok = [], True
    for x in op.get("lines") or []:
        line = nfc(str((x or {}).get("line") or "")).strip()
        ids = [int(i) for i in (x or {}).get("ids") or [] if str(i).isdigit()]
        if not line.startswith(SPEECH) or any(i not in first or i < min_id for i in ids):
            ok = False
            break
        ol.append(line)
    if ok and ol:
        sid = int(op.get("scene_id") or 0) if str(op.get("scene_id") or "").isdigit() else 0
        ins[1] = ["[BEAT:0]", f"[SCENE:{_scene_code_at(body, first.get(sid, 1))}]", "[NL:TĂNG]"] + ol + ins.get(1, [])
        rep["open"] = len(ol)
    elif op.get("lines"):
        rep["warnings"].append("đoạn mở đầu bị bỏ (sai tag hoặc ids không có trong truyện)")
    for k, v in pre.items():
        ins[k] = v + ins.get(k, [])
    out = insert_lines(body, ins)
    if comment:                       # lời bình cuối tập: sau truyện, trước câu nhãn + câu kết cố định
        out += ["[NGẮT:1.0]"] + list(comment)
        rep["comment"] = len(comment)
    out.append(f"[DẪN] Đây là {label}, bài tập luyện chuyển thể." if st.practice else f"[DẪN] Đây là {label}, truyện số "
               f"{__import__('titi.textnorm', fromlist=['read_int']).read_int(st.index)}.")
    if closing:                       # câu kết cố định (channel.yaml → closing): code chèn, không qua dịch / kiểm
        out.append(f"[DẪN] {closing}")
    return out, rep


# ---------------- kiểm code cuối ----------------
def slogan_ending(text: str, skip: set[str] | None = None) -> list[dict]:
    """skip: lời các câu bình cuối tập — không xét (luật cấm kết khẩu hiệu áp cho đoạn kết của TRUYỆN)."""
    pats = [nfc(p).lower() for p in (acfg().get("ending") or {}).get("slogan_patterns") or []]
    sp = [(i, l) for i, l in enumerate(text.splitlines(), 1) if l.startswith(SPEECH)]
    closing = str((read_yaml(ROOT / "config" / "channel.yaml") or {}).get("closing") or "").strip()   # câu kết cố định: không xét
    tail = [(i, l) for i, l in sp if "ti ti audio" not in l.lower() and speech_text(l).strip() != closing
            and speech_text(l).strip() not in (skip or set())][-8:]
    out = []
    for i, l in tail:
        low = nfc(speech_text(l)).lower()
        p = next((p for p in pats if p in low), None)
        if p:
            out.append({"check": "kết_khẩu_hiệu", "severity": "chặn", "msg": f"kết bằng khẩu hiệu/bài học ('{p}')", "line": i,
                        "quote": speech_text(l)[:80]})
    return out


def final_checks(ctx: Ctx, text: str, loc: dict, bible: dict, partial: bool = False) -> list[dict]:
    """Kiểm code trên kịch bản cuối: lint đầy đủ (tag, mã, gia phả, xưng hô, Shorts, vòng lặp…), dấu vết Trung, tên lạ, từ ngoại
    lai, số bằng chữ, tiền đúng bảng, kết khẩu hiệu. `line` = số dòng trong script.txt."""
    F = []
    for f in hard.lint_issues(ctx.cfg, text, bible, None, None, index=None if ctx.st.practice else ctx.st.index):
        if partial and ("mở mà không đóng" in f["msg"] or f["check"] in ("lint:kết", "lint:thời_lượng")):
            f["severity"] = "S4"
        if f["check"] == "lint:gọi_tên_lẻ":     # đã qua một vòng sửa theo câu ở lượt dịch: còn lại = cảnh báo, không chặn
            f["severity"] = "S2"
        F.append(f)
    sp = [(i, l) for i, l in enumerate(text.splitlines(), 1) if l.startswith(SPEECH)]
    F += hard.han_traces(sp) + hard.cn_traces(sp) + hard.strange_names(sp, loc) + hard.latin_readings(sp, loc)
    F += hard.digits(sp) + hard.money_in_table(sp, loc)
    from .viet import script_issues
    F += script_issues(sp, loc)                 # họ thống nhất, đơn vị tiền, cụm thời cổ (lưới an toàn ở G2)
    F += opening_dup(ctx.cfg, text)
    if not partial:
        from .commentary import comment_texts
        F += slogan_ending(text, comment_texts(ctx))
        from .commentary import law_problem   # lời bình không nhắc điều luật (chủ kênh 02/12/2026): câu nhắc luật → lỗi chặn, sửa theo câu
        cm = comment_texts(ctx)
        for i, l in enumerate(text.splitlines(), 1):
            s = l[len("[DẪN]"):].strip() if l.startswith("[DẪN]") else ""
            if s and s in cm and law_problem(s):
                F.append({"check": "lời_bình_luật", "severity": "chặn", "msg": law_problem(s), "line": i, "quote": s[:80],
                          "fix": "nói về nhân vật và câu chuyện, bỏ điều luật / tội danh / mức án"})
    return F


def opening_dup(cfg, text: str) -> list[dict]:
    """Đoạn mở đầu ([BEAT:0]) lặp cảnh ngay sau: câu mở đầu giống ≥ open.dup_ratio một câu trong open.dup_window_min phút sau
    đoạn mở đầu → lỗi chặn (người nghe nghe một chuyện hai lần liền)."""
    from difflib import SequenceMatcher
    O = acfg().get("open") or {}
    lines = text.splitlines()
    if not any(l.startswith("[BEAT:0]") for l in lines):
        return []
    end = next((i for i, l in enumerate(lines) if re.match(r"^\[BEAT:[1-9]", l)), len(lines))
    ts = line_times(cfg, lines)
    win = float(O.get("dup_window_min", 5)) * 60
    th = float(O.get("dup_ratio", 0.8))
    after = [(j + 1, nfc(speech_text(l)).lower()) for j, l in enumerate(lines[end:], end)
             if l.startswith(SPEECH) and ts[j] - (ts[end] if end < len(ts) else 0) <= win]
    out = []
    for i, l in enumerate(lines[:end], 1):
        if not l.startswith(SPEECH):
            continue
        a = nfc(speech_text(l)).lower()
        if len(a.split()) < 4:
            continue
        hit = max(((SequenceMatcher(None, a, b).ratio(), j) for j, b in after), default=(0.0, 0))
        if hit[0] >= th:
            out.append({"check": "mở_đầu_lặp", "severity": "chặn", "line": i, "quote": speech_text(l)[:80],
                        "msg": f"câu mở đầu giống {hit[0]:.0%} dòng {hit[1]} ngay sau — đoạn mở đầu lặp cảnh"})
    return out


def scene_lines(text: str) -> dict[int, list[tuple[int, str]]]:
    """{cảnh: [(dòng, nội dung)]} theo [BEAT:n]."""
    out: dict[int, list[tuple[int, str]]] = {}
    cur = None
    for i, l in enumerate(text.splitlines(), 1):
        m = re.match(r"^\[BEAT:(\d+)\]", l)
        if m:
            cur = int(m[1])
        if cur is not None:
            out.setdefault(cur, []).append((i, l))
    return out


_ = log
