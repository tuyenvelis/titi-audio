"""Câu móc (docs/THUMB.md §câu móc) — dùng CHUNG cho tiêu đề "[Truyện Audio Full] {Câu Móc} | Ti Ti Audio Số N" và thumbnail.

Sau G2, trước seo.plan: một lượt model viết (adapt models.write) đề xuất nhiều câu móc từ PHẦN MỞ ĐẦU đã duyệt + dữ kiện + từ khóa
thể loại (gói thể loại/benchmark) → model chấm KHÁC (models.judge) trả lời từng câu: dán được cho truyện khác không (chung chung),
có tình huống cụ thể + cú phản đòn không, lộ điều người nghe chưa biết không (bảng bí mật của bản đồ nguồn), có đúng truyện không.
Code loại câu trượt (thêm: độ dài, thực thể lạ, thiếu từ khóa thể loại), xếp theo điểm, giữ 3 → upload/hooks.json.
Chủ kênh chọn: `titi hook <id> --pick K` (terminal; bài tập được chọn không cần terminal). seo.plan dùng câu đã chọn.
"""
from __future__ import annotations

import json
import re

from .config import Config
from .project import Story
from .util import ROOT, TitiError, log, nfc, read_json, read_yaml, write_json


def _settings(cfg: Config) -> dict:
    return (read_yaml(ROOT / "config" / "thumb.yaml") or {}).get("hooks") or {}


def opening(st: Story, max_lines: int) -> str:
    """Phần mở đầu người nghe nghe thấy: từ đầu kịch bản tới hết BEAT đầu tiên có nội dung (hook), thêm BEAT kế để có tình huống."""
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


def late_secrets(st: Story) -> list[dict]:
    """Bí mật người nghe chỉ biết SAU hồi 1 (bản đồ nguồn) → không câu móc nào được nói ra."""
    smap = read_json(st.p("adapt", "source_map.json"), default={}) or {}
    loc = read_json(st.p("adapt", "localization.json"), default={}) or {}
    if not smap.get("secrets") or not loc:
        return []
    from .adapt.ledger import ent_keys, vn_ids
    keys = ent_keys(loc)
    act1 = (smap.get("acts") or [{}])[0].get("to_scene")
    end = max((s["to"] for s in smap.get("scenes", []) if act1 and s["id"] <= act1), default=0)
    return [{"id": k["id"], "fact": vn_ids(k["fact"], keys, loc.get("money"))} for k in smap["secrets"]
            if k.get("listener_learns_line") and int(k["listener_learns_line"]) > end]


def genre_keywords(cfg: Config, st: Story) -> list[str]:
    """Từ khóa thể loại: gói thể loại của truyện (config/style.yaml, rút từ benchmark) → dự phòng thumb.yaml genre_words."""
    facts = read_json(st.p("adapt", "content_facts.json"), default={}) or {}
    motifs = facts.get("motifs") or (st.bible().get("motif_tags") if st.p("bible.json").exists() else []) or []
    try:
        from .style.genres import keywords   # gói thể loại (agent benchmark) — có thể chưa có
        kw = keywords(motifs)
        if kw:
            return kw
    except Exception:  # noqa: BLE001
        pass
    return list((read_yaml(ROOT / "config" / "thumb.yaml") or {}).get("genre_words") or [])


def win_titles() -> list[str]:
    """Tiêu đề video thắng trong benchmark (data/style/benchmark.json) — mẫu CÁCH VIẾT cho model, bỏ nhãn kênh/tiền tố."""
    b = read_json(ROOT / "data" / "style" / "benchmark.json", default={}) or {}
    out = []
    for v in b.get("videos") or []:
        t = re.sub(r"\[[^\]]*\]|#\S+", " ", str(v.get("title") or ""))
        parts = [x.strip(" |:-") for x in re.split(r"\|\|?|\s:\s", t) if x.strip(" |:-")]
        core = max(parts, key=len) if parts else ""
        if len(core.split()) >= 4:
            out.append(core)
    return out


def _facts(st: Story) -> str:
    f = read_json(st.p("adapt", "content_facts.json"), default={}) or {}
    return json.dumps({k: f.get(k) for k in ("logline", "characters", "relations", "motifs", "peak_moment")}, ensure_ascii=False)[:5000]


