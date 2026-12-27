"""Tự săn truyện — Bilibili là thị trường thử key: tìm truyện MỚI ĐĂNG nhưng ĐÃ NỔ ở Bilibili → mang về remake.

    titi discover [--keywords 豪门,婆媳] [--window-days 4] [--no-llm] [--vn] [--auto N]
    titi discover used | unuse <BV>

Chỉ dựa vào Bilibili để chọn. Phía Việt Nam không tham gia lọc / chấm / xếp hạng (--vn chỉ thêm cột tham khảo cho top 5,
chạy SAU khi đã xếp hạng; mặc định tắt, không gọi YouTube API).

Đơn vị tìm kiếm: TỪ KHÓA → VIDEO. Kênh chỉ là thuộc tính của video (mid lấy từ video). Không resolve kênh theo tên ở đâu cả.
1. Thu thập: mỗi từ khóa, chỉ video đăng trong discover.window_days (lọc pubtime của API tìm kiếm + lọc lại theo pubdate),
   sắp theo ngày đăng (đọc hết trang) + theo độ nóng; tách theo dải thời lượng của API để không chạm trần 1.000 kết quả.
2. Độ nóng: tốc độ = view / max(tuổi giờ, 6), so với trung vị nhóm tuổi trong cùng key, so với trung vị kênh, tương tác co
   về nền; < 12 giờ → danh sách theo dõi. KEY = motif bằng khớp từ Hán trong tiêu đề (code, discover.motif_terms; không khớp
   → "khác"). Model chỉ gọi cho top K (gate_top) sau mọi lớp lọc rẻ: thể loại, đã kết, chữ ký, motif chính xác.
3. Cổng Bilibili: độ dài, thể loại, đã kết, "mới thật" (tìm bản đăng sớm hơn), Việt hóa chỉ là cờ.
4. Chống trùng: sổ used / shown / rejected (titi/discover_store.py); gom video cùng truyện trong lần chạy.
5. Xếp hạng: độ nóng tương đối (0–100) + thưởng (có trần bonus_cap), kẹp 0–100. Tổng view không cộng điểm.
6. Báo cáo: data/discover/YYYY-MM-DD_HHMM.{md,json}. Tài liệu: docs/DISCOVER.md.
"""
from __future__ import annotations

import re
import time
from datetime import datetime
from pathlib import Path

from . import discover_heat as H
from . import discover_store as U
from .config import Config
from .util import TitiError, log, read_json, write_json, write_text

SEARCH_URL = "https://api.bilibili.com/x/web-interface/wbi/search/type"
DEFAULTS: dict = {
    "keywords": ["豪门", "总裁", "霸总", "婆媳", "家族恩怨", "赘婿", "真假千金", "逆袭", "重生", "闪婚", "有声小说", "情感故事"],
    "window_days": 4, "durations": [2, 3, 4], "pubdate_max_pages": 20, "hot_pages": 1, "page_size": 50,
    "target_per_keyword": 40, "sample_min_minutes": 10, "search_cache_hours": 1,
    "age_edges": [12, 24, 48, 72], "min_group": 5, "velocity_floor_h": 6, "watch_hours": 12,
    "low_conf_views": 1000, "mid_conf_hours": 24, "mid_conf_views": 5000, "low_conf_override_x": 5.0,
    "hot_x": 2.0, "cap_age": 8.0, "cap_channel": 8.0, "cap_engagement": 3.0,
    "w_age": 0.55, "w_channel": 0.25, "w_engagement": 0.2, "conf_factor": {"cao": 1.0, "vừa": 0.85, "thấp": 0.6},
    "prior_views": 3000, "channel_min_videos": 10, "channel_cache_days": 3, "small_channel_followers": 50000,
    "motifs": [], "motif_terms": {}, "key_min_videos": 15, "key_min_hot": 2,
    "one_shot_x": 10.0, "one_shot_min_hot": 3,
    "min_minutes": 15, "max_minutes": 120, "complete_max_minutes": 180, "complete_words": ["完结", "全集", "全文"],
    "gate_top": 25, "gate_batch": 6, "gate_model": "", "allowed_genres": ["story_audio"], "allowed_eras": ["đương_thời"], "manga_needs_narration": True,
    "max_prior_days": 7, "prior_title_sim": 0.5, "prior_title_sim_strong": 0.6, "prior_verify": 2,
    "simhash_max_bits": 12, "sig_title_sim": 0.3, "cluster_title_sim": 0.8,
    "reject_memory_days": 7, "reshow_factor": 2.0,
    "bonus_complete_title": 6, "bonus_ended": 4, "bonus_young": [[24, 6], [48, 3]], "bonus_cap": 10, "report_top": 10, "vn_top": 5,
    "report_stale_hours": 48,
}


def settings(cfg: Config) -> dict:
    d = dict(DEFAULTS)
    d.update(cfg.pipeline.get("discover") or {})
    d["window_days"] = max(3, min(5, int(d["window_days"])))
    return d


def data_dir(cfg: Config | None = None) -> Path:
    return U.store_dir()


def cache_dir() -> Path:
    return U.store_dir() / "cache"


def link(bv: str) -> str:
    return f"https://www.bilibili.com/video/{bv}"


def parse_minutes(d) -> float:
    """'41:37' / '1:02:03' / 2497 (giây) → phút."""
    if isinstance(d, (int, float)):
        return float(d) / 60
    sec = 0
    for p in [int(x) for x in str(d).split(":") if x.strip().isdigit()]:
        sec = sec * 60 + p
    return sec / 60


def clean_title(t: str) -> str:
    return re.sub(r"<[^>]+>", "", t or "").replace("&quot;", '"').replace("&#x27;", "'").replace("&amp;", "&").strip()


def _int(x) -> int:
    try:
        return int(x)
    except (TypeError, ValueError):
        return 0


def from_search(r: dict, kw: str) -> dict:
    return {"bvid": r["bvid"], "title": clean_title(r.get("title", "")), "author": r.get("author", ""), "mid": _int(r.get("mid")),
            "views": _int(r.get("play")), "favorite": _int(r.get("favorites")), "like": _int(r.get("like")), "coin": None,
            "minutes": round(parse_minutes(r.get("duration", 0)), 1), "pubdate": _int(r.get("pubdate")),
            "desc": clean_title(r.get("description", ""))[:300], "typename": r.get("typename", ""), "keywords": [kw]}


