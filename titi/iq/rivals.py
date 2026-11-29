"""Đối thủ — `titi iq rivals` (+ `list`). CHỈ ĐỂ BÁO CÁO: không ảnh hưởng `titi discover` (chọn truyện chỉ dựa vào Bilibili).

"Đối thủ" = nhóm channelId xuất hiện trong video top kết quả tìm kiếm VN của các từ khóa đang theo dõi. Kênh luôn là
channelId của VIDEO trả về. Không có danh sách tên gõ tay, không ghim, không tìm/resolve kênh theo tên ở bất kỳ đâu.

1. Nguồn: kết quả search (regionCode=VN, relevanceLanguage=vi) của data/iq/watch.json + iq.rival_extra_keywords + vài cụm
   "còn đất" mới nhất của kho từ khóa — dùng lại cache của `titi iq keywords` (data/iq/cache/competition.json → items),
   thiếu mới search (trần iq.rival_search_per_day).
2. Lọc đúng ngách (classify): ≥ N video dài (> 20 phút) trong 30 ngày, phần lớn có dấu hiệu truyện audio, tiêu đề/mô tả/tag
   khớp motif kênh mình → "đối thủ trực tiếp"; motif khác nhưng cùng khán giả → "đối thủ gần". Định dạng hình đoán bằng chữ
   (nền game / minh họa / MC kể / chưa rõ).
3. Xếp hạng (rank_score): trung vị view 30 ngày, tần suất video vượt trội, tốc độ tăng (view/ngày + xu hướng 7 ngày).
   Giữ top 20 (data/iq/rivals_auto.json); kênh tụt khỏi top giữ lịch sử 30 ngày rồi bỏ.
4. data/iq/rivals.json: chỉ `exclude_channel_ids` (sửa tay, theo channelId) để bỏ kênh lạc ngách khỏi báo cáo.
Hạn mức: search 100 đơn vị (ưu tiên cache), mỗi kênh đọc video ≈ 2 đơn vị (playlistItems + videos), channels.list 1/50 kênh.
Kết quả cho bước khác: data/iq/rivals_latest.json (R3 tham chiếu cấu trúc tiêu đề, seo, giờ đăng), data/iq/hot_motifs.json.
"""
from __future__ import annotations

import math
import re
import time
from collections import Counter
from datetime import datetime, timedelta, timezone

from ..config import Config
from ..util import TitiError, log, nfc, read_json, write_json
from .common import (VN_TZ, contains_phrase, fold, iq_dir, median, now_vn, parse_time, quota_day, settings, watch_list)
from .titles import best_hours, fmt_window, structure_stats, winning_ngrams
from .yt import YT, NoKey, QuotaBudget, iso_dur

NICHE = ("đối thủ trực tiếp", "đối thủ gần")
LIST_NOTE = ("Đối thủ chỉ để báo cáo: nhóm channelId xuất hiện trong video top kết quả tìm kiếm VN của từ khóa đang theo dõi "
             "(data/iq/rivals_auto.json). Không ghim, không danh sách tên. exclude_channel_ids: channelId (UC…) bỏ khỏi báo cáo.")


# ---------------- đường dẫn ----------------
def rivals_path():
    return iq_dir() / "rivals.json"


def auto_path():
    return iq_dir() / "rivals_auto.json"


def load_exclude() -> set[str]:
    """channelId (UC…) bỏ khỏi báo cáo — sửa tay data/iq/rivals.json → exclude_channel_ids. Chỉ nhận channelId."""
    d = read_json(rivals_path(), default={}) or {}
    return {x for x in d.get("exclude_channel_ids") or [] if re.fullmatch(r"UC[\w-]{22}", str(x))}


