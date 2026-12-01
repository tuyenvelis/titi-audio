"""Câu móc (docs/THUMB.md §2) — dùng CHUNG cho tiêu đề "[Truyện Audio Full] {Câu Móc} | Ti Ti Audio Số N" và thumbnail.

Sau G2, trước seo.plan (`titi hook N`):
1. VIẾT (adapt models.write): từ bảng sự kiện phần đầu + phần mở đầu đã duyệt, theo KHUÔN CÂU học từ tiêu đề thắng
   (config/title_patterns.json), độ dài trong khoảng của tiêu đề thắng; một câu tự nhiên, một hình ảnh chính.
2. ĐỌC LÀ HIỂU (lỗi chặn): model khác chỉ thấy câu móc, kể lại tình huống bằng một câu.
3. CHẤM (models.judge, có thấy truyện): lời kể lại có đúng truyện không (sai → loại), chung chung, lộ kết (bảng bí mật), sai sự thật,
   không theo khuôn, không tự nhiên. Code thêm: độ dài, thực thể lạ.
4. XẾP HẠNG MÙ: model khác chấm "muốn bấm" cho câu móc trộn lẫn 10 tiêu đề thắng thật (không biết câu nào của kênh).
Giữ 3 câu tốt nhất → upload/hooks.json; chủ kênh chọn `titi hook N --pick K` (truyện thật chỉ ở terminal).
"""
from __future__ import annotations

import random
import re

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


def _smap_loc(st: Story) -> tuple[dict, dict]:
    return (read_json(st.p("adapt", "source_map.json"), default={}) or {}), (read_json(st.p("adapt", "localization.json"), default={}) or {})


def _act1_end(smap: dict) -> int:
    act1 = (smap.get("acts") or [{}])[0].get("to_scene")
    return max((s["to"] for s in smap.get("scenes", []) if act1 and s["id"] <= act1), default=0)


def late_secrets(st: Story) -> list[dict]:
    """Bí mật người nghe chỉ biết SAU hồi 1 (bản đồ nguồn) → không câu móc nào được nói ra."""
    smap, loc = _smap_loc(st)
    if not smap.get("secrets") or not loc:
        return []
    from .adapt.ledger import ent_keys, vn_ids
    keys, end = ent_keys(loc), _act1_end(smap)
    return [{"id": k["id"], "fact": vn_ids(k["fact"], keys, loc.get("money"))} for k in smap["secrets"]
            if k.get("listener_learns_line") and int(k["listener_learns_line"]) > end]


def early_events(st: Story, limit: int) -> list[str]:
    """Bảng sự kiện hồi 1 (bản đồ nguồn, đã Việt hóa tên/tiền) — nguồn sự thật để viết câu móc."""
    smap, loc = _smap_loc(st)
    if not smap.get("events") or not loc:
        return []
    from .adapt.ledger import ent_keys, vn_ids
    keys, end = ent_keys(loc), _act1_end(smap)
    tl = {"past_life": "kiếp trước", "now": "", "flashback": "hồi tưởng"}
    out = []
    for e in smap["events"]:
        if int((e.get("lines") or [0])[0]) > end:
            break
        pre = tl.get(e.get("timeline"), "")
        out.append((f"({pre}) " if pre else "") + vn_ids(e["what"], keys, loc.get("money")))
    return out[:limit]


def genre_keywords(cfg: Config, st: Story) -> list[str]:
    facts = read_json(st.p("adapt", "content_facts.json"), default={}) or {}
    motifs = facts.get("motifs") or (st.bible().get("motif_tags") if st.p("bible.json").exists() else []) or []
    try:
        from .style.genres import keywords
        kw = keywords(motifs)
        if kw:
            return kw
    except Exception:  # noqa: BLE001
        pass
    return list((read_yaml(ROOT / "config" / "thumb.yaml") or {}).get("genre_words") or [])


def length_range(cfg: Config, st: Story) -> tuple[int, int]:
    """Khoảng ký tự của phần câu móc: p25–p75 của tiêu đề thắng, trần là chỗ còn lại trong tiêu đề YouTube."""
    from .seo import full_title, title_label
    from .title_patterns import load
    L = (load().get("length") or {}).get("chars") or {}
    room = int(cfg.channel["title"]["max_chars"]) - len(full_title(cfg, "", title_label(cfg, st))) - 1
    lo = int(L.get("p25") or 30)
    return min(lo, room), min(int(L.get("p75") or room), room)


