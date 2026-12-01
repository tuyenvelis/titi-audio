"""Gói đăng, hai bước:
- seo.plan (ngay sau G2, trước voice) — ĐÓNG BĂNG chữ: tiêu đề, từ khóa, mô tả ngắn, chữ thumbnail, nhãn sổ, hashtag, tag →
  upload/plan.json (kèm băm đầu vào). Kiểm cứng: thực thể trong tiêu đề/từ khóa phải có trong truyện.
- seo.pack (sau audio) — chương, phụ đề .srt (tải lên, không đốt vào hình), mốc quảng cáo, mô tả đủ → upload/metadata.{md,json}.
Mọi thứ ra stories/<id>/upload/."""
from __future__ import annotations

import re
import unicodedata

from .config import Config
from .project import Registry, Story
from .util import TitiError, log, mmss, nfc, read_json, srt_time, write_json, write_text

STOP = set("của và là thì mà cho với một những các có không được bị đã sẽ đang tôi cô anh em bà ông nó họ ta này đó khi rồi lại".split())


def check_title(cfg: Config, title: str, n: int, label: str | None = None) -> list[str]:
    """label: nhãn cuối tiêu đề (mặc định "| Ti Ti Audio Số n"; truyện bài tập: seo.title_label)."""
    T = cfg.channel["title"]
    label = label or T["label_format"].format(n=n)
    errs = []
    t = nfc(title).strip()
    if len(t) > T["max_chars"]:
        errs.append(f"dài {len(t)} ký tự (> {T['max_chars']})")
    if not t.endswith(label):
        errs.append(f"phải kết thúc bằng '{label}'")
    pre = T.get("prefix") or ""
    if pre and not t.startswith(pre):
        errs.append(f"phải bắt đầu bằng '{pre}'")
    hook = t[: -len(label)].strip() if t.endswith(label) else t
    hook = hook[len(pre):].strip() if pre and hook.startswith(pre) else hook
    if len(hook) < 15:
        errs.append("phần móc quá ngắn")
    if t.isupper():
        errs.append("không viết hoa toàn bộ")
    return errs


def ascii_fold(s: str) -> str:
    """Bỏ dấu tiếng Việt (đ → d)."""
    s = unicodedata.normalize("NFD", nfc(s).replace("đ", "d").replace("Đ", "D"))
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def norm_hashtag(h: str) -> str:
    """'#truyện hào môn' / 'mẹ_chồng nàng-dâu' → '#TruyenHaoMon' / '#MeChongNangDau'. Đã ghép sẵn ('#TiTiAudio') thì giữ chữ hoa bên trong."""
    raw = ascii_fold(h.strip().lstrip("#"))
    parts = [w for w in re.split(r"[^0-9A-Za-z]+", raw) if w]
    if not parts:
        return ""
    return "#" + "".join(w[0].upper() + w[1:] for w in parts)


def build_hashtags(cfg: Config, draft_tags: list[str], motifs: list[str], keywords: list[str] | None = None) -> list[str]:
    """Cố định (#TiTiAudio #TruyenAudio) đứng đầu + 1–3 theo motif (bảng hashtags_by_motif, rồi hashtag LLM đề xuất)."""
    ch = cfg.channel
    fixed = [norm_hashtag(h) for h in ch.get("hashtags_fixed", ["#TiTiAudio", "#TruyenAudio"])]
    table = {ascii_fold(k).lower().replace(" ", "_"): v for k, v in (ch.get("hashtags_by_motif") or {}).items()}
    found: list[str] = []
    for m in list(motifs) + list(keywords or []):
        key = ascii_fold(m).lower().replace(" ", "_").replace("-", "_")
        for pat, tag in table.items():
            if pat in key:
                found.append(norm_hashtag(tag))
    found += [norm_hashtag(h) for h in draft_tags or []]
    seen = {x.lower() for x in fixed}
    extra = []
    for h in found:
        if h and h.lower() not in seen:
            seen.add(h.lower())
            extra.append(h)
    return (fixed + extra)[: int(ch.get("hashtags_max", 5))]


