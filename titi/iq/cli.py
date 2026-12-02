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


def do_titlekb() -> dict:
    from . import title_kb as K
    try:
        kb = K.build()
    except TitiError as e:
        log(f"  ⚠ titlekb: {e}")
        return {}
    for line in K.report_lines(kb):
        print(line)
    return kb


def main(cfg: Config, a) -> None:
    act = a.action
    if act == "keywords":
        do_keywords(cfg, a.args, offline=getattr(a, "offline", False))
    elif act == "rivals":
        from . import rivals as R
        if a.args and a.args[0] in ("pin", "add", "exclude", "unpin", "remove", "unexclude"):
            raise TitiError("Đã bỏ ghim/danh sách tên: đối thủ = channelId xuất hiện trong video top của từ khóa đang theo dõi "
                            "(chỉ để báo cáo). Bỏ kênh lạc ngách: sửa data/iq/rivals.json → exclude_channel_ids (UC…).")
        if a.args and a.args[0] == "list":
            st = (R.read_json(R.auto_path(), default={}) or {}).get("channels") or {}
            ex = R.load_exclude()
            if ex:
                print("Bỏ khỏi báo cáo (exclude_channel_ids): " + ", ".join(sorted(ex)))
            for cid, c in sorted(st.items(), key=lambda kv: (kv[1].get("status") != "top", kv[1].get("rank") or 99)):
                print(f"  {c.get('status', ''):<8} #{c.get('rank') or '–':<3} {cid}  {c.get('name', '')}  · {c.get('label')} · {c.get('format')} · {c.get('score')}")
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
        do_titlekb()                            # kho kiến thức tiêu đề dựng lại từ tiêu đề đối thủ mới (docs/TITLE.md §2, §8)
    elif act == "titlekb":
        do_titlekb()
    elif act == "ab":
        from .title_kb import record_ab
        if len(a.args) < 2 or not str(a.args[1]).isdigit():
            raise TitiError("dùng: titi iq ab <video_id | số truyện> <số gói thắng>")
        record_ab(cfg, a.args[0], int(a.args[1]))
    else:
        raise TitiError(f"lệnh iq lạ: {act}")
