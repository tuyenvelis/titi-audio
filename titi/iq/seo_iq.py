"""Phần titi iq trong `titi seo`: CHỈ từ khóa (chính/phụ → tag, mô tả) và giờ đăng đề xuất. Tiêu đề = câu móc (titi hook),
iq không chấm tiêu đề (chủ kênh 02/12/2026)."""
from __future__ import annotations

from ..config import Config
from ..util import read_json
from .common import iq_dir, settings
from .keywords import store_load
from .rivals import own_hours
from .titles import best_hours, fmt_window, pick_keywords


def analyze(cfg: Config, keywords: list[str], motifs: list[str], *, store: dict | None = None,
            rivals: dict | None = None, corpus: dict | None = None) -> dict:
    """keywords: từ khóa nháp (seo_draft). corpus (titles.story_corpus): chỉ giữ từ khóa hợp truyện.
    Trả {primary, secondary, candidates, rejected, post_windows, post_note, has_rivals, store_size}."""
    S = settings(cfg)
    store = store_load() if store is None else store
    rivals = (read_json(iq_dir() / "rivals_latest.json", default={}) or {}) if rivals is None else rivals
    kw = pick_keywords(motifs, keywords, store, S["intent_words"], int(S["secondary_max"]), corpus=corpus)
    windows = rivals.get("post_windows") or []
    if not windows:
        own = own_hours()
        windows = best_hours([], own, int(S["post_windows"]), float(S["own_weight"])) if own else []
    return {"primary": kw["primary"], "secondary": kw["secondary"], "candidates": kw["candidates"], "rejected": kw.get("rejected", []),
            "post_windows": windows, "post_note": ("từ giờ đăng video vượt trội đối thủ" + (" + kênh mình" if any(w.get("own") for w in windows) else "")
                                                   + f" (dữ liệu {rivals.get('date')})") if rivals.get("post_windows") else
            ("từ video kênh mình" if windows else "chưa có dữ liệu (chạy `titi iq rivals` / `titi iq audit`)"),
            "has_rivals": bool(rivals.get("titles")), "store_size": len(store)}


def md_section(iq: dict, desc_warn: list[str]) -> list[str]:
    return ["## SEO (titi iq: từ khóa, tag, mô tả, giờ đăng)", "",
            f"- Từ khóa chính: **{iq['primary'] or '—'}**" + ("" if iq["store_size"] else " (kho từ khóa iq trống — chạy `titi iq keywords`)"),
            f"- Từ khóa phụ: {', '.join(iq['secondary']) or '—'}",
            *([f"- Bỏ (không hợp truyện): " + "; ".join(f"{r['phrase']} ({r['why']})" for r in iq["rejected"][:6])] if iq.get("rejected") else []),
            "- Nhu cầu từ khóa là ước lượng từ gợi ý tìm kiếm, không phải lượng tìm kiếm thật.",
            f"- Giờ đăng đề xuất (giờ VN): {', '.join(fmt_window(w) for w in iq['post_windows']) or '—'} — {iq['post_note']}",
            *[f"- ⚠ {w}" for w in desc_warn], ""]