def strip_banned(text: str, banned: list[str]) -> tuple[str, list[str]]:
    """Bỏ câu kiểu hướng dẫn kênh ('tìm số truyện', 'kênh này sẽ…') khỏi đoạn mô tả. Trả (đoạn sạch, câu đã bỏ)."""
    sents = re.split(r"(?<=[.!?…])\s+", text.strip())
    keep, drop = [], []
    for x in sents:
        (drop if any(b.lower() in nfc(x).lower() for b in banned) else keep).append(x)
    return " ".join(keep).strip(), drop


def description_line1(hook: str, keyword: str, line1: str = "") -> str:
    """Dòng 1 mô tả: móc + từ khóa chính, không lặp nguyên văn tiêu đề. Ưu tiên câu LLM viết (description_line1)."""
    if line1 and nfc(line1).strip().lower() != nfc(hook).strip().lower():
        return line1.strip()
    kw = (keyword or "").strip()
    if kw and kw.lower() not in hook.lower():
        return f"{hook} – {kw[0].upper() + kw[1:]}"
    return f"{hook} – truyện audio trọn bộ" if "trọn bộ" not in hook.lower() else f"{hook} – nghe full"


def words(s: str) -> set[str]:
    return {w for w in re.findall(r"\w+", nfc(s).lower()) if w not in STOP and len(w) > 1}


def title_core(title: str) -> str:
    """Phần câu móc của tiêu đề: bỏ tiền tố [..] đầu và nhãn "| Ti Ti Audio …" cuối."""
    t = re.sub(r"\|\s*ti\s*ti\s*audio.*$", "", nfc(title), flags=re.I).strip()
    return re.sub(r"^\s*\[[^\]]*\]\s*", "", t).strip()


def full_title(cfg: Config, core: str, label: str) -> str:
    """'CÂU MÓC | Ti Ti Audio Số N' (tiền tố title.prefix nếu có) — thumbnail dùng CÙNG câu móc (thumb.hook_of)."""
    pre = cfg.channel["title"].get("prefix") or ""
    return " ".join(x for x in (pre, core, label) if x)


def chapters(tl: dict, draft: dict) -> list[dict]:
    beat_at = {str(b["n"]): b["at"] for b in tl["beats"]}
    rows = []
    for c in draft.get("chapters") or []:
        at = beat_at.get(str(c.get("beat")))
        if at is not None:
            rows.append({"at": at, "label": c["label"].strip()})
    rows.sort(key=lambda r: r["at"])
    if rows:
        rows[0]["at"] = 0.0
    clean = []
    for r in rows:  # YouTube: chương đầu 0:00, mỗi chương ≥ 10 s
        if clean and r["at"] - clean[-1]["at"] < 10:
            continue
        clean.append(r)
    return clean


def disclosure_lines(cfg: Config) -> list[str]:
    """Mục "Khai báo" của metadata.md: nhắc trả lời đúng câu hỏi nội dung đã thay đổi/tổng hợp của YouTube Studio."""
    return ["- YouTube Studio → Chi tiết → \"Nội dung đã thay đổi hoặc tổng hợp\": trả lời đúng thực tế — giọng đọc là giọng AI; "
            "hình là tranh minh họa do code vẽ, không chân thật, không phải người/cảnh thật.",
            "- Mô tả đã có dòng \"Giọng đọc được tạo bằng AI.\""]


def build_tags(cfg: Config, n: int, motifs: list[str], keywords: list[str], seo_keywords: list[str] | None = None,
               label_variants: bool = True) -> list[str]:
    """Tag: biến thể nhãn số (bắt lỗi gõ) + cụm từ khóa thật của titi iq (chính + phụ, có dấu + không dấu)
    + từ khóa search intent của tiêu đề + motif của truyện + tag chung. ≤ 480 ký tự (bỏ từ cuối)."""
    tags = [t.format(n=n) for t in cfg.channel["label_tag_variants"]] if label_variants else []   # bài tập: không tag "số N"
    for k in seo_keywords or []:
        k = nfc(k).strip().lower()
        if k:
            tags += [k, ascii_fold(k)]
    tags += [k.strip().lower() for k in keywords if k.strip()]
    tags += [m.replace("_", " ").strip().lower() for m in motifs if m.strip()]
    tags += list(cfg.channel.get("tags_base") or [])
    tags = list(dict.fromkeys(tags))
    while len(", ".join(tags)) > 480:
        tags.pop()
    return tags


