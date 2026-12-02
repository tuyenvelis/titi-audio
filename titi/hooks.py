"""Câu móc = DỊCH TIÊU ĐỀ NGUỒN (docs/THUMB.md §2) — dùng CHUNG cho tiêu đề "{Câu Móc} | Ti Ti Audio Số N"
và chữ thumbnail. Không sinh nhiều phương án, không tự sáng tác.

`titi hook N` (sau G2, trước seo.plan) — đúng việc, in tiến độ từng lượt gọi:
1. Tiêu đề gốc của video nguồn (scout.json do ingest ghi; thiếu thì data/discover/used.json) → bỏ nhãn không phải nội dung
   (config/thumb.yaml hooks.source_strip + tên kênh).
2. DỊCH (một lượt, adapt models.write): giữ cấu trúc + ý móc, Việt hóa theo bảng Việt hóa của truyện.
3. KIỂM gộp (một lượt, models.judge): đọc là hiểu (kể lại từ riêng câu móc, phải đúng tình huống) + giữ ý tiêu đề gốc (danh từ /
   quan hệ dịch theo nghĩa, không thay bằng vai trong truyện). Code: truyện trọng sinh thì câu móc phải có "Trọng Sinh".
   Trượt → sửa CÂU CHỮ một lần (giữ ý tiêu đề gốc, ghi đã sửa gì) rồi kiểm lại một lượt. Bước kiểm là phụ: lỗi mãi → bỏ qua,
   ghi cảnh báo (titi.resilience), vẫn ra câu móc.
→ upload/hooks.json {source_title, clean, translation, literal, check, fix, text, title, calls}.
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


def reborn(source: str, loc_json: str) -> bool:
    """Truyện trọng sinh: tiêu đề gốc có 重生 hoặc motif/thể loại trọng sinh."""
    low = nfc(loc_json).lower().replace("_", " ")
    return "重生" in source or "trọng sinh" in low or "trong sinh" in low


def check(ctx, text: str, *, source: str, op: str, loc: str, step: str = "hook.check") -> dict | None:
    """MỘT lượt: đọc là hiểu + giữ ý tiêu đề gốc. Lỗi mãi → None (bỏ kiểm, ghi cảnh báo)."""
    def run():
        return ctx.llm(_fill(_prompt("hook_check"), TEXT=text, SOURCE=source, OPENING=op, LOC=loc),
                       role="judge", step=step, as_json=True,
                       validate=lambda d: "retell" in d or (_ for _ in ()).throw(AssertionError("thiếu retell")))
    v = resilience.optional(f"{step} (đọc là hiểu)", run)
    if v is None:
        return None
    tests = {"doc_la_hieu": bool(v.get("understood")) and bool(v.get("retell_correct")),
             "giu_y_goc": bool(v.get("keeps_source", True)) and not [d for d in v.get("drift") or [] if str(d).strip()]}
    if reborn(source, loc):
        tests["co_trong_sinh"] = "trọng sinh" in nfc(text).lower()
    probs = []
    if not tests["doc_la_hieu"]:
        probs.append(f"người lạ hiểu sai/không hiểu (kể: «{v.get('retell', '')}»; khựng ở: {', '.join(v.get('confusing') or []) or '—'})")
    if not tests["giu_y_goc"]:
        probs.append(f"lệch ý tiêu đề gốc: {'; '.join(str(d) for d in v.get('drift') or []) or 'dịch theo vai trong truyện thay cho nghĩa gốc'}")
    if not tests.get("co_trong_sinh", True):
        probs.append('truyện trọng sinh: câu móc phải có chữ "Trọng Sinh"')
    if v.get("fix_hint") and probs:
        probs.append(f"gợi ý: {v['fix_hint']}")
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


def propose(cfg: Config, st: Story) -> dict:
    from .adapt.common import Ctx
    from .seo import full_title, title_label
    if int(st.episode.get("n") or 1) > 1:          # tập ≥ 2: dùng CHUNG câu móc của tập 1 (không dịch lại), chỉ khác nhãn tập
        first = series_first(cfg, st)
        text = chosen(first) if first else None
        if not text:
            raise TitiError(f"Tập {st.episode['n']}: chưa có câu móc của tập 1 cùng nguồn — chạy `titi hook` cho tập 1 trước")
        src = read_json(first.p("upload", "hooks.json"), default={}) or {}
        label = title_label(cfg, st)
        out = {**{k: src.get(k) for k in ("source_title", "source_owner", "clean", "translation", "literal", "check", "fix")},
               "text": text, "chosen": text, "title": full_title(cfg, text, label), "shared_from": first.id, "seconds": 0.0, "calls": []}
        st.p("upload").mkdir(exist_ok=True)
        write_json(st.p("upload", "hooks.json"), out)
        log(f"✔ câu móc (chung với tập 1 {first.id}): {text} · tiêu đề: {out['title']}")
        return out
    H = _settings(cfg)
    ctx = Ctx(cfg, st, practice=st.practice)
    t0 = time.time()
    raw, owner = source_title(st)
    src = clean_source(raw, owner, H)
    log(f"  tiêu đề gốc: {raw}")
    log(f"  bỏ nhãn:     {src}")
    label = title_label(cfg, st)
    room = int(cfg.channel["title"]["max_chars"]) - len(full_title(cfg, "", label)) - 1
    loc = loc_brief(st)
    op = opening(st, int(H.get("opening_lines", 40)))
    tr = ctx.llm(_fill(_prompt("hook_translate"), CHANNEL=cfg.channel["name"], SOURCE=src, LOC=loc, MAX_CHARS=room),
                 role="write", step="hook.translate", as_json=True,
                 validate=lambda d: str(d.get("text") or "").strip() or (_ for _ in ()).throw(AssertionError("thiếu text")))
    first = text = _clean(tr["text"])
    log(f"  bản dịch:    {text}  ({len(text)}/{room} ký tự)")
    chk = check(ctx, text, source=src, op=op, loc=loc)
    fix = None
    if chk and not chk["ok"]:
        log("  kiểm trượt: " + "; ".join(chk["problems"]))

        def run_fix():
            return ctx.llm(_fill(_prompt("hook_fix"), SOURCE=src, TEXT=text, PROBLEMS="\n".join(f"- {p}" for p in chk["problems"]),
                                 LOC=loc, MAX_CHARS=room), role="write", step="hook.fix", as_json=True,
                           validate=lambda d: str(d.get("text") or "").strip() or (_ for _ in ()).throw(AssertionError("thiếu text")))
        fx = resilience.optional("hook.fix (sửa câu chữ)", run_fix)
        if fx:
            fix = {"from": text, "to": _clean(fx["text"]), "changed": fx.get("changed", ""), "because": chk["problems"]}
            text = fix["to"]
            log(f"  sửa câu chữ: «{fix['from']}» → «{text}» — {fix['changed']}")
            chk2 = check(ctx, text, source=src, op=op, loc=loc, step="hook.recheck")
            if chk2:
                chk = {**chk2, "before_fix": chk}
    if chk is None:
        resilience.note("bỏ kiểm", "câu móc chưa được kiểm đọc là hiểu (model lỗi mãi) — dùng bản dịch")
    elif not chk["ok"]:
        log("  ⚠ vẫn trượt sau một lần sửa câu chữ: " + "; ".join(chk["problems"]))
    if len(text) > room:
        resilience.note("việc hỏng", f"câu móc dài {len(text)} > {room} ký tự — tiêu đề sẽ bị cắt ở seo.plan")
    calls = [c for c in ctx.calls() if str(c.get("step", "")).startswith("hook.")]
    out = {"source_title": raw, "source_owner": owner, "clean": src, "translation": first, "literal": tr.get("literal"),
           "check": chk, "fix": fix, "text": text, "chosen": text, "title": full_title(cfg, text, label),
           "seconds": round(time.time() - t0, 1), "calls": calls[-4:]}
    st.p("upload").mkdir(exist_ok=True)
    write_json(st.p("upload", "hooks.json"), out)
    log(f"✔ câu móc: {text}  ({'qua kiểm' if chk and chk['ok'] else 'CHƯA qua kiểm' if chk else 'chưa kiểm'}) · {out['seconds']}s")
    if chk:
        log("  phép kiểm: " + ", ".join(f"{k} {'đạt' if ok else 'TRƯỢT'}" for k, ok in chk["tests"].items()))
    if chk:
        log(f"  người lạ kể lại: {chk.get('retell', '')}")
    return out


def chosen(st: Story) -> str | None:
    return (read_json(st.p("upload", "hooks.json"), default={}) or {}).get("chosen")