# ---------------- gọi Bilibili (đếm request) ----------------
class Api:
    """Bọc titi.bilibili.Client: đếm request; endpoint phụ (kênh) gọi một lần, bị chặn thì tắt phần đó cho cả lần chạy."""

    def __init__(self, cfg: Config):
        from . import bilibili as B
        self.cfg = cfg
        self.cli = B.Client(cfg)
        self.n = 0
        self.channel_off = ""

    def get(self, url: str, params: dict, *, wbi: bool = False, retry: bool = True):
        self.n += 1
        if retry:
            return self.cli.get(url, params, wbi=wbi)
        return self.cli._get_once(url, dict(params), wbi=wbi)


def search_page(api: Api, kw: str, order: str, page: int, duration: int, S: dict, now: float, *, window: bool = True) -> tuple[list[dict], int]:
    """Một trang kết quả tìm kiếm video. window=True: chỉ video đăng trong cửa sổ (pubtime_begin_s/pubtime_end_s)."""
    p = {"search_type": "video", "keyword": kw, "order": order, "page": page, "page_size": int(S["page_size"])}
    if duration:
        p["duration"] = duration
    if window:
        p |= {"pubtime_begin_s": int(now - S["window_days"] * 86400), "pubtime_end_s": int(now)}
    d = api.get(SEARCH_URL, p, wbi=True).get("data") or {}
    rows = [r for r in d.get("result") or [] if r.get("bvid")]
    return rows, int(d.get("numPages") or 0)


def cached_search(api: Api, cache: dict, kw: str, order: str, page: int, duration: int, S: dict, now: float) -> tuple[list[dict], int]:
    k = f"{kw}|{order}|{duration}|{page}|{S['window_days']}"
    if k not in cache:
        rows, pages = search_page(api, kw, order, page, duration, S, now)
        cache[k] = {"rows": rows, "pages": pages}
    return cache[k]["rows"], cache[k]["pages"]


def collect(api: Api, kws: list[str], S: dict, now: float) -> tuple[dict[str, dict], dict, list[dict]]:
    """→ (bvid → video, thống kê theo từ khóa, video quá cũ). Cache kết quả tìm kiếm theo giờ."""
    cpath = cache_dir() / f"search_{datetime.fromtimestamp(now).strftime('%Y%m%d_%H')}.json"
    cache = read_json(cpath, default={}) or {}
    window_s = S["window_days"] * 86400
    pool: dict[str, dict] = {}
    too_old: dict[str, dict] = {}
    stats = {}
    for kw in kws:
        got: set[str] = set()
        pages_read = 0
        for dur in S["durations"] or [0]:
            for order, maxp in (("pubdate", int(S["pubdate_max_pages"])), ("click", int(S["hot_pages"]))):
                for page in range(1, maxp + 1):
                    try:
                        rows, npages = cached_search(api, cache, kw, order, page, int(dur), S, now)
                    except TitiError as e:
                        log(f"  ⚠ tìm «{kw}» ({order}, dải {dur}, trang {page}): {str(e)[:120]}")
                        break
                    write_json(cpath, cache)
                    pages_read += 1
                    for r in rows:
                        v = from_search(r, kw)
                        if not v["pubdate"] or now - v["pubdate"] > window_s:
                            too_old.setdefault(v["bvid"], v)
                            continue
                        got.add(v["bvid"])
                        if v["bvid"] in pool:
                            o = pool[v["bvid"]]
                            o["keywords"] = list(dict.fromkeys(o["keywords"] + [kw]))
                            o["views"] = max(o["views"], v["views"])
                        else:
                            pool[v["bvid"]] = v
                    if not rows or page >= npages:
                        break
        n_long = sum(1 for b in got if pool[b]["minutes"] >= float(S["sample_min_minutes"]))
        stats[kw] = {"videos": len(got), "long": n_long, "pages": pages_read,
                     "status": "đủ" if n_long >= int(S["target_per_keyword"]) else "thiếu dữ liệu"}
        log(f"  «{kw}»: {len(got)} video trong {S['window_days']} ngày ({n_long} video ≥ {S['sample_min_minutes']} phút) · {pages_read} trang")
    return pool, stats, [v | {"reason": f"quá cũ ({(now - v['pubdate']) / 86400:.0f} ngày)" if v["pubdate"] else "quá cũ (không rõ ngày đăng)"}
                         for v in too_old.values() if v["bvid"] not in pool]


def view(api: Api, bv: str) -> dict:
    return api.get("https://api.bilibili.com/x/web-interface/view", {"bvid": bv})["data"]


def refresh_watch(api: Api, pool: dict, watch: dict, S: dict, now: float) -> None:
    """Video trong danh sách theo dõi (lần trước < 12 giờ) mà lần này tìm kiếm không trả → đọc lại số liệu để chấm."""
    for bv, w in list(watch.items()):
        if now - float(w.get("pubdate", 0)) > S["window_days"] * 86400:
            watch.pop(bv)
            continue
        if bv in pool:
            continue
        try:
            d = view(api, bv)
        except TitiError as e:
            log(f"  ⚠ theo dõi {bv}: {str(e)[:80]}")
            continue
        st = d.get("stat") or {}
        pool[bv] = {"bvid": bv, "title": d.get("title", ""), "author": (d.get("owner") or {}).get("name", ""),
                    "mid": _int((d.get("owner") or {}).get("mid")), "views": _int(st.get("view")), "favorite": _int(st.get("favorite")),
                    "like": _int(st.get("like")), "coin": _int(st.get("coin")), "minutes": round(_int(d.get("duration")) / 60, 1),
                    "pubdate": _int(d.get("pubdate")), "desc": str(d.get("desc", ""))[:300], "typename": d.get("tname", ""),
                    "keywords": [w.get("keyword", "theo dõi")]}