# ---------------- video / kênh ----------------
def video_row(v: dict, now: datetime, S: dict) -> dict:
    sn, st = v["snippet"], v.get("statistics") or {}
    pub = parse_time(sn["publishedAt"])
    sec = iso_dur((v.get("contentDetails") or {}).get("duration"))
    views = int(st.get("viewCount", 0) or 0)
    age_h = max(1.0, (now - pub).total_seconds() / 3600)
    return {"id": v["id"], "title": sn.get("title", ""), "published": sn["publishedAt"], "hour_vn": pub.astimezone(VN_TZ).hour,
            "weekday_vn": pub.astimezone(VN_TZ).weekday(), "sec": sec, "kind": "Short" if sec and sec <= int(S["short_max_s"]) else "Dài",
            "views": views, "likes": int(st.get("likeCount", 0) or 0), "comments": int(st.get("commentCount", 0) or 0),
            "age_h": round(age_h, 1), "vph": round(views / age_h, 1), "tags": sn.get("tags") or [],
            "desc": nfc(sn.get("description", ""))[:600]}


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


def _text(r: dict) -> str:
    return " ".join([r.get("title", ""), r.get("desc", ""), " ".join(r.get("tags") or [])])


def classify(rows: list[dict], S: dict) -> dict:
    """Đúng ngách? → {label: "đối thủ trực tiếp" | "đối thủ gần" | None, format, long30, story_share, direct_share,
    near_share, motifs, why}. Chỉ xét video dài (> niche_min_sec) đăng trong niche_days ngày."""
    long30 = [r for r in rows if r["sec"] > int(S["niche_min_sec"]) and r["age_h"] <= 24 * float(S["niche_days"])]
    n = len(long30)
    story = sum(1 for r in long30 if any(contains_phrase(_text(r), w) for w in S["niche_story"]))
    dc, nc = Counter(), Counter()
    d_hit = n_hit = 0
    for r in long30:
        t = _text(r)
        ds = [w for w in S["niche_direct"] if contains_phrase(t, w)]
        ns = [w for w in S["niche_near"] if contains_phrase(t, w)]
        dc.update(ds)
        nc.update(ns)
        d_hit += bool(ds)
        n_hit += bool(ds or ns)
    ss, ds_, ns_ = (story / n, d_hit / n, n_hit / n) if n else (0.0, 0.0, 0.0)
    label, why = None, ""
    if n < int(S["niche_min_long"]):
        why = f"chỉ {n} video dài > {int(S['niche_min_sec']) // 60} phút trong {S['niche_days']} ngày (cần ≥ {S['niche_min_long']})"
    elif ss < float(S["niche_story_share"]):
        why = f"chỉ {round(100 * ss)} % video dài có dấu hiệu truyện audio"
    elif ds_ >= float(S["niche_direct_share"]):
        label = "đối thủ trực tiếp"
    elif ns_ >= float(S["niche_near_share"]):
        label = "đối thủ gần"
    else:
        why = f"motif không khớp (trực tiếp {round(100 * ds_)} %, gần {round(100 * ns_)} %)"
    motifs = [m for m, _ in (dc if label == "đối thủ trực tiếp" else dc + nc).most_common(4)]
    return {"label": label, "format": detect_format(rows, S), "long30": n, "story_share": round(ss, 2), "direct_share": round(ds_, 2),
            "near_share": round(ns_, 2), "motifs": motifs, "motif_counts": dict((dc + nc).most_common(6)), "why": why}


def detect_format(rows: list[dict], S: dict) -> str:
    """Định dạng hình đoán từ tiêu đề/mô tả/tag: định dạng có dấu hiệu ở ≥ 30 % video (hoặc ≥ 3 video). Không chắc → "chưa rõ"."""
    if not rows:
        return "chưa rõ"
    cnt = Counter()
    for r in rows:
        t = _text(r)
        for fmt, words in (S.get("formats") or {}).items():
            if any(contains_phrase(t, w) for w in words):
                cnt[fmt] += 1
    if not cnt:
        return "chưa rõ"
    fmt, k = cnt.most_common(1)[0]
    return fmt if k >= 3 or k / len(rows) >= 0.3 else "chưa rõ"


