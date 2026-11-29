"""Gói đăng: tiêu đề có nhãn Ti Ti Audio, mô tả, chương, tag biến thể nhãn, hashtag, phụ đề .srt (tải lên, không đốt vào hình),
mốc quảng cáo giữa video. Mọi thứ ra stories/<id>/upload/."""
from __future__ import annotations

import re
import unicodedata

from .config import Config
from .project import Registry, Story
from .util import TitiError, log, mmss, nfc, read_json, srt_time, write_json, write_text

STOP = set("của và là thì mà cho với một những các có không được bị đã sẽ đang tôi cô anh em bà ông nó họ ta này đó khi rồi lại".split())


def check_title(cfg: Config, title: str, n: int) -> list[str]:
    T = cfg.channel["title"]
    label = T["label_format"].format(n=n)
    errs = []
    t = nfc(title).strip()
    if len(t) > T["max_chars"]:
        errs.append(f"dài {len(t)} ký tự (> {T['max_chars']})")
    if not t.endswith(label):
        errs.append(f"phải kết thúc bằng '{label}'")
    hook = t[: -len(label)].strip() if t.endswith(label) else t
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


def check_thumb_text(title: str, thumb: str) -> list[str]:
    overlap = words(thumb) & words(title)
    return [f"chữ thumbnail trùng tiêu đề: {', '.join(sorted(overlap))}"] if len(overlap) >= 2 else []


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
    """Mục "Khai báo" của metadata.md. Hình chân thật + giọng AI → phải bật nhãn nội dung đã thay đổi/tổng hợp."""
    if cfg.channel.get("synthetic_disclosure", True):
        return ["- ✅ **CỜ KHAI BÁO: BẬT** — YouTube Studio → Chi tiết → \"Nội dung đã thay đổi hoặc tổng hợp\" → **Có** "
                "(giọng đọc AI + hình ảnh chân thật do AI tạo).",
                "- Mô tả đã có dòng \"Lồng tiếng và hình ảnh được tạo bằng AI.\""]
    return ["- Bật **nội dung đã chỉnh sửa/tổng hợp** (giọng AI)."]


def build_tags(cfg: Config, n: int, motifs: list[str], keywords: list[str], seo_keywords: list[str] | None = None) -> list[str]:
    """Tag: biến thể nhãn số (bắt lỗi gõ) + cụm từ khóa thật của titi iq (chính + phụ, có dấu + không dấu)
    + từ khóa search intent của tiêu đề + motif của truyện + tag chung. ≤ 480 ký tự (bỏ từ cuối)."""
    tags = [t.format(n=n) for t in cfg.channel["label_tag_variants"]]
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