def story_corpus_of(st: Story, draft: dict) -> dict:
    """Vốn từ truyện cho titi iq (chọn từ khóa hợp truyện): bible (logline, motif, nhân vật, nhịp…), kịch bản, tiêu đề/tóm tắt R3."""
    from .iq.titles import story_corpus
    b = st.bible() if st.p("bible.json").exists() else {}
    texts = [b.get("logline", ""), b.get("title_seed", ""), " ".join(map(str, b.get("motif_tags") or [])),
             " ".join(map(str, b.get("five_lines") or [])), " ".join(map(str, b.get("twenty_lines") or [])),
             json_text(b.get("hook")), *[f"{c.get('name', '')} {c.get('role', '')}" for c in b.get("characters") or []],
             *[f"{x.get('event', '')} {x.get('function', '')}" for x in b.get("beats") or [] if isinstance(x, dict)],
             draft.get("summary", ""), *[o.get("title", "") for o in draft.get("title_options") or []]]
    sp = st.p("script.txt")
    if sp.exists():
        texts.append(re.sub(r"\[[^\]]*\]", " ", sp.read_text(encoding="utf-8")))
    return story_corpus([t for t in texts if t], b.get("family"))


def json_text(x) -> str:
    if isinstance(x, dict):
        return " ".join(json_text(v) for v in x.values())
    if isinstance(x, list):
        return " ".join(json_text(v) for v in x)
    return str(x) if isinstance(x, str) else ""


def shorts_md(shorts: list[dict]) -> list[str]:
    """Mục Shorts của metadata.md (titi shorts ghi lại mục này sau khi cắt — seo chạy trước visual/shorts)."""
    return ["## Shorts / TikTok"] + [f"- `{s['file']}` ({s['duration']}s): {s['title']}" for s in shorts]


def frozen(st: Story) -> dict:
    """Bản chữ ĐÃ ĐÓNG BĂNG của truyện (upload/plan.json, sau `titi seo` / seo.plan): title, keyword, description_line1, summary,
    thumb_texts [{text, warnings}], label {num, title}, hashtags, tags. Chưa có → {}."""
    return read_json(st.p("upload", "plan.json"), default={}) or {}


def _sha1(p) -> str:
    import hashlib
    return hashlib.sha1(p.read_bytes()).hexdigest() if p.exists() else ""


FROZEN_KEYS = ["title", "keyword", "description_line1", "summary", "thumb_texts", "label", "hashtags", "tags"]
# mục đóng băng đổi → bước phải làm lại
AFFECTS = {"title": ["seo_pack", "thumb", "qa"], "label": ["visual", "shorts", "qa"], "thumb_texts": ["thumb", "qa"],
           "keyword": ["seo_pack", "qa"], "description_line1": ["seo_pack", "qa"], "summary": ["seo_pack", "qa"],
           "hashtags": ["seo_pack", "qa"], "tags": ["seo_pack", "qa"]}


def rebuild_estimate(cfg: Config, st: Story, steps: list[str]) -> dict:
    """Ước lượng phút làm lại từng bước (dựng hình ~150 khung/s trên máy 20 luồng; thumbnail ~3 phút với ComfyUI)."""
    tl = read_json(st.p("timeline.json"), default={}) or {}
    dur = float(tl.get("duration") or 0)
    fps = int((cfg.pipeline.get("visual") or {}).get("fps", 15))
    sh = sum(float(x.get("end", 0)) - float(x.get("start", 0)) for x in tl.get("shorts") or [])
    est = {"visual": dur * fps / 150 / 60 + 0.5, "shorts": max(15.0, sh) * fps / 60 / 60 + 0.3 * len(tl.get("shorts") or []),
           "thumb": 3.0, "seo_pack": 0.1, "qa": 0.5 + dur / 3600}
    return {s: round(est.get(s, 0.5), 1) for s in steps}