# ---------------- kênh (thuộc tính của video) ----------------
def channel_info(api: Api, mid: int, cache: dict, S: dict, now: float, *, median_needed: bool) -> dict:
    """{followers, median, n} của kênh theo mid (lấy từ video). Cache discover.channel_cache_days ngày."""
    k = str(mid)
    c = cache.get(k) or {}
    fresh = now - float(c.get("ts", 0)) < float(S["channel_cache_days"]) * 86400
    if not (fresh and "followers" in c):
        try:
            c["followers"] = _int(api.get("https://api.bilibili.com/x/relation/stat", {"vmid": mid}, retry=False)["data"]["follower"])
        except (TitiError, KeyError, TypeError):
            c["followers"] = None
        c["ts"] = now
    if median_needed and not (fresh and "median" in c) and not api.channel_off:
        try:
            arc = api.get("https://api.bilibili.com/x/space/wbi/arc/search", {"mid": mid, "ps": 30, "pn": 1, "order": "pubdate"},
                          wbi=True, retry=False)
            views = [x["play"] for x in ((arc.get("data") or {}).get("list") or {}).get("vlist") or [] if isinstance(x.get("play"), int)]
            c["median"], c["n"] = (H.median(views), len(views))
        except TitiError as e:
            if any(str(x) in str(e) for x in (-352, -412, -799)):
                api.channel_off = f"API danh sách video kênh bị chặn ({str(e)[:60]}) → bỏ phần so với kênh lần này"
                log("  ⚠ " + api.channel_off)
            c.setdefault("median", None)
            c.setdefault("n", 0)
        c["ts"] = now
    cache[k] = c
    return c


# ---------------- độ nóng + KEY ----------------
def motif_of(title: str, terms: dict) -> str:
    """KEY bằng code: motif đầu tiên (theo thứ tự discover.motif_terms) có từ Hán xuất hiện trong tiêu đề; không khớp → "khác"."""
    for m, ws in terms.items():
        if any(w and w in title for w in ws or []):
            return m
    return "khác"


def assign_keys(pool: list[dict], S: dict) -> str:
    """KEY = motif khớp từ khóa trong tiêu đề (không gọi model); chưa có motif_terms → KEY = từ khóa tìm kiếm."""
    terms = S.get("motif_terms") or {}
    if not terms:
        for v in pool:
            v["key"] = v["keywords"][0]
        return "từ khóa"
    for v in pool:
        v["key"] = motif_of(v["title"], terms)
    return "motif (khớp từ khóa tiêu đề)"


def load_gate_cache(path: Path, now: float, window_s: float) -> dict:
    """Kết quả model theo bvid; mục quá cửa sổ thì bỏ (video đã ra khỏi cửa sổ, không cần nữa). Mục cũ chưa có dấu giờ → đóng
    dấu bây giờ (hết hạn sau một cửa sổ)."""
    c = read_json(path, default={}) or {}
    out = {}
    for k, g in c.items():
        if not isinstance(g, dict):
            continue
        g.setdefault("_at", now)
        if now - float(g["_at"]) <= window_s:
            out[k] = g
    return out


def score_heat(items: list[dict], S: dict) -> tuple[dict, dict]:
    """Gắn rel_age, eng, conf, heat cho video (tuổi ≥ 12h) theo key. Trả (key → nhóm tuổi, key → tỉ lệ nền)."""
    by: dict[str, list[dict]] = {}
    for v in items:
        by.setdefault(v["key"], []).append(v)
    groups, bases = {}, {}
    for k, vs in by.items():
        groups[k] = H.rel_by_age(vs, [float(x) for x in S["age_edges"]], int(S["min_group"]))
        bases[k] = H.base_rates(vs)
        for v in vs:
            rescore(v, bases[k], S)
    return groups, bases


def rescore(v: dict, base: dict, S: dict) -> None:
    v["eng"] = H.engagement(v, base, float(S["prior_views"]))
    v["conf"] = H.confidence(v["age_h"], v["views"], S)
    v["heat"] = H.heat_score(v.get("rel_age"), v.get("rel_channel"), v["eng"], v["conf"], S)


# ---------------- cổng ----------------
def is_complete_title(title: str, S: dict) -> bool:
    return any(w in title for w in S["complete_words"])


def duration_gate(v: dict, S: dict) -> str:
    m = v["minutes"]
    if m < float(S["min_minutes"]):
        return f"quá ngắn ({m:.0f} phút)"
    hi = float(S["complete_max_minutes"]) if is_complete_title(v["title"], S) else float(S["max_minutes"])
    if m > hi:
        return f"quá dài ({m:.0f} phút > {hi:.0f})"
    return ""


def genre_gate(g: dict, S: dict) -> str:
    """Kết quả LLM → lý do loại ('' = qua). Nhận xét 'clip / thông tin hạn chế' là cổng chặn."""
    t = g.get("the_loai")
    if t == "manga_video" and (not S["manga_needs_narration"] or g.get("loi_ke_lien_mach")):
        pass
    elif t not in S["allowed_genres"]:
        return f"thể loại {t}" + (" (không phải lời kể liền mạch)" if t == "manga_video" else "")
    eras = list(S.get("allowed_eras") or [])
    if eras and g.get("thoi_dai") not in eras:    # kênh chỉ làm truyện hiện đại đương thời (chủ kênh 05/12/2026)
        return f"thời đại {g.get('thoi_dai') or 'chưa kiểm'} (kênh chỉ làm truyện đương thời)"
    if g.get("du_thong_tin") is False:
        return "LLM: clip / thông tin hạn chế"
    if g.get("da_ket") is False:
        return f"chưa kết ({str(g.get('bang_chung_ket') or '').strip()[:40]})"
    if g.get("da_ket") is None:
        return "không xác định đã kết (thiếu phụ đề cuối)"
    return ""


