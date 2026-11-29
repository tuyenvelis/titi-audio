"""Theo dõi đối thủ — `titi iq rivals` (+ `add|remove <kênh>`).

Danh sách: data/iq/rivals.json (tên → channelId, cache vĩnh viễn). Tìm id: handle đoán từ tên (channels.list forHandle,
1 đơn vị) → không khớp tên thì search.list type=channel (100 đơn vị). Mỗi lần chạy: channels.list (1/50 kênh) +
playlistItems uploads (1/kênh) + videos.list (1/50 video) ≈ 2 đơn vị mỗi kênh.
Tính: video mới, vượt trội (view ≥ 2× trung vị kênh, đăng trong 7 ngày), view/giờ, motif + mẫu tiêu đề thắng (n-gram bỏ dấu),
tag hay dùng (snippet.tags), giờ đăng (giờ VN). Ghi data/iq/rivals_latest.json + data/iq/hot_motifs.json (discover dùng).
"""
from __future__ import annotations

import re
from collections import Counter
from datetime import datetime, timezone

from ..config import Config
from ..util import TitiError, log, read_json, write_json
from .common import VN_TZ, fold, iq_dir, median, now_vn, parse_time, settings, strip_label
from .titles import best_hours, fmt_window, structure_stats, winning_ngrams
from .yt import YT, NoKey, QuotaBudget, iso_dur

INITIAL = ["Trạm Audio", "Khoai Tây Audio", "Bắp Nhỏ Audio", "Ví Dày Audio", "Quýt mỏ giãn Audio", "Túi Mù Audio",
           "Trà Xanh Audio", "Thạch Anh Tím Audio", "Kẹo Bông Gòn Audio", "Bít Tết Audio"]


def rivals_path():
    return iq_dir() / "rivals.json"


def load_rivals() -> dict:
    d = read_json(rivals_path(), default={}) or {}
    if not d.get("channels"):
        d = {"note": "Danh sách kênh đối thủ cho `titi iq rivals`. channel_id tìm một lần rồi giữ; sửa tay handle/channel_id nếu tìm sai.",
             "channels": [{"name": n, "handle": "", "channel_id": "", "resolved_by": ""} for n in INITIAL]}
        write_json(rivals_path(), d)
    return d


def save_rivals(d: dict) -> None:
    write_json(rivals_path(), d)


def _ref(raw: str) -> dict:
    raw = raw.strip()
    m = re.search(r"(UC[\w-]{22})", raw)
    if m:
        return {"channel_id": m.group(1)}
    m = re.search(r"youtube\.com/@([^/?#]+)", raw)
    if m:
        return {"handle": m.group(1)}
    if raw.startswith("@"):
        return {"handle": raw[1:]}
    return {"name": raw}


def add(cfg: Config, raw: str) -> str:
    d = load_rivals()
    r = _ref(raw)
    key = r.get("channel_id") or r.get("handle") or r.get("name")
    for c in d["channels"]:
        if key and key.lower() in {str(c.get("channel_id", "")).lower(), str(c.get("handle", "")).lower(), fold(c.get("name", ""))} | {c.get("name", "").lower()}:
            return f"đã có: {c.get('name') or key}"
    d["channels"].append({"name": r.get("name", ""), "handle": r.get("handle", ""), "channel_id": r.get("channel_id", ""), "resolved_by": "nhập tay" if r.get("channel_id") else "",
                          "added": now_vn().date().isoformat()})
    save_rivals(d)
    return f"đã thêm {key}"


def remove(cfg: Config, raw: str) -> str:
    d = load_rivals()
    k = fold(raw.lstrip("@"))
    keep = [c for c in d["channels"] if k not in {fold(c.get("name", "")), fold(c.get("handle", "")), fold(c.get("channel_id", ""))}]
    if len(keep) == len(d["channels"]):
        return f"không thấy kênh «{raw}»"
    d["channels"] = keep
    save_rivals(d)
    return f"đã bỏ «{raw}»"


def guess_handles(name: str) -> list[str]:
    w = fold(name).split()
    return list(dict.fromkeys(["".join(w), ".".join(w), "".join(w[:-1]) + "audio" if w and w[-1] != "audio" else "".join(w)]))[:1]


