"""Lệnh `titi iq …` (gọi từ titi/cli.py)."""
from __future__ import annotations

from ..config import Config
from ..util import TitiError, log
from . import report
from .common import watch_list  # noqa: F401 — giữ tên cũ cho chỗ khác import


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
    for t in res.get("discovered", []):
        m = t.get("metrics") or {}
        print(f"  #{t.get('rank') or '–':<3} {t['name'][:28]:<28} {t.get('label', ''):<18} {t.get('format', ''):<9} điểm {t.get('score')} · trung vị 30 ngày {m.get('median30', 0):,}")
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
        acts = {"pin": lambda x: R.pin(cfg, x), "add": lambda x: R.pin(cfg, x), "exclude": lambda x: R.exclude(cfg, x),
                "unpin": lambda x: R.unlist(cfg, x, "pin"), "remove": lambda x: R.unlist(cfg, x, "pin"),
                "unexclude": lambda x: R.unlist(cfg, x, "exclude")}
        if a.args and a.args[0] in acts:
            if len(a.args) < 2:
                raise TitiError(f"dùng: titi iq rivals {a.args[0]} <UC… | id/link một video của kênh>")
            for x in a.args[1:]:
                log("  " + acts[a.args[0]](x))
            return
        if a.args and a.args[0] == "list":
            d = R.load_rivals()
            st = (R.read_json(R.auto_path(), default={}) or {}).get("channels") or {}
            print("Ghim:")
            for c in d["pin"]:
                print(f"  📌 {c['channel_id']}  {c.get('name', '')}  ({c.get('evidence', '')})")
            print("Loại:")
            for c in d["exclude"]:
                print(f"  ✘ {c['channel_id']}  {c.get('name', '')}  ({c.get('reason', '')})")
            print("Tự phát hiện:")
            for cid, c in sorted(st.items(), key=lambda kv: (kv[1].get("status") != "top", kv[1].get("rank") or 99)):
                print(f"  {c.get('status', ''):<8} #{c.get('rank') or '–':<3} {cid}  {c.get('name', '')}  · {c.get('label')} · {c.get('format')} · {c.get('score')}")
            if d.get("legacy"):
                print("  (rivals.json còn dạng tên cũ — lần chạy `titi iq rivals` tới sẽ chuyển sang channelId)")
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
        do_keywords(cfg, watch_list())          # trước: kết quả search của từ khóa là nguồn phát hiện đối thủ
        try:
            do_rivals(cfg, limit=a.limit)
        except TitiError as e:
            log(f"  ⚠ rivals: {e}")
    else:
        raise TitiError(f"lệnh iq lạ: {act}")
