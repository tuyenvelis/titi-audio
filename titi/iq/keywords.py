"""Nghiên cứu từ khóa — `titi iq keywords "<từ khóa gốc>"`.

1. Gợi ý tìm kiếm YouTube (suggestqueries.google.com, client=youtube; miễn phí, không tốn hạn mức): từ khóa gốc + chữ cái
   tiếng Việt + tiền tố/hậu tố hay gặp, độ sâu 2, cả bản có dấu và không dấu. Cache 7 ngày (data/iq/cache/suggest.json).
2. Google Trends VN 90 ngày (pytrends, TÙY CHỌN — chưa cài thì bỏ qua).
3. Cạnh tranh (YouTube Data API, cần YOUTUBE_API_KEY): top 20 search VN → trung vị view, view/ngày, tuổi video,
   tỉ lệ kênh nhỏ (< 50 nghìn đăng ký), số tiêu đề chứa đúng cụm từ. Mỗi cụm = 100 + 2 đơn vị; trần theo ngày.

Điểm 0–100 = nhu cầu (ƯỚC LƯỢNG từ thứ hạng/độ phủ gợi ý, không phải lượng tìm kiếm thật) so với cạnh tranh.
"""
from __future__ import annotations

import html
import json
import math
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

from ..config import Config
from ..util import TitiError, log, read_json, write_json
from .common import cache_dir, contains_phrase, fold, iq_dir, median, parse_time, quota_day, settings
from .yt import YT, NoKey, QuotaBudget

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) titi-iq"


# ---------------- gợi ý tìm kiếm ----------------
def parse_suggest(body: str, client: str) -> list[str]:
    """client=youtube trả JSONP `window.google.ac.h([...])`; client=firefox trả JSON `[q, [gợi ý…]]`."""
    body = body.strip()
    if client == "youtube" or not body.startswith("["):
        a, b = body.find("("), body.rfind(")")
        if a < 0 or b < 0:
            raise ValueError("không phải JSONP")
        data = json.loads(body[a + 1 : b])
        return [x[0] if isinstance(x, list) else str(x) for x in data[1]]
    data = json.loads(body)
    return [str(x) for x in data[1]]


class Suggest:
    def __init__(self, S: dict, offline: bool = False):
        self.S = S
        self.path = cache_dir() / "suggest.json"
        self.cache = read_json(self.path, default={}) or {}
        self.ttl = float(S["suggest_cache_days"]) * 86400
        self.requests = 0
        self.hits = 0
        self.errors = 0
        self.offline = offline
        self._last = 0.0
        now = time.time()
        self.cache = {k: v for k, v in self.cache.items() if now - v.get("t", 0) < self.ttl}

    def save(self) -> None:
        write_json(self.path, self.cache)

    def _fetch(self, q: str, client: str) -> list[str]:
        params = {"client": client, "ds": "yt", "hl": "vi", "gl": "VN", "q": q}
        if client == "youtube":
            params["oe"] = "utf-8"
        url = self.S["suggest_url"] + "?" + urllib.parse.urlencode(params)
        wait = float(self.S["suggest_delay_s"]) - (time.time() - self._last)
        if wait > 0:
            time.sleep(wait)
        self._last = time.time()
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "vi-VN,vi;q=0.9"})
        with urllib.request.urlopen(req, timeout=15) as r:
            cs = r.headers.get_content_charset() or "utf-8"
            body = r.read().decode(cs, "replace")
        self.requests += 1
        return parse_suggest(body, client)

    def get(self, q: str) -> list[str]:
        key = fold(q) + "|" + q
        if key in self.cache:
            self.hits += 1
            return self.cache[key]["s"]
        if self.offline:
            return []
        first = self.S["suggest_client"]
        out: list[str] | None = None
        for client in (first, "firefox" if first == "youtube" else "youtube"):
            for attempt in range(2):
                try:
                    out = self._fetch(q, client)
                    break
                except urllib.error.HTTPError as e:
                    if e.code in (429, 503):
                        time.sleep(5 * (attempt + 1))
                        continue
                    break
                except (urllib.error.URLError, ValueError, TimeoutError, json.JSONDecodeError):
                    break
            if out is not None:
                break
        if out is None:
            self.errors += 1
            return []
        self.cache[key] = {"t": time.time(), "s": out}
        if self.requests % 20 == 0:
            self.save()
        return out


