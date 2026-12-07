"""Săn truyện chữ tiếng Anh trên Reddit — `titi discover reddit` (chủ kênh 07/12/2026: "kịch bản từ truyện chữ, nhiều nguồn").

Cùng tinh thần `titi discover` Bilibili (docs/DISCOVER.md): truyện MỚI ĐĂNG đã nổ, đo TƯƠNG ĐỐI, lọc rẻ bằng code trước,
model chỉ cho top K. Khác Bilibili: đơn vị là bài viết (selftext), "view" thay bằng điểm (upvote − downvote), KEY = subreddit.

1. Thu thập: mỗi subreddit `new.json` (đọc tới hết cửa sổ `window_days`, tối đa `pages` trang × 100) + `top.json?t=week`.
   Có REDDIT_CLIENT_ID / REDDIT_CLIENT_SECRET (env hoặc .env) → API chính thức oauth.reddit.com (app-only, hạn mức cao);
   không có → JSON công khai www.reddit.com (giãn cách `delay_s`, 429 → chờ tăng dần).
2. Lọc rẻ (code): bài chữ (is_self), chưa xóa, không NSFW, độ dài `min_words`–`max_words` từ (ước số phút đọc tiếng Việt =
   từ / `words_per_minute`), chưa dùng / chưa hiện / chưa bị loại gần đây, tuổi ≥ `watch_hours` (trẻ hơn → theo dõi).
3. Độ nóng: tốc độ = điểm / max(tuổi giờ, `velocity_floor_h`), so trung vị đúng nhóm tuổi trong CÙNG subreddit
   (discover_heat.rel_by_age) + tỉ lệ bình luận co về nền; độ tin cậy theo điểm (`low_conf_score`, `mid_conf_score`).
4. Cổng model (top K, theo lô, prompts/discover_text_gate.md): là truyện kể (không phải hỏi ý kiến / tin / bài vụn), đã kết,
   thời đại, motif, cờ Việt hóa, tóm tắt tiếng Việt, chữ ký (nhân vật + tiền đề) để chống trùng.
5. Báo cáo: data/discover/text/YYYY-MM-DD_HHMM_reddit.md + .json. Làm truyện: `titi go <link reddit>` (ingest lấy chữ bài).
Nguồn tiếng Anh: chuyển thể (G0/G2) hiện viết cho nguồn tiếng Trung — xem docs/DISCOVER.md mục "Truyện chữ".
"""
from __future__ import annotations

import base64
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

from . import discover_heat as H
from . import discover_store as U
from .config import Config
from .util import TitiError, env_value, log, read_json, write_json, write_text

DEFAULTS = {
    "subreddits": ["BestofRedditorUpdates", "ProRevenge", "JUSTNOMIL", "entitledparents", "MaliciousCompliance",
                   "pettyrevenge", "TrueOffMyChest", "AmItheAsshole"],
    "window_days": 4, "pages": 5, "top_week": True,
    "min_words": 2500, "max_words": 20000, "words_per_minute": 120,
    "watch_hours": 6, "velocity_floor_h": 3, "age_edges": [6, 12, 24, 48], "min_group": 5,
    "low_conf_score": 100, "mid_conf_score": 500, "mid_conf_hours": 12,
    "hot_x": 2.0, "prior_score": 300,
    "gate_top": 20, "gate_batch": 5, "gate_model": "", "head_chars": 1800, "tail_chars": 1500,
    "allowed_eras": ["đương_thời"], "report_top": 10,
    "delay_s": 2.0, "block_waits_s": [10, 30, 90], "user_agent": "windows:titi-audio-discover:1.0 (truyen audio tieng Viet)",
    "reject_memory_days": 7, "reshow_factor": 2.0, "simhash_max_bits": 12, "sig_title_sim": 0.3,
}
PREFIX = "rd_"                       # khóa trong sổ đã dùng (cùng chỗ với bvid Bilibili)
ID_RE = re.compile(r"reddit\.com/r/[^/]+/comments/([a-z0-9]+)|redd\.it/([a-z0-9]+)", re.I)


