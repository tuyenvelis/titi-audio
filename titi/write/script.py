"""Bước 4–6 của luồng sáng tác (docs/RULES.md §2.8): viết theo cảnh → kiểm kịch bản (code + một lượt model đọc độc lập, không đưa
dàn) → sai câu nào sửa câu đó, một vòng → lời bình, câu nhãn, câu nhắc kênh, AD_BREAK (titi/adapt/review.finalize như hiện tại).
"""
from __future__ import annotations

import json
import re
from datetime import date

from ..util import ROOT, log, nfc, read_text
from ..adapt import hard
from ..adapt.common import SPEECH, quote_in, speech_text, tpl
from ..adapt.linefix import LineFixError, apply_fixes
from . import check as CK
from .rules import rules_text

READ_TYPES = {"logic", "khó_hiểu", "mâu_thuẫn", "nhạt", "câu_chữ", "người_nghe_lạc", "khác"}
SCENES_PER_CALL = 2


def syntax(emotions: str) -> str:
    """Khối CÚ PHÁP tag lấy nguyên từ prompts/adapt_translate.md (một nguồn duy nhất, khớp titi/script.py) — bỏ dấu phủ ⟦n⟧ của
    luồng dịch."""
    t = (ROOT / "prompts" / "adapt_translate.md").read_text(encoding="utf-8")
    blk = t[t.index("CÚ PHÁP"):]
    blk = blk[: blk.index("XUẤT:")] if "XUẤT:" in blk else blk
    blk = re.sub(r"\s*⟦n⟧", "", blk)
    blk = blk.replace("đầu mỗi cảnh nguồn bắt đầu ở đoạn này (số cảnh như trong \"Cảnh:\")", "CODE đặt — bạn KHÔNG viết")
    return blk.replace("{{EMOTIONS}}", emotions).strip()


def people_table(loc: dict) -> str:
    rows = [f"- {p['key']}: {p['name']}, {p['gender']}, {p['age']} tuổi, {p['role_vn']}" + (f", {p['job']}" if p.get("job") else "")
            + (f"; {p['appearance']}" if p.get("appearance") else "") + (" — NGƯỜI KỂ (ngôi thứ nhất, xưng tôi)" if p.get("narrator") else "")
            for p in loc["persons"]]
    from ..kinship import Family
    F = Family.from_bible({"family": loc["family"], "characters": []})
    kin = F.ties_text() if F else ""
    addr = [f"- {a['a']} gọi {a['b']} \"{a['a_goi_b']}\", xưng \"{a['a_xung']}\"" for a in loc.get("address") or []]
    money = [f"- {m['words']} ({m['what'][0]})" for m in loc.get("money") or [] if m.get("words")]
    return ("NHÂN VẬT (key dùng trong tag thoại):\n" + "\n".join(rows) + "\n\nHỌ HÀNG + XƯNG HÔ TRONG NHÀ (code tính từ cây):\n"
            + (kin or "(không)") + "\n\nXƯNG HÔ NGOÀI GIA ĐÌNH (một cặp một cách):\n" + ("\n".join(addr) or "(không)")
            + "\n\nTIỀN (chỉ được nói đúng các số này, viết bằng chữ):\n" + ("\n".join(money) or "(không có khoản tiền)"))


def label_line(cfg, st) -> str:
    from ..textnorm import read_int
    lab = cfg.channel["label"]
    return f"[DẪN] Đây là {lab}, bài tập luyện chuyển thể." if st.practice else f"[DẪN] Đây là {lab}, truyện số {read_int(st.index)}."


# ---------------- bước 4: viết theo cảnh ----------------
def _groups(scenes: list[dict], k: int = SCENES_PER_CALL) -> list[list[dict]]:
    return [scenes[i:i + k] for i in range(0, len(scenes), k)]


def split_scenes(raw: str, n: int) -> list[list[str]]:
    """Bản model viết cho n cảnh → n khối, mỗi khối mở bằng [SCENE:…]. Sai số cảnh / có [BEAT] → ValueError (gọi lại)."""
    lines = [nfc(l).strip() for l in raw.replace("\r", "").split("\n") if l.strip()]
    lines = [l for l in lines if not l.startswith("```")]
    if any(l.startswith("[BEAT") for l in lines):
        raise ValueError("không được viết [BEAT] (code đặt)")
    bad = [l for l in lines if not l.startswith("[")]
    if bad:
        raise ValueError(f"dòng không có tag: {bad[0][:60]}")
    out: list[list[str]] = []
    for l in lines:
        if l.startswith("[SCENE:"):
            out.append([l])
        elif out:
            out[-1].append(l)
        else:
            raise ValueError("phải mở cảnh bằng [SCENE:mã]")
    if len(out) != n:
        raise ValueError(f"cần đúng {n} cảnh (mỗi cảnh mở bằng [SCENE:…]), nhận {len(out)}")
    return out


