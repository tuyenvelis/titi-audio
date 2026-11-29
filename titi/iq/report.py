"""Báo cáo ngày data/iq/YYYY-MM-DD.{md,json}: mỗi lệnh iq ghi phần của mình vào JSON ngày rồi dựng lại .md từ mọi phần."""
from __future__ import annotations

from ..util import read_json, write_json, write_text
from . import audit as A
from . import keywords as K
from . import rivals as R
from . import track as T
from .common import iq_dir, settings, today_vn
from .titles import fmt_window


def day_path(day: str | None = None, ext: str = "json"):
    return iq_dir() / f"{day or today_vn()}.{ext}"


def save_section(cfg, name: str, data, day: str | None = None) -> str:
    p = day_path(day)
    d = read_json(p, default={}) or {}
    d["date"] = day or today_vn()
    if name == "track":
        d.setdefault("track", [])
        d["track"] = [x for x in d["track"] if x.get("video") != data.get("video")] + [data]
    else:
        d[name] = data
    write_json(p, d)
    md = render(cfg, d)
    write_text(day_path(day, "md"), md)
    return str(day_path(day, "md"))


def summary(d: dict) -> list[str]:
    L = ["## Tóm tắt & gợi ý", ""]
    kw = d.get("keywords") or {}
    rows = [x | {"seed": s["seed"]} for s in kw.get("seeds", []) for x in [s["seed_row"]] + s["suggestions"]]
    if rows:
        open_ = [x for x in rows if x["label"] == "còn đất"]
        best = sorted(open_ or rows, key=lambda x: -x["score"])[:8]
        L.append(("- Từ khóa **còn đất**: " if open_ else "- Từ khóa điểm cao nhất (nhu cầu ước lượng; chưa đo cạnh tranh hoặc chưa có cụm còn đất): ")
                 + ", ".join(f"{x['phrase']} ({x['score']})" for x in best))
    rv = d.get("rivals") or {}
    agg = rv.get("aggregate") or {}
    if agg.get("outliers"):
        L.append(f"- {len(agg['outliers'])} video đối thủ vượt trội trong 7 ngày — xem mục Đối thủ")
    if agg.get("ngrams"):
        L.append("- Motif đang thắng ở VN: " + ", ".join(g["display"] for g in agg["ngrams"][:6]))
    if agg.get("structures"):
        L.append("- Mẫu tiêu đề thắng: " + ", ".join(f"{s['structure']} ({round(100 * s['share'])} %)" for s in agg["structures"][:3]))
    if agg.get("post_windows"):
        L.append("- **Giờ đăng đề xuất (giờ VN)**: " + ", ".join(fmt_window(w) for w in agg["post_windows"])
                 + " — từ giờ đăng video vượt trội đối thủ" + (" + video kênh mình" if any(w.get("own") for w in agg["post_windows"]) else ""))
    else:
        L.append("- Giờ đăng đề xuất: chưa có (cần `titi iq rivals` với YOUTUBE_API_KEY)")
    au = d.get("audit") or {}
    if au.get("videos"):
        bad = [v for v in au["videos"] if v["issues"]]
        L.append(f"- Audit: {len(bad)}/{len(au['videos'])} video còn mục thiếu")
    for t in d.get("track") or []:
        for s in t.get("suggestions") or []:
            L.append(f"- Track {t.get('video')}: {s}")
    notes = (kw.get("notes") or []) + (rv.get("notes") or []) + (au.get("notes") or [])
    L += [f"- ⚠ {n}" for n in dict.fromkeys(notes)]
    return L + [""]


def render(cfg, d: dict) -> str:
    S = settings(cfg)
    L = [f"# Ti Ti Audio iq — {d['date']}", "",
         "> Nhu cầu là **ước lượng** (thứ hạng/độ phủ gợi ý tìm kiếm + Trends nếu có), **không phải lượng tìm kiếm thật**.", ""]
    L += summary(d)
    if d.get("keywords"):
        L += K.render_md(d["keywords"], S)
    if d.get("rivals"):
        L += R.render_md(d["rivals"])
    if d.get("audit"):
        L += A.render_md(d["audit"])
    for t in d.get("track") or []:
        L += T.render_md(t)
    return "\n".join(L) + "\n"