def build(cfg: Config, st: Story, choose: int | None = None) -> dict:
    """choose = None → phương án tiêu đề điểm titi iq cao nhất; số → đúng phương án đó (DUYỆT 2)."""
    st.require("seo")
    tl = read_json(st.p("timeline.json"))
    draft = read_json(st.p("seo_draft.json"), default={})
    n = st.index
    opts = draft.get("title_options") or []
    if not opts:
        raise TitiError("seo_draft.json không có title_options (chạy lại bước remake)")
    checked = [{"title": o["title"], "type": o.get("type", ""), "keyword": o.get("keyword", ""), "errors": check_title(cfg, o["title"], n)}
               for o in opts]
    valid = [c for c in checked if not c["errors"]]
    motifs = [str(m) for m in (st.bible().get("motif_tags") or [])]
    iq = None
    try:
        from .iq import seo_iq
        iq = seo_iq.analyze(cfg, n, checked, motifs)
    except Exception as e:  # noqa: BLE001 — iq chỉ là phần thêm, lỗi thì gói đăng vẫn ra như cũ
        log(f"  ⚠ titi iq không chấm được tiêu đề: {str(e)[:120]}")
    if choose is None:
        choose = iq["best"] if iq else checked.index((valid or checked)[0])
    pick = checked[choose] if choose < len(checked) else (valid or checked)[0]
    title = pick["title"]
    if pick["errors"]:  # sửa nhanh phần nhãn nếu LLM viết lệch
        label = cfg.channel["title"]["label_format"].format(n=n)
        core = re.sub(r"\|\s*ti\s*ti\s*audio.*$", "", title, flags=re.I).strip()
        core = core[: cfg.channel["title"]["max_chars"] - len(label) - 1].rstrip()
        title = f"{core} {label}"[: cfg.channel["title"]["max_chars"]]
        pick["errors"] = check_title(cfg, title, n)

    chs = chapters(tl, draft)
    if len(chs) < 3:
        log("  ⚠ ít hơn 3 chương hợp lệ — YouTube sẽ không hiện chapters")
    keywords = [str(c.get("keyword") or "") for c in checked if c.get("keyword")]
    seo_kw = [k for k in ([iq["primary"]] + iq["secondary"] if iq else []) if k]
    hashtags = build_hashtags(cfg, draft.get("hashtags") or [], motifs, keywords + seo_kw)
    label = cfg.channel["label"]
    hook = re.sub(r"\|\s*ti\s*ti\s*audio.*$", "", title, flags=re.I).strip()
    banned = cfg.channel.get("description_banned") or []
    summary, dropped = strip_banned(draft.get("summary", ""), banned)
    primary = iq["primary"] if iq and iq["primary"] else pick.get("keyword", "")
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
    desc = cfg.channel["description_template"].format(
        label=label, n=n, hook=hook, line1=line1 or hook, summary=summary,
        chapters="\n".join(f"{mmss(c['at'])} {c['label']}" for c in chs), hashtags=" ".join(hashtags))
    tags = build_tags(cfg, n, motifs, keywords, seo_kw)
    thumb_texts = [{"text": t, "warnings": check_thumb_text(title, t)} for t in (draft.get("thumbnail_text_options") or [])]

    up = st.p("upload")
    up.mkdir(exist_ok=True)
    srt = "\n".join(f"{k}\n{srt_time(l['start'])} --> {srt_time(l['end'])}\n{l['text']}\n" for k, l in enumerate(tl["lines"], 1))
    write_text(up / "captions.srt", srt)
    write_text(up / "chapters.txt", "\n".join(f"{mmss(c['at'])} {c['label']}" for c in chs) + "\n")
    write_text(up / "ad_breaks.txt", "\n".join(mmss(t) for t in tl["ad_breaks"]) + "\n")
    # tương thích tools/yt/yt-report.mjs
    chj = [{"n": i + 1, "title": c["label"], "start": c["at"], "end": (chs[i + 1]["at"] if i + 1 < len(chs) else tl["duration"])} for i, c in enumerate(chs)]
    write_json(st.p("chapters.json"), chj)

    shorts = read_json(st.p("shorts", "shorts.json"), default=[])
    md = [f"# {title}", "", f"Độ dài: {mmss(tl['duration'])} · Nhãn: {cfg.channel['title']['label_format'].format(n=n).lstrip('| ')}", "",
          "## Tiêu đề (đã chọn)", title, "", "### Các phương án"]
    md += [f"- [{c['type']}] {c['title']}" + (f"  · từ khóa: {c['keyword']}" if c.get("keyword") else "")
           + (f"  ⚠ {'; '.join(c['errors'])}" if c["errors"] else "") for c in checked]
    if iq:
        md += [""] + seo_iq.md_section(iq, checked.index(pick), desc_warn)
    md += ["", "## Mô tả", "```", desc.strip(), "```", "", "## Tag", ", ".join(tags), "", "## Hashtag", " ".join(hashtags), "",
           "## Chữ thumbnail"] + [f"- {t['text']}" + (f"  ⚠ {'; '.join(t['warnings'])}" if t["warnings"] else "") for t in thumb_texts]
    md += ["", "## Mốc quảng cáo giữa video (dán vào YouTube Studio)", *[f"- {mmss(t)}" for t in tl["ad_breaks"]], "",
           "## Khai báo", *disclosure_lines(cfg), "- Tải `captions.srt` làm phụ đề (không đốt vào hình).", ""]
    if shorts:
        md += ["## Shorts / TikTok"] + [f"- `{s['file']}` ({s['duration']}s): {s['title']}" for s in shorts]
    write_text(up / "metadata.md", "\n".join(md) + "\n")
    pkg = {"title": title, "title_errors": pick["errors"], "description": desc, "tags": tags, "hashtags": hashtags,
           "chapters": chs, "thumb_texts": thumb_texts, "ad_breaks": tl["ad_breaks"],
           "synthetic_disclosure": bool(cfg.channel.get("synthetic_disclosure", True))}
    if iq:
        pkg |= {"seo_keywords": {"primary": iq["primary"], "secondary": iq["secondary"]}, "title_choice": checked.index(pick),
                "title_scores": [{k: s[k] for k in ("i", "title", "score", "reasons")} for s in iq["scores"]],
                "post_windows": iq["post_windows"], "description_warnings": desc_warn}
    write_json(up / "metadata.json", pkg)
    Registry(cfg).set(n, title=title, status="packaged")
    log(f"✔ upload/metadata.md · {title}")
    st.mark("seo", title=title)
    return pkg
