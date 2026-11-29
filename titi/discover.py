"""Tự săn truyện: tìm trên Bilibili → lọc → chấm điểm → LLM tóm motif + từ khóa Việt → đo thị trường YouTube VN → báo cáo.

    titi discover [--keywords 豪门,婆媳] [--auto N] [--no-yt] [--no-llm]

Nguồn: (a) tìm kiếm theo discover.keywords (thời lượng ≥ min_minutes, sắp theo lượt xem và theo ngày đăng);
(b) video mới của kênh trong data/discover/sources.json (kênh có video đạt WIN được tự thêm);
(c) bảng xếp hạng phân mục (discover.ranking_rids), chỉ giữ video có từ khóa trong tiêu đề.
Lọc: BV đã có trong data/scout_log.json / registry / stories; motif trùng 10 truyện gần nhất.
Kết quả: data/discover/YYYY-MM-DD.{md,json}; cache trong ngày: data/discover/cache/YYYY-MM-DD.json.
"""
from __future__ import annotations

import json
import math
import re
import statistics
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

from .config import Config
from .util import ROOT, TitiError, env_value, log, read_json, write_json, write_text


# ---------------- cấu hình / đường dẫn ----------------
def settings(cfg: Config) -> dict:
    d = {
        "keywords": ["豪门", "总裁", "霸总", "婆媳", "家族恩怨", "赘婿", "真假千金", "逆袭", "重生", "闪婚", "有声小说", "情感故事"],
        "min_minutes": 15, "search_pages": 1, "orders": ["click", "pubdate"], "max_age_days": 365,
        "pre_top": 40, "llm_top": 20, "report_top": 10, "channel_videos": 10, "ranking_rids": [0],
        "min_motif_overlap": 2, "w_bilibili": 0.6, "w_vn": 0.4, "yt_max_queries": 30, "yt_results": 20,
        "vn_demand_good": 200000, "vn_open_demand": 0.6, "vn_open_competition": 0.5, "vn_saturated_competition": 0.75,
    }
    d.update(cfg.pipeline.get("discover") or {})
    return d


def data_dir(cfg: Config) -> Path:
    return ROOT / "data" / "discover"


# ---------------- ứng viên ----------------
@dataclass
class Cand:
    bvid: str
    title: str
    author: str = ""
    mid: int = 0
    play: int = 0
    minutes: float = 0.0
    pubdate: int = 0
    desc: str = ""
    sources: list[str] = field(default_factory=list)
    score: dict | None = None
    llm: dict | None = None
    vn: dict | None = None
    total: float | None = None
    note: str = ""
    iq: dict | None = None   # motif đối thủ VN đang thắng (titi iq rivals → data/iq/hot_motifs.json)

    @property
    def link(self) -> str:
        return f"https://www.bilibili.com/video/{self.bvid}"


def parse_minutes(d) -> float:
    """'41:37' / '1:02:03' / 2497 (giây) → phút."""
    if isinstance(d, (int, float)):
        return float(d) / 60
    parts = [int(x) for x in str(d).split(":") if x.strip().isdigit()]
    sec = 0
    for p in parts:
        sec = sec * 60 + p
    return sec / 60


def clean_title(t: str) -> str:
    return re.sub(r"<[^>]+>", "", t or "").replace("&quot;", '"').replace("&#x27;", "'").replace("&amp;", "&").strip()


def merge(cands: list[Cand]) -> list[Cand]:
    """Gộp ứng viên trùng BV (giữ nguồn của cả hai)."""
    by: dict[str, Cand] = {}
    for c in cands:
        if c.bvid in by:
            o = by[c.bvid]
            o.sources = list(dict.fromkeys(o.sources + c.sources))
            o.play = max(o.play, c.play)
        else:
            by[c.bvid] = c
    return list(by.values())


def known_bvids(cfg: Config) -> set[str]:
    """BV đã chấm (scout_log), đã làm (registry source_bvid, stories/*/state.json → source.ref)."""
    s = set((read_json(ROOT / "data" / "scout_log.json", default={}) or {}).keys())
    reg = read_json(cfg.path("registry"), default={"items": {}}) or {"items": {}}
    for v in reg.get("items", {}).values():
        if v.get("source_bvid"):
            s.add(v["source_bvid"])
    if cfg.stories.exists():
        for f in cfg.stories.glob("*/state.json"):
            ref = ((read_json(f, default={}) or {}).get("source") or {}).get("ref", "")
            m = re.search(r"BV[0-9A-Za-z]{10}", ref)
            if m:
                s.add(m.group(0))
    return s


