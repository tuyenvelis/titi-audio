"""Phân tích tiêu đề (thuần, không gọi mạng): gom n-gram motif, phân loại cấu trúc, chấm phương án tiêu đề,
chọn từ khóa chính/phụ cho truyện, đề xuất giờ đăng."""
from __future__ import annotations

import re
from collections import Counter, defaultdict

from ..util import nfc
from .common import STOP, contains_phrase, fold, fold_words, strip_label


# ---------------- n-gram motif ----------------
def ngrams(title: str, nmin: int = 2, nmax: int = 4) -> set[str]:
    """n-gram từ đã bỏ dấu (gom 'Mẹ Chồng' / 'me chong'), bỏ n-gram mở đầu/kết thúc bằng từ dừng, bỏ số."""
    w = fold_words(strip_label(title))
    out = set()
    for n in range(nmin, nmax + 1):
        for i in range(len(w) - n + 1):
            g = w[i : i + n]
            if g[0] in STOP or g[-1] in STOP or any(x.isdigit() for x in g):
                continue
            out.add(" ".join(g))
    return out


def display_forms(titles: list[str], nmin: int = 2, nmax: int = 4) -> dict[str, str]:
    """n-gram bỏ dấu → dạng có dấu gặp nhiều nhất (để hiển thị)."""
    forms: dict[str, Counter] = defaultdict(Counter)
    for t in titles:
        toks = re.findall(r"\w+", strip_label(nfc(t)))
        f = [fold(x) for x in toks]
        for n in range(nmin, nmax + 1):
            for i in range(len(toks) - n + 1):
                forms[" ".join(f[i : i + n])][" ".join(toks[i : i + n]).lower()] += 1
    return {k: c.most_common(1)[0][0] for k, c in forms.items()}


def winning_ngrams(winners: list[str], others: list[str], nmin: int = 2, nmax: int = 4, top: int = 15, min_count: int = 2) -> list[dict]:
    """n-gram hay gặp trong tiêu đề vượt trội. lift = tỉ lệ trong nhóm thắng / tỉ lệ trong toàn bộ."""
    if not winners:
        return []
    wc = Counter(g for t in winners for g in ngrams(t, nmin, nmax))
    allc = Counter(g for t in winners + others for g in ngrams(t, nmin, nmax))
    nw, na = len(winners), len(winners) + len(others)
    disp = display_forms(winners + others, nmin, nmax)
    rows = []
    for g, c in wc.items():
        if c < min_count:
            continue
        lift = (c / nw) / (allc[g] / na)
        rows.append({"ngram": g, "display": disp.get(g, g), "count": c, "total": allc[g], "lift": round(lift, 2),
                     "score": round(c * lift * (1 + 0.15 * (len(g.split()) - 2)), 2)})
    rows.sort(key=lambda r: -r["score"])
    # bỏ n-gram con đã nằm trong n-gram dài hơn có cùng số lần
    keep: list[dict] = []
    for r in rows:
        if any(f" {r['ngram']} " in f" {k['ngram']} " and k["count"] >= r["count"] for k in keep):
            continue
        keep.append(r)
    return keep[:top]


# ---------------- cấu trúc tiêu đề ----------------
FIRST_PERSON = {"toi", "em", "minh", "con"}


def structures(title: str) -> set[str]:
    """Nhãn cấu trúc: xung_đột_phản_đòn ('…, Tôi …'), ngôi_thứ_nhất, có_số, câu_hỏi, trích_thoại, mốc_thời_gian, kết_quả."""
    t = strip_label(nfc(title))
    f = fold(t)
    w = fold_words(t)
    out = set()
    parts = [p.strip() for p in re.split(r"[,;–—-]", t) if p.strip()]
    if len(parts) >= 2 and any(fold_words(p)[:1] and fold_words(p)[0] in FIRST_PERSON for p in parts[1:]):
        out.add("xung_đột_phản_đòn")
    if any(x in FIRST_PERSON for x in w[:6]) or "toi" in w:
        out.add("ngôi_thứ_nhất")
    if re.search(r"\d", t) or re.search(r"\b(mot|hai|ba|nam|muoi|tram|nghin|ty|trieu)\b", f):
        out.add("có_số")
    if "?" in t:
        out.add("câu_hỏi")
    if re.search(r"[\"“”'‘’«»]", t):
        out.add("trích_thoại")
    if re.search(r"\b(nam sau|ngay sau|thang sau|nam truoc|dem|giua dem|ngay cuoi)\b", f):
        out.add("mốc_thời_gian")
    if re.search(r"\b(ket cuc|cuoi cung|hoi han|qua bao|tra gia|sung so|chet lang|bang hoang)\b", f):
        out.add("kết_quả")
    return out or {"kể_thẳng"}