def duel_text(s: dict) -> str:
    """Màn đối đầu của cảnh (RULES 2.3) cho lượt viết: muốn / cản / các nước / lật / câu chốt."""
    if not s.get("nuoc"):
        return ""
    return (f"\n  MÀN: {s.get('muon', '')} · cản: {s.get('can', '')}\n" + "\n".join(f"  nước {i}: {x}" for i, x in enumerate(s["nuoc"], 1))
            + f"\n  lật: {s.get('lat', '')} · câu chốt: «{s.get('cau_chot', '')}»")


def write_scenes(ctx, N: dict, loc: dict) -> list[str]:
    """N: dàn đã thay id → key. → kịch bản thân truyện (có [BEAT:n] do code đặt)."""
    scenes = sorted(N.get("scenes") or [], key=lambda s: int(s.get("n") or 0))
    G = _groups(scenes)
    ctx.set_passes(0, len(G), getattr(ctx, "outline_rounds", 0))
    body: list[str] = []
    lab = label_line(ctx.cfg, ctx.st)
    dan = json.dumps({k: N.get(k) for k in ("logline", "today", "persons", "truth", "money", "knowledge", "steps", "schemes", "scenes", "trends")},
                     ensure_ascii=False)
    for gi, grp in enumerate(G):
        first, last = gi == 0, gi == len(G) - 1
        tail = "\n".join(body[-14:]) if body else "(chưa có — đây là đầu truyện)"
        extra = []
        if first:
            extra.append(f"ĐẦU TRUYỆN: mở bằng câu móc theo luật Mở đầu (2.5); ngay sau câu móc là đúng dòng `{lab}` (nguyên văn), rồi "
                         "vào cảnh cụ thể.")
        if last:
            extra.append("CUỐI TRUYỆN: kết theo luật Kết (2.5); dòng CUỐI CÙNG là MỘT câu hỏi bình luận cho người nghe ([DẪN], kết bằng "
                         "dấu ?; code chuyển xuống sau lời bình). KHÔNG viết lời bình, câu nhãn cuối, câu chào (code chèn).")
        want = "\n".join(f"- Cảnh {s['n']} (mã [SCENE:{s.get('scene_code') or 'office_open'}]): {s.get('date')} · {s.get('place')} · có mặt "
                         f"{', '.join(map(str, s.get('present') or []))} · {s.get('summary')}" + duel_text(s) for s in grp)

        def val(raw, n=len(grp)):
            split_scenes(raw, n)
        raw = ctx.llm(tpl("write_scene", RULES=rules_text("2.5"), SYNTAX=syntax(", ".join(ctx.cfg.emotions)), EMOTIONS=", ".join(ctx.cfg.emotions),
                          PEOPLE=people_table(loc), DAN=dan, TAIL=tail, SCENES=want, EXTRA="\n".join(extra) or "(không)"),
                      role="write_scene", step=f"4 viết cảnh {grp[0]['n']}–{grp[-1]['n']}", validate=val)
        for s, blk in zip(grp, split_scenes(raw, len(grp))):
            body += [f"[BEAT:{s['n']}]"] + blk
    return body


# ---------------- bước 5: kiểm ----------------
def numbered(lines: list[str]) -> str:
    return "\n".join(f"{i} · {l}" for i, l in enumerate(lines, 1))


def read_independent(ctx, lines: list[str]) -> list[dict]:
    """MỘT lượt model đọc cả truyện như người nghe lần đầu (KHÔNG đưa dàn) theo bảng 2.7. Code giữ phát hiện có id câu lời +
    trích đúng nguyên văn câu đó; còn lại S4 (không tính)."""
    def val(d):
        assert isinstance(d.get("issues"), list), "issues phải là list"
    d = ctx.llm(tpl("write_read", RULES=rules_text("2.7"), SCRIPT=numbered(lines)), role="write_read", step="5 người đọc độc lập",
                as_json=True, validate=val)
    out = []
    for x in d.get("issues") or []:
        try:
            i = int(x.get("id"))
        except (TypeError, ValueError):
            continue
        ok = 1 <= i <= len(lines) and lines[i - 1].startswith(SPEECH) and quote_in(str(x.get("quote") or ""), speech_text(lines[i - 1]))
        sev = str(x.get("severity") or "S2").upper()
        out.append({"check": f"đọc:{x.get('type') if x.get('type') in READ_TYPES else 'khác'}", "severity": sev if ok and sev in ("S1", "S2", "S3") else "S4",
                    "msg": str(x.get("problem") or "")[:300], "fix": str(x.get("fix") or "")[:300], "line": i,
                    "quote": str(x.get("quote") or "")[:120], "where": "người đọc độc lập"})
    return out