def rank_metrics(rows: list[dict], S: dict) -> dict:
    """Trung vị view 30 ngày (video dài), tần suất vượt trội, view/ngày, xu hướng (7 ngày so với 8–30 ngày)."""
    long = [r for r in rows if r["kind"] == "Dài"]
    med_all = median([r["views"] for r in long])
    d30 = [r for r in long if r["age_h"] <= 24 * float(S["niche_days"])]
    x = float(S["outlier_x"])
    out_rate = (sum(1 for r in d30 if med_all and r["views"] >= x * med_all) / len(d30)) if d30 else 0.0
    vpd = lambda r: r["views"] / max(1.0, r["age_h"] / 24)  # noqa: E731
    recent = [vpd(r) for r in d30 if r["age_h"] <= 24 * 7]
    older = [vpd(r) for r in d30 if r["age_h"] > 24 * 7]
    trend = (median(recent) / median(older)) if recent and older and median(older) else 1.0
    return {"median30": int(median([r["views"] for r in d30])), "outlier_rate": round(out_rate, 2),
            "vpd30": round(median([vpd(r) for r in d30]), 1), "trend": round(trend, 2), "videos30": len(d30)}


def rank_score(m: dict, S: dict) -> float:
    n = lambda v, good: min(1.0, math.log10(max(v, 0) + 1) / math.log10(good + 1))  # noqa: E731
    grow = 0.7 * n(m["vpd30"], float(S["rank_vpd_good"])) + 0.3 * max(0.0, min(1.0, (m["trend"] - 0.5) / 1.5))
    return round(100 * (0.45 * n(m["median30"], float(S["rank_views_good"])) + 0.30 * min(1.0, m["outlier_rate"] / 0.3) + 0.25 * grow), 1)


# ---------------- nguồn ứng viên ----------------
def gather(search_results: dict[str, list[dict]]) -> dict[str, dict]:
    """{từ khóa: [items (id, ch, cht, title, views)]} → {channelId: {name, keywords, best_rank, videos, hits}}.
    Kênh = channelId của video trong kết quả, tên chỉ để hiển thị."""
    cands: dict[str, dict] = {}
    for kw, items in search_results.items():
        for rank, it in enumerate(items):
            c = cands.setdefault(it["ch"], {"channel_id": it["ch"], "name": it.get("cht", ""), "keywords": {}, "videos": []})
            c["keywords"].setdefault(kw, rank + 1)
            c["videos"].append(it.get("title", ""))
    for c in cands.values():
        c["hits"] = len(c["keywords"])
        c["best_rank"] = min(c["keywords"].values(), default=99)
    return cands


def source_keywords(S: dict) -> list[str]:
    from .keywords import store_load
    kws = list(dict.fromkeys(watch_list() + list(S.get("rival_extra_keywords") or [])))
    store = store_load()
    fresh = sorted((v for v in store.values() if v.get("label") == "còn đất" and fold(v["phrase"]) not in {fold(k) for k in kws}
                    and v["phrase"] != fold(v["phrase"])), key=lambda v: -float(v.get("score") or 0))
    return kws + [v["phrase"] for v in fresh[: int(S["rival_new_keywords"])]]


