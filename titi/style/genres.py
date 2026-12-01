"""Gói thể loại (`titi style genres`) — config/genres/<gói>.md, rút từ data/style/benchmark.json; và pick(motifs).

- pick(motifs): motif của bible/content_facts (vd "trọng_sinh_báo_thù") → gói thể loại (config/style.yaml → motif_to_genre,
  dự phòng motif_keywords). Prompt chuyển thể sẽ nhận nội dung gói (việc nối vào prompt do bước adapt làm).
- build(cfg): mỗi gói một lượt LLM (model_main) từ số đo + mẫu hook TRỪU TƯỢNG của video cùng thể loại; phần "Căn cứ" và bảng số
  do code viết. Cập nhật config/style.yaml → genre_keywords (từ khóa thể loại trong tiêu đề video vượt trội, cho câu móc tiêu đề).
"""
from __future__ import annotations

import json
import re
import time
from collections import Counter
from datetime import date
from pathlib import Path

from ..config import Config
from ..seo import ascii_fold
from ..util import ROOT, TitiError, log, nfc, read_json, write_json, write_text
from .benchmark import (BENCH_PATH, GENRE_KEYS, LLMBudget, _prompt, classify_genre, iq_candidates, is_story, load_benchmark,
                        style_cfg)

GENRE_DIR = ROOT / "config" / "genres"
KW_BEGIN = "# >>> genre_keywords (titi style genres tự ghi — đừng sửa tay trong khối này)"
KW_END = "# <<< genre_keywords"


def _key(s: str) -> str:
    """'Trọng sinh báo-thù' → 'trong_sinh_bao_thu'."""
    return re.sub(r"[^a-z0-9]+", "_", ascii_fold(nfc(str(s))).lower()).strip("_")


def pick(motifs, scfg: dict | None = None) -> dict | None:
    """motifs (list hoặc chuỗi) → {genre, name, path, text, matched} hoặc None khi không khớp gói nào.
    Khớp đúng tên (motif_to_genre) được 3 điểm, khớp từ khóa (motif_keywords) 1 điểm; hòa → theo genres.priority."""
    scfg = scfg or style_cfg()
    if isinstance(motifs, str):
        motifs = [motifs]
    exact = {_key(k): v for k, v in (scfg.get("motif_to_genre") or {}).items()}
    kws = scfg.get("motif_keywords") or {}
    order = (scfg.get("genres") or {}).get("priority") or list(GENRE_KEYS)
    score, matched = Counter(), {}
    for m in motifs or []:
        k = _key(m)
        if not k:
            continue
        if k in exact:
            score[exact[k]] += 3
            matched.setdefault(exact[k], []).append(str(m))
            continue
        for g in order:
            if any(w in k for w in kws.get(g, [])):
                score[g] += 1
                matched.setdefault(g, []).append(str(m))
                break
    if not score:
        return None
    best = max(score, key=lambda g: (score[g], -order.index(g) if g in order else -99))
    p = GENRE_DIR / f"{best}.md"
    return {"genre": best, "name": ((scfg.get("genres") or {}).get(best) or {}).get("name", best), "path": str(p.relative_to(ROOT)),
            "text": p.read_text(encoding="utf-8") if p.exists() else "", "matched": matched[best]}


# ---------------------------------------------------------------- từ khóa thể loại trong tiêu đề
_SHELL = {"truyện", "audio", "full", "trọn", "bộ", "trọn bộ", "đọc", "kể", "chuyện", "số", "hay", "nhất", "mới", "đêm", "khuya", "nghe"}
_STOP = {"tôi", "của", "và", "là", "cho", "các", "những", "một", "đã", "bị", "được", "khi", "lại", "cả", "nào", "ngờ", "thì", "mà",
         "với", "vào", "ra", "đi", "này", "đó", "không", "có", "để", "rồi", "liền", "ai", "lên", "về", "sau", "trước", "ở", "anh", "cô",
         "em", "chị", "ta", "họ", "nó", "vừa", "đang", "sẽ", "còn", "luôn", "cũng", "như", "thế"}