def confirm(st: Story, msg: str) -> bool:
    """Xác nhận ở terminal: gõ lại số truyện. Truyện bài tập: chỉ ghi log. Không có TTY → từ chối (TitiError)."""
    import sys
    if st.practice:
        log(f"  (bài tập) {msg} — tự đồng ý")
        return True
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        raise TitiError(f"{msg}\nCần xác nhận ở terminal (gõ lại số truyện) — chạy lại lệnh này trong cửa sổ dòng lệnh.")
    ans = input(f"{msg}\nGõ lại số truyện ({st.index}) để đồng ý, Enter để hủy: ").strip()
    if ans != str(st.index):
        raise TitiError("Đã hủy — giữ bản chữ đóng băng cũ.")
    return True


def story_corpus_full(st: Story, draft: dict) -> dict:
    """story_corpus_of + adapt/content_facts.json (sau G2): nhân vật, quan hệ, motif, nơi chốn, tiền, cao trào."""
    from .iq.titles import fold_words, story_corpus
    cf = read_json(st.p("adapt", "content_facts.json"), default={}) or {}
    base = story_corpus_of(st, draft)
    if not cf:
        return base
    extra = story_corpus([json_text(cf)])
    rels = " ".join(str(r.get("label", "")) for r in cf.get("relations") or [])
    married = base["married"]
    if cf.get("relations") is not None:
        w = set(fold_words(rels))
        married = bool(w & {"vo", "chong", "dau", "re", "thong"})
    return {"words": base["words"] | extra["words"], "bigrams": base["bigrams"] | extra["bigrams"], "married": married}


def entity_problems(cfg: Config, text: str, corpus: dict) -> list[str]:
    """Kiểm cứng: cụm thực thể ngách (mẹ chồng, hào môn, tổng tài, ly hôn… — iq niche_direct/near) có trong `text` thì truyện phải có."""
    from .iq.common import contains_phrase, settings as iq_settings
    from .iq.titles import relevant
    S = iq_settings(cfg)
    out = []
    for ent in list(S.get("niche_direct") or []) + list(S.get("niche_near") or []):
        if contains_phrase(text, ent):
            ok, why = relevant(ent, corpus)
            if not ok:
                out.append(f"«{ent}»: {why}")
    return out


def title_label(cfg: Config, st: Story) -> str:
    """Nhãn cuối tiêu đề: "| Ti Ti Audio Số N"; truyện bài tập: "| Ti Ti Audio · Bài tập" (không số)."""
    if st.practice:
        from .project import PRACTICE_LABEL
        return f"| {cfg.channel.get('label', 'Ti Ti Audio')} · {PRACTICE_LABEL}"
    return cfg.channel["title"]["label_format"].format(n=st.index)


