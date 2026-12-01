"""Phần titi iq trong `titi seo`: chọn từ khóa chính/phụ cho truyện, chấm từng phương án tiêu đề R3, giờ đăng đề xuất."""
from __future__ import annotations

from ..config import Config
from ..project import Registry
from ..util import read_json
from .common import iq_dir, settings
from .keywords import store_load
from .rivals import own_hours
from .titles import best_hours, fmt_window, pick_keywords, score_title


def analyze(cfg: Config, n: int, options: list[dict], motifs: list[str], *, store: dict | None = None,
            rivals: dict | None = None, own_titles: list[str] | None = None, corpus: dict | None = None) -> dict:
    """options: [{title, keyword, errors}] (seo.build đã check_title). corpus (titles.story_corpus): chỉ giữ từ khóa hợp truyện.
    Trả {primary, secondary, scores[], best, post_windows, rejected}."""
    S = settings(cfg)
    store = store_load() if store is None else store
    rivals = (read_json(iq_dir() / "rivals_latest.json", default={}) or {}) if rivals is None else rivals
    if own_titles is None:
        items = Registry(cfg).data.get("items", {})
        own_titles = [v["title"] for k, v in items.items() if v.get("title") and str(k) != str(n)]
    kw = pick_keywords(motifs, [o.get("keyword", "") for o in options], store, S["intent_words"], int(S["secondary_max"]), corpus=corpus)
    label = cfg.channel["title"]["label_format"].format(n=n)
    scores = []
    for i, o in enumerate(options):
        sc = score_title(o["title"], label=label, primary=kw["primary"], intent_words=S["intent_words"], own_titles=own_titles,
                         rival_titles=rivals.get("titles") or [], win_structures=rivals.get("structures") or None, errors=o.get("errors"), S=S)
        scores.append({"i": i, "title": o["title"], **sc})
    valid = [s for s in scores if not options[s["i"]].get("errors")] or scores
    best = max(valid, key=lambda s: (s["score"], -s["i"]))["i"] if valid else 0
    windows = rivals.get("post_windows") or []
    if not windows:
        own = own_hours()
        windows = best_hours([], own, int(S["post_windows"]), float(S["own_weight"])) if own else []
    return {"primary": kw["primary"], "secondary": kw["secondary"], "candidates": kw["candidates"], "rejected": kw.get("rejected", []),
            "scores": scores, "best": best,
            "post_windows": windows, "post_note": ("từ giờ đăng video vượt trội đối thủ" + (" + kênh mình" if any(w.get("own") for w in windows) else "")
                                                   + f" (dữ liệu {rivals.get('date')})") if rivals.get("post_windows") else
            ("từ video kênh mình" if windows else "chưa có dữ liệu (chạy `titi iq rivals` / `titi iq audit`)"),
            "has_rivals": bool(rivals.get("titles")), "store_size": len(store)}


def md_section(iq: dict, chosen: int, desc_warn: list[str]) -> list[str]:
    L = ["## SEO (titi iq)", "",
         f"- Từ khóa chính: **{iq['primary'] or '—'}**" + ("" if iq["store_size"] else " (kho từ khóa iq trống — chạy `titi iq keywords`)"),
         f"- Từ khóa phụ: {', '.join(iq['secondary']) or '—'}",
         *([f"- Bỏ (không hợp truyện): " + "; ".join(f"{r['phrase']} ({r['why']})" for r in iq["rejected"][:6])] if iq.get("rejected") else []),
         "- Nhu cầu từ khóa là ước lượng từ gợi ý tìm kiếm, không phải lượng tìm kiếm thật.",
         f"- Giờ đăng đề xuất (giờ VN): {', '.join(fmt_window(w) for w in iq['post_windows']) or '—'} — {iq['post_note']}"]
    if not iq["has_rivals"]:
        L.append("- Chưa có dữ liệu đối thủ: phần khác biệt/cấu trúc chấm theo docs/AUDIT-DOI-THU.md")
    L += [f"- ⚠ {w}" for w in desc_warn]
    L += ["", "### Điểm từng phương án tiêu đề", "", "| # | Điểm | Tiêu đề | Lý do |", "|---|---|---|---|"]
    for s in iq["scores"]:
        mark = " ← chọn" if s["i"] == chosen else (" (điểm cao nhất)" if s["i"] == iq["best"] else "")
        L.append(f"| {s['i']}{mark} | {s['score']} | {s['title'].replace('|', '/')} | {'; '.join(s['reasons']).replace('|', '/')} |")
    L += ["", "Đổi tiêu đề: sửa câu móc (`titi hook <số truyện>`) rồi `titi seo <số truyện>`.", ""]
    return L
