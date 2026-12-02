"""LỜI BÌNH CUỐI MỖI TẬP (chủ kênh 02/12/2026, docs/ADAPT.md §Lời bình) — ~1–2 phút, trước câu nhãn + câu kết cố định.

- MỘT lượt model (`comment`): góc nhìn riêng của người kể về chính truyện này, soi bằng pháp luật / đạo lý Việt Nam.
- Luật: chỉ được nhắc luật trong `config/laws.yaml` (mỗi mục đã kiểm nguồn web chính thức, ghi url + ngày kiểm). CODE dò câu nhắc
  luật (`laws.yaml → markers`): câu không chứa đúng cụm `say` của một mục đã kiểm → bỏ câu đó (cảnh báo).
- Riêng từng truyện: CODE — phải gọi ít nhất `comment.min_names` tên nhân vật; MỘT lượt model rẻ (`comment_check`) — "thay tên thì
  dán được cho truyện khác không" (đưa logline vài truyện khác của kênh). Chung chung → LOẠI cả lời bình (truyện vẫn đi tiếp).
- Câu có chữ số / chữ Hán / dấu vết Trung → bỏ câu đó. Độ dài ngoài `comment.syllables` → cảnh báo.
Không chặn luồng: lỗi → không có lời bình + cảnh báo trong adapt/report.md. Kết quả: adapt/commentary.json.
"""
from __future__ import annotations

import re
from functools import lru_cache

from ..textnorm import syllables
from ..util import ROOT, log, nfc, read_json, read_yaml
from . import hard
from .common import Ctx, acfg, tpl


@lru_cache(maxsize=1)
def laws() -> dict:
    return read_yaml(ROOT / "config" / "laws.yaml") or {}