def search_results(yt: YT, kws: list[str], S: dict, notes: list[str]) -> tuple[dict, int]:
    """Dùng lại kết quả search của `titi iq keywords` (cache 7 ngày, có items); thiếu thì search (trần rival_search_per_day)."""
    from .keywords import measure_competition
    cpath = iq_dir() / "cache" / "competition.json"
    comp = read_json(cpath, default={}) or {}
    ttl = float(S["suggest_cache_days"]) * 86400
    logp = iq_dir() / "rival_search_log.json"
    used_today = int((read_json(logp, default={}) or {}).get(quota_day(), 0))
    left = int(S["rival_search_per_day"]) - used_today
    out, new = {}, 0
    for kw in kws:
        k = fold(kw)
        c = comp.get(k)
        ok = c and c.get("items") is not None and time.time() - datetime.fromisoformat(c["measured"]).timestamp() < ttl
        if not ok:
            if left <= 0:
                notes.append(f"chưa search «{kw}»: chạm trần iq.rival_search_per_day ({S['rival_search_per_day']}/ngày)")
                continue
            try:
                c = measure_competition(yt, kw, S)
            except (QuotaBudget, NoKey):
                raise
            except TitiError as e:
                notes.append(f"search «{kw}» lỗi: {str(e)[:80]}")
                continue
            comp[k] = c
            left -= 1
            new += 1
        out[kw] = c.get("items") or []
    write_json(cpath, comp)
    if new:
        lg = read_json(logp, default={}) or {}
        lg[quota_day()] = used_today + new
        write_json(logp, lg)
    return out, new


# ---------------- top 20 ----------------
def update_state(state: dict, evaluated: list[dict], today: str, S: dict) -> tuple[list[dict], list[dict]]:
    """evaluated: [{channel_id, name, label, format, score, metrics, reasons, …}] (đã bỏ kênh bị loại).
    Top N theo điểm trong các kênh đúng ngách. Kênh rời top → "dropped" (giữ lịch sử rival_keep_days ngày tính từ lần cuối
    trong top) rồi bỏ. Trả (top theo hạng, vừa rời top)."""
    chans = state.setdefault("channels", {})
    ranked = sorted([e for e in evaluated if e.get("label") in NICHE], key=lambda e: -e["score"])
    top_ids = [e["channel_id"] for e in ranked[: int(S["rival_top"])]]
    rank_of = {e["channel_id"]: i + 1 for i, e in enumerate(ranked)}
    for e in evaluated:
        cid = e["channel_id"]
        if cid not in top_ids and cid not in chans:
            continue   # ứng viên ngoài top chưa từng theo dõi: không lưu
        s = chans.setdefault(cid, {"first_seen": today, "history": []})
        s.update({k: e[k] for k in ("name", "label", "format", "score", "metrics", "reasons") if k in e})
        s["rank"] = rank_of.get(cid)
        s["history"] = [h for h in s["history"] if h["date"] != today] + [{"date": today, "score": e["score"], "rank": rank_of.get(cid)}]
        s["history"] = s["history"][-60:]
    dropped = []
    keep_from = (datetime.fromisoformat(today) - timedelta(days=int(S["rival_keep_days"]))).date().isoformat()
    for cid in list(chans):
        s = chans[cid]
        if cid in top_ids:
            s["status"], s["last_in_top"] = "top", today
        else:
            if s.get("status") == "top":
                dropped.append(s | {"channel_id": cid})
            s["status"] = "dropped"
            if (s.get("last_in_top") or s.get("first_seen", today)) < keep_from:
                del chans[cid]
    state["updated"] = today
    tracked = [chans[c] | {"channel_id": c} for c in top_ids]
    return tracked, dropped


def reasons(c: dict, cls: dict, m: dict) -> str:
    src = [f"«{k}» #{r}" for k, r in sorted(c.get("keywords", {}).items(), key=lambda x: x[1])[:4]]
    parts = []
    if src:
        parts.append("tìm thấy qua " + ", ".join(src))
    parts.append(f"{cls['long30']} video dài/30 ngày, {round(100 * cls['story_share'])} % dạng truyện audio")
    if cls["motifs"]:
        parts.append(f"motif {', '.join(cls['motifs'])} ({round(100 * (cls['direct_share'] if cls['label'] == 'đối thủ trực tiếp' else cls['near_share']))} % video)")
    parts.append(f"trung vị 30 ngày {m['median30']:,} view, vượt trội {round(100 * m['outlier_rate'])} %, {m['vpd30']:,} view/ngày, xu hướng ×{m['trend']}")
    return "; ".join(parts)


# ---------------- tổng hợp nội dung ----------------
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