def expand_queries(seed: str, S: dict) -> list[tuple[str, int]]:
    """Tầng 1: gốc, gốc + chữ cái, tiền tố + gốc, gốc + hậu tố — cả có dấu và không dấu. (truy vấn, tầng)."""
    out: list[tuple[str, int]] = []
    variants = [(seed.strip(), S["alphabet_vi"].split())]
    if fold(seed) != seed.strip().lower():
        variants.append((fold(seed), S["alphabet_ascii"].split()))
    for v, letters in variants:
        is_fold = v == fold(v)
        out.append((v, 1))
        out += [(f"{v} {c}", 1) for c in letters]
        out += [(f"{fold(p) if is_fold else p} {v}", 1) for p in S.get("prefixes") or []]
        out += [(f"{v} {fold(x) if is_fold else x}", 1) for x in S.get("suffixes") or []]
    return list(dict.fromkeys(out))


def tally(results: list[tuple[str, int, list[str]]]) -> dict:
    """(truy vấn, tầng, danh sách gợi ý) → {cụm bỏ dấu: {phrase, rank_score, hits, best_rank}}. Tầng 2 nặng 0,5."""
    agg: dict[str, dict] = {}
    for q, level, sugg in results:
        w = 1.0 if level == 1 else 0.5
        for rank, s in enumerate(sugg):
            k = fold(s)
            if not k:
                continue
            a = agg.setdefault(k, {"phrase": s, "rank_score": 0.0, "hits": 0, "best_rank": rank, "queries": set()})
            if a["phrase"] == fold(a["phrase"]) and s != fold(s):
                a["phrase"] = s   # ưu tiên dạng có dấu để hiển thị / làm tag
            if q not in a["queries"]:
                a["queries"].add(q)
                a["hits"] += 1
                a["rank_score"] += w / (1 + rank)
            a["best_rank"] = min(a["best_rank"], rank)
    for a in agg.values():
        a.pop("queries", None)
        a["rank_score"] = round(a["rank_score"], 3)
    return agg


def phrase_demand(rank_score: float, hits: int, S: dict) -> float:
    """Nhu cầu ƯỚC LƯỢNG 0–1 của một cụm: thứ hạng gợi ý (gợi ý càng cao, càng nhiều truy vấn trả về) + độ phủ."""
    r = min(1.0, rank_score / float(S["rank_good"]))
    h = min(1.0, hits / float(S["hits_good"]))
    return round(0.6 * r + 0.4 * h, 3)


def seed_demand(breadth: int, answered: int, asked: int, S: dict) -> float:
    """Nhu cầu ƯỚC LƯỢNG của từ khóa gốc: số gợi ý khác nhau quanh nó + tỉ lệ truy vấn mở rộng có gợi ý."""
    b = min(1.0, breadth / float(S["seed_breadth_good"]))
    a = answered / asked if asked else 0.0
    return round(0.6 * b + 0.4 * a, 3)