def body_checks(ctx, lines: list[str], loc: dict, bible: dict) -> list[dict]:
    """Kiểm code trên thân truyện (trước khi chèn mở đầu / lời bình / nhãn / AD_BREAK): lint + dấu vết + tên + số + tiền + Việt hóa +
    câu trend. Luật chỉ đo được trên bản cuối (nhắc kênh, kết, câu nhãn) để cổng G2 xét."""
    text = "\n".join(lines) + "\n"
    skip = {"lint:nhắc_kênh", "lint:kết", "lint:ad_break", "lint:thời_lượng"}
    F = [f for f in hard.lint_issues(ctx.cfg, text, bible, None, None, index=None) if f["check"] not in skip]
    sp = [(i, l) for i, l in enumerate(lines, 1) if l.startswith(SPEECH)]
    F += hard.han_traces(sp) + hard.cn_traces(sp) + hard.strange_names(sp, loc) + hard.latin_readings(sp, loc)
    F += hard.digits(sp) + hard.money_in_table(sp, loc)
    from ..adapt.viet import script_issues
    F += script_issues(sp, loc)
    from .outline import trends
    F += CK.trends_in_script(sp, bible, trends(), date.today())
    return F


# ---------------- sửa theo câu, một vòng ----------------
FIX_SEV = ("chặn", "S1", "S2", "S3")


def fix_lines(ctx, loc: dict, lines: list[str], findings: list[dict], recheck) -> dict:
    """SAI CÂU NÀO SỬA CÂU ĐÓ: một lượt model nhận đúng các câu có lỗi (id + ngữ cảnh 2 câu mỗi bên), trả {"lines": {id: dòng mới}}.
    Code so theo id (linefix.apply_fixes: đổi câu ngoài danh sách → hủy cả lần sửa); câu sửa làm PHÁT SINH lỗi chặn đo bằng code →
    giữ câu cũ. → {"lines", "applied", "ids", "kept_old", "reason"}."""
    want: dict[int, list[dict]] = {}
    for f in findings:
        i = int(f.get("line") or 0)
        if f.get("severity") in FIX_SEV and 1 <= i <= len(lines) and lines[i - 1].startswith(SPEECH):
            want.setdefault(i, []).append(f)
    rep = {"lines": lines, "applied": False, "ids": [], "kept_old": [], "reason": ""}
    if not want:
        return rep
    items = []
    for i in sorted(want):
        ctxl = [f"{j} · {lines[j - 1]}" for j in range(max(1, i - 2), min(len(lines), i + 2) + 1) if j != i]
        items.append(f"ID {i}: {lines[i - 1]}\n  lỗi: " + " | ".join(f"[{f['severity']}] {f['check']}: {f['msg']}" + (f" → {f['fix']}" if f.get("fix") else "")
                                                         for f in want[i]) + "\n  ngữ cảnh:\n    " + "\n    ".join(ctxl))
    lone = {i for i, fs in want.items() if any(f["check"] == "lint:gọi_tên_lẻ" for f in fs)}

    def val(d):
        assert isinstance(d.get("lines"), dict), "lines phải là object {id: dòng}"
    try:
        d = ctx.llm(tpl("write_fixline", RULES=rules_text("2.5"), SYNTAX=syntax(", ".join(ctx.cfg.emotions)), EMOTIONS=", ".join(ctx.cfg.emotions), PEOPLE=people_table(loc),
                        ITEMS="\n\n".join(items)), role="write_fix", step="5 sửa theo câu", as_json=True, validate=val)
    except Exception as e:  # noqa: BLE001 — sửa lỗi không làm hỏng luồng: lỗi còn lại → cổng
        rep["reason"] = f"lượt sửa lỗi: {e}"
        return rep
    fixes, outside = {}, []
    for k, v in (d.get("lines") or {}).items():
        if str(k).strip().isdigit() and int(k) in want:
            fixes[int(k)] = nfc(str(v)).strip()
        else:
            outside.append(str(k))
    if outside:                                   # đổi câu ngoài danh sách → hủy cả lần sửa (CLAUDE.md: sai câu nào sửa câu đó)
        rep["reason"] = f"trả câu ngoài danh sách ({', '.join(outside[:5])}) — hủy lần sửa"
        return rep
    try:
        new, where = apply_fixes(lines, fixes, set(want), may_delete=lone)
        bad = [x for k in fixes for x in where[k] if not new[x - 1].startswith(SPEECH)]
        if bad:
            raise LineFixError(f"câu sửa không phải câu lời (dòng mới {bad})")
        before = {f.get("line") for f in recheck(lines) if f["severity"] == "chặn"}
        after = {f.get("line") for f in recheck(new) if f["severity"] == "chặn"}
        worse = {k for k in fixes if any(x in after for x in where[k]) and k not in before}
        if worse:
            rep["kept_old"] = sorted(worse)
            fixes = {k: v for k, v in fixes.items() if k not in worse}
            new, where = apply_fixes(lines, fixes, set(want), may_delete=lone)
        rep.update(lines=new, applied=bool(fixes), ids=sorted(fixes), where=where)
    except LineFixError as e:
        rep["reason"] = str(e)
    return rep