def clusters(items: list[dict], same) -> list[list[dict]]:
    parent = list(range(len(items)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            if find(i) != find(j) and same(items[i], items[j]):
                parent[find(j)] = find(i)
    out: dict[int, list[dict]] = {}
    for i, it in enumerate(items):
        out.setdefault(find(i), []).append(it)
    return list(out.values())


def best_first(vs: list[dict], S: dict) -> list[dict]:
    return sorted(vs, key=lambda v: (not is_complete_title(v["title"], S), -(v.get("heat") or 0)))


def fetch_subs(cfg: Config, api: Api, d: dict, cache: dict) -> dict:
    """~40 dòng phụ đề đầu (P đầu) + ~40 dòng cuối (P cuối) qua API phụ đề (không tải audio). Cache theo bvid."""
    from . import bilibili as B
    bv = d["bvid"]
    if bv in cache:
        return cache[bv]
    v = B.VideoInfo(d["bvid"], d["aid"], d["title"], d["owner"]["name"], d["owner"]["mid"], d["pubdate"], d["duration"], d["pages"], d["stat"])
    first, last = v.pages[0]["page"], v.pages[-1]["page"]
    try:
        sub = B.fetch_subtitles(cfg, api.cli, v, pages=sorted({first, last}))
        api.n += 2 * len({first, last})
        bp = sub["by_page"]
        res = {"head": U.head_text(bp.get(first, "")), "tail": U.tail_text(bp.get(last, "")), "missing": sub["missing"]}
    except TitiError as e:
        res = {"head": "", "tail": "", "missing": [first, last], "error": str(e)[:100]}
    cache[bv] = res
    return res


def prior_versions(api: Api, v: dict, query: str, S: dict, subs_cache: dict, cfg: Config) -> dict | None:
    """'Mới thật': tìm lại trên Bilibili theo chữ ký truyện, KHÔNG giới hạn thời gian. Bản đăng sớm hơn > max_prior_days
    ngày mà cùng truyện → trả bản đó (video đang xét là bản đăng lại của truyện cũ)."""
    if not query:
        return None
    try:
        rows, _ = search_page(api, query, "totalrank", 1, 0, S, time.time(), window=False)
    except TitiError as e:
        v["prior_note"] = f"chưa kiểm bản sớm hơn ({str(e)[:60]})"
        return None
    limit = v["pubdate"] - float(S["max_prior_days"]) * 86400
    names = [n for n in ((v.get("sig") or {}).get("names") or []) if len(str(n)) >= 2]
    qn = U.norm_title(query)
    hits = []
    for r in rows:
        if r["bvid"] == v["bvid"] or _int(r.get("pubdate")) >= limit:
            continue
        t = clean_title(r.get("title", ""))
        tn = U.norm_title(t, r.get("author", ""))
        sim = max(U.title_sim(tn, v["title_norm"]), U.title_sim(tn, qn))
        txt = t + clean_title(r.get("description", ""))
        name_hit = len(names) >= 1 and all(n in txt for n in names[:2])
        if sim >= float(S["prior_title_sim"]) or name_hit:
            hits.append({"bvid": r["bvid"], "title": t, "pubdate": _int(r.get("pubdate")), "sim": round(sim, 2), "name_hit": name_hit})
    hits.sort(key=lambda h: (-h["sim"], h["pubdate"]))
    for h in hits[: int(S["prior_verify"])]:
        try:
            d = view(api, h["bvid"])
            sh = U.simhash(fetch_subs(cfg, api, d, subs_cache)["head"])
        except TitiError:
            sh = ""
        if sh and v.get("simhash"):
            if U.hamming(sh, v["simhash"]) <= int(S["simhash_max_bits"]):
                return h | {"how": "phụ đề giống"}
            continue   # phụ đề khác hẳn → truyện khác, chỉ trùng tên
        if h["sim"] >= float(S["prior_title_sim_strong"]) or h["name_hit"]:
            return h | {"how": "tiêu đề/nhân vật giống"}
    return None


# ---------------- chạy ----------------
def run(cfg: Config, *, keywords: list[str] | None = None, use_llm: bool = True, vn: bool = False, window_days: int | None = None,
        now: float | None = None, stamp: str | None = None) -> dict:
    from . import discover_llm as L
    S = settings(cfg)
    if window_days:
        S["window_days"] = max(3, min(5, int(window_days)))
    kws = keywords or list(S["keywords"])
    now = float(now or time.time())
    stamp = stamp or datetime.fromtimestamp(now).strftime("%Y-%m-%d_%H%M")
    t0 = time.time()
    L.reset_counter()
    stages: list[dict] = []
    tlap = [t0]

    def lap(name: str, left: int, what: str = "video") -> None:
        now_t = time.time()
        stages.append({"stage": name, "s": round(now_t - tlap[0], 1), "left": left, "what": what})
        log(f"⏱ {name}: {now_t - tlap[0]:.1f} s · còn {left} {what}")
        tlap[0] = now_t
    notes: list[str] = []
    api = Api(cfg)
    window_s = S["window_days"] * 86400

    # sổ
    U.preload_stories(cfg.stories)
    used = U.load_used()
    shown = U.load_shown()
    remembered = U.load_rejected(now, float(S["reject_memory_days"]))
    watch = U.load_watch()
    rejected: list[dict] = []

    def drop(v: dict, reason: str, remember: bool = False) -> None:
        v["reason"] = reason
        rejected.append(v)
        if remember:
            U.remember_reject(remembered, v["bvid"], reason, now)

    # 1) thu thập
    log(f"Thu thập: {len(kws)} từ khóa · cửa sổ {S['window_days']} ngày")
    pool, kw_stats, too_old = collect(api, kws, S, now)
    refresh_watch(api, pool, watch, S, now)
    for v in too_old:
        rejected.append(v)
    vids = [v for v in pool.values() if v["minutes"] >= float(S["sample_min_minutes"])]
    for v in vids:
        v["age_h"] = round(H.age_hours(v["pubdate"], now), 1)
        v["velocity"] = round(H.velocity(v["views"], v["age_h"], float(S["velocity_floor_h"])), 1)
        v["title_norm"] = U.norm_title(v["title"], v["author"])
    young = [v for v in vids if v["age_h"] < float(S["watch_hours"])]
    sample = [v for v in vids if v["age_h"] >= float(S["watch_hours"])]
    for v in young:
        watch[v["bvid"]] = {"keyword": v["keywords"][0], "pubdate": v["pubdate"], "first_seen": watch.get(v["bvid"], {}).get("first_seen", stamp)}
    for v in sample:
        watch.pop(v["bvid"], None)
    log(f"Mẫu: {len(sample)} video ≥ {S['sample_min_minutes']} phút, ≥ {S['watch_hours']} giờ tuổi · theo dõi {len(young)} video < {S['watch_hours']} giờ")
    lap("thu thập + lọc tuổi/độ dài", len(sample))

    # 2) KEY (code, khớp từ khóa tiêu đề) + độ nóng
    key_mode = assign_keys(sample + young, S)
    lap("KEY (khớp từ khóa)", len(sample))
    groups, bases = score_heat(sample, S)
    ccache_p = cache_dir() / "channels.json"
    ccache = read_json(ccache_p, default={}) or {}
    cdays = float(S["channel_cache_days"]) * 86400
    for v in sample:      # follower chỉ lấy từ cache ở đây; gọi API kênh dời xuống sau cổng rẻ (kiểm sâu)
        c = ccache.get(str(v["mid"])) or {}
        if now - float(c.get("ts", 0)) < cdays and c.get("followers") is not None:
            v["followers"] = c["followers"]
    by_key: dict[str, list[dict]] = {}
    for v in sample:
        by_key.setdefault(v["key"], []).append(v)
    keys = {k: H.key_stats(vs, S) | {"key": k, "age_groups": list(groups[k].values())} for k, vs in by_key.items()}
    lap("độ nóng", sum(1 for v in sample if (v.get("rel_age") or 0) >= float(S["hot_x"])), "video vượt ngưỡng")

    # 3) cổng rẻ (không gọi API)
    ub = U.used_bvids(used)
    n_rej0 = len(rejected)
    cands = []
    for v in sorted(sample, key=lambda x: -(x.get("heat") or 0)):
        k = keys[v["key"]]
        if (v.get("rel_age") or 0) < float(S["hot_x"]):
            v["reason"] = "chưa vượt ngưỡng"     # chưa nổ: chỉ đếm, không liệt kê
        elif v["bvid"] in ub:
            drop(v, f"đã dùng (truyện {ub[v['bvid']]})")
        elif (why := duration_gate(v, S)):
            drop(v, why)
        elif v["bvid"] in remembered:
            drop(v, f"{remembered[v['bvid']]['reason']} (đã chấm {remembered[v['bvid']]['date']}, chưa chấm lại)")
        elif (why := U.hidden(shown, v["bvid"], v["velocity"], float(S["reshow_factor"]))):
            drop(v, why)
        elif k["status"] == "thiếu dữ liệu":
            drop(v, f"thiếu mẫu (key «{v['key']}»: {k['videos']} video)")
        elif k["one_shot"]:
            drop(v, f"một cú nổ (key «{v['key']}»: {k['why']})")
        elif k["status"] != "đạt":
            drop(v, f"key «{v['key']}» không đạt ({k['why']})")
        elif v["conf"] == "thấp" and (v.get("rel_age") or 0) < float(S["low_conf_override_x"]):
            drop(v, f"độ tin cậy thấp ({v['views']:,} view, {v['age_h']:.0f} giờ)")
        else:
            cands.append(v)
    not_hot = sum(1 for v in sample if v.get("reason") == "chưa vượt ngưỡng")
    by_why: dict[str, int] = {}
    for v in rejected[n_rej0:]:
        by_why[reason_kind(v["reason"])] = by_why.get(reason_kind(v["reason"]), 0) + 1
    left = len(sample) - not_hot
    log(f"  lớp lọc rẻ: {len(sample)} mẫu → bỏ {not_hot} chưa vượt ngưỡng → còn {left}"
        + "".join(f" → bỏ {n} {k} → còn {(left := left - n)}" for k, n in sorted(by_why.items(), key=lambda kv: -kv[1])))
    # gom bản cùng tiêu đề trước khi kiểm sâu (ưu tiên bản 完结, rồi độ nóng)
    pre = []
    for cl in clusters(cands, lambda a, b: U.title_sim(a["title_norm"], b["title_norm"]) >= float(S["cluster_title_sim"])):
        cl = best_first(cl, S)
        hottest = max(cl, key=lambda x: x["heat"])
        if hottest is not cl[0]:   # truyện được đo bằng bản nóng nhất của cụm; giữ bản hoàn chỉnh để làm
            cl[0]["heat"], cl[0]["cluster_heat"], cl[0]["heat_from"] = hottest["heat"], hottest["heat"], hottest["bvid"]
        pre.append(cl[0])
        for o in cl[1:]:
            drop(o, f"cùng truyện với {cl[0]['bvid']} (tiêu đề giống)")
    pre.sort(key=lambda v: -v["heat"])
    deep, waiting = pre[: int(S["gate_top"])], pre[int(S["gate_top"]):]
    log(f"Cổng rẻ: {len(cands)} video vượt ngưỡng qua → kiểm sâu {len(deep)} (còn {len(waiting)} chờ lượt sau)")
    lap("cổng rẻ (ngưỡng, đã dùng/đã hiện/đã loại, độ dài, key, gom tiêu đề)", len(deep), f"video vào top K={S['gate_top']}")

    # 4) kiểm sâu: số liệu đầy đủ, kênh, phụ đề, LLM, bản sớm hơn
    scache_p = cache_dir() / "subs.json"
    scache = read_json(scache_p, default={}) or {}
    details = {}
    for v in deep:
        try:
            d = view(api, v["bvid"])
        except TitiError as e:
            drop(v, f"không đọc được video ({str(e)[:60]})")
            continue
        details[v["bvid"]] = d
        st = d.get("stat") or {}
        v.update(views=max(v["views"], _int(st.get("view"))), favorite=_int(st.get("favorite")), like=_int(st.get("like")),
                 coin=_int(st.get("coin")), pages=len(d.get("pages") or []), desc=str(d.get("desc", ""))[:300])
        v["velocity"] = round(H.velocity(v["views"], v["age_h"], float(S["velocity_floor_h"])), 1)
        c = channel_info(api, v["mid"], ccache, S, now, median_needed=True)
        v["followers"] = c.get("followers")
        v["channel_median"], v["channel_n"] = c.get("median"), c.get("n", 0)
        v["rel_channel"] = (v["views"] / c["median"]) if c.get("median") and c.get("n", 0) >= int(S["channel_min_videos"]) else None
        rescore(v, bases[v["key"]], S)
        if v.get("cluster_heat"):
            v["heat"] = max(v["heat"], v["cluster_heat"])
        sub = fetch_subs(cfg, api, d, scache)
        v["subs"] = {"head_lines": len(sub["head"].splitlines()), "tail_lines": len(sub["tail"].splitlines())}
        v["simhash"] = U.simhash(sub["head"])
        write_json(ccache_p, ccache)
        write_json(scache_p, scache)
    deep = [v for v in deep if v["bvid"] in details]
    for v in deep:   # trùng truyện đã dùng theo phụ đề (chưa cần chữ ký)
        k, why = U.find_used(v, used, S)
        if k:
            drop(v, f"đã dùng (truyện {k}: {why})", remember=True)
            U.attach(used, k, v["bvid"])
    deep = [v for v in deep if not v.get("reason")]
    lap("kiểm sâu (số liệu, kênh, phụ đề, trùng đã dùng)", len(deep))

    gcache_p = cache_dir() / "gate.json"
    gcache = load_gate_cache(gcache_p, now, window_s)
    if use_llm and deep:
        todo = [v for v in deep if v["bvid"] not in gcache or "thoi_dai" not in gcache[v["bvid"]]]   # cache cũ chưa chấm thời đại
        # chữ ký cho truyện trong sổ đã dùng còn thiếu (đi chung lô)
        backfill = [(k, e) for k, e in used["stories"].items() if not e.get("sig") and e.get("head")][:6]
        items = [{"bvid": v["bvid"], "title": v["title"], "desc": v["desc"][:200], "minutes": v["minutes"], "pages": v.get("pages", 1),
                  "head": scache[v["bvid"]]["head"][:1600], "tail": scache[v["bvid"]]["tail"][:1600]} for v in todo]
        items += [{"bvid": f"used:{k}", "title": e.get("title", ""), "desc": "", "minutes": 0, "pages": 1, "head": e["head"][:1600], "tail": ""}
                  for k, e in backfill]
        if items:
            try:
                res = L.gate(cfg, items, batch=int(S["gate_batch"]), model=S["gate_model"], motifs=list(S.get("motifs") or []))
                for k, e in backfill:
                    g = res.pop(f"used:{k}", None)
                    if g:
                        e["sig"] = {"names": g.get("nhan_vat") or [], "premise": g.get("tien_de", "")}
                if backfill:
                    U.save_used(used)
                gcache.update({k: g | {"_at": now} for k, g in res.items()})
                write_json(gcache_p, gcache)
            except TitiError as e:
                notes.append(f"LLM kiểm cổng lỗi: {str(e)[:120]}")
    for v in deep:
        g = gcache.get(v["bvid"]) if use_llm else None
        if use_llm and not g:
            drop(v, "chưa kiểm (LLM không trả kết quả)")
            continue
        if g:
            v["gate"] = {k: g.get(k) for k in ("the_loai", "loi_ke_lien_mach", "du_thong_tin", "da_ket", "bang_chung_ket", "tien_de",
                                               "tieu_de_loi", "thoi_dai", "viet_hoa", "ghi_chu_viet_hoa", "tu_khoa_vn", "motif")}
            v["sig"] = {"names": g.get("nhan_vat") or [], "premise": g.get("tien_de", "")}
            why = genre_gate(g, S)
            if why:
                drop(v, why, remember=True)
                continue
            k, why = U.find_used(v, used, S)
            if k:
                drop(v, f"đã dùng (truyện {k}: {why})", remember=True)
                U.attach(used, k, v["bvid"])
                continue
        else:
            v["gate"] = {"the_loai": "chưa kiểm", "da_ket": "chưa kiểm", "viet_hoa": None}
    deep = [v for v in deep if not v.get("reason")]
    lap("model (thể loại, đã kết, chữ ký, motif) + cổng", len(deep))
    # gom cùng truyện theo vân tay (phụ đề / chữ ký + tiêu đề)
    kept = []
    for cl in clusters(deep, lambda a, b: bool(U.same_story(a, b, S))):
        cl = best_first(cl, S)
        kept.append(cl[0])
        for o in cl[1:]:
            drop(o, f"cùng truyện với {cl[0]['bvid']} ({U.same_story(o, cl[0], S)})")
    # "mới thật"
    final = []
    for v in kept:
        q = ((v.get("gate") or {}).get("tieu_de_loi") or v["title_norm"][:16]).strip()
        p = prior_versions(api, v, q, S, scache, cfg)
        if p:
            days = (v["pubdate"] - p["pubdate"]) / 86400
            drop(v, f"truyện cũ đăng lại (bản sớm {p['bvid']} đăng {datetime.fromtimestamp(p['pubdate']).date()}, sớm hơn {days:.0f} ngày; {p['how']})",
                 remember=True)
            continue
        final.append(v)
    write_json(scache_p, scache)
    write_json(ccache_p, ccache)
    lap("gom cùng truyện + tìm bản đăng sớm hơn", len(final))

    # 5) xếp hạng
    for v in final:
        b = 0.0
        if is_complete_title(v["title"], S):
            b += float(S["bonus_complete_title"])
        if (v.get("gate") or {}).get("da_ket") is True:
            b += float(S["bonus_ended"])
        young_b = next((float(x) for h, x in S["bonus_young"] if v["age_h"] < float(h)), 0.0)
        total = min(b + young_b, float(S["bonus_cap"]))      # thưởng có trần; điểm cuối kẹp 0–100
        v["bonus"] = {"complete": b, "young": young_b, "total": total}
        v["score"] = round(max(0.0, min(100.0, v["heat"] + total)), 1)
    final.sort(key=lambda v: -v["score"])
    top = final[: int(S["report_top"])]
    for v in final[int(S["report_top"]):]:
        v["reason"] = "ngoài top báo cáo"
    vn_note = ""
    if vn and top:
        vn_note = vn_reference(cfg, top[: int(S["vn_top"])])

    # sổ
    lap("xếp hạng", len(top), "truyện vào báo cáo")
    for v in top:
        shown[v["bvid"]] = {"date": stamp, "velocity": v["velocity"], "pubdate": v["pubdate"]}
    U.save_shown(shown, now, window_s)
    U.save_rejected(remembered)
    U.save_watch(watch)

    keep_keys = ("bvid", "title", "author", "mid", "views", "favorite", "like", "coin", "minutes", "pubdate", "keywords", "key", "age_h",
                 "velocity", "age_group", "group_median", "rel_age", "rel_channel", "channel_median", "channel_n", "followers", "eng",
                 "conf", "heat", "heat_from", "score", "bonus", "gate", "reason", "vn", "pages", "subs", "prior_note")
    slim = lambda v: {k: v.get(k) for k in keep_keys if k in v} | {"link": link(v["bvid"])}  # noqa: E731
    res = {"stamp": stamp, "now": int(now), "keywords": kws, "window_days": S["window_days"], "key_mode": key_mode,
           "collect": kw_stats, "sample": len(sample), "not_hot": not_hot, "hot_x": float(S["hot_x"]),
           "keys": sorted(keys.values(), key=lambda k: ({"đạt": 0, "không đạt": 1, "thiếu dữ liệu": 2}.get(k["status"], 3), -k["median_velocity"])),
           "top": [slim(v) for v in top], "watch": [slim(v) for v in sorted(young, key=lambda x: -x["velocity"])],
           "waiting": [slim(v) for v in waiting], "rejected": [slim(v) for v in rejected],
           "llm_calls": L.CALLS["n"], "llm_by": dict(L.CALLS["by"]), "bili_requests": api.n, "youtube_units": 0,
           "notes": notes + ([api.channel_off] if api.channel_off else []) + ([vn_note] if vn_note else []),
           "use_llm": use_llm, "vn": vn, "stages": stages, "elapsed_s": round(time.time() - t0, 1)}
    if vn:
        res["youtube_units"] = sum((v.get("vn") or {}).get("units", 0) for v in top)
    d = data_dir()
    write_json(d / f"{stamp}.json", res)
    write_text(d / f"{stamp}.md", render(res))
    log(f"✔ data/discover/{stamp}.md · {len(top)} truyện · {len(rejected)} bị loại · LLM {L.CALLS['n']} lần · Bilibili {api.n} request · {res['elapsed_s']} s")
    return res


def vn_reference(cfg: Config, top: list[dict]) -> str:
    """--vn (mặc định tắt): CHỈ tham khảo, chạy sau khi đã xếp hạng, không đổi lọc/điểm/thứ tự. YouTube search VN cho top 5."""
    from .iq.yt import YT, NoKey
    yt = YT(who="discover")
    if not yt.ok:
        return "--vn: chưa có YOUTUBE_API_KEY → bỏ cột tham khảo bản Việt"
    for v in top:
        q = ((v.get("gate") or {}).get("tu_khoa_vn") or "").strip()
        if not q:
            v["vn"] = {"note": "không có cụm tra (cần LLM)"}
            continue
        try:
            before = yt.units
            s = yt.get("search", {"part": "snippet", "q": q, "type": "video", "regionCode": "VN", "relevanceLanguage": "vi", "maxResults": 5})
            ids = [it["id"]["videoId"] for it in s.get("items", []) if (it.get("id") or {}).get("videoId")]
            stats = {it["id"]: int((it.get("statistics") or {}).get("viewCount", 0) or 0) for it in yt.videos(ids, part="statistics")} if ids else {}
            first = next((it for it in s.get("items", []) if (it.get("id") or {}).get("videoId")), None)
            v["vn"] = {"query": q, "units": yt.units - before, "found": bool(first),
                       "title": (first or {}).get("snippet", {}).get("title", ""),
                       "link": f"https://youtu.be/{first['id']['videoId']}" if first else "",
                       "views": stats.get(first["id"]["videoId"], 0) if first else 0}
        except (TitiError, NoKey) as e:
            v["vn"] = {"note": str(e)[:80]}
    return ""


# ---------------- báo cáo ----------------
def _pct(x) -> str:
    return "–" if x is None else f"{round(100 * x)} %"


def _x(x) -> str:
    return "–" if x is None else f"{x:.1f}×"


def render(res: dict) -> str:
    when = datetime.fromtimestamp(res["now"]).strftime("%Y-%m-%d %H:%M")
    L = [f"# Săn truyện Bilibili — {when}", "",
         f"Từ khóa: {', '.join(res['keywords'])} · cửa sổ {res['window_days']} ngày · mẫu {res['sample']} video "
         f"(≥ 10 phút, ≥ 12 giờ tuổi) · KEY theo {res['key_mode']} · LLM {res['llm_calls']} lần gọi · Bilibili {res['bili_requests']} request · "
         f"YouTube {res['youtube_units']} đơn vị · {res['elapsed_s']} s", "",
         "> Chỉ dựa vào Bilibili. Điểm (0–100) = độ nóng tương đối (so nhóm tuổi, so kênh, tương tác co về nền; nhân độ tin cậy) + thưởng "
         "truyện hoàn chỉnh + thưởng tuổi nhỏ (thưởng có trần), kẹp về 100. Tổng view không cộng điểm.", ""]
    for n in res.get("notes") or []:
        L.append(f"> ⚠ {n}")
    if res.get("stages"):
        L += ["", "## Thời gian từng chặng", "", "| Chặng | Giây | Còn lại |", "|---|---|---|"]
        L += [f"| {x['stage']} | {x['s']} | {x['left']} {x['what']} |" for x in res["stages"]]
    L += ["", "## Thu thập", "", "| Từ khóa | Video trong cửa sổ | ≥ 10 phút | Trang đọc | Trạng thái |", "|---|---|---|---|---|"]
    for kw, s in res["collect"].items():
        L.append(f"| {kw} | {s['videos']} | {s['long']} | {s['pages']} | {s['status']} |")
    L += ["", "## Bảng KEY", "",
          "| Key (motif) | Video | Trung vị tốc độ (view/giờ) | p75 | % vượt ngưỡng | Kênh | % vượt ngưỡng từ kênh nhỏ | Một cú nổ | Trạng thái |",
          "|---|---|---|---|---|---|---|---|---|"]
    for k in res["keys"]:
        st = k["status"] + (f" — {k['why']}" if k["why"] else "")
        L.append(f"| {k['key']} | {k['videos']} | {k['median_velocity']:,} | {k['p75_velocity']:,} | {_pct(k['hot_share'])} | {k['channels']} | "
                 f"{_pct(k['small_hot_share'])} | {'CÓ' if k['one_shot'] else '–'} | {st} |")
    L += ["", f"## Bảng TRUYỆN ({len(res['top'])})", ""]
    if res["top"]:
        L += ["| # | Điểm | Tuổi (giờ) | Tốc độ (view/giờ) | So nhóm tuổi | So kênh | Tương tác | Tin cậy | Đã kết | Việt hóa | Thể loại | Key | Motif (model) | Truyện |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for i, v in enumerate(res["top"], 1):
            g = v.get("gate") or {}
            vh = g.get("viet_hoa")
            vh = f"{vh}" + (f" ({g.get('ghi_chu_viet_hoa')})" if g.get("ghi_chu_viet_hoa") else "") if vh is not None else "chưa kiểm"
            ended = {True: "đã kết", False: "chưa", None: "?"}.get(g.get("da_ket"), str(g.get("da_ket")))
            L.append(f"| {i} | **{v['score']}** | {v['age_h']:.0f} | {v['velocity']:,.0f} | {_x(v.get('rel_age'))} ({v.get('age_group')}) | "
                     f"{_x(v.get('rel_channel'))} | {_x(v.get('eng'))} | {v['conf']} | {ended} | {vh} | {g.get('the_loai', '–')} | {v['key']} | {g.get('motif') or '–'} | "
                     f"[{v['bvid']}]({v['link']}) {v['title'][:40].replace('|', '/')} |")
        L.append("")
        for i, v in enumerate(res["top"], 1):
            g = v.get("gate") or {}
            L += [f"### {i}. {v['title']}",
                  f"{v['link']} · {v['author']} · {v['minutes']:.0f} phút · {v['views']:,} view · {v['age_h']:.0f} giờ tuổi · "
                  f"từ khóa: {', '.join(v['keywords'])}"]
            if v.get("heat_from"):
                L.append(f"- Độ nóng đo theo bản nóng nhất cùng truyện: {v['heat_from']} (giữ bản này vì hoàn chỉnh hơn)")
            if g.get("tien_de"):
                L.append(f"- Tiền đề: {g['tien_de']}")
            if g.get("bang_chung_ket"):
                L.append(f"- Đoạn cuối: {g['bang_chung_ket']}")
            if v.get("vn"):
                x = v["vn"]
                L.append(f"- (tham khảo --vn, không ảnh hưởng điểm) «{x.get('query', '')}»: " +
                         (f"[{x['title'][:60]}]({x['link']}) · {x['views']:,} view" if x.get("found") else x.get("note", "không thấy")))
            L += [f"- Làm: `titi go {v['link']}`", ""]
    else:
        L += ["Không có truyện nào qua đủ cổng lần này.", ""]
    L += [f"## Danh sách theo dõi (< 12 giờ, chấm lại lần sau) — {len(res['watch'])}", ""]
    if res["watch"]:
        L += ["| BV | Tuổi (giờ) | View | Tốc độ | Key | Tiêu đề |", "|---|---|---|---|---|---|"]
        L += [f"| [{v['bvid']}]({v['link']}) | {v['age_h']:.0f} | {v['views']:,} | {v['velocity']:,.0f} | {v.get('key', '–')} | {v['title'][:50].replace('|', '/')} |"
              for v in res["watch"][:30]]
    if res.get("waiting"):
        L += ["", f"Vượt ngưỡng nhưng ngoài lượt kiểm sâu (discover.gate_top) — xét lần sau: "
              + ", ".join(f"[{v['bvid']}]({v['link']})" for v in res["waiting"])]
    L += ["", f"## Bị loại — {len(res['rejected'])} (+ {res['not_hot']} video chưa vượt ngưỡng {res.get('hot_x', 2):g}× nhóm tuổi, không liệt kê)", ""]
    groups: dict[str, list[dict]] = {}
    for v in res["rejected"]:
        groups.setdefault(reason_kind(v["reason"]), []).append(v)
    for kind, vs in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        rows = [f"- [{v['bvid']}]({v['link']}) {v['title'][:50]} — {v['reason']}" for v in vs]
        if len(rows) > 15:
            L += [f"<details><summary>{kind}: {len(vs)}</summary>", "", *rows, "", "</details>", ""]
        else:
            L += [f"**{kind}: {len(vs)}**", "", *rows, ""]
    return "\n".join(L) + "\n"


def reason_kind(r: str) -> str:
    for k in ("quá cũ", "đã dùng", "cùng truyện", "truyện cũ đăng lại", "thể loại", "chưa kết", "không xác định đã kết", "LLM: clip",
              "quá dài", "quá ngắn", "một cú nổ", "thiếu mẫu", "không đạt", "độ tin cậy thấp", "đã hiện", "chưa kiểm"):
        if k in r:
            return k
    return "khác"


# ---------------- lệnh phụ ----------------
def pick_latest(cfg: Config, now: float | None = None) -> tuple[dict, dict, str]:
    """`titi go` không link: truyện điểm cao nhất CHƯA DÙNG, gộp mọi báo cáo discover còn trong cửa sổ (`window_days`) —
    không chỉ báo cáo mới nhất (chủ kênh 27/12/2026: hạng 2–N điểm vẫn cao thì làm tiếp được; lần discover sau ẩn chúng
    qua shown.json nên chỉ đọc báo cáo mới nhất là mất). Cùng BV ở nhiều báo cáo → lấy bản ở báo cáo mới nhất.
    discover chạy nền mỗi ngày, không nằm trên đường làm video. → (truyện, báo cáo chứa nó, cảnh báo cũ — '' nếu còn mới)."""
    S = settings(cfg)
    reps = sorted(p for p in data_dir().glob("20*.json"))
    if not reps:
        raise TitiError("Chưa có báo cáo discover (data/discover/<ngày_giờ>.json) — chạy `titi discover` hoặc discover_daily.bat")
    t = now or time.time()
    win = float(S["window_days"]) * 86400
    loaded = [read_json(p) for p in reps]
    pool = [r for r in loaded[:-1] if t - float(r.get("now") or 0) <= win] + [loaded[-1]]   # báo cáo mới nhất luôn có
    U.preload_stories(cfg.stories)
    used = U.used_bvids(U.load_used())
    best: dict[str, tuple[dict, dict]] = {}
    for r in pool:                                  # cũ → mới: bản ở báo cáo mới hơn ghi đè
        for v in r.get("top") or []:
            if v["bvid"] not in used:
                best[v["bvid"]] = (v, r)
    if not best:
        raise TitiError(f"Các báo cáo discover trong {S['window_days']} ngày: mọi truyện trong top đã dùng — chờ lần discover kế tiếp hoặc đưa link")
    v, rep = max(best.values(), key=lambda x: (float(x[0].get("score") or 0), float(x[1].get("now") or 0)))
    age_h = (t - float(loaded[-1].get("now") or 0)) / 3600
    warn = (f"báo cáo {reps[-1].name} đã {age_h:.0f} giờ (> {S['report_stale_hours']} giờ) — discover nền có thể không chạy"
            if age_h > float(S["report_stale_hours"]) else "")
    return v, rep, warn


def list_used() -> list[dict]:
    d = U.load_used()
    return [{"key": k, **{x: e.get(x) for x in ("story", "date", "bvids", "title", "source")},
             "fingerprint": "phụ đề" if e.get("simhash") else "chỉ bvid/tiêu đề", "sig": bool(e.get("sig"))}
            for k, e in d["stories"].items()]


def print_used() -> None:
    rows = list_used()
    if not rows:
        print("Sổ đã dùng trống (data/discover/used.json).")
    for r in rows:
        print(f"  {r['date']}  {r['key']:<28} {', '.join(r['bvids']) or '–'}  {str(r.get('title') or '')[:40]}  [{r['fingerprint']}{', chữ ký' if r['sig'] else ''}]")


def do_unuse(bv: str) -> str:
    e = U.unuse(bv)
    return f"đã gỡ truyện {e['key']} ({', '.join(e.get('bvids', []))}) khỏi sổ đã dùng" if e else f"{bv} không có trong sổ đã dùng"


def print_summary(res: dict) -> None:
    for i, v in enumerate(res["top"], 1):
        g = v.get("gate") or {}
        print(f"  {i:>2}. {v['score']:>5}  {v['age_h']:>3.0f}h  {_x(v.get('rel_age')):>6}  {str(g.get('da_ket')):<9} {v['bvid']}  {v['title'][:50]}")

