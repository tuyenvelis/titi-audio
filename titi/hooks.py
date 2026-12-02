"""Câu móc = DỊCH TIÊU ĐỀ NGUỒN THÀNH VẾ + CODE GHÉP (docs/THUMB.md §2, chủ kênh 02/12/2026) — dùng chung cho tiêu đề
"{Câu Móc} | Ti Ti Audio Số N · Tập k" và chữ thumbnail. Không tự sáng tác, không để model nén chữ.

`titi hook N` (sau G2, trước seo.plan):
1. Tiêu đề gốc (scout.json; thiếu thì data/discover/used.json) → bỏ nhãn không phải nội dung (thumb.yaml hooks.source_strip + tên kênh).
2. DỊCH THÀNH VẾ (một lượt, models.write): mỗi vế tự nhiên, đủ chủ–vị, dịch theo nghĩa, có độ ưu tiên (1 = sự việc + cú lật).
   Chưa vế nào có từ khóa thể loại → thêm vế mở đầu ngắn bằng từ khóa của GÓI THỂ LOẠI (style.yaml genres.<gói>.title_words) — code kiểm.
3. CODE GHÉP: vế theo ưu tiên, giữ nguyên chữ, vế không vừa (cả tiêu đề ≤ 100 ký tự kể cả nhãn) bỏ NGUYÊN vế; cấm dấu chấm phẩy.
4. KIỂM (một lượt mỗi tổ hợp, models.judge): đọc là hiểu + giữ ý gốc trên tiêu đề đã ghép; trượt → đổi tổ hợp vế (không viết lại
   chữ), tối đa hooks.max_combos tổ hợp. Kiểm là phụ: lỗi mãi → bỏ qua, ghi cảnh báo, vẫn ra câu móc.
Nhiều tập cùng nguồn: tập ≥ 2 dùng CHUNG vế + tổ hợp của tập 1.
→ upload/hooks.json {source_title, clean, literal, parts[{text, priority, order}], chosen_parts, text, title, thumb_text, check, tried}.
"""
from __future__ import annotations

import json
import re
import time

from . import resilience
from .config import Config
from .project import Story
from .util import ROOT, TitiError, log, nfc, read_json, read_yaml, write_json


def _settings(cfg: Config) -> dict:
    return (read_yaml(ROOT / "config" / "thumb.yaml") or {}).get("hooks") or {}


def opening(st: Story, max_lines: int) -> str:
    """Phần mở đầu người nghe nghe thấy: từ đầu kịch bản qua hết BEAT thứ hai (hook + cảnh đầu)."""
    out, beats = [], 0
    for line in (st.p("script.txt").read_text(encoding="utf-8")).splitlines():
        if line.startswith("[BEAT:"):
            beats += 1
            if beats > 2:
                break
        m = re.match(r"^\[(?:DẪN|NAM|NỮ)[^\]]*\]\s*(.+)$", line)
        if m:
            out.append(m.group(1))
        if len(out) >= max_lines:
            break
    return "\n".join(out)


def source_title(st: Story) -> tuple[str, str]:
    """(tiêu đề gốc, tên kênh nguồn) — scout.json (ingest) → data/discover/used.json (theo id truyện)."""
    sc = read_json(st.p("scout.json"), default={}) or {}
    if sc.get("title"):
        return sc["title"], sc.get("owner") or sc.get("author") or ""
    used = read_json(ROOT / "data" / "discover" / "used.json", default={}) or {}
    for k, e in (used.get("stories") or {}).items():
        if (k == st.id or e.get("story") == st.id) and e.get("title"):
            return e["title"], e.get("author", "")
    raise TitiError("Không tìm thấy tiêu đề gốc của video nguồn (scout.json / data/discover/used.json) — chạy `titi ingest` lại")


def clean_source(title: str, owner: str, H: dict) -> str:
    """Bỏ nhãn không phải nội dung: 【…】, 合集, số tập, tên kênh, hashtag, ký hiệu (mẫu ở hooks.source_strip)."""
    t = nfc(title)
    if owner:
        t = t.replace(owner, " ")
    for pat in H.get("source_strip") or []:
        t = re.sub(pat, " ", t)
    return re.sub(r"\s+", " ", t).strip(" |｜/-_·•~～")