def structure_stats(winners: list[str], others: list[str]) -> list[dict]:
    """Mỗi cấu trúc: tỉ lệ trong nhóm thắng so với toàn bộ (lift)."""
    if not winners:
        return []
    wc = Counter(s for t in winners for s in structures(t))
    ac = Counter(s for t in winners + others for s in structures(t))
    nw, na = len(winners), len(winners) + len(others)
    rows = [{"structure": s, "count": wc[s], "share": round(wc[s] / nw, 2), "lift": round((wc[s] / nw) / (ac[s] / na), 2)} for s in wc]
    rows.sort(key=lambda r: (-r["lift"] * r["share"], -r["count"]))
    return rows


# ---------------- độ giống ----------------
def similarity(a: str, b: str) -> float:
    """Jaccard trên tập từ đã bỏ dấu (bỏ nhãn số, bỏ từ dừng)."""
    A = {x for x in fold_words(strip_label(a)) if x not in STOP}
    B = {x for x in fold_words(strip_label(b)) if x not in STOP}
    if not A or not B:
        return 0.0
    return len(A & B) / len(A | B)


def max_similarity(title: str, others: list[str]) -> tuple[float, str]:
    best, who = 0.0, ""
    for o in others:
        s = similarity(title, o)
        if s > best:
            best, who = s, o
    return round(best, 2), who