def plan(cfg: Config, st: Story, choose: int | None = None) -> dict:
    """ĐÓNG BĂNG CHỮ ngay sau G2 (trước voice): tiêu đề, từ khóa, mô tả ngắn, chữ thumbnail, nhãn sổ, hashtag → upload/plan.json.
    Kiểm cứng: từ khóa chính + tiêu đề không được có thực thể truyện không có (relevant/entity_problems). Chạy lại mà mục đóng băng
    đổi → báo bước phải làm lại + phút ước tính, cần xác nhận (TTY; bài tập: chỉ log), rồi đánh dấu các bước đó ↻."""
    st.require("seo_plan")
    draft = read_json(st.p("seo_draft.json"), default={})
    n = st.index
    label = title_label(cfg, st)
    opts = draft.get("title_options") or []
    if not opts:
        raise TitiError("seo_draft.json không có title_options (chạy lại bước remake)")
    from .hooks import chosen as hook_chosen
    picked = hook_chosen(st)   # câu móc chủ kênh đã chọn (titi hook) → phương án 0, bắt buộc dùng
    if picked:
        opts = [{"title": picked, "type": "câu_móc_đã_chọn", "keyword": (opts[0] or {}).get("keyword", "")}] + list(opts)
        choose = 0
    opts = [{**o, "title": full_title(cfg, title_core(o["title"]), label)} for o in opts]   # tiền tố + nhãn do code ghép
    checked = [{"title": o["title"], "type": o.get("type", ""), "keyword": o.get("keyword", ""),
                "errors": check_title(cfg, o["title"], n, label=label)} for o in opts]
    motifs = [str(m) for m in (st.bible().get("motif_tags") or [])] if st.p("bible.json").exists() else []
    cf = read_json(st.p("adapt", "content_facts.json"), default={}) or {}
    motifs += [str(m) for m in cf.get("motifs") or [] if str(m) not in motifs]
    corpus = story_corpus_full(st, draft)
    for c in checked:   # thực thể trong tiêu đề phải có trong truyện
        c["entity_errors"] = entity_problems(cfg, c["title"], corpus)
    iq = None
    try:
        from .iq import seo_iq
        iq = seo_iq.analyze(cfg, n, [{**c, "errors": c["errors"] + c["entity_errors"]} for c in checked], motifs, corpus=corpus,
                            own_titles=None if not st.practice else [])
    except Exception as e:  # noqa: BLE001 — iq chỉ là phần thêm
        log(f"  ⚠ titi iq không chấm được tiêu đề: {str(e)[:120]}")
    ok_idx = [i for i, c in enumerate(checked) if not c["entity_errors"]]
    if not ok_idx:
        raise TitiError("Mọi phương án tiêu đề có thực thể truyện không có:\n  " +
                        "\n  ".join(f"{c['title']}: {'; '.join(c['entity_errors'])}" for c in checked))
    if choose is None:
        valid = [i for i in ok_idx if not checked[i]["errors"]] or ok_idx
        choose = iq["best"] if iq and iq["best"] in valid else valid[0]
    elif choose >= len(checked) or checked[choose]["entity_errors"]:
        raise TitiError(f"Phương án tiêu đề {choose} không dùng được: " + "; ".join(checked[choose]["entity_errors"] if choose < len(checked) else ["không có"]))
    pick = checked[choose]
    title = pick["title"]
    if pick["errors"]:  # quá dài → cắt phần câu móc ở ranh giới chữ
        core = title_core(title)
        room = cfg.channel["title"]["max_chars"] - len(full_title(cfg, "", label)) - 1
        if len(core) > room:
            core = core[:room].rsplit(" ", 1)[0].rstrip(" ,")
        title = full_title(cfg, core, label)
        pick["errors"] = check_title(cfg, title, n, label=label)
    keywords = [str(c.get("keyword") or "") for c in checked if c.get("keyword") and not c["entity_errors"]]
    from .iq.titles import relevant
    keywords = [k for k in keywords if relevant(k, corpus)[0]]
    seo_kw = [k for k in ([iq["primary"]] + iq["secondary"] if iq else []) if k]
    primary = iq["primary"] if iq and iq["primary"] else (pick.get("keyword", "") if relevant(pick.get("keyword", ""), corpus)[0] else "")
    hashtags = build_hashtags(cfg, draft.get("hashtags") or [], motifs, keywords + seo_kw)
    hook = title_core(title)
    banned = cfg.channel.get("description_banned") or []
    summary, dropped = strip_banned(draft.get("summary", ""), banned)
    line1, dropped1 = strip_banned(description_line1(hook, primary, draft.get("description_line1", "")), banned)
    desc_warn: list[str] = []
    if iq and primary:
        from .iq.common import contains_phrase
        from .iq.titles import check_description
        if line1 and not contains_phrase(line1, primary):   # dòng đầu phải chứa từ khóa chính
            line1 = f"{line1.rstrip(' .')} – {primary[0].upper() + primary[1:]}"
            log(f"  dòng đầu mô tả thêm từ khóa chính «{primary}»")
        desc_warn = check_description(line1, summary, primary, iq["secondary"])
        for w in desc_warn:
            log(f"  ⚠ {w}")
    if dropped or dropped1:
        log(f"  bỏ {len(dropped) + len(dropped1)} câu kiểu hướng dẫn kênh khỏi mô tả")
    tags = build_tags(cfg, n, motifs, keywords, seo_kw, label_variants=not st.practice)
    from .thumb import hook_of   # chữ thumbnail = CÙNG câu móc của tiêu đề, IN HOA (mẫu kênh, docs/THUMB.md)
    thumb_texts = [{"text": hook_of(title), "warnings": []}]
    from .visual import label_from_title
    new = {"title": title, "title_errors": pick["errors"], "title_choice": choose, "keyword": {"primary": primary, "secondary": iq["secondary"] if iq else []},
           "description_line1": line1, "summary": summary, "thumb_texts": thumb_texts, "label": label_from_title(st, title),
           "hashtags": hashtags, "tags": tags, "practice": st.practice,
           "options": [{k: c[k] for k in ("title", "type", "keyword", "errors", "entity_errors")} for c in checked],
           "inputs": {"script.txt": _sha1(st.p("script.txt")), "bible.json": _sha1(st.p("bible.json")),
                      "seo_draft.json": _sha1(st.p("seo_draft.json")), "content_facts.json": _sha1(st.p("adapt", "content_facts.json"))}}
    if iq:
        new |= {"iq": {"primary": iq["primary"], "secondary": iq["secondary"], "rejected": iq.get("rejected", [])[:12],
                       "scores": [{k: s[k] for k in ("i", "title", "score", "reasons")} for s in iq["scores"]], "best": iq["best"],
                       "post_windows": iq["post_windows"], "post_note": iq.get("post_note", ""), "store_size": iq.get("store_size", 0),
                       "has_rivals": iq.get("has_rivals", False), "candidates": iq.get("candidates", [])[:10]},
                "description_warnings": desc_warn}
    old = frozen(st)
    changed = [k for k in FROZEN_KEYS if old and old.get(k) != new.get(k)]
    if changed:
        steps = sorted({s for k in changed for s in AFFECTS[k] if st.done(s)}, key=lambda s: __import__("titi.project", fromlist=["STEPS"]).STEPS.index(s))
        if steps:
            est = rebuild_estimate(cfg, st, steps)
            msg = (f"Bản chữ đóng băng ĐỔI ({', '.join(changed)}): phải làm lại " + ", ".join(f"{s} ~{est[s]} phút" for s in steps)
                   + f" (tổng ~{round(sum(est.values()), 1)} phút).")
            confirm(st, msg)
            for s in steps:
                st.state["steps"][s]["status"] = "stale"
            st.save()
            new["rebuild"] = {"changed": changed, "steps": steps, "minutes": est}
    up = st.p("upload")
    up.mkdir(exist_ok=True)
    write_json(up / "plan.json", new)
    if not st.practice:
        Registry(cfg).set(n, title=title, status="planned")
    log(f"✔ upload/plan.json (đóng băng chữ) · {title}")
    st.mark("seo_plan", title=title)
    return new