def title_keywords(titles: list[str], channels: list[str], genre_words: list[str], top: int = 12, min_titles: int = 3) -> list[str]:
    """Cụm 2–3 từ lặp lại (≥ min_titles tiêu đề) trong tiêu đề video vượt trội của một thể loại + từ thể loại có xuất hiện.
    Bỏ vỏ (truyện, audio, full…), tên kênh, số, hashtag; cụm toàn từ dừng bị bỏ."""
    chan_tokens = {w for c in channels for w in nfc(c).lower().split()}
    cnt: Counter = Counter()
    for t in titles:
        t = nfc(t).lower()
        t = re.sub(r"#\S+|\d+", " ", t)
        segs = re.split(r"[|\[\]\(\)\-–,.!?:;\"'“”…]+", t)
        seen = set()
        for seg in segs:
            ws = [w for w in seg.split() if w]
            for n in (2, 3):
                for i in range(len(ws) - n + 1):
                    g = ws[i:i + n]
                    if any(w in _SHELL or w in chan_tokens for w in g) or all(w in _STOP for w in g):
                        continue
                    if g[0] in _STOP or g[-1] in _STOP:
                        continue
                    seen.add(" ".join(g))
        cnt.update(seen)
    low = [nfc(t).lower() for t in titles]
    base = [w for w in genre_words if sum(1 for t in low if nfc(w).lower() in t) >= 1]
    base.sort(key=lambda w: -sum(1 for t in low if nfc(w).lower() in t))
    gw_tokens = {w for x in genre_words for w in nfc(x).lower().split()}   # mảnh của từ thể loại ("kim thật", "nhà hào") → bỏ
    rep = [g for g, c in cnt.most_common() if c >= min_titles and not (set(g.split()) & gw_tokens)]
    out: list[str] = []
    for w in base + rep:
        if w not in out and not any(w in o or o in w for o in out if len(o.split()) > 1 and len(w.split()) > 1):
            out.append(w)
    return out[:top]


def genre_keywords(scfg: dict, bench_videos: list[dict]) -> dict:
    """Từ khóa theo gói từ tiêu đề video vượt trội (dữ liệu titi iq, không tốn quota) + tiêu đề trong benchmark."""
    b, g = scfg["bench"], scfg["genres"]
    pool, _ = iq_candidates(b, "", date.today())
    pool = [c for c in pool if c["ratio"] >= b["outlier_x"] and is_story(c["title"], b)]
    out = {}
    for k in GENRE_KEYS:
        titles = [c["title"] for c in pool if classify_genre(c["title"], g) == k]
        titles += [v["title"] for v in bench_videos if v.get("genre") == k and v["title"] not in titles]
        chans = [c["channel"] for c in pool] + [v.get("channel", "") for v in bench_videos]
        out[k] = {"n_titles": len(titles), "keywords": title_keywords(titles, chans, g.get(k, {}).get("title_words", []))}
    return out


def write_genre_keywords(kw: dict, path: Path | None = None) -> None:
    import yaml
    path = path or ROOT / "config" / "style.yaml"
    s = path.read_text(encoding="utf-8")
    body = yaml.safe_dump({"genre_keywords": {k: v["keywords"] for k, v in kw.items()}}, allow_unicode=True, sort_keys=False,
                          default_flow_style=None, width=200)
    note = (f"# từ khóa thể loại người nghe hay gặp trong tiêu đề video vượt trội (n tiêu đề: "
            + ", ".join(f"{k} {v['n_titles']}" for k, v in kw.items()) + f"; {date.today().isoformat()})\n")
    block = f"{KW_BEGIN}\n{note}{body}{KW_END}\n"
    if KW_BEGIN in s and KW_END in s:
        a = s.index(KW_BEGIN)
        z = s.index(KW_END) + len(KW_END)
        s = s[:a] + block.rstrip("\n") + s[z:]
    else:
        s = s.rstrip("\n") + "\n\n" + block
    path.write_text(s, encoding="utf-8", newline="\n")


# ---------------------------------------------------------------- gói
def _slim(agg: dict) -> dict:
    keep = ("dialogue_share_sent", "dialogue_share_syl", "sentence_syl_median", "attribution_truoc", "attribution_sau",
            "attribution_goi", "attribution_ngucanh", "opening_entities_120s", "opening_entities_300syl", "cliff_gap_median_s",
            "cliff_per_10min", "cliff_first_s", "conflict_onset_s", "hook_sentences", "hook_seconds", "escalations", "reversals")
    out = {k: {x: agg[k][x] for x in ("n", "p25", "median", "p75")} for k in keep if k in agg}
    for k in ("hook_flags_share", "hook_opens_with", "ending_kind", "ending_lesson_share", "beat_first_pos"):
        if k in agg:
            out[k] = agg[k]
    return out


def _fmt(d: dict | None, unit: str = "") -> str:
    if not d or d.get("n", 0) == 0 or d.get("median") is None:
        return "chưa đo"
    f = lambda x: f"{x:g}"  # noqa: E731
    return f"{f(d['median'])}{unit} (p25–p75 {f(d['p25'])}–{f(d['p75'])}{unit}, n={d['n']})"