# ---------------- chấm phương án tiêu đề ----------------
def score_title(title: str, *, label: str, primary: str, intent_words: list[str], own_titles: list[str], rival_titles: list[str],
                win_structures: list[dict] | None = None, errors: list[str] | None = None, S: dict | None = None) -> dict:
    """Điểm 0–100 + lý do. Thành phần: từ khóa chính trong 45 ký tự đầu (30), từ search intent (15), độ dài phần móc (15),
    khác tiêu đề cũ của kênh + đối thủ (20), giống cấu trúc tiêu đề vượt trội (20). Sai luật tiêu đề → −40."""
    S = S or {}
    zone = int(S.get("hook_zone", 45))
    lo, hi = S.get("hook_len_good", [30, 72])
    sim_max = float(S.get("similar_max", 0.6))
    t = nfc(title).strip()
    hook = t[: -len(label)].strip() if label and t.endswith(label) else strip_label(t)
    hook = re.sub(r"^\s*\[[^\]]*\]\s*", "", hook)   # tiền tố cố định "[Truyện Audio Full]" không tính vào phần móc / vùng 45 ký tự
    t = re.sub(r"^\s*\[[^\]]*\]\s*", "", t)
    reasons: list[str] = []
    pts = 0.0
    # 1. từ khóa chính
    if primary and contains_phrase(t[:zone], primary):
        pts += 30
        reasons.append(f"+30 từ khóa chính «{primary}» trong {zone} ký tự đầu")
    elif primary and contains_phrase(t, primary):
        pts += 12
        reasons.append(f"+12 có «{primary}» nhưng sau ký tự {zone}")
    elif primary:
        reasons.append(f"+0 thiếu từ khóa chính «{primary}»")
    # 2. search intent
    hit = [w for w in intent_words if contains_phrase(hook, w)]
    if hit:
        pts += 15
        reasons.append(f"+15 từ search intent: {', '.join(hit[:3])}")
    else:
        reasons.append("+0 không có từ search intent")
    # 3. độ dài phần móc
    L = len(hook)
    if lo <= L <= hi:
        pts += 15
        reasons.append(f"+15 móc dài {L} ký tự (tốt {lo}–{hi})")
    else:
        k = max(0.0, 1 - min(abs(L - lo), abs(L - hi)) / 25)
        pts += round(15 * k, 1)
        reasons.append(f"+{round(15 * k, 1)} móc dài {L} ký tự (tốt {lo}–{hi})")
    # 4. khác biệt
    s_own, w_own = max_similarity(t, own_titles)
    s_riv, w_riv = max_similarity(t, rival_titles)
    s = max(s_own, s_riv)
    d = round(20 * (1 - min(1.0, s / max(sim_max, 0.01))) if s < sim_max else 0.0, 1)
    pts += d
    if s >= sim_max:
        reasons.append(f"+0 giống {'tiêu đề cũ' if s_own >= s_riv else 'đối thủ'} {s}: «{(w_own if s_own >= s_riv else w_riv)[:50]}»")
    else:
        reasons.append(f"+{d} khác biệt (giống nhất {s})")
    # 5. cấu trúc thắng
    st = structures(t)
    if win_structures:
        best = max((w for w in win_structures if w["structure"] in st), key=lambda w: w["lift"] * w["share"], default=None)
        if best:
            v = round(min(20.0, 20 * best["share"] * min(best["lift"], 2.0) / 1.0), 1)
            pts += v
            reasons.append(f"+{v} cấu trúc {best['structure']} (đối thủ: {round(100 * best['share'])} % video vượt trội, lift {best['lift']})")
        else:
            reasons.append(f"+0 cấu trúc {', '.join(sorted(st))} không nằm trong nhóm thắng")
    else:
        v = 12.0 if "xung_đột_phản_đòn" in st else 6.0 if "ngôi_thứ_nhất" in st else 0.0
        pts += v
        reasons.append(f"+{v} cấu trúc {', '.join(sorted(st))} (chưa có số liệu đối thủ — theo docs/AUDIT-DOI-THU.md)")
    if errors:
        pts -= 40
        reasons.append(f"−40 sai luật: {'; '.join(errors)}")
    return {"score": round(max(0.0, min(100.0, pts)), 1), "reasons": reasons, "structures": sorted(st), "similar": s}


# ---------------- độ liên quan của từ khóa với truyện ----------------
# từ "vỏ" của cụm tìm kiếm (không nói gì về nội dung truyện) — bỏ khi xét lõi
GENERIC = set("truyen audio full tron bo dem khuya hay nhat moi nghe ke chuyen phan tap review ve ban video phim cuc sieu "
              "radio tieu thuyet vietsub giong noi ai".split())
# quan hệ hôn nhân: chỉ hợp khi gia phả truyện có hôn nhân (bible.family.marriages) — truyện công sở không có "mẹ chồng"
KIN_MARRIAGE = {"me chong", "bo chong", "nang dau", "con dau", "con re", "o re", "em chong", "chi dau", "nha chong", "me vo", "bo vo",
                "chong cu", "vo cu", "ly hon", "tieu tam", "ngoai tinh", "thong gia", "hon nhan"}


def keyword_core(phrase: str) -> list[str]:
    """Lõi nội dung của cụm từ khóa: từ đã bỏ dấu, bỏ từ dừng + từ vỏ ('truyện', 'trọn bộ', 'full'…)."""
    return [w for w in fold_words(phrase) if w not in STOP and w not in GENERIC]


def story_corpus(texts: list[str], family: dict | None = None) -> dict:
    """Vốn từ của truyện (bible, kịch bản, tiêu đề R3…) để xét từ khóa: từ + cặp từ liền nhau (bỏ dấu), có hôn nhân không."""
    words: set[str] = set()
    bigrams: set[str] = set()
    for t in texts:
        for seq in (fold_words(str(t).replace("_", " ")),):
            seq2 = [w for w in seq if w not in STOP]
            words.update(seq)
            for s in (seq, seq2):
                bigrams.update(f"{a} {b}" for a, b in zip(s, s[1:]))
    married = None
    if isinstance(family, dict) and "marriages" in family:
        married = bool(family.get("marriages"))
    return {"words": words, "bigrams": bigrams, "married": married}