def pack(cfg: Config, st: Story) -> dict:
    """Sau audio: chương, .srt, mốc quảng cáo, mô tả đủ (có chương), metadata.{md,json} — từ bản chữ đóng băng (plan.json)."""
    st.require("seo_pack")
    P = frozen(st)
    if not P:
        raise TitiError(f"Chưa đóng băng chữ (upload/plan.json) — chạy `titi seo {st.ref}`")
    tl = read_json(st.p("timeline.json"))
    draft = read_json(st.p("seo_draft.json"), default={})
    n = st.index
    title = P["title"]
    hook = re.sub(r"\|\s*ti\s*ti\s*audio.*$", "", title, flags=re.I).strip()
    chs = chapters(tl, draft)
    if len(chs) < 3:
        log("  ⚠ ít hơn 3 chương hợp lệ — YouTube sẽ không hiện chapters")
    desc = cfg.channel["description_template"].format(
        label=cfg.channel["label"], n=n if not st.practice else st.num_text, hook=hook, line1=P.get("description_line1") or hook,
        summary=P.get("summary", ""), chapters="\n".join(f"{mmss(c['at'])} {c['label']}" for c in chs), hashtags=" ".join(P["hashtags"]))
    up = st.p("upload")
    up.mkdir(exist_ok=True)
    srt = "\n".join(f"{k}\n{srt_time(l['start'])} --> {srt_time(l['end'])}\n{l['text']}\n" for k, l in enumerate(tl["lines"], 1))
    write_text(up / "captions.srt", srt)
    write_text(up / "chapters.txt", "\n".join(f"{mmss(c['at'])} {c['label']}" for c in chs) + "\n")
    write_text(up / "ad_breaks.txt", "\n".join(mmss(t) for t in tl["ad_breaks"]) + "\n")
    chj = [{"n": i + 1, "title": c["label"], "start": c["at"], "end": (chs[i + 1]["at"] if i + 1 < len(chs) else tl["duration"])} for i, c in enumerate(chs)]
    write_json(st.p("chapters.json"), chj)   # tương thích tools/yt/yt-report.mjs

    iq = P.get("iq")
    shorts = read_json(st.p("shorts", "shorts.json"), default=[])
    md = [f"# {title}", "", f"Độ dài: {mmss(tl['duration'])} · Nhãn: {title_label(cfg, st).lstrip('| ')}", "",
          "## Tiêu đề (đã chọn — đóng băng ở upload/plan.json)", title, "", "### Các phương án"]
    md += [f"- [{c['type']}] {c['title']}" + (f"  · từ khóa: {c['keyword']}" if c.get("keyword") else "")
           + (f"  ⚠ {'; '.join(c['errors'] + c.get('entity_errors', []))}" if c["errors"] or c.get("entity_errors") else "") for c in P.get("options", [])]
    if iq:
        from .iq import seo_iq
        md += [""] + seo_iq.md_section({**iq, "post_windows": iq.get("post_windows", [])}, P.get("title_choice", 0), P.get("description_warnings", []))
    md += ["", "## Mô tả", "```", desc.strip(), "```", "", "## Tag", ", ".join(P["tags"]), "", "## Hashtag", " ".join(P["hashtags"]), "",
           "## Chữ thumbnail"] + [f"- {t['text']}" + (f"  ⚠ {'; '.join(t['warnings'])}" if t["warnings"] else "") for t in P["thumb_texts"]]
    md += ["", "## Mốc quảng cáo giữa video (dán vào YouTube Studio)", *[f"- {mmss(t)}" for t in tl["ad_breaks"]], "",
           "## Khai báo", *disclosure_lines(cfg), "- Tải `captions.srt` làm phụ đề (không đốt vào hình).", ""]
    if shorts:
        md += shorts_md(shorts)
    write_text(up / "metadata.md", "\n".join(md) + "\n")
    pkg = {"title": title, "title_errors": P.get("title_errors", []), "description": desc, "tags": P["tags"], "hashtags": P["hashtags"],
           "chapters": chs, "thumb_texts": P["thumb_texts"], "ad_breaks": tl["ad_breaks"], "practice": st.practice,
           "inputs": {"timeline.json": _sha1(st.p("timeline.json")), "plan.json": _sha1(up / "plan.json")}}
    if iq:
        pkg |= {"seo_keywords": P["keyword"], "title_choice": P.get("title_choice", 0), "title_scores": iq.get("scores", []),
                "post_windows": iq.get("post_windows", []), "description_warnings": P.get("description_warnings", [])}
    write_json(up / "metadata.json", pkg)
    if not st.practice:
        Registry(cfg).set(n, title=title, status="packaged")
    log(f"✔ upload/metadata.md · {title}")
    st.mark("seo_pack", title=title)
    return pkg


def build(cfg: Config, st: Story, choose: int | None = None) -> dict:
    """Tương thích: plan (đóng băng chữ) + pack (khi đã có audio). choose = phương án tiêu đề (None = điểm titi iq cao nhất)."""
    P = plan(cfg, st, choose)
    if st.done("audio"):
        return pack(cfg, st)
    return P
