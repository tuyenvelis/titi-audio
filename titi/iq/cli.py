"""Lệnh `titi iq …` (gọi từ titi/cli.py)."""
from __future__ import annotations

from ..config import Config
from ..util import TitiError, log, read_json, write_json
from . import report
from .common import iq_dir

WATCH_DEFAULT = {"note": "Từ khóa gốc `titi iq daily` theo dõi mỗi ngày (sửa tay được).",
                 "keywords": ["truyện mẹ chồng", "truyện hào môn", "truyện tổng tài", "truyện đêm khuya", "truyện báo thù", "truyện giả nghèo"]}


def watch_list() -> list[str]:
    p = iq_dir() / "watch.json"
    d = read_json(p, default={}) or {}
    if not d.get("keywords"):
        d = WATCH_DEFAULT
        write_json(p, d)
    return list(d["keywords"])


def do_keywords(cfg: Config, seeds: list[str], offline: bool = False) -> dict:
    from . import keywords as K
    seeds = [s.strip() for s in seeds if s.strip()]
    if not seeds:
        raise TitiError('dùng: titi iq keywords "truyện mẹ chồng" ["truyện hào môn" …]')
    res = K.run(cfg, seeds, offline=offline)
    if not res["has_key"]:
        res["notes"] = ["chưa có YOUTUBE_API_KEY → chưa đo cạnh tranh; điểm chỉ dựa trên nhu cầu ước lượng"]
    md = report.save_section(cfg, "keywords", res)
    for s in res["seeds"]:
        h = s["seed_row"]
        print(f"  «{s['seed']}» điểm {h['score']} ({h['label']}) · {s['breadth']} gợi ý")
        for x in s["suggestions"][:8]:
            print(f"     {x['score']:>5}  {x['label']:<18} {x['phrase']}")
    log(f"✔ {md}")
    return res


def do_rivals(cfg: Config, limit: int | None = None) -> dict:
    from . import rivals as R
    res = R.run(cfg, limit=limit)
    md = report.save_section(cfg, "rivals", res)
    a = res.get("aggregate") or {}
    for c in res.get("channels", []):
        print(f"  {c['name']:<24} trung vị {c['median_views']:>8,} · {c['long']} dài / {c['shorts']} Shorts")
    if a.get("outliers"):
        print(f"  vượt trội 7 ngày: {len(a['outliers'])}")
    log(f"✔ {md}")
    return res


def main(cfg: Config, a) -> None:
    act = a.action
    if act == "keywords":
        do_keywords(cfg, a.args, offline=getattr(a, "offline", False))
    elif act == "rivals":
        from . import rivals as R
        if a.args and a.args[0] in ("add", "remove"):
            if len(a.args) < 2:
                raise TitiError(f"dùng: titi iq rivals {a.args[0]} <tên kênh | @handle | UC… | link>")
            fn = R.add if a.args[0] == "add" else R.remove
            for x in a.args[1:]:
                log("  " + fn(cfg, x))
            return
        if a.args and a.args[0] == "list":
            for c in R.load_rivals()["channels"]:
                print(f"  {c.get('name') or '-':<24} {c.get('handle') or '':<20} {c.get('channel_id') or '(chưa tìm id)'}  {c.get('resolved_by', '')}")
            return
        do_rivals(cfg, limit=a.limit)
    elif act == "track":
        from . import track as T
        if not a.args:
            raise TitiError("dùng: titi iq track <video_id | số truyện> [--video ID]")
        res = T.run(cfg, a.args[0], video=a.video)
        md = report.save_section(cfg, "track", res)
        for n in res.get("notes") or []:
            print(f"  ⚠ {n}")
        for s in res.get("suggestions") or []:
            print(f"  → {s}")
        log(f"✔ {md}")
    elif act == "audit":
        from . import audit as A
        res = A.run(cfg)
        md = report.save_section(cfg, "audit", res)
        for n in res.get("notes") or []:
            print(f"  ⚠ {n}")
        for v in res.get("videos") or []:
            if v["issues"]:
                print(f"  ✘ {v['title'][:60]}: {'; '.join(v['issues'])}")
        log(f"✔ {md}")
    elif act == "daily":
        try:
            do_rivals(cfg, limit=a.limit)
        except TitiError as e:
            log(f"  ⚠ rivals: {e}")
        do_keywords(cfg, watch_list())
    else:
        raise TitiError(f"lệnh iq lạ: {act}")