def exact_name(s: str) -> str:
    """Tên kênh để so khớp CHÍNH XÁC: giữ nguyên dấu tiếng Việt, chỉ bỏ qua hoa/thường và khoảng trắng thừa.
    ("Quýt mỏ giãn Audio" == "Quýt mỏ giãn audio", nhưng != "Quýt Mỏ Hỗn Audio")."""
    import unicodedata
    return " ".join(unicodedata.normalize("NFC", s or "").casefold().split())


def name_match(name: str, title: str) -> bool:
    return bool(exact_name(name)) and exact_name(name) == exact_name(title)


class NameMismatch(TitiError):
    """Không có kênh nào khớp tên chính xác — KHÔNG tự chọn kênh gần giống; báo chủ kênh kèm ứng viên."""


def resolve(yt: YT, c: dict, min_videos: int = 20) -> None:
    """Điền channel_id (forHandle 1 đơn vị → search 100 đơn vị). Cache vĩnh viễn trong rivals.json.
    Handle đoán từ tên hay trúng kênh rỗng/giữ chỗ cùng tên → chỉ nhận khi kênh có ≥ min_videos video; không thì search,
    chọn kênh khớp tên có nhiều người đăng ký nhất."""
    if c.get("channel_id"):
        return
    handles = [c["handle"]] if c.get("handle") else guess_handles(c.get("name", ""))
    for h in handles:
        j = yt.get("channels", {"part": "snippet,statistics", "forHandle": h})
        it = (j.get("items") or [None])[0]
        if not it:
            continue
        nvid = int((it.get("statistics") or {}).get("videoCount", 0) or 0)
        if c.get("handle") or (name_match(c.get("name", ""), it["snippet"]["title"]) and nvid >= min_videos):
            c.update(channel_id=it["id"], handle=c.get("handle") or h, title=it["snippet"]["title"], resolved_by=f"forHandle @{h}")
            return
    if not c.get("name"):
        raise TitiError(f"không tìm được kênh @{c.get('handle')}")
    j = yt.get("search", {"part": "snippet", "q": c["name"], "type": "channel", "maxResults": 10, "regionCode": "VN"})
    ids = [it["snippet"]["channelId"] for it in j.get("items") or []]
    if not ids:
        raise TitiError(f"không tìm thấy kênh «{c['name']}»")
    info = {x["id"]: x for x in yt.channels(ids, part="snippet,statistics")}
    def subs(i):
        return int((info.get(i, {}).get("statistics") or {}).get("subscriberCount", 0) or 0)
    match = [i for i in ids if i in info and name_match(c["name"], info[i]["snippet"]["title"])]
    if not match:
        cands = ", ".join(f"«{info[i]['snippet']['title']}» ({i}, {subs(i):,} sub)" for i in ids if i in info)
        c["resolved_by"] = "CHƯA XÁC ĐỊNH: không kênh nào khớp tên chính xác"
        raise NameMismatch(f"không có kênh nào tên đúng «{c['name']}» — ứng viên: {cands or '(không có)'}. "
                           f"Điền channel_id cho kênh này trong data/iq/rivals.json (hoặc `titi iq rivals add <channel_id>`).")
    best, how = max(match, key=subs), "search type=channel (khớp tên chính xác" + (", nhiều đăng ký nhất)" if len(match) > 1 else ")")
    c.update(channel_id=best, title=info.get(best, {}).get("snippet", {}).get("title", ""), resolved_by=how,
             handle=info.get(best, {}).get("snippet", {}).get("customUrl", "").lstrip("@"))


def video_row(v: dict, now: datetime, S: dict) -> dict:
    sn, st = v["snippet"], v.get("statistics") or {}
    pub = parse_time(sn["publishedAt"])
    sec = iso_dur((v.get("contentDetails") or {}).get("duration"))
    views = int(st.get("viewCount", 0) or 0)
    age_h = max(1.0, (now - pub).total_seconds() / 3600)
    return {"id": v["id"], "title": sn.get("title", ""), "published": sn["publishedAt"], "hour_vn": pub.astimezone(VN_TZ).hour,
            "weekday_vn": pub.astimezone(VN_TZ).weekday(), "sec": sec, "kind": "Short" if sec and sec <= int(S["short_max_s"]) else "Dài",
            "views": views, "likes": int(st.get("likeCount", 0) or 0), "comments": int(st.get("commentCount", 0) or 0),
            "age_h": round(age_h, 1), "vph": round(views / age_h, 1), "tags": sn.get("tags") or []}