# ---------------- chạy ----------------
def fetch_channel_rows(yt: YT, ch: dict, now: datetime, S: dict) -> list[dict]:
    """Video gần nhất của một kênh + ảnh chụp lượt xem (data/iq/rivals/<id>.json) để tính view/giờ giữa hai lần chạy."""
    now_s = now.isoformat(timespec="seconds")
    snap_p = iq_dir() / "rivals" / f"{ch['id']}.json"
    snap = read_json(snap_p, default={"videos": {}}) or {"videos": {}}
    had_prior = bool(snap["videos"])   # lần đầu theo dõi kênh: chưa có gì là "mới"
    vids = yt.videos(yt.uploads(ch["contentDetails"]["relatedPlaylists"]["uploads"], int(S["rival_videos"])))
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
    return rows


def run(cfg: Config, *, limit: int | None = None) -> dict:
    S = settings(cfg)
    today = now_vn().date().isoformat()
    yt = YT(budget=int(S["daily_quota_budget"]))
    res: dict = {"date": today, "channels": [], "discovered": [], "dropped": [], "rejected": [], "notes": [],
                 "yt_units": 0, "has_key": yt.ok, "sources": {}}
    if not yt.ok:
        res["notes"].append("chưa có YOUTUBE_API_KEY trong .env → không phát hiện/đọc được kênh đối thủ (docs/YOUTUBE-API.md mục 2)")
        log("  ⚠ " + res["notes"][-1])
        res["aggregate"] = aggregate([], S, own_hours())
        return res
    own_id = str(cfg.channel.get("youtube_channel_id") or "").strip()
    now = datetime.now(timezone.utc)
    state = read_json(auto_path(), default={}) or {}
    try:
        excl = load_exclude() | ({own_id} if own_id else set())
        kws = source_keywords(S)
        sr, new_searches = search_results(yt, kws, S, res["notes"])
        cands = gather(sr)
        res["sources"] = {"keywords": list(sr), "new_searches": new_searches, "channels_seen": len(cands)}
        prev = set((state.get("channels") or {}).keys())
        order = sorted((c for c in cands.values() if c["channel_id"] not in excl),
                       key=lambda c: (c["channel_id"] not in prev, -c["hits"], c["best_rank"]))
        cap = limit or int(S["rival_eval_max"])
        todo = order[:cap]
        if len(order) > cap:
            res["notes"].append(f"{len(order) - cap} kênh ứng viên chưa đọc lần này (trần iq.rival_eval_max = {cap})")
        info = {x["id"]: x for x in yt.channels([c["channel_id"] for c in todo])}
        evaluated = []
        for c in todo:
            ch = info.get(c["channel_id"])
            if not ch:
                continue
            if int((ch.get("statistics") or {}).get("videoCount", 0) or 0) == 0:
                res["rejected"].append({"channel_id": ch["id"], "name": ch["snippet"]["title"], "why": "kênh chưa có video"})
                continue
            try:
                rows = fetch_channel_rows(yt, ch, now, S)
            except (QuotaBudget, NoKey):
                raise
            except TitiError as e:
                res["notes"].append(f"{ch['snippet']['title']}: không đọc được video ({str(e)[:80]})")
                continue
            cls = classify(rows, S)
            m = rank_metrics(rows, S)
            name = ch["snippet"]["title"]
            if not cls["label"]:
                res["rejected"].append({"channel_id": ch["id"], "name": name, "why": cls["why"]})
                continue
            st = ch.get("statistics") or {}
            e = {"channel_id": ch["id"], "name": name, "handle": ch["snippet"].get("customUrl", ""), "label": cls["label"],
                 "format": cls["format"], "score": rank_score(m, S), "metrics": m | {"subs": None if st.get("hiddenSubscriberCount") else int(st.get("subscriberCount", 0) or 0)},
                 "reasons": reasons(c, cls, m)}
            evaluated.append(e)
            for r in rows:
                r.pop("desc", None)
            summ = analyze_channel(rows, S)
            res["channels"].append({"name": name, "title": name, "id": ch["id"], "handle": e["handle"], "subs": e["metrics"]["subs"], **summ, "videos": rows})
        tracked, dropped = update_state(state, evaluated, today, S)
        write_json(auto_path(), state)
        res["discovered"] = [t | {"rank": t.get("rank")} for t in tracked]
        res["dropped"] = dropped
        keep = {t["channel_id"] for t in tracked}
        res["channels"] = [c for c in res["channels"] if c["id"] in keep]
    except (QuotaBudget, NoKey) as e:
        res["notes"].append(str(e))
        log(f"  ⚠ {e}")
    res["yt_units"] = yt.units
    agg = aggregate(res["channels"], S, own_hours())
    res["aggregate"] = agg
    if res["channels"]:
        write_json(iq_dir() / "rivals_latest.json", {"date": res["date"], "outliers": agg["outliers"][:20], "winners": agg["winners"][:30],
                                                     "ngrams": agg["ngrams"], "structures": agg["structures"], "tags": agg["tags"],
                                                     "post_windows": agg["post_windows"], "hours_winners": agg["hours_winners"],
                                                     "titles": [r["title"] for c in res["channels"] for r in c["videos"]],
                                                     "rivals": [{k: t.get(k) for k in ("channel_id", "name", "label", "format", "score")} for t in res["discovered"]]})
    if agg["ngrams"]:
        write_json(iq_dir() / "hot_motifs.json", {"date": res["date"], "motifs": agg["ngrams"]})
    return res


