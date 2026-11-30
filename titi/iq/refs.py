"""Đoạn tham chiếu tiêu đề cho SEO nháp sau G2 (prompts/adapt_seo.md → {{TITLE_REFS}}, titi/adapt seo_draft): tiêu đề vượt trội gần nhất của đối thủ, motif + mẫu
đang thắng. Chỉ để học CẤU TRÚC — không chép nguyên văn. Chưa có dữ liệu `titi iq rivals` → chuỗi báo chưa có."""
from __future__ import annotations

from ..util import read_json
from .common import contains_phrase, fold_words, iq_dir

EMPTY = "(chưa có dữ liệu đối thủ — chạy `titi iq rivals`)"


def title_refs(cfg=None, motifs: list[str] | None = None, n: int = 6, data: dict | None = None) -> str:
    d = data if data is not None else (read_json(iq_dir() / "rivals_latest.json", default={}) or {})
    rows = list(d.get("outliers") or []) + [w for w in d.get("winners") or [] if w.get("id") not in {o.get("id") for o in d.get("outliers") or []}]
    if not rows:
        return EMPTY
    mw = [m.replace("_", " ") for m in motifs or []]

    def rel(r: dict) -> int:   # ưu tiên tiêu đề cùng motif với truyện
        return sum(1 for m in mw if fold_words(m) and contains_phrase(r["title"], m))

    rows.sort(key=lambda r: (-rel(r), -(r.get("x_median") or 0)))
    L = [f"Tiêu đề đang thắng của kênh cùng ngách (dữ liệu {d.get('date', '?')}; × = số lần trung vị view của kênh đó).",
         "CHỈ học cấu trúc, nhịp chữ, từ khóa — KHÔNG chép nguyên văn, không dùng lại cụm 4 từ liên tiếp của họ:"]
    L += [f"- {r['title']}  (×{r.get('x_median')})" for r in rows[:n]]
    if d.get("structures"):
        L.append("Mẫu tiêu đề thắng: " + ", ".join(f"{s['structure']} ({round(100 * s['share'])} %)" for s in d["structures"][:3]))
    if d.get("ngrams"):
        L.append("Motif/cụm đang thắng: " + ", ".join(g["display"] for g in d["ngrams"][:8]))
    return "\n".join(L)