def prefilter(cands: list[Cand], S: dict, known: set[str], now: float | None = None) -> tuple[list[Cand], dict]:
    """Bỏ BV đã biết, quá ngắn, quá cũ; xếp sơ bộ theo lượt xem/ngày để chỉ chấm điểm đầy đủ top pre_top."""
    now = now or time.time()
    why = {"known": 0, "short": 0, "old": 0}
    keep = []
    for c in cands:
        if c.bvid in known:
            why["known"] += 1
        elif c.minutes < S["min_minutes"]:
            why["short"] += 1
        elif c.pubdate and (now - c.pubdate) / 86400 > S["max_age_days"]:
            why["old"] += 1
        else:
            keep.append(c)
    keep.sort(key=lambda c: -(c.play / max(1.0, (now - c.pubdate) / 86400 if c.pubdate else 30)))
    return keep[: int(S["pre_top"])], why


def motif_dup(motifs: list[str], recent: list[str], min_overlap: int) -> list[str]:
    norm = lambda x: re.sub(r"[\s_-]+", "_", str(x).strip().lower())  # noqa: E731
    return sorted({norm(m) for m in motifs} & {norm(r) for r in recent}) if len({norm(m) for m in motifs} & {norm(r) for r in recent}) >= min_overlap else []


# ---------------- thị trường YouTube VN ----------------
def vn_market(views: list[int], channels: list[str], S: dict) -> dict:
    """20 video đầu của 1 từ khóa (regionCode=VN) → nhu cầu (trung vị view), cạnh tranh (tỉ lệ kênh khác nhau) → nhãn + điểm."""
    n = len(views)
    med = float(statistics.median(views)) if views else 0.0
    demand = max(0.0, min(1.0, math.log10(max(med, 1)) / math.log10(S["vn_demand_good"])))
    competition = (len(set(channels)) / max(n, 1)) if n else 0.0
    if n < S["yt_results"] // 2:
        competition *= n / max(1, S["yt_results"])   # ít video → ít người làm
    if demand >= S["vn_open_demand"] and competition <= S["vn_open_competition"]:
        label = "còn đất"
    elif competition >= S["vn_saturated_competition"] and demand < S["vn_open_demand"]:
        label = "bão hòa"
    else:
        label = "đông"
    score = round(100 * (0.6 * demand + 0.4 * (1 - competition)), 1)
    return {"videos": n, "channels": len(set(channels)), "median_views": int(med), "demand": round(demand, 2),
            "competition": round(competition, 2), "label": label, "score": score}


def combine_vn(markets: list[dict]) -> dict | None:
    if not markets:
        return None
    sc = round(sum(m["score"] for m in markets) / len(markets), 1)
    labels = [m["label"] for m in markets]
    label = "còn đất" if "còn đất" in labels else "bão hòa" if labels.count("bão hòa") > len(labels) / 2 else "đông"
    return {"score": sc, "label": label, "by_keyword": markets}


def iq_hot(llm: dict | None, hot: list[dict], bonus: float) -> dict | None:
    """Motif/từ khóa Việt của truyện trùng cụm đang thắng ở kênh đối thủ VN (n-gram bỏ dấu) → cộng điểm + nhãn."""
    if not llm or not hot:
        return None
    from .iq.common import contains_phrase
    terms = [str(m).replace("_", " ") for m in llm.get("motif_tags") or []] + list(llm.get("keywords_vi") or [])
    terms = [t for t in terms if len(t.split()) >= 2]
    hit = [h["display"] for h in hot if any(contains_phrase(t, h["ngram"]) or contains_phrase(h["ngram"], t) for t in terms)]
    if not hit:
        return None
    return {"bonus": bonus, "motifs": list(dict.fromkeys(hit))[:4]}


