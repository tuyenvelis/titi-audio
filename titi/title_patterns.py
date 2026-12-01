"""Khuôn câu tiêu đề học từ ~50 tiêu đề video THẮNG trong ngách (data/style/benchmark.json + data/iq/rivals) — chỉ học CẤU TRÚC.

`titi style titles` (hoặc `python -m titi.title_patterns`):
1. Gom tiêu đề: video thắng của benchmark + video đối thủ có lượt xem ≥ `min_ratio` lần trung vị kênh (đúng ngách truyện audio /
   truyện đọc; loại hoạt hình, phim, review manhwa). Bỏ nhãn kênh, tiền tố "[Truyện Audio…]", hashtag → phần câu móc.
2. Code đo độ dài phần câu móc (chữ, ký tự: p25–p75).
3. Một lượt model rút KHUÔN CÂU trừu tượng có chỗ trống ([ai], [làm điều gây ấm ức], [phản đòn cụ thể]…), mỗi khuôn kèm số tiêu đề khớp.
→ config/title_patterns.md (người đọc) + config/title_patterns.json (code đọc: khuôn, độ dài, tiêu đề mẫu cho phép thử xếp hạng).
"""
from __future__ import annotations

import glob
import json
import re
import statistics

from .util import ROOT, log, read_json, read_yaml, write_json, write_text

OUT_JSON = ROOT / "config" / "title_patterns.json"
OUT_MD = ROOT / "config" / "title_patterns.md"


def _settings() -> dict:
    return (read_yaml(ROOT / "config" / "thumb.yaml") or {}).get("title_patterns") or {}


def core(title: str) -> str:
    """Phần câu móc: bỏ [..], hashtag, nhãn kênh (đoạn chứa 'audio'/'đọc truyện'… sau dấu | hoặc :), lấy đoạn dài nhất."""
    t = re.sub(r"\[[^\]]*\]|#\S+", " ", title)
    parts = [x.strip(" |:-–!.") for x in re.split(r"\s*\|\|?\s*|\s[-–]\s|:\s", t) if x.strip(" |:-–!.")]
    S = _settings()
    noise = re.compile("|".join(S.get("label_words") or ["audio", "đọc truyện", "truyện audio", "full", "đêm khuya"]), re.I)
    keep = [p for p in parts if len(p.split()) >= 4 and not (noise.search(p) and len(p.split()) <= 5)]
    return max(keep or parts or [""], key=len).strip()


def collect() -> list[dict]:
    S = _settings()
    bad = re.compile("|".join(S.get("exclude") or ["hoạt hình", "phim", "vietsub", "manhwa", "review"]), re.I)
    seen, out = set(), []
    for v in (read_json(ROOT / "data" / "style" / "benchmark.json", default={}) or {}).get("videos") or []:
        c = core(v.get("title", ""))
        if c and c.lower() not in seen:
            seen.add(c.lower())
            out.append({"id": v.get("id"), "title": v.get("title"), "core": c, "ratio": v.get("outlier_ratio"), "src": "benchmark"})
    rows = []
    for f in glob.glob(str(ROOT / "data" / "iq" / "rivals" / "*.json")):
        vids = (read_json(f, default={}) or {}).get("videos") or {}
        vs = [(k, x.get("title", ""), max((s[1] for s in x.get("snaps") or []), default=0)) for k, x in vids.items()]
        vs = [x for x in vs if x[2] > 0]
        if len(vs) < int(S.get("min_channel_videos", 5)):
            continue
        med = statistics.median([x[2] for x in vs]) or 1
        rows += [(n / med, n, k, t) for k, t, n in vs if not bad.search(t)]
    rows.sort(reverse=True)
    for ratio, n, k, t in rows:
        if len(out) >= int(S.get("count", 50)):
            break
        if ratio < float(S.get("min_ratio", 3)) or n < int(S.get("min_views", 5000)):
            continue
        c = core(t)
        if c and len(c.split()) >= 4 and c.lower() not in seen:
            seen.add(c.lower())
            out.append({"id": k, "title": t, "core": c, "ratio": round(ratio, 1), "views": n, "src": "iq"})
    return out


def _q(xs, q):
    xs = sorted(xs)
    k = (len(xs) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(xs) - 1)
    return round(xs[lo] + (xs[hi] - xs[lo]) * (k - lo), 1)


PROMPT = """Dưới đây là {n} tiêu đề (phần câu móc) của các video truyện audio tiếng Việt có lượt xem vượt trội. Rút ra các KHUÔN CÂU
trừu tượng mà chúng dùng — chỉ cấu trúc, có chỗ trống trong ngoặc vuông, không giữ nội dung cụ thể. Ví dụ dạng khuôn:
"[ai] [làm điều gây ấm ức cho tôi], tôi liền [phản đòn cụ thể]", "Trọng sinh về [khoảnh khắc], tôi [làm gì]",
"Tưởng [tôi/nhân vật] [yếu thế], [kẻ ác] liền [bắt nạt], nào ngờ [sự thật/thân phận]".
Gộp khuôn gần nhau; 6–12 khuôn; mỗi khuôn ghi số tiêu đề khớp (đếm thật trong danh sách) và 1 dòng "khi nào dùng".

TIÊU ĐỀ:
{titles}

Trả JSON: {{"patterns": [{{"id": "P1", "template": "...", "count": 7, "when": "..."}}]}}"""


def build(cfg) -> dict:
    from .adapt.common import _complete
    from .llm import extract_json
    rows = collect()
    words = [len(r["core"].split()) for r in rows]
    chars = [len(r["core"]) for r in rows]
    length = {"words": {"p25": _q(words, .25), "median": _q(words, .5), "p75": _q(words, .75)},
              "chars": {"p25": _q(chars, .25), "median": _q(chars, .5), "p75": _q(chars, .75)}, "n": len(rows)}
    txt = _complete(cfg, PROMPT.format(n=len(rows), titles="\n".join(f"- {r['core']}" for r in rows)), "",
                    _settings().get("model", "sonnet"))
    pats = (extract_json(txt) or {}).get("patterns") or []
    out = {"source": "data/style/benchmark.json + data/iq/rivals (lượt xem ≥ min_ratio × trung vị kênh)", "length": length,
           "patterns": pats, "titles": rows}
    write_json(OUT_JSON, out)
    md = ["# Khuôn câu tiêu đề (học từ tiêu đề video thắng — chỉ cấu trúc)", "",
          f"Nguồn: {len(rows)} tiêu đề thắng (benchmark + titi iq). Sinh bằng `titi style titles`; đừng sửa tay, chạy lại.", "",
          f"Độ dài phần câu móc: {length['words']['p25']}–{length['words']['p75']} chữ (trung vị {length['words']['median']}), "
          f"{length['chars']['p25']}–{length['chars']['p75']} ký tự.", "", "## Khuôn", ""]
    md += [f"- **{p.get('id')}** `{p.get('template')}` — {p.get('count')} tiêu đề · {p.get('when', '')}" for p in pats]
    md += ["", "## Tiêu đề nguồn (phần câu móc)", ""] + [f"- {r['core']}" for r in rows]
    write_text(OUT_MD, "\n".join(md) + "\n")
    log(f"✔ {len(pats)} khuôn từ {len(rows)} tiêu đề · độ dài {length['words']['p25']}–{length['words']['p75']} chữ → {OUT_MD.name}")
    return out


def load() -> dict:
    return read_json(OUT_JSON, default={}) or {}


if __name__ == "__main__":
    from .config import load as cload
    build(cload())