def settings(cfg: Config) -> dict:
    d = dict(DEFAULTS)
    d.update(((cfg.pipeline.get("discover") or {}).get("reddit")) or {})
    d["allowed_eras"] = d.get("allowed_eras") or (cfg.pipeline.get("discover") or {}).get("allowed_eras") or ["đương_thời"]
    return d


def post_id(ref: str) -> str:
    """Link bài Reddit / redd.it / 'rd_xxx' → id bài ('' nếu không phải)."""
    ref = (ref or "").strip()
    if ref.startswith(PREFIX):
        return ref[len(PREFIX):]
    m = ID_RE.search(ref)
    return (m.group(1) or m.group(2)).lower() if m else ""


def is_reddit(ref: str) -> bool:
    return bool(post_id(ref))


def words(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9'’]+", text or ""))


# ----------------------------------------------------------------- mạng
class Api:
    """GET JSON Reddit. Có client id/secret → oauth.reddit.com (token app-only); không → JSON công khai."""

    def __init__(self, S: dict, opener=None):
        self.S = S
        self.ua = S["user_agent"]
        self.cid, self.secret = env_value("REDDIT_CLIENT_ID"), env_value("REDDIT_CLIENT_SECRET")
        self.token, self.token_exp = "", 0.0
        self.last = 0.0
        self.calls = 0
        self.open = opener or (lambda req, timeout: urllib.request.urlopen(req, timeout=timeout))

    @property
    def mode(self) -> str:
        return "oauth" if self.cid and self.secret else "public"

    def _token(self) -> str:
        if self.token and time.time() < self.token_exp - 60:
            return self.token
        auth = base64.b64encode(f"{self.cid}:{self.secret}".encode()).decode()
        req = urllib.request.Request("https://www.reddit.com/api/v1/access_token", data=b"grant_type=client_credentials",
                                     headers={"Authorization": f"Basic {auth}", "User-Agent": self.ua})
        with self.open(req, 30) as r:
            j = json.loads(r.read().decode("utf-8"))
        if not j.get("access_token"):
            raise TitiError("Reddit không cấp token — kiểm REDDIT_CLIENT_ID / REDDIT_CLIENT_SECRET (app loại script)")
        self.token, self.token_exp = j["access_token"], time.time() + float(j.get("expires_in") or 3600)
        return self.token

    def get(self, path: str, params: dict | None = None):
        q = urllib.parse.urlencode({**(params or {}), "raw_json": 1})
        if self.mode == "oauth":
            url, hdr = f"https://oauth.reddit.com{path}?{q}", {"Authorization": f"Bearer {self._token()}", "User-Agent": self.ua}
        else:
            url, hdr = f"https://www.reddit.com{path}.json?{q}", {"User-Agent": self.ua}
        waits = [0, *[float(x) for x in self.S["block_waits_s"]]]
        for i, w in enumerate(waits):
            if w:
                log(f"  … Reddit chặn/bận — chờ {w:g} s rồi thử lại")
                time.sleep(w)
            gap = float(self.S["delay_s"]) - (time.time() - self.last)
            if gap > 0:
                time.sleep(gap)
            self.last = time.time()
            self.calls += 1
            try:
                with self.open(urllib.request.Request(url, headers=hdr), 30) as r:
                    return json.loads(r.read().decode("utf-8"))
            except urllib.error.HTTPError as e:
                if e.code in (429, 500, 502, 503, 504) and i < len(waits) - 1:
                    continue
                if e.code in (401, 403):
                    raise TitiError(f"Reddit từ chối ({e.code}) {path} — JSON công khai có thể bị chặn: tạo app script ở "
                                    "reddit.com/prefs/apps, đặt REDDIT_CLIENT_ID / REDDIT_CLIENT_SECRET trong .env")
                raise TitiError(f"Reddit lỗi {e.code} ở {path}")
            except (urllib.error.URLError, TimeoutError) as e:
                if i < len(waits) - 1:
                    continue
                raise TitiError(f"Reddit không kết nối được: {e}")
        raise TitiError(f"Reddit: hết lượt thử {path}")


def from_listing(d: dict) -> dict:
    """Một bài trong listing → bản ghi discover (bvid = 'rd_<id>' để dùng chung sổ đã dùng / đã hiện / đã loại)."""
    text = d.get("selftext") or ""
    return {"bvid": PREFIX + d["id"], "id": d["id"], "sub": d.get("subreddit") or "", "title": d.get("title") or "",
            "author": d.get("author") or "", "pubdate": float(d.get("created_utc") or 0), "views": int(d.get("score") or 0),
            "comments": int(d.get("num_comments") or 0), "upvote_ratio": d.get("upvote_ratio"), "text": text,
            "words": words(text), "is_self": bool(d.get("is_self")), "nsfw": bool(d.get("over_18")),
            "removed": text in ("[removed]", "[deleted]") or bool(d.get("removed_by_category")),
            "link": "https://www.reddit.com" + (d.get("permalink") or f"/comments/{d['id']}"),
            "flair": d.get("link_flair_text") or ""}


def collect(api: Api, S: dict, now: float) -> dict[str, dict]:
    pool: dict[str, dict] = {}
    edge = now - float(S["window_days"]) * 86400
    for sub in S["subreddits"]:
        n0, after = len(pool), None
        for _ in range(int(S["pages"])):
            j = api.get(f"/r/{sub}/new", {"limit": 100, **({"after": after} if after else {})})
            kids = (j.get("data") or {}).get("children") or []
            old = False
            for c in kids:
                it = from_listing(c.get("data") or {})
                if it["pubdate"] < edge:
                    old = True
                    continue
                pool.setdefault(it["id"], it)
            after = (j.get("data") or {}).get("after")
            if old or not after or not kids:
                break
        if S.get("top_week"):
            j = api.get(f"/r/{sub}/top", {"t": "week", "limit": 100})
            for c in (j.get("data") or {}).get("children") or []:
                it = from_listing(c.get("data") or {})
                if it["pubdate"] >= edge:
                    pool.setdefault(it["id"], it)
        log(f"  r/{sub}: +{len(pool) - n0} bài trong {S['window_days']} ngày")
    return pool


def fetch_post(ref: str, cfg: Config | None = None, api: Api | None = None) -> dict:
    """Một bài (cho ingest): {id, title, text, sub, author, link, …}."""
    pid = post_id(ref)
    if not pid:
        raise TitiError(f"không phải link bài Reddit: {ref}")
    api = api or Api(settings(cfg) if cfg else dict(DEFAULTS))
    j = api.get(f"/comments/{pid}", {"limit": 1})
    try:
        d = j[0]["data"]["children"][0]["data"]
    except (KeyError, IndexError, TypeError):
        raise TitiError(f"Reddit không trả bài {pid}")
    it = from_listing(d)
    if it["removed"] or not it["text"].strip():
        raise TitiError(f"bài {pid} đã xóa hoặc không có chữ")
    return it


# ----------------------------------------------------------------- chấm (hàm thuần, test được)
def cheap_gate(it: dict, S: dict) -> str:
    """'' = qua; không thì lý do loại."""
    if not it["is_self"]:
        return "không phải bài chữ"
    if it["removed"]:
        return "bài đã xóa"
    if it["nsfw"]:
        return "NSFW"
    if it["words"] < int(S["min_words"]):
        return f"quá ngắn ({it['words']} từ ≈ {minutes(it, S):.0f} phút)"
    if it["words"] > int(S["max_words"]):
        return f"quá dài ({it['words']} từ)"
    return ""


def minutes(it: dict, S: dict) -> float:
    return it["words"] / float(S["words_per_minute"])


def confidence(age_h: float, score: float, S: dict) -> str:
    if age_h < float(S["watch_hours"]) or score < float(S["low_conf_score"]):
        return "thấp"
    if age_h < float(S["mid_conf_hours"]) or score < float(S["mid_conf_score"]):
        return "vừa"
    return "cao"


def score_heat(items: list[dict], S: dict) -> dict[str, dict]:
    """Gắn age_group, rel_age, eng, conf, heat cho từng bài; so trong CÙNG subreddit. Trả {sub: {n, median_vel, hot}}."""
    HS = {"cap_age": 8, "cap_channel": 8, "cap_engagement": 3, "w_age": 0.75, "w_channel": 0.0, "w_engagement": 0.25,
          "conf_factor": {"cao": 1.0, "vừa": 0.85, "thấp": 0.6}, **{k: v for k, v in S.items() if k.startswith(("cap_", "w_", "conf_factor"))}}
    out = {}
    by: dict[str, list[dict]] = {}
    for it in items:
        by.setdefault(it["sub"], []).append(it)
    for sub, xs in by.items():
        H.rel_by_age(xs, [float(e) for e in S["age_edges"]], int(S["min_group"]))
        good = [x for x in xs if x["views"] >= 50]
        base = H.median([x["comments"] / x["views"] for x in good]) if good else 0.0
        for x in xs:
            x["eng"] = (H.shrink(x["comments"], max(x["views"], 0), base, float(S["prior_score"])) / base) if base else None
            x["conf"] = confidence(x["age_h"], x["views"], S)
            x["heat"] = round(H.heat_score(x.get("rel_age"), None, x["eng"], x["conf"], HS), 1)
        hot = [x for x in xs if (x.get("rel_age") or 0) >= float(S["hot_x"])]
        out[sub] = {"n": len(xs), "median_vel": round(H.median([x["velocity"] for x in xs]), 1), "hot": len(hot)}
    return out


def gate_ok(g: dict, S: dict) -> str:
    """Kết quả model → '' = qua; không thì lý do."""
    if not g:
        return "chưa kiểm (model)"
    if g.get("the_loai") != "truyen_ke":
        return f"không phải truyện kể ({g.get('the_loai')})"
    if g.get("da_ket") is not True:
        return "chưa kết / còn phần sau" if g.get("da_ket") is False else "không xác định đã kết"
    if g.get("thoi_dai") not in S["allowed_eras"]:
        return f"thời đại {g.get('thoi_dai')}"
    return ""


# ----------------------------------------------------------------- chạy
def text_dir() -> Path:
    return U.store_dir() / "text"


def run(cfg: Config, *, use_llm: bool = True, now: float | None = None, stamp: str | None = None, api: Api | None = None) -> dict:
    from . import discover_llm as L
    S = settings(cfg)
    now = float(now or time.time())
    stamp = stamp or datetime.fromtimestamp(now).strftime("%Y-%m-%d_%H%M")
    t0 = time.time()
    L.reset_counter()
    api = api or Api(S)
    log(f"Reddit ({api.mode}): {len(S['subreddits'])} subreddit · cửa sổ {S['window_days']} ngày")
    U.preload_stories(cfg.stories)
    used, shown = U.load_used(), U.load_shown()
    remembered = U.load_rejected(now, float(S["reject_memory_days"]))
    rejected: list[dict] = []

    def drop(it: dict, why: str, remember: bool = False) -> None:
        it["reason"] = why
        rejected.append(it)
        if remember:
            U.remember_reject(remembered, it["bvid"], why, now)

    pool = collect(api, S, now)
    log(f"⏱ thu thập: {time.time() - t0:.1f} s · {len(pool)} bài · {api.calls} lượt gọi")
    items, watch = [], []
    for it in pool.values():
        it["age_h"] = round(H.age_hours(it["pubdate"], now), 1)
        it["velocity"] = round(H.velocity(it["views"], it["age_h"], float(S["velocity_floor_h"])), 2)
        it["title_norm"] = U.norm_title(it["title"], it["author"])
        it["simhash"] = U.simhash(U.head_text(it["text"])) if it["text"] else ""
        it["minutes"] = round(minutes(it, S), 1)
        why = cheap_gate(it, S)
        if why:
            drop(it, why)
            continue
        if it["bvid"] in remembered:
            drop(it, f"đã loại gần đây ({remembered[it['bvid']].get('reason', '')})")
            continue
        k, why_used = U.find_used(it, used, S)
        if k:
            drop(it, f"đã dùng ({k}, {why_used})")
            continue
        (watch if it["age_h"] < float(S["watch_hours"]) else items).append(it)
    subs = score_heat(items, S)
    cand = []
    for it in items:
        h = U.hidden(shown, it["bvid"], it["velocity"], float(S["reshow_factor"]))
        if h:
            drop(it, h)
        elif it["conf"] == "thấp" and (it.get("rel_age") or 0) < 5:
            drop(it, "độ tin cậy thấp")
        elif (it.get("rel_age") or 0) < float(S["hot_x"]):
            drop(it, "chưa vượt ngưỡng")
        else:
            cand.append(it)
    cand.sort(key=lambda x: -x["heat"])
    log(f"Lọc rẻ: {len(items)} bài đủ tuổi + độ dài · {len(cand)} bài vượt ngưỡng · theo dõi {len(watch)}")

    # cổng model cho top K
    top_k = cand[: int(S["gate_top"])]
    gates: dict[str, dict] = {}
    if use_llm and top_k:
        gates = gate(cfg, top_k, S)
    passed = []
    for it in cand:
        if it not in top_k:
            drop(it, "ngoài top K")
            continue
        g = gates.get(it["bvid"]) or {}
        it["gate"] = g
        if use_llm:
            why = gate_ok(g, S)
            if why:
                drop(it, why, remember=g.get("the_loai") is not None)
                continue
            sig = {"names": g.get("nhan_vat") or [], "premise": g.get("tien_de") or ""}
            it["sig"] = sig
            k, why_used = U.find_used(it, used, S)
            if k:
                drop(it, f"đã dùng ({k}, {why_used})")
                continue
        passed.append(it)
    top = passed[: int(S["report_top"])]
    for it in top:
        shown[it["bvid"]] = {"velocity": it["velocity"], "pubdate": it["pubdate"], "date": stamp[:10]}
    U.save_shown(shown, now, float(S["window_days"]) * 86400)
    U.save_rejected(remembered)
    res = {"stamp": stamp, "now": now, "source": "reddit", "mode": api.mode, "calls": api.calls, "llm_calls": L.CALLS["n"],
           "seconds": round(time.time() - t0, 1), "subs": subs, "top": [_slim(x) for x in top],
           "watch": [_slim(x) for x in watch], "rejected": [{"bvid": x["bvid"], "sub": x["sub"], "title": x["title"][:90],
                                                            "reason": x.get("reason", "")} for x in rejected],
           "settings": {k: S[k] for k in ("subreddits", "window_days", "min_words", "max_words", "words_per_minute", "hot_x")}}
    d = text_dir()
    write_json(d / f"{stamp}_reddit.json", res)
    write_text(d / f"{stamp}_reddit.md", render(res))
    log(f"✔ báo cáo: data/discover/text/{stamp}_reddit.md · {len(top)} truyện · {api.calls} lượt gọi Reddit · {L.CALLS['n']} lượt model")
    return res


def gate(cfg: Config, items: list[dict], S: dict) -> dict[str, dict]:
    from . import discover_llm as L
    from .util import ROOT
    tpl = (ROOT / "prompts" / "discover_text_gate.md").read_text(encoding="utf-8")
    motifs = list(((cfg.pipeline.get("discover") or {}).get("motifs")) or [])
    out: dict[str, dict] = {}
    b = int(S["gate_batch"])
    for i in range(0, len(items), b):
        part = [{"id": x["bvid"], "sub": x["sub"], "title": x["title"], "flair": x["flair"], "words": x["words"],
                 "head": x["text"][: int(S["head_chars"])], "tail": x["text"][-int(S["tail_chars"]):]} for x in items[i : i + b]]
        prompt = tpl.replace("{{ITEMS_JSON}}", json.dumps(part, ensure_ascii=False, indent=0)) \
                    .replace("{{MOTIFS}}", ", ".join([*motifs, "khác"]))
        t = time.time()
        res = L.ask_json(cfg, prompt, what="text_gate", model=S["gate_model"], validate=lambda d: [x["id"] for x in d])
        log(f"  model kiểm truyện {i + 1}–{i + len(part)}/{len(items)} · {time.time() - t:.0f} s")
        for x in res:
            if isinstance(x, dict) and x.get("id"):
                out[x["id"]] = x
    return out


def _slim(x: dict) -> dict:
    g = x.get("gate") or {}
    return {k: x.get(k) for k in ("bvid", "id", "sub", "title", "author", "link", "views", "comments", "words", "minutes",
                                  "age_h", "velocity", "rel_age", "eng", "conf", "heat", "age_group", "flair")} | {
        "score": x.get("heat"), "tom_tat": g.get("tom_tat"), "motif": g.get("motif"), "viet_hoa": g.get("viet_hoa"),
        "ghi_chu_viet_hoa": g.get("ghi_chu_viet_hoa"), "thoi_dai": g.get("thoi_dai"), "nhan_vat": g.get("nhan_vat")}


def _x(v) -> str:
    return f"{v:.1f}×" if isinstance(v, (int, float)) else "—"


def render(res: dict) -> str:
    L = [f"# Truyện chữ Reddit — {res['stamp']}", "",
         f"Chế độ API: {res['mode']} · {res['calls']} lượt gọi Reddit · {res['llm_calls']} lượt model · {res['seconds']} s", "",
         "## Subreddit", "| Subreddit | Bài đủ tuổi + độ dài | Trung vị điểm/giờ | Vượt ngưỡng |", "|---|---|---|---|"]
    L += [f"| r/{s} | {v['n']} | {v['median_vel']} | {v['hot']} |" for s, v in res["subs"].items()]
    L += ["", "## Truyện (đã qua cổng)", "| # | Điểm | Sub | Tiêu đề | Từ ≈ phút | Tuổi | Điểm/giờ so nhóm | Tin cậy | Motif | Việt hóa | Tóm tắt |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for i, x in enumerate(res["top"], 1):
        vh = f"{x.get('viet_hoa') or '—'}" + (f" ({x['ghi_chu_viet_hoa']})" if x.get("ghi_chu_viet_hoa") else "")
        L.append(f"| {i} | {x['heat']} | r/{x['sub']} | [{x['title'][:70]}]({x['link']}) | {x['words']} ≈ {x['minutes']:.0f} | "
                 f"{x['age_h']:.0f}h | {_x(x.get('rel_age'))} | {x['conf']} | {x.get('motif') or '—'} | {vh} | {x.get('tom_tat') or ''} |")
    if not res["top"]:
        L.append("| — | | | (không có truyện qua cổng lần này) | | | | | | | |")
    L += ["", "Làm truyện: `titi go <link>` (ingest lấy chữ bài Reddit).", "", f"## Theo dõi (< giờ tuổi tối thiểu): {len(res['watch'])} bài", ""]
    L += [f"- r/{x['sub']} · {x['title'][:80]} · {x['views']} điểm · {x['age_h']:.0f}h" for x in res["watch"][:20]]
    kinds: dict[str, int] = {}
    for r in res["rejected"]:
        k = re.sub(r"\s*\(.*", "", r["reason"])
        kinds[k] = kinds.get(k, 0) + 1
    L += ["", "## Bị loại", *[f"- {k}: {n}" for k, n in sorted(kinds.items(), key=lambda kv: -kv[1])]]
    return "\n".join(L) + "\n"


def latest(now: float | None = None) -> tuple[dict, Path] | tuple[None, None]:
    ps = sorted(text_dir().glob("20*_reddit.json"))
    return (read_json(ps[-1]), ps[-1]) if ps else (None, None)