def load_hot_motifs(cfg: Config) -> tuple[list[dict], float]:
    from .iq.common import iq_dir, settings as iq_settings
    d = read_json(iq_dir() / "hot_motifs.json", default={}) or {}
    return list(d.get("motifs") or []), float(iq_settings(cfg)["discover_bonus"])


def total_score(bili: float, vn: float | None, S: dict) -> float:
    if vn is None:
        return round(bili, 1)
    return round(S["w_bilibili"] * bili + S["w_vn"] * vn, 1)


class YouTube:
    """YouTube Data API v3 bằng YOUTUBE_API_KEY (.env) — cùng cách gọi với tools/yt (search.list 100 đơn vị/lần)."""

    def __init__(self, cache: dict):
        self.key = env_value("YOUTUBE_API_KEY")
        self.cache = cache.setdefault("yt", {})
        self.used = 0
        self.units = 0   # đơn vị hạn mức (search 100, list 1) — ghi vào sổ data/iq/quota.json

    def get(self, resource: str, params: dict) -> dict:
        q = urllib.parse.urlencode({**params, "key": self.key})
        self.units += 100 if resource == "search" else 1
        try:
            with urllib.request.urlopen(f"https://www.googleapis.com/youtube/v3/{resource}?{q}", timeout=30) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:  # type: ignore[attr-defined]
            body = e.read().decode("utf-8", "replace")
            if "quotaExceeded" in body:
                raise TitiError("Hết hạn mức YouTube Data API hôm nay (10.000 đơn vị) — chạy lại ngày mai hoặc giảm discover.yt_max_queries") from None
            raise TitiError(f"YouTube API lỗi {e.code}: {body[:200]}") from None

    def market(self, keyword: str, S: dict) -> dict:
        if keyword in self.cache:
            return self.cache[keyword]
        if self.used >= S["yt_max_queries"]:
            raise TitiError("đã chạm discover.yt_max_queries")
        s = self.get("search", {"part": "snippet", "q": keyword, "type": "video", "regionCode": "VN", "relevanceLanguage": "vi",
                                "maxResults": S["yt_results"]})
        self.used += 1
        ids = [it["id"]["videoId"] for it in s.get("items", []) if it.get("id", {}).get("videoId")]
        chans = [it["snippet"]["channelId"] for it in s.get("items", []) if it.get("id", {}).get("videoId")]
        views = []
        by_id: dict[str, int] = {}
        if ids:
            v = self.get("videos", {"part": "statistics", "id": ",".join(ids)})
            views = [int(it["statistics"].get("viewCount", 0)) for it in v.get("items", [])]
            by_id = {it["id"]: int(it["statistics"].get("viewCount", 0)) for it in v.get("items", [])}
        m = vn_market(views, chans, S) | {"keyword": keyword}
        # video + channelId của top kết quả: `titi iq rivals` lấy kênh có video vượt trội (≥ 2× trung vị) làm ứng viên đối thủ
        m["top"] = [{"id": it["id"]["videoId"], "ch": it["snippet"]["channelId"], "cht": it["snippet"].get("channelTitle", ""),
                     "title": it["snippet"].get("title", ""), "views": by_id.get(it["id"]["videoId"], 0)}
                    for it in s.get("items", []) if it.get("id", {}).get("videoId")]
        self.cache[keyword] = m
        return m


# ---------------- Bilibili ----------------
def search(cli, kw: str, order: str, page: int = 1) -> list[Cand]:
    d = cli.get("https://api.bilibili.com/x/web-interface/wbi/search/type",
                {"search_type": "video", "keyword": kw, "order": order, "page": page}, wbi=True)
    out = []
    for r in (d.get("data") or {}).get("result") or []:
        if not r.get("bvid"):
            continue
        out.append(Cand(r["bvid"], clean_title(r.get("title", "")), r.get("author", ""), int(r.get("mid") or 0),
                        int(r.get("play") or 0) if str(r.get("play", "")).isdigit() else 0, parse_minutes(r.get("duration", 0)),
                        int(r.get("pubdate") or 0), clean_title(r.get("description", "")), [f"tìm:{kw}/{order}"]))
    return out