def velocity(row: dict, snaps: list[list]) -> float:
    """View/giờ giữa lần chụp trước và bây giờ (≥ 1 giờ), không có thì view / tuổi."""
    if snaps:
        t0, v0 = snaps[-1]
        dt = (parse_time(row["_now"]) - parse_time(t0)).total_seconds() / 3600
        if dt >= 1:
            return round((row["views"] - v0) / dt, 1)
    return row["vph"]


def analyze_channel(rows: list[dict], S: dict) -> dict:
    """rows: video_row của một kênh. Trung vị chỉ tính video dài; vượt trội theo view ≥ outlier_x × trung vị."""
    long = [r for r in rows if r["kind"] == "Dài"]
    med = median([r["views"] for r in long])
    x = float(S["outlier_x"])
    for r in rows:
        base = med if r["kind"] == "Dài" else median([q["views"] for q in rows if q["kind"] == "Short"])
        r["x_median"] = round(r["views"] / base, 2) if base else None
        r["winner"] = bool(base) and r["views"] >= x * base
        r["outlier"] = r["winner"] and r["age_h"] <= 24 * float(S["outlier_days"])
    gaps = sorted(r["age_h"] for r in long)
    cadence = round((gaps[-1] - gaps[0]) / 24 / max(1, len(gaps) - 1), 2) if len(gaps) > 1 else None
    return {"median_views": int(med), "long": len(long), "shorts": len(rows) - len(long), "cadence_days": cadence,
            "median_len_min": round(median([r["sec"] for r in long]) / 60, 1) if long else None}


def aggregate(chans: list[dict], S: dict, own: list[tuple[int, float]] | None = None) -> dict:
    """Gộp mọi kênh: vượt trội 7 ngày, motif + cấu trúc thắng (pattern_days), tag hay dùng, phân bố giờ đăng."""
    allrows = [r | {"channel": c["name"]} for c in chans for r in c["videos"]]
    long = [r for r in allrows if r["kind"] == "Dài"]
    pat_h = 24 * float(S["pattern_days"])
    winners = [r for r in long if r["winner"] and r["age_h"] <= pat_h]
    others = [r for r in long if not (r["winner"] and r["age_h"] <= pat_h)]
    nmin, nmax = S["ngram"]
    grams = winning_ngrams([r["title"] for r in winners], [r["title"] for r in others], nmin, nmax, int(S["hot_motifs_top"]))
    structs = structure_stats([r["title"] for r in winners], [r["title"] for r in others])
    tagc, tagw, disp = Counter(), Counter(), {}
    for r in long:
        for t in {fold(t) for t in r["tags"]}:
            tagc[t] += 1
        for t in r["tags"]:
            disp.setdefault(fold(t), t)
    for r in winners:
        for t in {fold(t) for t in r["tags"]}:
            tagw[t] += 1
    tags = [{"tag": disp[t], "count": n, "in_winners": tagw.get(t, 0)} for t, n in tagc.most_common(25)]
    hours_all = Counter(r["hour_vn"] for r in long)
    hours_win = Counter(r["hour_vn"] for r in winners)
    windows = best_hours([r["hour_vn"] for r in winners] or [r["hour_vn"] for r in long], own, int(S["post_windows"]), float(S["own_weight"]))
    outliers = sorted([r for r in long if r["outlier"]], key=lambda r: -(r["x_median"] or 0))
    return {"outliers": outliers, "winners": sorted(winners, key=lambda r: -(r["x_median"] or 0)), "ngrams": grams, "structures": structs,
            "tags": tags, "hours_all": dict(sorted(hours_all.items())), "hours_winners": dict(sorted(hours_win.items())), "post_windows": windows,
            "new": sorted([r for r in allrows if r.get("new")], key=lambda r: r["published"], reverse=True)}