# ---------------- Google Trends (tùy chọn) ----------------
def trends(seed: str, S: dict) -> dict:
    if not S.get("trends"):
        return {"ok": False, "note": "tắt (iq.trends: false)"}
    try:
        from pytrends.request import TrendReq  # type: ignore
    except ImportError:
        return {"ok": False, "note": "chưa cài pytrends (tùy chọn) — bỏ qua"}
    try:
        tr = TrendReq(hl="vi-VN", tz=-420, timeout=(10, 25))
        tr.build_payload([seed], timeframe="today 3-m", geo="VN")
        df = tr.interest_over_time()
        if df is None or df.empty or seed not in df:
            return {"ok": False, "note": "Trends không có dữ liệu cho cụm này"}
        s = [int(x) for x in df[seed].tolist()]
        k = max(1, len(s) // 3)
        first, last = sum(s[:k]) / k, sum(s[-k:]) / k
        direction = "tăng" if last > first * 1.2 else "giảm" if last < first * 0.8 else "đều"
        return {"ok": True, "mean": round(sum(s) / len(s), 1), "last30": round(last, 1), "first30": round(first, 1), "direction": direction}
    except Exception as e:  # noqa: BLE001 — thư viện không chính thức, hay lỗi 429
        return {"ok": False, "note": f"Trends lỗi: {str(e)[:80]}"}


# ---------------- cạnh tranh ----------------
def competition_metrics(phrase: str, items: list[dict], subs: dict[str, int | None], S: dict, now: datetime | None = None) -> dict:
    """items: videos.list (snippet, statistics) theo thứ tự kết quả search; subs: channelId → số đăng ký (None = ẩn)."""
    now = now or datetime.now(timezone.utc)
    n = len(items)
    views, vpd, ages, exact, small, fresh = [], [], [], 0, 0, 0
    for v in items:
        vc = int((v.get("statistics") or {}).get("viewCount", 0) or 0)
        pub = parse_time(v["snippet"]["publishedAt"])
        age = max(1.0, (now - pub).total_seconds() / 86400)
        views.append(vc)
        vpd.append(vc / age)
        ages.append(age)
        if contains_phrase(v["snippet"].get("title", ""), phrase):
            exact += 1
        s = subs.get(v["snippet"].get("channelId", ""))
        if s is not None and s < int(S["small_channel_subs"]):
            small += 1
        if age <= float(S["fresh_days"]):
            fresh += 1
    if not n:
        return {"videos": 0, "competition": 0.0, "demand_api": 0.0}
    exact_r, small_r, fresh_r = exact / n, small / n, fresh / n
    comp = 0.35 * exact_r + 0.35 * (1 - small_r) + 0.30 * fresh_r
    if n < int(S["yt_results"]) // 2:
        comp *= n / max(1, int(S["yt_results"]))   # ít video → ít người làm
    mvpd = median(vpd)
    demand_api = min(1.0, math.log10(mvpd + 1) / math.log10(float(S["vpd_good"]) + 1))
    return {"videos": n, "median_views": int(median(views)), "median_views_per_day": round(mvpd, 1),
            "median_age_days": round(median(ages), 1), "small_channel_ratio": round(small_r, 2),
            "exact_title": exact, "fresh_ratio": round(fresh_r, 2), "competition": round(comp, 3), "demand_api": round(demand_api, 3)}


def label(demand: float, competition: float | None, S: dict) -> str:
    if competition is None:
        return "chưa đo cạnh tranh"
    if competition >= float(S["saturated_competition"]):
        return "bão hòa"
    if demand >= float(S["open_demand"]) and competition <= float(S["open_competition"]):
        return "còn đất"
    return "đông"


def kw_score(demand: float, competition: float | None, S: dict) -> float:
    """Điểm 0–100. Chưa đo cạnh tranh → coi cạnh tranh trung bình (0,5)."""
    c = 0.5 if competition is None else competition
    w = float(S["w_demand"])
    return round(100 * (w * demand + (1 - w) * (1 - c)), 1)


def measure_competition(yt: YT, phrase: str, S: dict) -> dict:
    s = yt.get("search", {"part": "snippet", "q": phrase, "type": "video", "regionCode": "VN", "relevanceLanguage": "vi",
                          "maxResults": int(S["yt_results"])})
    ids = [it["id"]["videoId"] for it in s.get("items", []) if (it.get("id") or {}).get("videoId")]
    vids = yt.videos(ids, part="snippet,statistics") if ids else []
    order = {i: k for k, i in enumerate(ids)}
    vids.sort(key=lambda v: order.get(v["id"], 99))
    chans = sorted({v["snippet"]["channelId"] for v in vids})
    subs: dict[str, int | None] = {}
    for c in yt.channels(chans, part="statistics") if chans else []:
        st = c.get("statistics") or {}
        subs[c["id"]] = None if st.get("hiddenSubscriberCount") else int(st.get("subscriberCount", 0) or 0)
    m = competition_metrics(phrase, vids, subs, S)
    m["top_titles"] = [v["snippet"]["title"] for v in vids[:5]]
    # kết quả search giữ lại theo channelId — `titi iq rivals` dùng để tự phát hiện đối thủ (không tốn thêm search)
    m["items"] = [{"id": v["id"], "ch": v["snippet"]["channelId"], "cht": v["snippet"].get("channelTitle", ""),
                   "title": html.unescape(v["snippet"].get("title", "")), "views": int((v.get("statistics") or {}).get("viewCount", 0) or 0),
                   "published": v["snippet"].get("publishedAt", ""), "subs": subs.get(v["snippet"]["channelId"])} for v in vids]
    m["measured"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return m


# ---------------- chạy ----------------
def research(cfg: Config, seed: str, *, S: dict | None = None, sugg: Suggest | None = None, yt: YT | None = None,
             comp_cache: dict | None = None, comp_left: list[int] | None = None) -> dict:
    S = S or settings(cfg)
    sugg = sugg or Suggest(S)
    t0 = time.time()
    qs = expand_queries(seed, S)
    results: list[tuple[str, int, list[str]]] = []
    for q, lvl in qs:
        results.append((q, lvl, sugg.get(q)))
    agg = tally(results)
    seed_k = fold(seed)
    lvl1_top = sorted((a for k, a in agg.items() if k != seed_k), key=lambda a: -a["rank_score"])[: int(S["depth2_top"])]
    for a in lvl1_top:
        results.append((a["phrase"], 2, sugg.get(a["phrase"])))
    agg = tally(results)
    sugg.save()
    answered = sum(1 for _, _, s in results if s)
    rows = []
    for k, a in agg.items():
        if k == seed_k:
            continue
        d = phrase_demand(a["rank_score"], a["hits"], S)
        rows.append({"phrase": a["phrase"], "fold": k, "demand": d, "rank_score": a["rank_score"], "hits": a["hits"],
                     "best_rank": a["best_rank"], "competition": None})
    rows.sort(key=lambda r: (-r["demand"], r["best_rank"]))
    sd = seed_demand(len(agg), answered, len(results), S)
    tr = trends(seed, S)
    if tr.get("ok"):
        sd = round(0.85 * sd + 0.15 * min(1.0, tr["mean"] / 50.0), 3)
    head = {"phrase": seed.strip(), "fold": seed_k, "demand": sd, "rank_score": None, "hits": None, "best_rank": None, "competition": None}

    # cạnh tranh: gốc + vài cụm gợi ý hạng cao nhất, trong trần hạn mức
    comp_note = ""
    comp_cache = comp_cache if comp_cache is not None else {}
    targets = [head] + rows[: max(0, int(S["competition_per_seed"]) - 1)]
    for r in targets:
        c = comp_cache.get(r["fold"])
        if c is None:
            if yt is None or not yt.ok:
                comp_note = "chưa có YOUTUBE_API_KEY → chưa đo cạnh tranh (điểm chỉ dựa trên nhu cầu ước lượng)"
                break
            if comp_left is not None and comp_left[0] <= 0:
                comp_note = f"đã chạm trần iq.max_competition_per_day ({S['max_competition_per_day']} cụm/ngày)"
                break
            try:
                c = measure_competition(yt, r["phrase"], S)
            except (QuotaBudget, NoKey) as e:
                comp_note = str(e)
                break
            except TitiError as e:
                comp_note = str(e)
                break
            comp_cache[r["fold"]] = c
            if comp_left is not None:
                comp_left[0] -= 1
        r["competition"] = c
    for r in [head] + rows:
        c = r.get("competition")
        comp = c["competition"] if c else None
        d = r["demand"]
        if c:
            d = round(0.6 * d + 0.4 * c["demand_api"], 3)
            r["demand"] = d
        r["score"] = kw_score(d, comp, S)
        r["label"] = label(d, comp, S)
    rows.sort(key=lambda r: -r["score"])
    return {"seed": seed.strip(), "seed_row": head, "suggestions": rows, "breadth": len(agg), "queries": len(results),
            "answered": answered, "trends": tr, "competition_note": comp_note, "elapsed_s": round(time.time() - t0, 1)}


def run(cfg: Config, seeds: list[str], *, offline: bool = False) -> dict:
    S = settings(cfg)
    sugg = Suggest(S, offline=offline)
    yt = YT(budget=int(S["daily_quota_budget"]))
    cpath = cache_dir() / "competition.json"
    comp_all = read_json(cpath, default={}) or {}
    ttl = float(S["suggest_cache_days"]) * 86400
    now = time.time()
    comp_cache = {k: v for k, v in comp_all.items()
                  if now - datetime.fromisoformat(v.get("measured", "1970-01-01T00:00:00+00:00")).timestamp() < ttl}
    done_today = (read_json(iq_dir() / "competition_log.json", default={}) or {}).get(quota_day(), 0)
    left = [max(0, int(S["max_competition_per_day"]) - int(done_today))]
    before = left[0]
    out = []
    for seed in seeds:
        log(f"iq keywords · «{seed}» …")
        r = research(cfg, seed, S=S, sugg=sugg, yt=yt, comp_cache=comp_cache, comp_left=left)
        log(f"  {r['breadth']} gợi ý khác nhau · {r['queries']} truy vấn · nhu cầu ước lượng {r['seed_row']['demand']}"
            + (f" · {r['competition_note']}" if r["competition_note"] else ""))
        out.append(r)
    write_json(cpath, comp_cache)
    if before != left[0]:
        logd = read_json(iq_dir() / "competition_log.json", default={}) or {}
        logd[quota_day()] = int(logd.get(quota_day(), 0)) + (before - left[0])
        write_json(iq_dir() / "competition_log.json", logd)
    sugg.save()
    store_update(out, S)
    return {"seeds": out, "suggest_requests": sugg.requests, "suggest_cached": sugg.hits, "suggest_errors": sugg.errors,
            "yt_units": yt.units, "has_key": yt.ok}


# ---------------- kho từ khóa (seo dùng) ----------------
def store_path():
    return iq_dir() / "keywords.json"


def store_update(results: list[dict], S: dict) -> None:
    st = read_json(store_path(), default={}) or {}
    today = datetime.now().date().isoformat()
    keep = int(S["report_suggestions"]) * 3
    for r in results:
        for row in [r["seed_row"]] + r["suggestions"][:keep]:
            c = row.get("competition") or {}
            st[row["fold"]] = {"phrase": row["phrase"], "seed": r["seed"], "demand": row["demand"], "score": row["score"],
                               "label": row["label"], "competition": c.get("competition"), "updated": today}
    write_json(store_path(), st)


def store_load() -> dict:
    return read_json(store_path(), default={}) or {}


def render_md(res: dict, S: dict) -> list[str]:
    L = ["## Từ khóa", "",
         "> Nhu cầu là **ước lượng** từ thứ hạng / độ phủ gợi ý tìm kiếm YouTube (và Google Trends nếu có), "
         "**không phải lượng tìm kiếm thật**.", "",
         f"Gợi ý: {res.get('suggest_requests', 0)} request mới · {res.get('suggest_cached', 0)} lấy từ cache · lỗi {res.get('suggest_errors', 0)} · "
         f"YouTube API {res.get('yt_units', 0)} đơn vị", ""]
    for r in res.get("seeds", []):
        h = r["seed_row"]
        c = h.get("competition") or {}
        tr = r.get("trends") or {}
        L += [f"### «{r['seed']}» — điểm {h['score']} · {h['label']}", "",
              f"- Nhu cầu ước lượng {h['demand']} · {r['breadth']} gợi ý khác nhau · {r['answered']}/{r['queries']} truy vấn có gợi ý",
              f"- Google Trends VN 90 ngày: " + (f"trung bình {tr['mean']}/100, xu hướng {tr['direction']}" if tr.get("ok") else tr.get("note", "—"))]
        if c:
            L.append(f"- Cạnh tranh {c['competition']}: trung vị {c['median_views']:,} view · {c['median_views_per_day']:,} view/ngày · tuổi "
                     f"{c['median_age_days']} ngày · kênh nhỏ {round(100 * c['small_channel_ratio'])} % · {c['exact_title']}/{c['videos']} tiêu đề chứa đúng cụm")
        if r.get("competition_note"):
            L.append(f"- ⚠ {r['competition_note']}")
        L += ["", "| # | Cụm gợi ý | Điểm | Nhãn | Nhu cầu (ước lượng) | Hạng tốt nhất | Số truy vấn trả về | Cạnh tranh |", "|---|---|---|---|---|---|---|---|"]
        for i, x in enumerate(r["suggestions"][: int(S["report_suggestions"])], 1):
            cc = x.get("competition") or {}
            L.append(f"| {i} | {x['phrase']} | {x['score']} | {x['label']} | {x['demand']} | {x['best_rank'] + 1} | {x['hits']} | "
                     f"{cc.get('competition', '–')} |")
        L.append("")
    return L