def channel_videos(cli, mid: int, n: int) -> list[Cand]:
    d = cli.get("https://api.bilibili.com/x/space/wbi/arc/search", {"mid": mid, "ps": n, "pn": 1, "order": "pubdate"}, wbi=True)
    out = []
    for r in ((d.get("data") or {}).get("list") or {}).get("vlist") or []:
        out.append(Cand(r["bvid"], clean_title(r.get("title", "")), r.get("author", ""), mid, int(r.get("play") or 0) if isinstance(r.get("play"), int) else 0,
                        parse_minutes(r.get("length", 0)), int(r.get("created") or 0), clean_title(r.get("description", "")), [f"kênh:{mid}"]))
    return out


def ranking(cli, rid: int, keywords: list[str]) -> list[Cand]:
    d = cli.get("https://api.bilibili.com/x/web-interface/ranking/v2", {"rid": rid, "type": "all"}, wbi=True)
    out = []
    for r in (d.get("data") or {}).get("list") or []:
        t = r.get("title", "")
        if any(k in t for k in keywords):
            out.append(Cand(r["bvid"], t, (r.get("owner") or {}).get("name", ""), int((r.get("owner") or {}).get("mid") or 0),
                            int((r.get("stat") or {}).get("view") or 0), parse_minutes(r.get("duration", 0)), int(r.get("pubdate") or 0),
                            r.get("desc", ""), [f"xếp hạng:{rid}"]))
    return out


def load_sources(cfg: Config) -> list[dict]:
    return read_json(data_dir(cfg) / "sources.json", default=[]) or []


def add_source(cfg: Config, mid: int, name: str, reason: str) -> bool:
    src = load_sources(cfg)
    if not mid or any(int(x.get("mid", 0)) == int(mid) for x in src):
        return False
    src.append({"mid": int(mid), "name": name, "added": date.today().isoformat(), "reason": reason})
    write_json(data_dir(cfg) / "sources.json", src)
    return True


# ---------------- LLM ----------------
def llm_motifs(cfg: Config, cands: list[Cand], cli) -> None:
    """Một lần gọi LLM cho cả lô: tiêu đề + mô tả + ~40 dòng phụ đề đầu → motif_tags, tóm tắt, 3 từ khóa tiếng Việt."""
    from . import bilibili as B
    from . import llm
    items = []
    for c in cands:
        head = ""
        try:
            v = B.fetch_info(cli, {"bvid": c.bvid}, with_channel=False)
            sub = B.fetch_subtitles(cfg, cli, v, pages=[v.pages[0]["page"]]) if v.pages else {"by_page": {}}
            head = "\n".join(next(iter(sub["by_page"].values()), "").splitlines()[:40])
        except TitiError as e:
            log(f"  ⚠ {c.bvid}: không lấy được phụ đề ({str(e)[:80]})")
        items.append({"bvid": c.bvid, "title": c.title, "desc": c.desc[:300], "subtitle_head": head[:1500]})
    prompt = (ROOT / "prompts" / "discover_motif.md").read_text(encoding="utf-8").replace("{{ITEMS_JSON}}", json.dumps(items, ensure_ascii=False))
    res = llm.complete_json(cfg, prompt, validate=lambda d: [x["bvid"] for x in d])
    by = {x["bvid"]: x for x in res if isinstance(x, dict)}
    for c in cands:
        c.llm = by.get(c.bvid)