def own_hours() -> list[tuple[int, float]]:
    """(giờ VN, view/ngày ÷ trung vị) các video kênh mình — do `titi iq audit` lưu ở data/iq/own_videos.json."""
    rows = (read_json(iq_dir() / "own_videos.json", default={}) or {}).get("videos") or []
    rows = [r for r in rows if r.get("kind") == "Dài" and r.get("vpd") is not None]
    med = median([r["vpd"] for r in rows])
    return [(int(r["hour_vn"]), r["vpd"] / med) for r in rows] if med else []


def run(cfg: Config, *, limit: int | None = None) -> dict:
    S = settings(cfg)
    d = load_rivals()
    chans_cfg = d["channels"][:limit] if limit else d["channels"]
    yt = YT(budget=int(S["daily_quota_budget"]))
    res: dict = {"date": now_vn().date().isoformat(), "channels": [], "notes": [], "yt_units": 0, "has_key": yt.ok}
    if not yt.ok:
        res["notes"].append("chưa có YOUTUBE_API_KEY trong .env → không đọc được kênh đối thủ (docs/YOUTUBE-API.md mục 2)")
        log("  ⚠ " + res["notes"][-1])
        res["aggregate"] = aggregate([], S, own_hours())
        return res
    now = datetime.now(timezone.utc)
    now_s = now.isoformat(timespec="seconds")
    try:
        for c in chans_cfg:
            if not c.get("channel_id"):
                try:
                    resolve(yt, c, int(S.get("rival_min_videos", 20)))
                    log(f"  {c.get('name')}: {c['channel_id']} ({c['resolved_by']})")
                except TitiError as e:
                    res["notes"].append(f"{c.get('name') or c.get('handle')}: {e}")
                    if isinstance(e, (QuotaBudget, NoKey)):
                        raise
        save_rivals(d)
        ids = [c["channel_id"] for c in chans_cfg if c.get("channel_id")]
        info = {x["id"]: x for x in yt.channels(ids)}
        for c in chans_cfg:
            ch = info.get(c.get("channel_id", ""))
            if not ch:
                continue
            snap_p = iq_dir() / "rivals" / f"{ch['id']}.json"
            snap = read_json(snap_p, default={"videos": {}}) or {"videos": {}}
            had_prior = bool(snap["videos"])   # lần đầu theo dõi kênh: chưa có gì là "mới"
            try:
                vids = yt.videos(yt.uploads(ch["contentDetails"]["relatedPlaylists"]["uploads"], int(S["rival_videos"])))
            except (QuotaBudget, NoKey):
                raise
            except TitiError as e:   # kênh chưa có video công khai → playlist uploads 404
                res["notes"].append(f"{c.get('name')}: không đọc được video ({str(e)[:90]})")
                log(f"  ⚠ {c.get('name')}: không đọc được video")
                continue
            rows = []
            for v in vids:
                r = video_row(v, now, S)
                old = snap["videos"].get(r["id"])
                r["_now"] = now_s
                r["vph_now"] = velocity(r, (old or {}).get("snaps") or [])
                r["new"] = old is None and had_prior
                r.pop("_now")
                rows.append(r)
                ent = snap["videos"].setdefault(r["id"], {"title": r["title"], "published": r["published"], "snaps": []})
                ent["title"] = r["title"]
                ent["snaps"] = (ent["snaps"] + [[now_s, r["views"]]])[-10:]
            write_json(snap_p, snap)
            st = ch.get("statistics") or {}
            summ = analyze_channel(rows, S)
            res["channels"].append({"name": c.get("name") or ch["snippet"]["title"], "title": ch["snippet"]["title"], "id": ch["id"],
                                    "handle": ch["snippet"].get("customUrl", ""), "subs": None if st.get("hiddenSubscriberCount") else int(st.get("subscriberCount", 0) or 0),
                                    **summ, "videos": rows})
    except (QuotaBudget, NoKey) as e:
        res["notes"].append(str(e))
        log(f"  ⚠ {e}")
    res["yt_units"] = yt.units
    agg = aggregate(res["channels"], S, own_hours())
    res["aggregate"] = agg
    write_json(iq_dir() / "rivals_latest.json", {"date": res["date"], "outliers": agg["outliers"][:20], "winners": agg["winners"][:30],
                                                 "ngrams": agg["ngrams"], "structures": agg["structures"], "tags": agg["tags"],
                                                 "post_windows": agg["post_windows"], "hours_winners": agg["hours_winners"],
                                                 "titles": [r["title"] for c in res["channels"] for r in c["videos"]]})
    if agg["ngrams"]:
        write_json(iq_dir() / "hot_motifs.json", {"date": res["date"], "motifs": agg["ngrams"]})
    return res