def propose(cfg: Config, st: Story, *, n: int | None = None) -> dict:
    from .adapt.common import Ctx
    from .seo import entity_problems, full_title, story_corpus_full, title_label
    H = _settings(cfg)
    keep = int(n or H.get("keep", 3))
    ctx = Ctx(cfg, st, practice=st.practice)
    op = opening(st, int(H.get("opening_lines", 40)))
    secrets = late_secrets(st)
    kws = genre_keywords(cfg, st)
    label = title_label(cfg, st)
    room = int(cfg.channel["title"]["max_chars"]) - len(full_title(cfg, "", label)) - 1
    sec_txt = "\n".join(f"{s['id']} · {s['fact']}" for s in secrets) or "(không có)"
    tpl = (ROOT / "prompts" / "hook_write.md").read_text(encoding="utf-8")
    prompt = (tpl.replace("{{CHANNEL}}", cfg.channel["name"]).replace("{{OPENING}}", op).replace("{{FACTS}}", _facts(st))
              .replace("{{GENRE_KEYWORDS}}", ", ".join(kws)).replace("{{SECRETS}}", sec_txt)
              .replace("{{N}}", str(int(H.get("candidates", 6)))).replace("{{MAX_CHARS}}", str(room))
              .replace("{{WIN_TITLES}}", "\n".join(f"- {t}" for t in win_titles()) or "(chưa có benchmark)"))

    def ok_write(d):
        assert len(d.get("hooks") or []) >= keep, f"cần ít nhất {keep} câu móc"
    cands = [h for h in ctx.llm(prompt, role="write", step="hook.write", as_json=True, validate=ok_write)["hooks"] if str(h.get("text") or "").strip()]
    for i, h in enumerate(cands, 1):
        h["id"] = i
        h["text"] = re.sub(r"\s+", " ", nfc(str(h["text"]))).strip(" .\"'“”")
    jt = (ROOT / "prompts" / "hook_judge.md").read_text(encoding="utf-8")
    jp = (jt.replace("{{OPENING}}", op).replace("{{FACTS}}", _facts(st)).replace("{{SECRETS}}", sec_txt)
          .replace("{{HOOKS}}", "\n".join(f"{h['id']} · {h['text']}" for h in cands)))

    def ok_judge(d):
        assert {v.get("id") for v in d.get("verdicts") or []} >= {h["id"] for h in cands}, "thiếu phán cho một số câu"
    ver = {v["id"]: v for v in ctx.llm(jp, role="judge", step="hook.judge", as_json=True, validate=ok_judge)["verdicts"]}
    # ĐỌC LẠNH: model khác, KHÔNG cho xem gì về truyện — người lạ đọc lướt một lần phải hiểu ai làm gì với ai
    ct = (ROOT / "prompts" / "hook_cold.md").read_text(encoding="utf-8").replace("{{HOOKS}}", "\n".join(f"{h['id']} · {h['text']}" for h in cands))

    def ok_cold(d):
        assert {v.get("id") for v in d.get("reads") or []} >= {h["id"] for h in cands}, "thiếu câu"
    cold = {v["id"]: v for v in ctx.llm(ct, role="judge", step="hook.cold", as_json=True, validate=ok_cold)["reads"]}
    corpus = story_corpus_full(st, read_json(st.p("seo_draft.json"), default={}))
    sec_ids = {s["id"] for s in secrets}
    for h in cands:
        v = ver.get(h["id"], {})
        h["judge"] = v
        c = cold.get(h["id"], {})
        h["cold_read"] = c
        why = []
        if not c.get("understood"):
            why.append("người lạ đọc không hiểu" + (f" ({', '.join(c.get('confusing') or [])})" if c.get("confusing") else ""))
        if v.get("generic"):
            why.append(f"chung chung: {v.get('generic_why', '')}")
        if not v.get("concrete", False):
            why.append("không nêu ai làm gì / cú phản đòn")
        sp = [x for x in v.get("spoiler") or [] if x in sec_ids]
        if sp:
            why.append("lộ điều chưa biết: " + ", ".join(sp))
        if v.get("faithful") is False:
            why.append(f"sai truyện: {v.get('faithful_why', '')}")
        if len(h["text"]) > room:
            why.append(f"dài {len(h['text'])} > {room} ký tự")
        if h["text"].isupper():
            why.append("viết hoa toàn bộ")
        low = nfc(h["text"]).lower()
        if kws and not any(nfc(k).lower() in low for k in kws):
            why.append("thiếu từ khóa thể loại")
        why += [f"thực thể: {e}" for e in entity_problems(cfg, h["text"], corpus)]
        h["rejected"] = why
        h["score"] = int(v.get("score") or 0) + int(c.get("want_to_click") or 0)   # chấm trong truyện + muốn bấm khi đọc lạnh
    good = sorted([h for h in cands if not h["rejected"]], key=lambda h: -h["score"])
    if len(good) < keep:
        log(f"  ⚠ chỉ {len(good)} câu móc qua kiểm (cần {keep}) — bổ sung câu trượt ít lỗi nhất, ghi rõ lỗi")
        good += sorted([h for h in cands if h["rejected"]], key=lambda h: (len(h["rejected"]), -h["score"]))[: keep - len(good)]
    out = {"hooks": good[:keep], "all": cands, "chosen": None, "genre_keywords": kws, "secrets_checked": len(secrets),
           "titles": [full_title(cfg, h["text"], label) for h in good[:keep]]}
    old = read_json(st.p("upload", "hooks.json"), default={}) or {}
    if old.get("chosen") and old["chosen"] in [h["text"] for h in good[:keep]]:
        out["chosen"] = old["chosen"]
    st.p("upload").mkdir(exist_ok=True)
    write_json(st.p("upload", "hooks.json"), out)
    for k, h in enumerate(out["hooks"], 1):
        log(f"  {k}. {h['text']}  (điểm {h['score']}/20" + (f"; ⚠ {'; '.join(h['rejected'])}" if h["rejected"] else "") + ")")
        log(f"     người lạ hiểu là: {(h.get('cold_read') or {}).get('retell', '')}")
    return out


def pick(st: Story, k: int, *, tty: bool) -> str:
    """Chủ kênh chọn câu móc thứ k (1-based). Truyện thật: chỉ ở terminal (tty); bài tập: được chọn từ script."""
    if not st.practice and not tty:
        raise TitiError("Chọn câu móc chỉ chạy trong terminal tương tác (truyện thật)")
    d = read_json(st.p("upload", "hooks.json"), default={}) or {}
    hs = d.get("hooks") or []
    if not 1 <= k <= len(hs):
        raise TitiError(f"Không có câu móc số {k} (có {len(hs)}) — chạy `titi hook <id>` trước")
    d["chosen"] = hs[k - 1]["text"]
    write_json(st.p("upload", "hooks.json"), d)
    return d["chosen"]


def chosen(st: Story) -> str | None:
    return (read_json(st.p("upload", "hooks.json"), default={}) or {}).get("chosen")