def loc_brief(st: Story) -> str:
    """Bảng Việt hóa rút gọn cho prompt: nhân vật (gốc → tên/vai Việt, giới, tuổi), quan hệ, công ty, thuật ngữ, tiền, bối cảnh."""
    loc = read_json(st.p("adapt", "localization.json"), default={}) or {}
    rel = read_json(st.p("adapt", "content_facts.json"), default={}) or {}
    return json.dumps({
        "người_kể": loc.get("narrator"), "bối_cảnh": loc.get("setting_city") or loc.get("region"),
        "nhân_vật": [{"gốc": p.get("src"), "việt": p.get("name"), "vai": p.get("role_short") or p.get("role_vn"), "giới": p.get("gender"),
                      "tuổi": p.get("age")} for p in loc.get("persons") or []][:10],
        "quan_hệ": rel.get("relations"), "công_ty": [{"gốc": c.get("src"), "việt": c.get("vn")} for c in loc.get("companies") or []],
        "thuật_ngữ": [{"gốc": x.get("src"), "việt": x.get("vn")} for x in loc.get("terms") or []][:30],
        "tiền": [{"gốc": m.get("cny") or m.get("src"), "việt": m.get("words") or m.get("vn")} for m in loc.get("money") or []][:12],
        "motif": loc.get("motifs")}, ensure_ascii=False)[:7000]


def _fill(tpl: str, **kw) -> str:
    for k, v in kw.items():
        tpl = tpl.replace("{{" + k + "}}", str(v))
    return tpl


def _prompt(name: str) -> str:
    return (ROOT / "prompts" / f"{name}.md").read_text(encoding="utf-8")


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", nfc(str(text))).strip(" .\"'“”")


def genre_words(loc: dict) -> tuple[str, list[str]]:
    """Từ khóa thể loại của truyện: gói thể loại (bảng Việt hóa → genre) → config/style.yaml genres.<gói>.title_words."""
    from .adapt.genre import style_cfg
    g = (loc.get("genre") or {}).get("genre")
    G = ((style_cfg().get("genres") or {}).get(g) or {}) if g else {}
    return str(G.get("name") or g or ""), [nfc(str(w)) for w in G.get("title_words") or []]


def _low(s: str) -> str:
    return nfc(s).lower()


def validate_parts(d: dict, words: list[str]) -> list[dict]:
    """Kiểm kết quả dịch thành vế (code). Sai → AssertionError (gọi lại)."""
    ps = d.get("parts")
    assert isinstance(ps, list) and ps, "thiếu parts"
    out = []
    for i, p in enumerate(ps):
        t = _clean(str(p.get("text") or ""))
        assert t, f"vế {i + 1} rỗng"
        assert ";" not in t, "cấm dấu chấm phẩy trong vế"
        out.append({"text": t.rstrip(","), "priority": int(p.get("priority") or 0), "order": i})
    pr = [p["priority"] for p in out]
    assert sorted(pr) == list(range(1, len(out) + 1)), f"priority phải là 1..{len(out)}, mỗi số một vế: {pr}"
    if words:
        assert any(f" {_low(w)} " in f" {_low(p['text'])} " for p in out for w in words), \
            f"không vế nào có từ khóa thể loại ({', '.join(words)}) — thêm một vế mở đầu ngắn"
    return out


def join_parts(parts: list[dict]) -> str:
    """Ghép các vế theo THỨ TỰ ĐỌC, giữ nguyên chữ từng vế."""
    return ", ".join(p["text"] for p in sorted(parts, key=lambda p: p["order"]))


def combos(parts: list[dict], room: int) -> list[list[dict]]:
    """Mọi tổ hợp vế vừa `room` ký tự, xếp theo độ ưu tiên (tổ hợp nào có vế ưu tiên cao hơn đứng trước — so từng vế theo thứ tự
    ưu tiên). combos[0] = lấy vế theo ưu tiên, vế không vừa bỏ nguyên vế."""
    from itertools import combinations
    n = len(parts)
    out = []
    for k in range(n, 0, -1):
        for sub in combinations(parts, k):
            if len(join_parts(list(sub))) <= room:
                out.append(list(sub))
    prs = sorted(p["priority"] for p in parts)
    out.sort(key=lambda sub: [0 if any(p["priority"] == pr for p in sub) else 1 for pr in prs])   # có vế ưu tiên cao hơn → trước
    return out


