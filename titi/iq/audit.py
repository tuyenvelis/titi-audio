"""Audit kênh — `titi iq audit`: từng video đã đăng của kênh mình (config/channel.yaml → youtube_channel_id / youtube_handle).

Kiểm: nhãn "| Ti Ti Audio Số N" (seo.check_title), chương trong mô tả (0:00, ≥ 3, cách ≥ 10 s), số hashtag (2 cố định đứng đầu,
≤ hashtags_max), tag (có, có biến thể nhãn số), dòng đầu mô tả (có, không lặp tiêu đề, không câu cấm, có từ khóa), có trong
danh sách phát. Hạn mức: channels 1 + playlistItems 1/50 video + videos 1/50 + playlists 1 + playlistItems 1/playlist.
Lưu data/iq/own_videos.json (giờ đăng + view/ngày — dùng cho đề xuất giờ đăng và `titi iq track`).
"""
from __future__ import annotations

import re
from datetime import datetime, timezone

from ..config import Config
from ..seo import check_title
from ..util import log, nfc, write_json
from .common import VN_TZ, contains_phrase, iq_dir, median, now_vn, parse_time, settings, strip_label
from .keywords import store_load
from .yt import YT, NoKey, QuotaBudget, iso_dur

TS = re.compile(r"^\s*((?:\d{1,2}:)?\d{1,2}:\d{2})\s+\S")


def ts_sec(s: str) -> int:
    p = [int(x) for x in s.split(":")]
    return p[0] * 3600 + p[1] * 60 + p[2] if len(p) == 3 else p[0] * 60 + p[1]


def chapter_issues(desc: str) -> list[str]:
    stamps = [ts_sec(m.group(1)) for line in desc.splitlines() if (m := TS.match(line))]
    errs = []
    if not stamps:
        return ["mô tả không có chương"]
    if stamps[0] != 0:
        errs.append("chương đầu không phải 0:00")
    if len(stamps) < 3:
        errs.append(f"chỉ {len(stamps)} chương (cần ≥ 3)")
    gaps = [b - a for a, b in zip(stamps, stamps[1:])]
    if any(g < 10 for g in gaps):
        errs.append("có chương cách nhau < 10 s (hoặc không tăng dần)")
    return errs


def label_number(cfg: Config, title: str) -> int | None:
    fmt = cfg.channel["title"]["label_format"]
    pre = re.escape(fmt.split("{n}")[0].strip())
    m = re.search(pre + r"\s*(\d+)\s*$", nfc(title).strip())
    return int(m.group(1)) if m else None


def audit_video(cfg: Config, v: dict, in_playlist: bool | None, S: dict, keywords: list[str] | None = None) -> dict:
    """v: {id, title, description, tags, sec}. Trả {id, title, n, issues}."""
    ch = cfg.channel
    title, desc = nfc(v.get("title", "")), nfc(v.get("description", ""))
    short = 0 < int(v.get("sec") or 0) <= int(S["short_max_s"])
    issues: list[str] = []
    n = label_number(cfg, title)
    if n is None:
        issues.append(f"tiêu đề thiếu nhãn '{ch['title']['label_format'].format(n='N')}'")
    else:
        issues += [f"tiêu đề: {e}" for e in check_title(cfg, title, n)]
    if not short:
        issues += chapter_issues(desc)
    tags_h = re.findall(r"#[^\s#]+", desc)
    fixed = [h.lower() for h in ch.get("hashtags_fixed", [])]
    if not tags_h:
        issues.append("mô tả không có hashtag")
    else:
        if [h.lower() for h in tags_h[: len(fixed)]] != fixed:
            issues.append(f"hashtag cố định không đứng đầu ({' '.join(ch.get('hashtags_fixed', []))})")
        if len(tags_h) > int(ch.get("hashtags_max", 5)):
            issues.append(f"{len(tags_h)} hashtag (> {ch.get('hashtags_max', 5)})")
        if any(not h.isascii() for h in tags_h):
            issues.append("hashtag có dấu (quy ước: không dấu, ghép từ)")
    tags = [t.lower() for t in v.get("tags") or []]
    if not tags:
        issues.append("không có tag")
    elif n is not None and ch["label_tag_variants"][0].format(n=n).lower() not in tags:
        issues.append(f"tag thiếu biến thể nhãn '{ch['label_tag_variants'][0].format(n=n)}'")
    line1 = next((l.strip() for l in desc.splitlines() if l.strip()), "")
    if not line1:
        issues.append("mô tả trống")
    else:
        if line1.lower() == strip_label(title).lower() or line1.lower() == title.lower():
            issues.append("dòng đầu mô tả lặp nguyên văn tiêu đề")
        bad = [b for b in ch.get("description_banned") or [] if b.lower() in line1.lower()]
        if bad:
            issues.append(f"dòng đầu mô tả có câu cấm: {', '.join(bad)}")
        kws = list(S.get("intent_words") or []) + list(keywords or [])
        if not short and not any(contains_phrase(line1, k) for k in kws):
            issues.append("dòng đầu mô tả không có từ khóa (search intent / kho titi iq)")
    if in_playlist is False:
        issues.append("chưa có trong danh sách phát nào")
    return {"id": v.get("id", ""), "title": title, "n": n, "short": short, "issues": issues}