def _fold(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", nfc(s).lower())).strip()


def laws_text() -> str:
    L = laws().get("laws") or []
    return "\n".join(f"- {x['key']} · say: \"{x['say']}\" · gist: {x['gist']}" for x in L) or "(chưa có luật nào đã kiểm — không nhắc luật)"


def law_problem(line: str) -> str:
    """Câu nhắc luật mà không đúng cụm `say` của một mục đã kiểm nguồn → lý do; không nhắc luật / đúng → ""."""
    t = _fold(line)
    if not any(re.search(m, t) for m in laws().get("markers") or []):
        return ""
    if any(_fold(x["say"]) in t for x in laws().get("laws") or []):
        return ""
    return "nhắc luật không có trong danh sách luật đã kiểm nguồn (config/laws.yaml)"


def names_in(lines: list[str], loc: dict) -> list[str]:
    t = " " + _fold(" ".join(lines)) + " "
    out = []
    for p in loc.get("persons") or []:
        for n in {p.get("given"), p.get("name")} - {None, ""}:
            if f" {_fold(n)} " in t:
                out.append(p["key"])
                break
    return out


def other_loglines(ctx: Ctx, n: int) -> list[str]:
    """Logline các truyện khác của kênh (stories/*/adapt/localization.json), mới nhất trước."""
    me = ctx.st.dir.resolve()
    fs = [f for f in ctx.st.dir.parent.glob("*/adapt/localization.json") if f.parent.parent.resolve() != me]
    fs.sort(key=lambda f: f.stat().st_mtime, reverse=True)
    out = []
    for f in fs:
        lg = str((read_json(f, default={}) or {}).get("logline") or "").strip()
        if lg:
            out.append(lg)
        if len(out) >= n:
            break
    return out


def make(ctx: Ctx, loc: dict, sofar: str, body: list[str]) -> dict:
    """body: kịch bản (không ⟦n⟧) đến hết truyện / hết tập. → {"lines": ["[DẪN] …"], "warnings", "dropped", "pastable", …}."""
    C = acfg().get("comment") or {}
    lo, hi = C.get("syllables", [230, 460])
    rep = {"lines": [], "warnings": [], "dropped": [], "pastable": None, "laws": []}
    ending = "\n".join(re.sub(r"^\[[^\]]*\]\s*", "", l) for l in body if l.startswith(("[DẪN]", "[NAM", "[NỮ")))[-2000:]
    names = "; ".join(f"{p['key']} = {p['name']} ({p['role_vn']}{', NGƯỜI KỂ' if p.get('narrator') else ''})" for p in loc.get("persons") or [])
    try:
        def val(d):
            assert isinstance(d.get("lines"), list) and d["lines"], "thiếu lines"
        d = ctx.llm(tpl("adapt_comment", CHANNEL=ctx.cfg.channel.get("label", "Ti Ti Audio"), SOFAR=sofar or loc.get("logline", ""),
                        ENDING=ending, NAMES=names, LAWS=laws_text(), SYL=f"{lo}–{hi}"),
                    role="comment", step="comment", as_json=True, validate=val)
    except Exception as e:  # noqa: BLE001 — lời bình lỗi không chặn luồng
        rep["warnings"].append(f"lời bình lỗi: {e}")
        return _save(ctx, rep)
    keep = []
    for x in d.get("lines") or []:
        s = nfc(str(x)).strip()
        if not s:
            continue
        line = f"[DẪN] {s}"
        why = law_problem(s) or "; ".join(f["msg"] for f in hard.digits([(1, line)]) + hard.han_traces([(1, line)]) + hard.cn_traces([(1, line)]))
        if why:
            rep["dropped"].append({"line": s, "why": why})
            continue
        keep.append(line)
    rep["laws"] = [k for k in d.get("laws") or [] if any(k == x["key"] for x in laws().get("laws") or [])]
    syl = sum(syllables(l) for l in keep)
    if keep and not lo <= syl <= hi:
        rep["warnings"].append(f"lời bình {syl} âm tiết, ngoài {lo}–{hi}")
    if len(names_in(keep, loc)) < int(C.get("min_names", 1)):
        rep["warnings"].append("lời bình không gọi tên nhân vật nào của truyện — chung chung, loại")
        rep["dropped"] += [{"line": l, "why": "chung chung"} for l in keep]
        return _save(ctx, rep)
    others = other_loglines(ctx, int(C.get("others", 3)))
    try:
        chk = ctx.llm(tpl("adapt_comment_check", THIS=loc.get("logline", "") or (sofar or "")[:400],
                          COMMENT="\n".join(re.sub(r"^\[DẪN\]\s*", "", l) for l in keep),
                          OTHERS="\n".join(f"- {o}" for o in others) or "(chưa có truyện khác — hình dung một truyện khác cùng thể loại)"),
                      role="comment_check", step="comment_check", as_json=True,
                      validate=lambda c: isinstance(c.get("pastable"), bool) or (_ for _ in ()).throw(AssertionError("pastable phải là true/false")))
        rep["pastable"] = chk["pastable"]
        if chk["pastable"]:
            rep["warnings"].append(f"lời bình dán được cho truyện khác — loại ({chk.get('why', '')})")
            rep["dropped"] += [{"line": l, "why": "dán được cho truyện khác"} for l in keep]
            return _save(ctx, rep)
    except Exception as e:  # noqa: BLE001 — bước kiểm phụ lỗi mãi: bỏ qua, ghi cảnh báo (CLAUDE.md §VẬN HÀNH 1)
        rep["warnings"].append(f"kiểm 'dán được cho truyện khác' lỗi, bỏ qua: {e}")
    rep["lines"] = keep
    log(f"  lời bình: {len(keep)} câu, {syl} âm tiết" + (f", bỏ {len(rep['dropped'])} câu" if rep["dropped"] else ""))
    return _save(ctx, rep)


def _save(ctx: Ctx, rep: dict) -> dict:
    ctx.write("commentary.json", rep)
    for w in rep["warnings"]:
        log(f"  ⚠ {w}")
    return rep


def comment_texts(ctx: Ctx) -> set[str]:
    """Lời các câu bình đã chèn (để kiểm 'kết bằng khẩu hiệu' xét đoạn kết của TRUYỆN, không xét lời bình)."""
    return {re.sub(r"^\[DẪN\]\s*", "", l).strip() for l in (ctx.read("commentary.json") or {}).get("lines") or []}