# ---------------- chạy ----------------
def run(cfg: Config, *, keywords: list[str] | None = None, use_yt: bool = True, use_llm: bool = True, today: str | None = None) -> dict:
    from . import bilibili as B
    from .project import Registry
    S = settings(cfg)
    kws = keywords or S["keywords"]
    today = today or date.today().isoformat()
    cpath = data_dir(cfg) / "cache" / f"{today}.json"
    cache = read_json(cpath, default={}) or {}
    cli = B.Client(cfg)
    t0 = time.time()

    # 1) nguồn
    raw: list[Cand] = []
    for kw in kws:
        for order in S["orders"]:
            for page in range(1, int(S["search_pages"]) + 1):
                key = f"search|{kw}|{order}|{page}"
                if key not in cache:
                    try:
                        cache[key] = [c.__dict__ for c in search(cli, kw, order, page)]
                    except TitiError as e:
                        log(f"  ⚠ tìm '{kw}' ({order}): {str(e)[:120]}")
                        cache[key] = []
                    write_json(cpath, cache)
                raw += [Cand(**{k: v for k, v in x.items() if k in Cand.__dataclass_fields__}) for x in cache[key]]
    for s in load_sources(cfg):
        key = f"channel|{s['mid']}"
        if key not in cache:
            try:
                cache[key] = [c.__dict__ for c in channel_videos(cli, int(s["mid"]), int(S["channel_videos"]))]
            except TitiError as e:
                log(f"  ⚠ kênh {s.get('name')}: {str(e)[:120]}")
                cache[key] = []
            write_json(cpath, cache)
        raw += [Cand(**{k: v for k, v in x.items() if k in Cand.__dataclass_fields__}) for x in cache[key]]
    for rid in S["ranking_rids"]:
        key = f"ranking|{rid}"
        if key not in cache:
            try:
                cache[key] = [c.__dict__ for c in ranking(cli, int(rid), kws)]
            except TitiError as e:
                log(f"  ⚠ bảng xếp hạng {rid} không dùng được: {str(e)[:120]}")
                cache[key] = []
            write_json(cpath, cache)
        raw += [Cand(**{k: v for k, v in x.items() if k in Cand.__dataclass_fields__}) for x in cache[key]]
    cands = merge(raw)
    log(f"Nguồn: {len(raw)} kết quả → {len(cands)} video khác nhau")

    # 2) lọc + chấm điểm đầy đủ top pre_top
    seen = read_json(data_dir(cfg) / "seen.json", default={}) or {}
    top, why = prefilter(cands, S, known_bvids(cfg) | {bv for bv, d in seen.items() if d < today})
    log(f"Lọc: bỏ {why} → chấm điểm {len(top)} video")
    scores = cache.setdefault("scores", {})
    for c in top:
        if c.bvid not in scores:
            try:
                v = B.fetch_info(cli, {"bvid": c.bvid})
                scores[c.bvid] = B.score(cfg, v) | {"mid": v.mid, "owner": v.owner}
            except TitiError as e:
                log(f"  ⚠ {c.bvid}: {str(e)[:100]}")
                continue
            write_json(cpath, cache)
        c.score = scores[c.bvid]
    scored = sorted([c for c in top if c.score], key=lambda c: -c.score["score"])

    # 3) LLM: motif + từ khóa Việt cho top llm_top; bỏ motif trùng 10 truyện gần nhất
    head = scored[: int(S["llm_top"])]
    if use_llm and head:
        todo = [c for c in head if c.bvid not in cache.get("llm", {})]
        if todo:
            log(f"LLM tóm motif {len(todo)} truyện …")
            llm_motifs(cfg, todo, cli)
            cache.setdefault("llm", {}).update({c.bvid: c.llm for c in todo if c.llm})
            write_json(cpath, cache)
        for c in head:
            c.llm = cache.get("llm", {}).get(c.bvid)
    recent = Registry(cfg).recent_motifs(10)
    kept = []
    for c in head:
        if c.llm and c.llm.get("phu_hop") is False:
            c.note = "bỏ: LLM đánh giá không hợp ngách kênh"
            continue
        dup = motif_dup((c.llm or {}).get("motif_tags", []), recent, int(S["min_motif_overlap"]))
        if dup:
            c.note = f"bỏ: motif trùng truyện gần đây ({', '.join(dup)})"
            continue
        kept.append(c)

    # 4) YouTube VN
    yt_note = ""
    if use_yt and not env_value("YOUTUBE_API_KEY"):
        yt_note = "không có YOUTUBE_API_KEY trong .env → bỏ đo thị trường VN"
        use_yt = False
    yt = YouTube(cache) if use_yt else None
    hot, hot_bonus = load_hot_motifs(cfg)
    for c in kept:
        markets = []
        if yt:
            for kw in ((c.llm or {}).get("keywords_vi") or [])[:3]:
                try:
                    markets.append(yt.market(kw, S))
                except TitiError as e:
                    yt_note = str(e)
                    break
            write_json(cpath, cache)
        c.vn = combine_vn(markets)
        c.total = total_score(c.score["score"], (c.vn or {}).get("score"), S)
        c.iq = iq_hot(c.llm, hot, hot_bonus)
        if c.iq:
            c.total = round(c.total + c.iq["bonus"], 1)
    kept.sort(key=lambda c: -(c.total or 0))
    if yt and yt.units:
        from .iq.common import QuotaLedger
        QuotaLedger().add(yt.units, "discover")

    # 5) kênh có video WIN → thêm vào nguồn
    added = [s["owner"] for c in scored if c.score["verdict"] == "WIN"
             for s in [c.score] if add_source(cfg, s.get("mid", c.mid), s.get("owner", c.author), f"{c.bvid} WIN {c.score['score']}")]

    res = {"date": today, "keywords": kws, "found": len(cands), "filtered": why, "scored": len(scored),
           "yt_queries": yt.used if yt else 0, "yt_note": yt_note, "sources_added": added, "elapsed_s": round(time.time() - t0, 1),
           "top": [c.__dict__ | {"link": c.link} for c in kept[: int(S["report_top"])]],
           "dropped_motif": [{"bvid": c.bvid, "title": c.title, "note": c.note} for c in head if c.note]}
    for c in res["top"]:   # đã lên báo cáo → ngày sau không lặp lại
        seen.setdefault(c["bvid"], today)
    write_json(data_dir(cfg) / "seen.json", seen)
    write_json(data_dir(cfg) / f"{today}.json", res)
    write_text(data_dir(cfg) / f"{today}.md", render(res))
    log(f"✔ data/discover/{today}.md · top {len(res['top'])} · {res['elapsed_s']} s")
    return res


