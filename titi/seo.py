"""Gói đăng: tiêu đề có nhãn Ti Ti Audio, mô tả, chương, tag biến thể nhãn, hashtag, phụ đề .srt (tải lên, không đốt vào hình),
mốc quảng cáo giữa video. Mọi thứ ra stories/<id>/upload/."""
from __future__ import annotations

import re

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


def build(cfg: Config, st: Story, choose: int = 0) -> dict:
    st.require("seo")
    tl = read_json(st.p("timeline.json"))
    draft = read_json(st.p("seo_draft.json"), default={})
    n = st.index
    opts = draft.get("title_options") or []
    if not opts:
        raise TitiError("seo_draft.json không có title_options (chạy lại bước remake)")
    checked = [{"title": o["title"], "type": o.get("type", ""), "errors": check_title(cfg, o["title"], n)} for o in opts]
    valid = [c for c in checked if not c["errors"]]
    pick = checked[choose] if choose < len(checked) else (valid or checked)[0]
    title = pick["title"]
    if pick["errors"]:  # sửa nhanh phần nhãn nếu LLM viết lệch
        label = cfg.channel["title"]["label_format"].format(n=n)
        core = re.sub(r"\|\s*ti\s*ti\s*audio.*$", "", title, flags=re.I).strip()
        title = f"{core} {label}"[: cfg.channel["title"]["max_chars"]]
        pick["errors"] = check_title(cfg, title, n)

    chs = chapters(tl, draft)
    if len(chs) < 3:
        log("  ⚠ ít hơn 3 chương hợp lệ — YouTube sẽ không hiện chapters")
    tags_fixed = cfg.channel.get("hashtags_fixed", ["#TiTiAudio"])
    hashtags = list(dict.fromkeys(tags_fixed + [h if h.startswith("#") else "#" + h for h in (draft.get("hashtags") or [])]))[: cfg.channel["hashtags_max"]]
    label = cfg.channel["label"]
    hook = re.sub(r"\|\s*ti\s*ti\s*audio.*$", "", title, flags=re.I).strip()
    desc = cfg.channel["description_template"].format(
        label=label, n=n, hook=hook, summary=draft.get("summary", "").strip(),
        chapters="\n".join(f"{mmss(c['at'])} {c['label']}" for c in chs), hashtags=" ".join(hashtags))
    tags = [t.format(n=n) for t in cfg.channel["label_tag_variants"]]
    tags += [m.replace("_", " ") for m in st.bible().get("motif_tags", [])] + ["truyện audio", "truyện hào môn", "truyện gia đình"]
    tags = list(dict.fromkeys(tags))
    while len(", ".join(tags)) > 480:
        tags.pop()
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
    md = [f"# {title}", "", f"Độ dài: {mmss(tl['duration'])} · Số: {label} {n}", "",
          "## Tiêu đề (đã chọn)", title, "", "### Các phương án"]
    md += [f"- [{c['type']}] {c['title']}" + (f"  ⚠ {'; '.join(c['errors'])}" if c["errors"] else "") for c in checked]
    md += ["", "## Mô tả", "```", desc.strip(), "```", "", "## Tag", ", ".join(tags), "", "## Hashtag", " ".join(hashtags), "",
           "## Chữ thumbnail"] + [f"- {t['text']}" + (f"  ⚠ {'; '.join(t['warnings'])}" if t["warnings"] else "") for t in thumb_texts]
    md += ["", "## Mốc quảng cáo giữa video (dán vào YouTube Studio)", *[f"- {mmss(t)}" for t in tl["ad_breaks"]], "",
           "## Khai báo", "- Bật **nội dung đã chỉnh sửa/tổng hợp** (giọng AI).", "- Tải `captions.srt` làm phụ đề (không đốt vào hình).", ""]
    if shorts:
        md += ["## Shorts / TikTok"] + [f"- `{s['file']}` ({s['duration']}s): {s['title']}" for s in shorts]
    write_text(up / "metadata.md", "\n".join(md) + "\n")
    pkg = {"title": title, "title_errors": pick["errors"], "description": desc, "tags": tags, "hashtags": hashtags,
           "chapters": chs, "thumb_texts": thumb_texts, "ad_breaks": tl["ad_breaks"]}
    write_json(up / "metadata.json", pkg)
    Registry(cfg).set(n, title=title, status="packaged")
    log(f"✔ upload/metadata.md · {title}")
    st.mark("seo", title=title)
    return pkg