def resolve(findings: list[dict], fx: dict) -> list[dict]:
    """Lỗi trên câu đã sửa → đã_sửa (lỗi code sẽ đo lại ở cổng); id còn lại đổi sang số dòng của bản mới."""
    where = fx.get("where") or {}
    out = []
    for f in findings:
        g = dict(f)
        i = int(g.get("line") or 0)
        if fx.get("applied") and i in fx["ids"]:
            g["status"] = "đã_sửa"
        if fx.get("applied") and where.get(i):
            g["line"] = where[i][0]
        out.append(g)
    return out


# ---------------- bước 6: mở đầu / lời bình / nhãn / AD_BREAK ----------------
def finalize(ctx, loc: dict, body: list[str], sofar: str, recheck) -> tuple[list[str], dict, dict]:
    """review.finalize (câu treo, AD_BREAK, câu nhắc kênh, lời bình, câu nhãn cuối, câu kết cố định) như luồng cũ. Câu nhãn sau câu
    móc (RULES 2.5) do bước viết đặt; finalize bỏ mọi câu có tên kênh trong thân truyện → code chèn lại đúng chỗ sau câu móc."""
    from ..adapt.commentary import make as make_comment
    from ..adapt.review import finalize as fin
    lab = label_line(ctx.cfg, ctx.st)
    sp = [i for i, l in enumerate(body) if l.startswith(SPEECH)]
    hook_at = next((k for k, i in enumerate(sp) if body[i] == lab), None)   # số câu lời đứng trước câu nhãn
    anchor = body[sp[hook_at - 1]] if hook_at else None
    comment = make_comment(ctx, loc, sofar, body)
    # RULES 2.5 "Sau kết: lời bình riêng, một câu hỏi bình luận, câu nhãn" → câu hỏi bình luận (dòng [DẪN] cuối, bước viết đặt
    # sau câu kết) chuyển xuống sau lời bình
    q = body[-1] if body and body[-1].startswith("[DẪN]") and body[-1].rstrip().endswith("?") else None
    core = [l for l in (body[:-1] if q else body) if l != lab]
    lines_c = list(comment.get("lines") or [])
    if q:   # một câu hỏi bình luận duy nhất (của bước viết): lời bình tự kết bằng câu hỏi thì bỏ câu đó (p7 27/12/2026: hai câu
        #     hỏi cùng ý liền nhau ở cuối truyện)
        while lines_c and lines_c[-1].rstrip().endswith("?"):
            lines_c.pop()
        lines_c.append(q)
    out, orep = fin(ctx, loc, core, comment=lines_c or None, recheck=recheck)
    if not q:
        orep.setdefault("warnings", []).append("bước viết không đặt câu hỏi bình luận cuối truyện")
    if comment.get("warnings"):
        orep["warnings"] += comment["warnings"]
    if hook_at:
        start = next((j for j, l in enumerate(out) if re.match(r"^\[BEAT:[1-9]", l)), 0)
        pos = next((j for j in range(start, len(out)) if out[j] == anchor), None)
        if pos is None:                                  # câu móc đã được làm sắc → theo thứ tự câu lời
            cnt, pos = 0, None
            for j in range(start, len(out)):
                if out[j].startswith(SPEECH):
                    cnt += 1
                    if cnt == hook_at:
                        pos = j
                        break
        if pos is not None:
            out.insert(pos + 1, lab)
            orep["hook_label"] = pos + 2
    else:
        orep["warnings"].append("bước viết không đặt câu nhãn sau câu móc")
    return out, orep, comment


_ = read_text