def check(ctx, text: str, *, source: str, op: str, loc: str, step: str = "hook.check") -> dict | None:
    """MỘT lượt: đọc là hiểu + giữ ý tiêu đề gốc (trên tiêu đề đã ghép). Lỗi mãi → None (bỏ kiểm, ghi cảnh báo)."""
    def run():
        return ctx.llm(_fill(_prompt("hook_check"), TEXT=text, SOURCE=source, OPENING=op, LOC=loc),
                       role="judge", step=step, as_json=True,
                       validate=lambda d: "retell" in d or (_ for _ in ()).throw(AssertionError("thiếu retell")))
    v = resilience.optional(f"{step} (đọc là hiểu + giữ ý gốc)", run)
    if v is None:
        return None
    tests = {"doc_la_hieu": bool(v.get("understood")) and bool(v.get("retell_correct")),
             "giu_y_goc": bool(v.get("keeps_source", True)) and not [d for d in v.get("drift") or [] if str(d).strip()]}
    probs = []
    if not tests["doc_la_hieu"]:
        probs.append(f"người lạ hiểu sai/không hiểu (kể: «{v.get('retell', '')}»; khựng ở: {', '.join(v.get('confusing') or []) or '—'})")
    if not tests["giu_y_goc"]:
        probs.append(f"lệch ý tiêu đề gốc: {'; '.join(str(d) for d in v.get('drift') or []) or '—'}")
    return {"ok": all(tests.values()), "tests": tests, "problems": probs, "retell": v.get("retell"), "raw": v}


def series_first(cfg: Config, st: Story) -> Story | None:
    """Tập 1 của cùng nguồn (cùng video Bilibili trong scout.json, Story.episode.n == 1) — các tập chung câu móc."""
    me = read_json(st.p("scout.json"), default={}) or {}
    key = me.get("bvid") or me.get("title")
    if not key:
        return None
    for d in sorted(st.dir.parent.iterdir()):
        if d == st.dir or not (d / "state.json").exists() or not (d / "scout.json").exists():
            continue
        sc = read_json(d / "scout.json", default={}) or {}
        if (sc.get("bvid") or sc.get("title")) != key:
            continue
        o = Story(cfg, str(d))
        if int(o.episode.get("n") or 0) == 1 and bool(o.practice) == bool(st.practice):
            return o
    return None


def _room(cfg: Config, st: Story) -> int:
    from .seo import full_title, title_label
    return int(cfg.channel["title"]["max_chars"]) - len(full_title(cfg, "", title_label(cfg, st))) - 1


def _write(cfg: Config, st: Story, base: dict, parts: list[dict], chosen: list[dict], extra: dict) -> dict:
    from .seo import full_title, title_label
    text = join_parts(chosen)
    out = {**base, "parts": parts, "chosen_parts": [p["order"] for p in sorted(chosen, key=lambda p: p["order"])],
           "text": text, "chosen": text, "title": full_title(cfg, text, title_label(cfg, st)),
           "thumb_text": join_parts(parts), **extra}
    st.p("upload").mkdir(exist_ok=True)
    write_json(st.p("upload", "hooks.json"), out)
    return out