def render_md(res: dict) -> list[str]:
    L = ["## Đối thủ (channelId từ video top của từ khóa theo dõi — chỉ để báo cáo)", ""]
    for n in res.get("notes") or []:
        L.append(f"> ⚠ {n}")
    if res.get("notes"):
        L.append("")
    src = res.get("sources") or {}
    if src:
        L += [f"Nguồn: kết quả tìm kiếm VN của {len(src.get('keywords', []))} từ khóa ({', '.join(src.get('keywords', []))}) — "
              f"{src.get('new_searches', 0)} search mới, còn lại dùng cache · "
              f"{src.get('channels_seen', 0)} kênh xuất hiện · YouTube API {res.get('yt_units', 0)} đơn vị · chỉ để báo cáo", ""]
    if res.get("discovered"):
        L += ["| Hạng | Kênh | Nhãn | Định dạng | Điểm | Trung vị 30 ngày | Vượt trội | View/ngày | Lý do vào danh sách |", "|---|---|---|---|---|---|---|---|---|"]
        for t in res["discovered"]:
            m = t.get("metrics") or {}
            L.append(f"| {t.get('rank') or '–'} | {t['name']} ({t['channel_id']}) | {t.get('label')} | {t.get('format')} | "
                     f"{t.get('score')} | {m.get('median30', 0):,} | {round(100 * m.get('outlier_rate', 0))} % | {m.get('vpd30', 0):,} | "
                     f"{str(t.get('reasons', '')).replace('|', '/')} |")
        L.append("")
    if res.get("dropped"):
        L += ["Rời top lần này (giữ lịch sử 30 ngày): " + ", ".join(f"{t['name']} ({t['channel_id']})" for t in res["dropped"]), ""]
    if res.get("rejected"):
        L += [f"<details><summary>{len(res['rejected'])} kênh ứng viên không đúng ngách</summary>", ""]
        L += [f"- {r['name']} ({r['channel_id']}): {r['why']}" for r in res["rejected"]] + ["", "</details>", ""]
    if not res.get("channels"):
        return L + ["(chưa có số liệu kênh đối thủ)", ""]
    L += ["| Kênh | Đăng ký | Video dài / Shorts | Trung vị view (dài) | Nhịp đăng (ngày/video) | Dài trung vị (phút) |", "|---|---|---|---|---|---|"]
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