def _fill(tpl: str, **kw) -> str:
    for k, v in kw.items():
        tpl = tpl.replace("{{" + k + "}}", str(v))
    return tpl


def propose(cfg: Config, st: Story, *, n: int | None = None) -> dict:
    from .adapt.common import Ctx
    from .seo import entity_problems, full_title, story_corpus_full, title_label
    from .title_patterns import load as load_patterns
    H = _settings(cfg)
    keep = int(n or H.get("keep", 3))
    ctx = Ctx(cfg, st, practice=st.practice)
    TP = load_patterns()
    if not TP.get("patterns"):
        raise TitiError("Chưa có khuôn câu tiêu đề — chạy `titi style titles` (config/title_patterns.json)")
    pats = {p["id"]: p for p in TP["patterns"]}
    pat_txt = "\n".join(f"{p['id']} · {p['template']} ({p.get('when', '')})" for p in TP["patterns"])
    wins = [t["core"] for t in TP.get("titles") or []]
    op = opening(st, int(H.get("opening_lines", 40)))
    ev = "\n".join(f"- {e}" for e in early_events(st, int(H.get("events_max", 60)))) or "(không có)"
    secrets = late_secrets(st)
    sec_txt = "\n".join(f"{s['id']} · {s['fact']}" for s in secrets) or "(không có)"
    kws = genre_keywords(cfg, st)
    lo, hi = length_range(cfg, st)
    label = title_label(cfg, st)

    # 1. viết
    prompt = _fill((ROOT / "prompts" / "hook_write.md").read_text(encoding="utf-8"), CHANNEL=cfg.channel["name"], EVENTS=ev, OPENING=op,
                   SECRETS=sec_txt, PATTERNS=pat_txt, WIN_TITLES="\n".join(f"- {t}" for t in wins[: int(H.get("win_titles", 20))]),
                   GENRE_KEYWORDS=", ".join(kws), N=int(H.get("candidates", 10)), LEN_MIN=lo, LEN_MAX=hi)

    def ok_write(d):
        assert len(d.get("hooks") or []) >= keep, f"cần ít nhất {keep} câu móc"
    cands = [h for h in ctx.llm(prompt, role="write", step="hook.write", as_json=True, validate=ok_write)["hooks"]
             if str(h.get("text") or "").strip()]
    for i, h in enumerate(cands, 1):
        h["id"] = i
        h["text"] = re.sub(r"\s+", " ", nfc(str(h["text"]))).strip(" .\"'“”")
    listing = "\n".join(f"{h['id']} · {h['text']}" for h in cands)

    # 2. đọc là hiểu — model khác, không thấy truyện
    def ok_cold(d):
        assert {v.get("id") for v in d.get("reads") or []} >= {h["id"] for h in cands}, "thiếu câu"
    cold = {v["id"]: v for v in ctx.llm(_fill((ROOT / "prompts" / "hook_cold.md").read_text(encoding="utf-8"), HOOKS=listing),
                                        role="judge", step="hook.cold", as_json=True, validate=ok_cold)["reads"]}

    # 3. chấm có thấy truyện: lời kể lại đúng không, chung chung, lộ kết, sai sự thật, khuôn, tự nhiên
    def ok_judge(d):
        assert {v.get("id") for v in d.get("verdicts") or []} >= {h["id"] for h in cands}, "thiếu phán cho một số câu"
    jl = "\n".join(f"{h['id']} · {h['text']} · khuôn {h.get('pattern')} · người lạ kể: {cold.get(h['id'], {}).get('retell', 'không hiểu')}"
                   for h in cands)
    ver = {v["id"]: v for v in ctx.llm(_fill((ROOT / "prompts" / "hook_judge.md").read_text(encoding="utf-8"), OPENING=op, EVENTS=ev,
                                             SECRETS=sec_txt, PATTERNS=pat_txt, HOOKS=jl),
                                       role="judge", step="hook.judge", as_json=True, validate=ok_judge)["verdicts"]}
    corpus = story_corpus_full(st, read_json(st.p("seo_draft.json"), default={}))
    sec_ids = {s["id"] for s in secrets}
    for h in cands:
        v, c = ver.get(h["id"], {}), cold.get(h["id"], {})
        h["cold_read"], h["judge"] = c, v
        tests = {
            "doc_la_hieu": bool(c.get("understood")) and bool(v.get("retell_correct")),
            "khong_chung_chung": not v.get("generic"),
            "khong_lo_ket": not [x for x in v.get("spoiler") or [] if x in sec_ids],
            "dung_su_that": v.get("faithful") is not False,
            "theo_khuon": h.get("pattern") in pats and v.get("pattern_ok") is not False,
            "tu_nhien": v.get("natural") is not False,
            "do_dai": lo <= len(h["text"]) <= hi,
            "khong_hoa_toan_bo": not h["text"].isupper(),
            "thuc_the": not entity_problems(cfg, h["text"], corpus),
        }
        h["tests"] = tests
        h["genre_keyword"] = next((k for k in kws if nfc(k).lower() in nfc(h["text"]).lower()), "")
        h["rejected"] = [k for k, ok in tests.items() if not ok]
        if not tests["doc_la_hieu"]:
            h["why"] = c.get("retell") or "không hiểu"
    good = [h for h in cands if not h["rejected"]]

    # 4. xếp hạng mù: trộn với 10 tiêu đề thắng thật, model khác chấm "muốn bấm"
    pool = [h for h in cands if not h["rejected"]] or cands
    rng = random.Random(st.id)
    real = rng.sample(wins, min(int(H.get("rank_real", 10)), len(wins)))
    items = [("me", h["id"], h["text"]) for h in pool] + [("real", i, t) for i, t in enumerate(real)]
    rng.shuffle(items)
    rl = "\n".join(f"{k} · {t}" for k, (_, _, t) in enumerate(items, 1))

    def ok_rank(d):
        assert len(d.get("scores") or []) >= len(items), "thiếu điểm"
    sc = {s["id"]: int(s.get("click") or 0) for s in ctx.llm(_fill((ROOT / "prompts" / "hook_rank.md").read_text(encoding="utf-8"), TITLES=rl),
                                                           role="judge", step="hook.rank", as_json=True, validate=ok_rank)["scores"]}
    real_scores = sorted(sc.get(k, 0) for k, (who, _, _) in enumerate(items, 1) if who == "real")
    for k, (who, hid, _) in enumerate(items, 1):
        if who == "me":
            h = next(x for x in cands if x["id"] == hid)
            h["click"] = sc.get(k, 0)
            h["beats_real"] = sum(r < h["click"] for r in real_scores)   # hơn bao nhiêu / 10 tiêu đề thắng thật
    good = sorted(good, key=lambda h: (-h.get("click", 0), -h.get("beats_real", 0)))
    if len(good) < keep:
        log(f"  ⚠ chỉ {len(good)} câu móc qua mọi phép thử (cần {keep}) — bổ sung câu trượt ít nhất, ghi rõ phép thử trượt")
        rest = sorted([h for h in cands if h["rejected"]], key=lambda h: ("doc_la_hieu" in h["rejected"], len(h["rejected"]), -h.get("click", 0)))
        good += rest[: keep - len(good)]
    out = {"hooks": good[:keep], "all": cands, "chosen": None, "real_titles_ranked": real, "real_scores": real_scores,
           "length": [lo, hi], "genre_keywords": kws, "secrets_checked": len(secrets),
           "titles": [full_title(cfg, h["text"], label) for h in good[:keep]], "calls": ctx.calls()[-4:]}
    old = read_json(st.p("upload", "hooks.json"), default={}) or {}
    if old.get("chosen") and old["chosen"] in [h["text"] for h in good[:keep]]:
        out["chosen"] = old["chosen"]
    st.p("upload").mkdir(exist_ok=True)
    write_json(st.p("upload", "hooks.json"), out)
    for k, h in enumerate(out["hooks"], 1):
        log(f"  {k}. {h['text']}  (khuôn {h.get('pattern')} · muốn bấm {h.get('click')}/10 · hơn {h.get('beats_real')}/{len(real_scores)} "
            f"tiêu đề thắng" + (f" · ✘ {', '.join(h['rejected'])}" if h["rejected"] else "") + ")")
        log(f"     người lạ kể lại: {(h.get('cold_read') or {}).get('retell', '')}")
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