def render(res: dict) -> str:
    L = [f"# Săn truyện {res['date']}", "",
         f"Từ khóa: {', '.join(res['keywords'])} · {res['found']} video · đã chấm {res['scored']} · "
         f"truy vấn YouTube {res['yt_queries']} (×100 đơn vị) · {res['elapsed_s']} s", ""]
    if res.get("yt_note"):
        L += [f"> ⚠ {res['yt_note']}", ""]
    L += ["| # | Tổng | Bilibili | VN | Nhãn VN | Motif | Từ khóa Việt | Link |", "|---|---|---|---|---|---|---|---|"]
    for i, c in enumerate(res["top"], 1):
        llm = c.get("llm") or {}
        vn = c.get("vn") or {}
        hot = " · motif thắng" if c.get("iq") else ""
        L.append(f"| {i} | **{c.get('total')}** | {c['score']['score']} {c['score']['verdict']} | {vn.get('score', '–')} | {vn.get('label', '–')}{hot} | "
                 f"{', '.join(llm.get('motif_tags', [])) or '–'} | {', '.join(llm.get('keywords_vi', [])) or '–'} | "
                 f"[{c['bvid']}]({c['link']}) |")
    L += [""]
    for i, c in enumerate(res["top"], 1):
        llm = c.get("llm") or {}
        L += [f"### {i}. {c['title']}", f"{c['link']} · {c.get('author', '')} · {c['minutes']:.0f} phút · {c['play']:,} lượt xem · nguồn: {', '.join(c['sources'])}"]
        if llm.get("tom_tat"):
            L.append(f"- Tóm tắt: {llm['tom_tat']}")
        for m in ((c.get("vn") or {}).get("by_keyword") or []):
            L.append(f"- YouTube VN «{m['keyword']}»: {m['label']} · trung vị {m['median_views']:,} view · {m['channels']}/{m['videos']} kênh")
        if c.get("iq"):
            L.append(f"- Đối thủ VN đang thắng motif: {', '.join(c['iq']['motifs'])} (+{c['iq']['bonus']} điểm, titi iq rivals)")
        L.append(f"- Làm: `titi go {c['link']}`")
        L.append("")
    if res.get("dropped_motif"):
        L += ["## Bỏ vì trùng motif"] + [f"- {d['bvid']} {d['title'][:50]} — {d['note']}" for d in res["dropped_motif"]] + [""]
    if res.get("sources_added"):
        L += [f"Kênh mới thêm vào data/discover/sources.json: {', '.join(res['sources_added'])}", ""]
    return "\n".join(L)