def propose(cfg: Config, st: Story) -> dict:
    """Dịch tiêu đề gốc thành VẾ (một lượt) → CODE ghép theo ưu tiên (giữ nguyên chữ, bỏ nguyên vế không vừa 100 ký tự kể cả nhãn)
    → kiểm đọc là hiểu + giữ ý gốc trên tiêu đề đã ghép; trượt → đổi tổ hợp vế (tối đa hooks.max_combos lần kiểm), không viết lại chữ."""
    from .adapt.common import Ctx
    room = _room(cfg, st)
    if int(st.episode.get("n") or 1) > 1:          # tập ≥ 2: CHUNG vế + tổ hợp của tập 1, chỉ khác nhãn tập
        first = series_first(cfg, st)
        src = (read_json(first.p("upload", "hooks.json"), default={}) or {}) if first else {}
        if not src.get("parts"):
            raise TitiError(f"Tập {st.episode['n']}: chưa có câu móc (vế) của tập 1 cùng nguồn — chạy `titi hook` cho tập 1 trước")
        parts = src["parts"]
        chosen = [p for p in parts if p["order"] in set(src.get("chosen_parts") or [])]
        if len(join_parts(chosen)) > room:
            chosen = combos(parts, room)[0]
        base = {k: src.get(k) for k in ("source_title", "source_owner", "clean", "literal", "check", "tried")}
        out = _write(cfg, st, base, parts, chosen, {"shared_from": first.id, "seconds": 0.0, "calls": []})
        log(f"✔ câu móc (chung với tập 1 {first.id}): {out['text']} · tiêu đề: {out['title']}")
        return out
    H = _settings(cfg)
    ctx = Ctx(cfg, st, practice=st.practice)
    t0 = time.time()
    raw, owner = source_title(st)
    src = clean_source(raw, owner, H)
    log(f"  tiêu đề gốc: {raw}")
    log(f"  bỏ nhãn:     {src}")
    locj = read_json(st.p("adapt", "localization.json"), default={}) or {}
    gname, words = genre_words(locj)
    loc = loc_brief(st)
    op = opening(st, int(H.get("opening_lines", 40)))
    box = {}

    def val(d):
        box["parts"] = validate_parts(d, words)
    tr = ctx.llm(_fill(_prompt("hook_translate"), CHANNEL=cfg.channel["name"], SOURCE=src, LOC=loc, GENRE_NAME=gname or "(không rõ)",
                       GENRE_WORDS=", ".join(words) or "(không có)"), role="write", step="hook.translate", as_json=True, validate=val)
    parts = box.get("parts") or validate_parts(tr, words)
    for p in sorted(parts, key=lambda p: p["order"]):
        log(f"  vế {p['order'] + 1} (ưu tiên {p['priority']}, {len(p['text'])} ký tự): {p['text']}")
    cands = combos(parts, room)
    if not cands:
        raise TitiError(f"Không vế nào vừa {room} ký tự phần câu móc của tiêu đề")
    tried, chosen, chk = [], cands[0], None
    for k, sub in enumerate(cands[: max(1, int(H.get("max_combos", 3)))]):
        text = join_parts(sub)
        c = check(ctx, text, source=src, op=op, loc=loc, step="hook.check" if k == 0 else f"hook.check{k + 1}")
        tried.append({"text": text, "parts": [p["order"] for p in sub], "check": c})
        log(f"  tổ hợp {k + 1}: {text} ({len(text)}/{room}) → "
            + ("chưa kiểm" if c is None else ("ĐẠT" if c["ok"] else "trượt: " + "; ".join(c["problems"]))))
        if c is None:
            resilience.note("bỏ kiểm", "câu móc chưa được kiểm đọc là hiểu / giữ ý gốc (model lỗi mãi) — dùng tổ hợp ưu tiên")
            break
        if c["ok"]:
            chosen, chk = sub, c
            break
    else:
        chk = tried[0]["check"]
        log("  ⚠ mọi tổ hợp đã thử đều trượt kiểm — dùng tổ hợp ưu tiên cao nhất")
    if chk is None and tried:
        chk = tried[0]["check"]
    calls = [c for c in ctx.calls() if str(c.get("step", "")).startswith("hook.")]
    out = _write(cfg, st, {"source_title": raw, "source_owner": owner, "clean": src, "literal": tr.get("literal"), "check": chk,
                           "tried": tried}, parts, chosen,
                 {"genre": gname, "genre_words": words, "seconds": round(time.time() - t0, 1), "calls": calls[-6:]})
    log(f"✔ câu móc: {out['text']}  ({'qua kiểm' if chk and chk['ok'] else 'CHƯA qua kiểm' if chk else 'chưa kiểm'}) · {out['seconds']}s")
    log(f"  tiêu đề: {out['title']} ({len(out['title'])} ký tự)")
    return out


def chosen(st: Story) -> str | None:
    return (read_json(st.p("upload", "hooks.json"), default={}) or {}).get("chosen")