def header(gkey: str, name: str, bg: dict, videos: list[dict], few: int) -> str:
    n = bg.get("n", 0)
    chans = sorted({v.get("channel", "") for v in videos})
    lines = [f"# Gói thể loại: {name}", "",
             f"<!-- titi style genres tự sinh từ data/style/benchmark.json ({date.today().isoformat()}); sửa bằng cách dựng lại, không sửa tay -->",
             "", "## Căn cứ",
             f"- {n} video thắng cùng thể loại ({len(chans)} kênh) trong benchmark; số đo theo phân phối từng video.",
             ]
    if n < few:
        lines.append(f"- **Ít mẫu (n={n} < {few})**: xem các hướng dẫn dưới đây là gợi ý, ưu tiên số đo chung của benchmark khi mâu thuẫn.")
    lines += [
        f"- Xung đột chính lộ rõ sau: {_fmt(bg.get('conflict_onset_s'), ' s')} tính từ đầu truyện.",
        f"- Hook: {_fmt(bg.get('hook_sentences'), ' câu')}, {_fmt(bg.get('hook_seconds'), ' s')}.",
        f"- Tên riêng + thuật ngữ trong 2 phút đầu: {_fmt(bg.get('opening_entities_120s'))}; trong 300 âm tiết đầu: {_fmt(bg.get('opening_entities_300syl'))}.",
        f"- Khoảng cách giữa hai câu treo: {_fmt(bg.get('cliff_gap_median_s'), ' s')}; câu treo/10 phút: {_fmt(bg.get('cliff_per_10min'))}.",
        f"- Tỉ lệ câu thoại: {_fmt(bg.get('dialogue_share_sent'))}; độ dài câu (trung vị âm tiết): {_fmt(bg.get('sentence_syl_median'))}.",
        f"- Số nấc leo thang: {_fmt(bg.get('escalations'))}; đảo chiều: {_fmt(bg.get('reversals'))}.",
        "",
    ]
    return "\n".join(lines)


def build(cfg: Config) -> dict:
    t0 = time.time()
    scfg = style_cfg()
    b = scfg["bench"]
    d = load_benchmark()
    used = int(((d.get("runs") or {}).get("bench") or {}).get("llm_calls", 0))
    budget = LLMBudget(max(0, int(b["llm_budget"]) - used))
    few = 3
    allslim = _slim(d["aggregate"])
    GENRE_DIR.mkdir(parents=True, exist_ok=True)
    made = {}
    from .benchmark import ask_text
    for k in GENRE_KEYS:
        name = (scfg["genres"].get(k) or {}).get("name", k)
        vids = [v for v in d["videos"] if v.get("genre") == k]
        bg = d["by_genre"].get(k) or {"n": 0}
        data = {"n": len(vids), "so_do": _slim(bg) if vids else {},
                "hook_tung_video": [{"mo_bang": v["measures"]["hook"]["opens_with"],
                                     "co": {f: v["measures"]["hook"][f] for f in ("concrete_image", "conflict", "stakes", "open_question", "first_person")},
                                     "mau": v["measures"]["hook"]["pattern"], "so_cau": v["measures"]["hook"]["sentences"],
                                     "van_an": v["measures"]["hook"]["has_summary_blurb"],
                                     "moc_cau_truc": v["measures"]["structure"]["beats"], "ket": v["measures"]["structure"]["ending"]}
                                    for v in vids]}
        few_note = (f"Thể loại này chỉ có {len(vids)} video (< {few}): nói rõ trong mục nào là suy từ ít mẫu."
                    if len(vids) < few else "")
        prompt = _prompt("style_genre", GENRE_NAME=name, N=len(vids), FEW_NOTE=few_note,
                         GENRE_DATA=json.dumps(data, ensure_ascii=False), ALL_DATA=json.dumps(allslim, ensure_ascii=False))
        body = ask_text(cfg, budget, prompt, what=f"genre:{k}", model=b.get("model_main", ""),
                        validate=lambda t: [t.index(h) for h in ("## Mở đầu", "## Leo thang", "## Câu treo", "## Kết")])
        body = body[body.index("## Mở đầu"):].strip()
        text = header(k, name, bg, vids, few) + body + "\n"
        write_text(GENRE_DIR / f"{k}.md", text)
        made[k] = {"n": len(vids), "path": str((GENRE_DIR / f"{k}.md").relative_to(ROOT))}
        log(f"  ✔ config/genres/{k}.md (n={len(vids)})")
    kw = genre_keywords(scfg, d["videos"])
    write_genre_keywords(kw)
    log("  ✔ config/style.yaml → genre_keywords")
    d.setdefault("runs", {})["genres"] = {"date": date.today().isoformat(), "llm_calls": budget.used,
                                          "seconds": round(time.time() - t0), "packs": made}
    write_json(BENCH_PATH, d)
    log(f"✔ 5 gói thể loại — LLM {budget.used} lượt, {round(time.time() - t0)} s")
    return made