def relevant(phrase: str, corpus: dict | None) -> tuple[bool, str]:
    """Cụm từ khóa có hợp truyện không (không LLM). Lõi rỗng (chỉ 'truyện trọn bộ') → không (không nói gì về truyện).
    Lõi phải ghép được từ các CẶP từ có trong truyện (tối đa max(1, số từ lõi // 3) từ lẻ — 'mẹ chồng' cần đúng cụm 'mẹ chồng',
    không chấp nhận 'mẹ' và 'chồng' rời rạc). Cụm quan hệ hôn nhân cần gia phả có hôn nhân. Trả (đạt, lý do)."""
    if corpus is None:
        return True, ""
    core = keyword_core(phrase)
    if not core:
        return False, "chỉ có từ vỏ (truyện/trọn bộ/full…)"
    joined = " ".join(core)
    kin = [k for k in KIN_MARRIAGE if f" {k} " in f" {joined} "]
    if kin and corpus.get("married") is False:
        return False, f"«{kin[0]}» nhưng truyện không có hôn nhân"
    W, B = corpus["words"], corpus["bigrams"]
    n = len(core)
    # DP: ít từ lẻ nhất để phủ lõi bằng cặp có trong truyện (từ lẻ phải có trong truyện)
    INF = 10 ** 6
    best = [0] + [INF] * n
    for i in range(1, n + 1):
        if core[i - 1] in W:
            best[i] = min(best[i], best[i - 1] + 1)
        if i >= 2 and f"{core[i - 2]} {core[i - 1]}" in B:
            best[i] = min(best[i], best[i - 2])
    if best[n] >= INF:
        miss = [w for w in core if w not in W]
        return False, f"truyện không có «{' '.join(miss) or joined}»"
    if best[n] > max(1, n // 3):
        return False, f"truyện không có cụm «{joined}»"
    return True, ""


# ---------------- từ khóa chính / phụ của truyện ----------------
def pick_keywords(motifs: list[str], option_keywords: list[str], store: dict, intent_words: list[str], n_secondary: int = 4,
                  corpus: dict | None = None) -> dict:
    """Ứng viên: từ khóa của các phương án tiêu đề + motif (bible.motif_tags) + cụm trong kho titi iq liên quan tới chúng.
    corpus (story_corpus) → bỏ mọi cụm không hợp truyện (relevant): không bao giờ chọn cụm có thực thể truyện không có.
    Chính = điểm kho cao nhất (chưa có trong kho thì: từ khóa phương án gặp nhiều nhất). Phụ = 2–4 cụm kế tiếp, khác chính."""
    seeds = [k.strip() for k in option_keywords if k and k.strip()] + [m.replace("_", " ").strip() for m in motifs if m and str(m).strip()]
    seeds = list(dict.fromkeys(seeds))
    seed_words = [set(keyword_core(s)) for s in seeds]   # lõi: seed 'trọn bộ' không kéo theo mọi cụm '… trọn bộ' của kho
    cands: dict[str, dict] = {}
    rejected: list[dict] = []
    for k, v in (store or {}).items():
        w = set(k.split()) - STOP
        rel = sum(1 for sw in seed_words if sw and sw <= w)   # cụm kho chứa đủ từ của bao nhiêu ứng viên
        if rel:
            ok, why = relevant(v["phrase"], corpus)
            if not ok:
                rejected.append({"phrase": v["phrase"], "why": why})
                continue
        if rel:
            # khớp nhiều motif/từ khóa của truyện hơn → liên quan hơn; cụm chỉ có dạng không dấu → kém hợp làm tag/tiêu đề
            sc = float(v.get("score") or 0) + 12 * (rel - 1) - (8 if v["phrase"] == fold(v["phrase"]) else 0)
            cands[k] = {"phrase": v["phrase"], "score": round(sc, 1), "label": v.get("label", ""), "from": "kho iq"}
    counts = Counter(fold(k) for k in option_keywords if k)
    for s in seeds:
        k = fold(s)
        if k in cands:
            continue
        ok, why = relevant(store[k]["phrase"] if k in (store or {}) else s, corpus)
        if not ok:
            rejected.append({"phrase": s, "why": why})
            continue
        if k in (store or {}):
            v = store[k]
            cands[k] = {"phrase": v["phrase"], "score": float(v.get("score") or 0), "label": v.get("label", ""), "from": "kho iq"}
        elif k not in cands:
            base = 20.0 + 10 * counts.get(k, 0) + (10 if any(contains_phrase(s, w) for w in intent_words) else 0)
            cands[k] = {"phrase": s, "score": base, "label": "chưa đo", "from": "phương án tiêu đề" if k in counts else "motif"}
    ranked = sorted(cands.values(), key=lambda c: -c["score"])
    if not ranked:
        return {"primary": "", "secondary": [], "candidates": [], "rejected": rejected}
    primary = ranked[0]
    sec = []
    for c in ranked[1:]:
        if contains_phrase(c["phrase"], primary["phrase"]) and contains_phrase(primary["phrase"], c["phrase"]):
            continue
        if any(fold(c["phrase"]) == fold(x["phrase"]) for x in sec):
            continue
        sec.append(c)
        if len(sec) >= n_secondary:
            break
    return {"primary": primary["phrase"], "secondary": [c["phrase"] for c in sec], "candidates": ranked[:10], "rejected": rejected}


def check_description(line1: str, summary: str, primary: str, secondary: list[str]) -> list[str]:
    """Chỉ kiểm, không viết lại tóm tắt."""
    warn = []
    if primary and not contains_phrase(line1, primary):
        warn.append(f"dòng đầu mô tả thiếu từ khóa chính «{primary}»")
    miss = [s for s in secondary if not contains_phrase(summary, s) and not contains_phrase(line1, s)]
    if secondary and len(miss) == len(secondary):
        warn.append(f"tóm tắt chưa có từ khóa phụ nào ({', '.join(secondary)}) — sửa tay nếu tự nhiên được")
    elif miss:
        warn.append(f"từ khóa phụ chưa xuất hiện trong mô tả: {', '.join(miss)}")
    return warn


# ---------------- giờ đăng ----------------
def best_hours(rival_hours: list[int], own: list[tuple[int, float]] | None = None, windows: int = 3, own_weight: float = 2.0) -> list[dict]:
    """rival_hours: giờ VN (0–23) đăng của video vượt trội đối thủ. own: (giờ VN, hiệu quả tương đối ~1.0) của kênh mình.
    Trả các khung 2 giờ tốt nhất: {start, end, weight, rival, own}."""
    w = [0.0] * 24
    rc = [0] * 24
    oc = [0] * 24
    for h in rival_hours:
        w[int(h) % 24] += 1.0
        rc[int(h) % 24] += 1
    for h, perf in own or []:
        w[int(h) % 24] += own_weight * max(0.0, float(perf))
        oc[int(h) % 24] += 1
    if not any(w):
        return []
    sm = [w[h] + 0.5 * (w[(h - 1) % 24] + w[(h + 1) % 24]) for h in range(24)]
    order = sorted(range(24), key=lambda h: -sm[h])
    out: list[dict] = []
    for h in order:
        if sm[h] <= 0 or any(abs(((h - o["start"]) + 12) % 24 - 12) < 2 for o in out):
            continue
        out.append({"start": h, "end": (h + 2) % 24, "weight": round(sm[h], 2), "rival": rc[h] + rc[(h + 1) % 24], "own": oc[h] + oc[(h + 1) % 24]})
        if len(out) >= windows:
            break
    return out


def fmt_window(w: dict) -> str:
    return f"{w['start']:02d}:00–{w['end']:02d}:00"