def own_channel_ref(cfg: Config) -> dict:
    ch = cfg.channel
    return {"id": str(ch.get("youtube_channel_id") or "").strip(), "handle": str(ch.get("youtube_handle") or "").strip().lstrip("@")}


def fetch_own(yt: YT, ref: dict, n: int) -> tuple[dict, list[dict]]:
    q = {"part": "snippet,statistics,contentDetails"}
    q |= {"id": ref["id"]} if ref["id"] else {"forHandle": ref["handle"]}
    ch = (yt.get("channels", q).get("items") or [None])[0]
    if not ch:
        raise NoKey(f"không thấy kênh {ref['id'] or '@' + ref['handle']} — kiểm youtube_channel_id / youtube_handle trong config/channel.yaml")
    if int((ch.get("statistics") or {}).get("videoCount", 0) or 0) == 0:
        return ch, []   # kênh mới chưa đăng gì: YouTube chưa tạo playlist uploads (gọi sẽ lỗi 404)
    vids = yt.videos(yt.uploads(ch["contentDetails"]["relatedPlaylists"]["uploads"], n))
    return ch, vids


def playlist_videos(yt: YT, channel_id: str) -> set[str]:
    out: set[str] = set()
    pls = yt.get("playlists", {"part": "id", "channelId": channel_id, "maxResults": 50}).get("items", [])
    for p in pls:
        out |= set(yt.uploads(p["id"], 500))
    return out


def save_own(vids: list[dict], S: dict) -> list[dict]:
    now = datetime.now(timezone.utc)
    rows = []
    for v in vids:
        pub = parse_time(v["snippet"]["publishedAt"])
        sec = iso_dur((v.get("contentDetails") or {}).get("duration"))
        views = int((v.get("statistics") or {}).get("viewCount", 0) or 0)
        age_d = max(1 / 24, (now - pub).total_seconds() / 86400)
        rows.append({"id": v["id"], "title": v["snippet"]["title"], "published": v["snippet"]["publishedAt"], "hour_vn": pub.astimezone(VN_TZ).hour,
                     "kind": "Short" if sec and sec <= int(S["short_max_s"]) else "Dài", "views": views, "age_days": round(age_d, 2),
                     "vpd": round(views / age_d, 1) if age_d >= 2 else None})
    write_json(iq_dir() / "own_videos.json", {"updated": now.isoformat(timespec="seconds"), "videos": rows})
    return rows


def run(cfg: Config) -> dict:
    S = settings(cfg)
    ref = own_channel_ref(cfg)
    res = {"date": now_vn().date().isoformat(), "notes": [], "videos": [], "yt_units": 0}
    if not ref["id"] and not ref["handle"]:
        res["notes"].append("chưa điền youtube_channel_id hoặc youtube_handle trong config/channel.yaml")
        return res
    yt = YT(budget=int(S["daily_quota_budget"]))
    if not yt.ok:
        res["notes"].append("chưa có YOUTUBE_API_KEY trong .env (docs/YOUTUBE-API.md mục 2)")
        return res
    try:
        ch, vids = fetch_own(yt, ref, int(S["audit_max_videos"]))
        try:
            inpl = playlist_videos(yt, ch["id"])
        except Exception as e:  # noqa: BLE001
            inpl = None
            res["notes"].append(f"không đọc được danh sách phát: {str(e)[:100]}")
        save_own(vids, S)
        kws = [v["phrase"] for v in store_load().values()]
        for v in vids:
            sn = v["snippet"]
            row = {"id": v["id"], "title": sn.get("title", ""), "description": sn.get("description", ""), "tags": sn.get("tags") or [],
                   "sec": iso_dur((v.get("contentDetails") or {}).get("duration"))}
            res["videos"].append(audit_video(cfg, row, (v["id"] in inpl) if inpl is not None else None, S, kws))
        res["channel"] = {"id": ch["id"], "title": ch["snippet"]["title"], "subs": (ch.get("statistics") or {}).get("subscriberCount")}
    except (QuotaBudget, NoKey) as e:
        res["notes"].append(str(e))
    res["yt_units"] = yt.units
    bad = sum(1 for v in res["videos"] if v["issues"])
    log(f"  audit: {len(res['videos'])} video · {bad} video có mục thiếu")
    return res


def render_md(res: dict) -> list[str]:
    L = ["## Audit kênh", ""]
    L += [f"> ⚠ {n}" for n in res.get("notes") or []]
    if not res.get("videos"):
        return L + ["", "(chưa audit được video nào)", ""]
    c = res.get("channel") or {}
    L += ["", f"Kênh {c.get('title', '')} ({c.get('id', '')}) · {len(res['videos'])} video · YouTube API {res.get('yt_units', 0)} đơn vị", "",
          "| Video | Số | Mục thiếu |", "|---|---|---|"]
    for v in res["videos"]:
        L.append(f"| [{v['title'].replace('|', '/')[:70]}](https://youtu.be/{v['id']}) | {v['n'] or '–'} | {'; '.join(v['issues']) or '✔ đủ'} |")
    return L + [""]


def own_median_vpd() -> float:
    from ..util import read_json
    rows = (read_json(iq_dir() / "own_videos.json", default={}) or {}).get("videos") or []
    return median([r["vpd"] for r in rows if r.get("kind") == "Dài" and r.get("vpd")])
