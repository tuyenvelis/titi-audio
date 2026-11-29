"""Bilibili: chấm điểm "độ win" của một video truyện và tải phụ đề (CC hoặc AI) về làm nguồn remake.

Rút từ 3 repo đã xem:
- DavinciEvans/bilibili-subtitle-download-skill: view → cid → /x/player/v2 → subtitle_url → body[].content; cần cookie đăng nhập.
- IndieKKY/bilibili-subtitle: dùng /x/player/wbi/v2, LỌC subtitle_url rỗng (phụ đề AI trả url rỗng khi chưa đăng nhập),
  đổi http→https, hỗ trợ av/BV và nhiều P.
- AdvMaple/bilibili-subtitle-download-plugin: dành cho bilibili.tv (bản quốc tế) — không dùng cho bilibili.com.

Thêm ở đây: ký WBI (để lấy danh sách video của kênh làm mốc so sánh), gộp phụ đề mọi P của truyện nhiều phần, chấm điểm.
Cookie: dán chuỗi cookie trình duyệt (ít nhất SESSDATA=...) vào file ở `bilibili.cookie_file` — không commit, không in ra.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import statistics
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from .config import Config
from .util import ROOT, TitiError, log

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
MIXIN = [46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3, 45, 35, 27, 43, 5, 49, 33, 9, 42, 19, 29, 28, 14, 39, 12, 38, 41,
         13, 37, 48, 7, 16, 24, 55, 40, 61, 26, 17, 0, 1, 60, 51, 30, 4, 22, 25, 54, 21, 56, 59, 6, 63, 57, 62, 11, 36, 20, 34, 44, 52]


# ---------------- nhận diện link ----------------
def parse_ref(ref: str) -> dict:
    """BV…, av…, link bilibili.com/video/…?p=N, hoặc b23.tv (tự theo chuyển hướng)."""
    ref = ref.strip()
    if "b23.tv" in ref:
        req = urllib.request.Request(ref, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=20) as r:
            ref = r.geturl()
    p = None
    m = re.search(r"[?&]p=(\d+)", ref)
    if m:
        p = int(m.group(1))
    m = re.search(r"(BV[0-9A-Za-z]{10})", ref)
    if m:
        return {"bvid": m.group(1), "p": p}
    m = re.search(r"\bav(\d+)", ref, re.I)
    if m:
        return {"aid": int(m.group(1)), "p": p}
    raise TitiError(f"Không nhận ra mã video Bilibili trong: {ref}")


# ---------------- HTTP + WBI ----------------
class Client:
    def __init__(self, cfg: Config):
        B = cfg.pipeline.get("bilibili", {})
        cf = B.get("cookie_file", "")
        p = Path(cf).expanduser() if cf else None
        if p and not p.is_absolute():
            p = ROOT / p
        self.cookie = p.read_text(encoding="utf-8").strip() if p and p.exists() else ""
        self.delay = float(B.get("request_delay_s", 0.6))
        self.block_waits = [int(x) for x in B.get("block_waits_s", [30, 90, 180])]
        self._mixin: str | None = None
        self._last = 0.0

    BLOCK_CODES = (-412, -352, -799)   # bị chặn tạm thời / cần xác minh / quá nhiều yêu cầu

    def get(self, url: str, params: dict | None = None, *, wbi: bool = False, raw: bool = False):
        """Gọi API; bị chặn tạm thời (-412/-352/HTTP 412) thì chờ tăng dần (bilibili.block_waits_s) rồi thử lại."""
        waits = list(self.block_waits)
        while True:
            try:
                return self._get_once(url, dict(params) if params else None, wbi=wbi, raw=raw)
            except TitiError as e:
                blocked = any(str(c) in str(e) for c in self.BLOCK_CODES) or "HTTP Error 412" in str(e)
                if not blocked:
                    raise
                if not waits:
                    raise TitiError(f"{e}\nBilibili đang chặn tạm thời — chờ vài phút rồi chạy lại, hoặc cập nhật cookie "
                                    "(bilibili.cookie_file, `titi doctor`).") from None
                w = waits.pop(0)
                log(f"  Bilibili chặn tạm thời, chờ {w}s rồi thử lại …")
                time.sleep(w)

    def _get_once(self, url: str, params: dict | None = None, *, wbi: bool = False, raw: bool = False):
        if wbi:
            params = self.sign(dict(params or {}))
        if params:
            url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
        wait = self.delay - (time.time() - self._last)
        if wait > 0:
            time.sleep(wait)  # lịch sự với API, tránh bị chặn
        hdr = {"User-Agent": UA, "Referer": "https://www.bilibili.com/", "Origin": "https://www.bilibili.com"}
        if self.cookie and "bilibili.com" in url:
            hdr["Cookie"] = self.cookie
        req = urllib.request.Request(url, headers=hdr)
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                body = r.read()
        except Exception as e:  # noqa: BLE001
            raise TitiError(f"Bilibili không trả lời ({url.split('?')[0]}): {e}") from None
        finally:
            self._last = time.time()
        if raw:
            return body
        d = json.loads(body.decode("utf-8"))
        if isinstance(d, dict) and d.get("code") not in (0, None):
            raise TitiError(f"Bilibili lỗi {d.get('code')}: {d.get('message')} ({url.split('?')[0]})")
        return d

    def mixin_key(self) -> str:
        if self._mixin is None:
            nav = self.get("https://api.bilibili.com/x/web-interface/nav") if self.cookie else None
            try:
                img = (nav or self._nav_anon())["data"]["wbi_img"]
            except (KeyError, TypeError):
                img = self._nav_anon()["data"]["wbi_img"]
            raw = img["img_url"].rsplit("/", 1)[1].split(".")[0] + img["sub_url"].rsplit("/", 1)[1].split(".")[0]
            self._mixin = "".join(raw[i] for i in MIXIN)[:32]
        return self._mixin

    def _nav_anon(self) -> dict:
        # chưa đăng nhập nav trả code -101 nhưng vẫn có wbi_img
        body = self.get("https://api.bilibili.com/x/web-interface/nav", raw=True)
        return json.loads(body.decode("utf-8"))

    def sign(self, params: dict, wts: int | None = None, mixin: str | None = None) -> dict:
        params = {**params, "wts": wts or int(time.time())}
        clean = {k: "".join(c for c in str(v) if c not in "!'()*") for k, v in sorted(params.items())}
        q = urllib.parse.urlencode(clean)
        clean["w_rid"] = hashlib.md5((q + (mixin or self.mixin_key())).encode()).hexdigest()
        return clean


# ---------------- dữ liệu video ----------------
@dataclass
class VideoInfo:
    bvid: str
    aid: int
    title: str
    owner: str
    mid: int
    pubdate: int
    duration: int
    pages: list[dict]
    stat: dict
    followers: int = 0
    channel_median: float | None = None
    channel_sample: int = 0
    extra: dict = field(default_factory=dict)


def fetch_info(cli: Client, ref: dict, *, with_channel: bool = True) -> VideoInfo:
    q = {"bvid": ref["bvid"]} if "bvid" in ref else {"aid": ref["aid"]}
    d = cli.get("https://api.bilibili.com/x/web-interface/view", q)["data"]
    v = VideoInfo(d["bvid"], d["aid"], d["title"], d["owner"]["name"], d["owner"]["mid"], d["pubdate"], d["duration"], d["pages"], d["stat"])
    try:
        v.followers = cli.get("https://api.bilibili.com/x/relation/stat", {"vmid": v.mid})["data"]["follower"]
    except TitiError as e:
        log(f"  ⚠ không lấy được số người theo dõi: {e}")
    if with_channel:
        try:  # 30 video gần nhất của kênh → trung vị lượt xem (mốc so sánh "outlier")
            arc = cli.get("https://api.bilibili.com/x/space/wbi/arc/search", {"mid": v.mid, "ps": 30, "pn": 1, "order": "pubdate"}, wbi=True)
            views = [x["play"] for x in arc["data"]["list"]["vlist"] if isinstance(x.get("play"), int) and x["bvid"] != v.bvid]
            if views:
                v.channel_median, v.channel_sample = float(statistics.median(views)), len(views)
        except TitiError as e:
            log(f"  ⚠ không lấy được danh sách video của kênh (bỏ qua chỉ số outlier): {e}")
    return v


# ---------------- chấm điểm ----------------
def score(cfg: Config, v: VideoInfo) -> dict:
    """Điểm 0–100 theo luật chọn key: nhìn LƯỢT XEM SO VỚI KÊNH, không nhìn số sub. Ngưỡng ở pipeline.yaml → bilibili.score."""
    S = cfg.pipeline.get("bilibili", {}).get("score", {})
    st = v.stat
    view = max(1, st.get("view", 0))
    days = max(1.0, (time.time() - v.pubdate) / 86400)
    rate = lambda k: st.get(k, 0) / view  # noqa: E731
    parts: dict[str, tuple[float, float, str]] = {}

    def add(name: str, value: float, good: float, weight: float, label: str, log_scale: bool = False) -> None:
        if log_scale:
            x = math.log10(max(value, 1e-9)) / math.log10(good) if good > 1 else 0
        else:
            x = value / good if good else 0
        parts[name] = (round(max(0.0, min(1.0, x)) * weight, 1), weight, label)

    if v.channel_median:
        add("outlier", view / v.channel_median, S.get("outlier_good", 3.0), S.get("w_outlier", 30),
            f"{view / v.channel_median:.1f}× trung vị {v.channel_sample} video của kênh", log_scale=True)
    add("view_follower", view / max(1, v.followers), S.get("view_follower_good", 1.0), S.get("w_view_follower", 15),
        f"lượt xem = {view / max(1, v.followers):.2f}× người theo dõi")
    add("favorite", rate("favorite"), S.get("fav_rate_good", 0.02), S.get("w_favorite", 20), f"lưu {rate('favorite'):.2%} (nghe lại)")
    add("like", rate("like"), S.get("like_rate_good", 0.05), S.get("w_like", 10), f"thích {rate('like'):.2%}")
    add("coin", rate("coin"), S.get("coin_rate_good", 0.01), S.get("w_coin", 10), f"xu {rate('coin'):.2%}")
    add("velocity", view / days, S.get("views_per_day_good", 5000), S.get("w_velocity", 10), f"{view / days:,.0f} lượt/ngày", log_scale=True)
    total_min = sum(p.get("duration", 0) for p in v.pages) / 60 or v.duration / 60
    lo, hi = S.get("duration_min_range", [15, 180])
    parts["duration"] = (S.get("w_duration", 5) if lo <= total_min <= hi else 0, S.get("w_duration", 5), f"dài {total_min:.0f} phút ({len(v.pages)} P)")

    got = sum(p[0] for p in parts.values())
    cap = sum(p[1] for p in parts.values())
    pct = round(100 * got / cap, 1) if cap else 0
    win, maybe = S.get("win", 60), S.get("maybe", 40)
    verdict = "WIN" if pct >= win else "CÂN NHẮC" if pct >= maybe else "BỎ"
    return {"score": pct, "verdict": verdict, "parts": {k: {"points": a, "max": b, "note": c} for k, (a, b, c) in parts.items()},
            "stat": st, "followers": v.followers, "days": round(days, 1), "total_minutes": round(total_min, 1)}


def report(v: VideoInfo, s: dict) -> str:
    L = [f"{v.title}", f"https://www.bilibili.com/video/{v.bvid} · {v.owner} · {s['followers']:,} theo dõi · {s['days']:.0f} ngày trước",
         f"Xem {s['stat'].get('view', 0):,} · thích {s['stat'].get('like', 0):,} · xu {s['stat'].get('coin', 0):,} · lưu {s['stat'].get('favorite', 0):,} · bình luận {s['stat'].get('reply', 0):,}",
         f"ĐIỂM {s['score']}/100 → {s['verdict']}"]
    for k, p in s["parts"].items():
        L.append(f"  {k:<14} {p['points']:>5}/{p['max']:<3} {p['note']}")
    return "\n".join(L)


# ---------------- phụ đề ----------------
def _subtitle_list(cli: Client, aid: int, cid: int) -> list[dict]:
    try:
        d = cli.get("https://api.bilibili.com/x/player/wbi/v2", {"aid": aid, "cid": cid}, wbi=True)
    except TitiError:
        d = cli.get("https://api.bilibili.com/x/player/v2", {"aid": aid, "cid": cid})
    subs = (d.get("data") or {}).get("subtitle", {}).get("subtitles", []) or []
    return [s for s in subs if s.get("subtitle_url")]  # phụ đề AI có url rỗng khi chưa đăng nhập


def _pick(subs: list[dict], prefer: list[str]) -> dict | None:
    for want in prefer:
        for s in subs:
            if s.get("lan", "").lower() == want:
                return s
    for s in subs:
        if "zh" in s.get("lan", "").lower():
            return s
    return subs[0] if subs else None


def fetch_subtitles(cfg: Config, cli: Client, v: VideoInfo, pages: list[int] | None = None) -> dict:
    """Phụ đề từng P (truyện dài thường chia nhiều P). Trả {by_page: {P: text}, segments, pages, missing}."""
    prefer = cfg.pipeline.get("bilibili", {}).get("subtitle_prefer", ["zh-cn", "zh-hans", "ai-zh", "zh-hant"])
    sel = [p for p in v.pages if not pages or p["page"] in pages]
    segs, by_page, got, missing = [], {}, [], []
    offset = 0.0
    for p in sel:
        subs = _subtitle_list(cli, v.aid, p["cid"])
        s = _pick(subs, prefer)
        if not s:
            missing.append(p["page"])
            offset += p.get("duration", 0)
            continue
        url = s["subtitle_url"]
        url = "https:" + url if url.startswith("//") else url.replace("http://", "https://")
        body = json.loads(cli.get(url, raw=True).decode("utf-8")).get("body", [])
        lines = [b.get("content", "").strip() for b in body if b.get("content", "").strip()]
        head = f"【第{p['page']}P {p.get('part', '')}】\n" if len(v.pages) > 1 else ""
        by_page[p["page"]] = head + "\n".join(lines)
        segs += [{"start": round(offset + b["from"], 2), "end": round(offset + b["to"], 2), "text": b.get("content", ""), "page": p["page"]} for b in body]
        got.append({"page": p["page"], "lan": s.get("lan"), "lan_doc": s.get("lan_doc"), "lines": len(lines)})
        offset += p.get("duration", 0)
    if missing and not got and not cli.cookie:
        log("  ⚠ không có phụ đề: video có thể chỉ có phụ đề AI — cần cookie đăng nhập (bilibili.cookie_file)")
    return {"by_page": by_page, "segments": segs, "pages": got, "missing": missing}