def render_md(res: dict) -> list[str]:
    L = ["## Đối thủ", ""]
    for n in res.get("notes") or []:
        L.append(f"> ⚠ {n}")
    if res.get("notes"):
        L.append("")
    if not res.get("channels"):
        return L + ["(chưa có số liệu kênh đối thủ)", ""]
    L += [f"YouTube API {res.get('yt_units', 0)} đơn vị", "",
          "| Kênh | Đăng ký | Video dài / Shorts | Trung vị view (dài) | Nhịp đăng (ngày/video) | Dài trung vị (phút) |", "|---|---|---|---|---|---|"]
    for c in res["channels"]:
        L.append(f"| {c['name']} ({c.get('handle') or c['id']}) | {c['subs'] if c['subs'] is not None else 'ẩn'} | {c['long']} / {c['shorts']} | "
                 f"{c['median_views']:,} | {c['cadence_days'] if c['cadence_days'] is not None else '–'} | {c['median_len_min'] or '–'} |")
    a = res["aggregate"]
    L += ["", f"### Video vượt trội (≥ 2× trung vị kênh, đăng trong 7 ngày) — {len(a['outliers'])}", ""]
    if a["outliers"]:
        L += ["| Kênh | Tiêu đề | View | × trung vị | View/giờ | Giờ đăng (VN) |", "|---|---|---|---|---|---|"]
        for r in a["outliers"][:15]:
            L.append(f"| {r['channel']} | [{r['title'].replace('|', '/')}](https://youtu.be/{r['id']}) | {r['views']:,} | {r['x_median']} | {r['vph_now']:,} | {r['hour_vn']:02d}h |")
    else:
        L.append("Không có.")
    if a["new"]:
        L += ["", f"### Video mới từ lần chạy trước — {len(a['new'])}", ""]
        L += [f"- {r['channel']}: [{r['title']}](https://youtu.be/{r['id']}) · {r['views']:,} view · {r['vph_now']:,} view/giờ" for r in a["new"][:15]]
    L += ["", "### Motif đang thắng (n-gram trong tiêu đề vượt trội 30 ngày, gom bỏ dấu)", ""]
    L += [f"- **{g['display']}** — {g['count']} video thắng / {g['total']} tổng · lift {g['lift']}" for g in a["ngrams"]] or ["(chưa đủ dữ liệu)"]
    L += ["", "### Mẫu tiêu đề đang thắng", ""]
    L += [f"- {s['structure']}: {round(100 * s['share'])} % video thắng · lift {s['lift']}" for s in a["structures"]] or ["(chưa đủ dữ liệu)"]
    L += ["", "### Tag hay dùng (snippet.tags)", "", ", ".join(f"{t['tag']} ({t['count']}/{t['in_winners']} thắng)" for t in a["tags"]) or "(không có tag công khai)"]
    L += ["", "### Giờ đăng (giờ VN)", "",
          "- Video vượt trội: " + (", ".join(f"{int(h):02d}h×{n}" for h, n in sorted(a["hours_winners"].items(), key=lambda x: int(x[0]))) or "–"),
          "- Mọi video dài: " + (", ".join(f"{int(h):02d}h×{n}" for h, n in sorted(a["hours_all"].items(), key=lambda x: int(x[0]))) or "–"),
          "- Đề xuất khung đăng: " + (", ".join(fmt_window(w) for w in a["post_windows"]) or "–"), ""]
    return L
