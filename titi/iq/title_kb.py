"""Kho kiến thức tiêu đề (docs/TITLE.md §2, §8) — data/title_kb.json.

Từ tiêu đề đối thủ (data/iq/rivals/*.json): lift = view/ngày ÷ trung vị view/ngày của CHÍNH kênh đó; đo đặc điểm từng tiêu đề
(khuôn câu, độ dài phần móc, vị trí từ khóa thể loại, con số/vật, vai, tên riêng, kiểu viết hoa, dấu câu) → lift theo đặc điểm,
khuôn thắng theo gói thể loại (kèm ví dụ thật), khoảng độ dài phần móc của nhóm 25 % lift cao nhất, từ khóa thể loại theo gói,
tiêu đề thắng thật để xếp hạng mù. Học vòng lại: `titi iq track` ghi CTR/giữ chân + khuôn đã dùng (`own`) → hạ trọng số khuôn.
Không gọi model.
"""
from __future__ import annotations

import glob
import re
import statistics
from collections import Counter
from datetime import datetime, timezone
from functools import lru_cache

from ..discover_heat import percentile
from ..util import ROOT, TitiError, log, nfc, read_json, read_yaml, write_json
from .common import iq_dir, parse_time, strip_label
from .titles import structures

KB_PATH = ROOT / "data" / "title_kb.json"


def tcfg() -> dict:
    return read_yaml(ROOT / "config" / "title.yaml") or {}


@lru_cache(maxsize=1)
def packs() -> dict:
    """Gói thể loại: {gói: {name, keywords (title_words), roles (core_words + title_words)}} — config/style.yaml genres."""
    from ..adapt.genre import style_cfg
    out = {}
    for g, G in (style_cfg().get("genres") or {}).items():
        if not isinstance(G, dict):
            continue
        kw = [nfc(str(w)).lower() for w in G.get("title_words") or []]
        out[g] = {"name": G.get("name", g), "keywords": kw, "roles": sorted(set(kw) | {nfc(str(w)).lower() for w in G.get("core_words") or []})}
    return out


def has_word(text: str, w: str) -> bool:
    """Cụm `w` có trong `text` theo ranh giới từ (chữ thường, NFC)."""
    return re.search(rf"(?<!\w){re.escape(nfc(w).lower())}(?!\w)", nfc(text).lower()) is not None


def role_calques(text: str) -> list[str]:
    """Cụm "nữ + X" (cách gọi vai) trong một chuỗi — dùng CHUNG cho kho (role_terms) và bộ lọc tiêu đề."""
    return [m.group(0) for m in re.finditer(r"(?<!\w)nữ \w+", nfc(text).lower())]


@lru_cache(maxsize=1)
def _all_keywords() -> tuple:
    return tuple(sorted({w for p in packs().values() for w in p["keywords"]}, key=len, reverse=True))


def hook_part(title: str) -> str:
    """Phần móc: bỏ nhãn số/hashtag (strip_label) và tiền tố [..]/(..) ở đầu."""
    t = strip_label(nfc(title))
    return re.sub(r"^\s*(?:\[[^\]]*\]|【[^】]*】|\([^)]*\))\s*", "", t).strip()


def keyword_position(text: str, keywords) -> str:
    """Vị trí từ khóa thể loại xuất hiện SỚM NHẤT trong phần móc: đầu (< 20 %) / giữa / cuối (> 70 %) / không."""
    low = nfc(text).lower()
    starts = [m.start() for w in keywords for m in [re.search(rf"(?<!\w){re.escape(nfc(w).lower())}(?!\w)", low)] if m]
    if not starts:
        return "không"
    r = min(starts) / max(1, len(low))
    return "đầu" if r < 0.2 else "cuối" if r > 0.7 else "giữa"


def best_keyword_position(kb: dict) -> str | None:
    """Vị trí từ khóa thể loại có lift trung vị cao nhất trong kho (bỏ "không")."""
    t = {k: v for k, v in ((kb.get("features") or {}).get("vị_trí_từ_khóa") or {}).items() if k != "không"}
    return max(t, key=lambda k: t[k]["median_lift"]) if t else None


def features(title: str, P: dict) -> dict:
    """Đặc điểm một tiêu đề (code thuần)."""
    hook = hook_part(title)
    low = hook.lower()
    allkw = _all_keywords() if P is packs() else sorted({w for p in P.values() for w in p["keywords"]}, key=len, reverse=True)
    pos = keyword_position(hook, allkw)
    pats = set(structures(hook))
    first = low.split(",")[0].split(":")[0]
    if ":" in hook[:40] or any(first.startswith(w) for w in allkw):
        pats.add("thể_loại_mở_đầu")
    letters = [c for c in hook if c.isalpha()]
    up = sum(c.isupper() for c in letters) / max(1, len(letters))
    words = [w for w in re.findall(r"\w+", hook) if w[0].isalpha()]
    caps = "IN_HOA" if up > 0.85 else "Hoa_Đầu_Từ" if words and sum(w[0].isupper() for w in words) / len(words) > 0.7 else "câu_thường"
    roles = sorted({w for p in P.values() for w in p["roles"] if has_word(low, w)})
    name = bool(re.search(r"\b(?:nhà họ|họ|cô|anh|chị|ông|bà|cậu)\s+[A-ZĐ][a-zà-ỹđ]+", hook)) and caps != "IN_HOA"
    punct = sorted({p for p, rx in (("!", r"!"), ("?", r"\?"), (":", r":"), (",", r","), ("…", r"…|\.\.\."), ("ngoặc", r"[\"“”«»()]"))
                    if re.search(rx, hook)})
    return {"hook": hook, "len": len(hook), "patterns": sorted(pats), "kw_pos": pos, "direction": direction_of(hook),
            "number": "có_số" in pats, "role": bool(roles), "roles": roles, "name": name, "caps": caps, "punct": punct}


@lru_cache(maxsize=1)
def _dir_words() -> tuple:
    from .titles import fold
    D = tcfg().get("directions") or {}
    return (tuple(fold(nfc(w).lower()) for w in D.get("question_words") or []),
            tuple(fold(nfc(w).lower()) for w in D.get("emotion_words") or []))


def direction_of(hook: str) -> str:
    """Hướng của một phần móc (docs/TITLE.md §3b), code thuần: câu hỏi / trái kỳ vọng → cau_hoi_dao_nguoc; từ cảm xúc → cam_xuc;
    còn lại su_viec."""
    from .titles import fold
    q, e = _dir_words()
    f = " " + re.sub(r"\W+", " ", fold(nfc(hook).lower())) + " "
    if "?" in hook or any(f" {w} " in f for w in q):
        return "cau_hoi_dao_nguoc"
    return "cam_xuc" if any(f" {w} " in f for w in e) else "su_viec"


def _directions(rows: list[dict]) -> dict:
    """Lift theo hướng cho một nhóm tiêu đề: {hướng: {n, median_lift, share_top}} (đủ các hướng; hướng không có video → n 0)."""
    top_ids = {r["id"] for r in sorted(rows, key=lambda r: -r["lift"])[: max(1, len(rows) // 4)]}
    out = {}
    for d in (tcfg().get("directions") or {}).get("names") or []:
        rs = [r for r in rows if r["f"].get("direction") == d]
        out[d] = {"n": len(rs), "median_lift": round(statistics.median(r["lift"] for r in rs), 3) if rs else None,
                  "share_top": round(sum(r["id"] in top_ids for r in rs) / len(rs), 3) if rs else None}
    return out


def genre_of(roles: list[str], P: dict) -> list[str]:
    """Gói thể loại của một tiêu đề: gói có từ khóa nằm trong các vai/từ khóa features() đã tìm thấy."""
    found = set(roles)
    return [g for g, p in P.items() if found & set(p["keywords"])]


def load_titles() -> list[dict]:
    """[{title, channel, vpd, lift}] — chỉ video có ≥ 1 lần chụp lượt xem; lift theo trung vị CHÍNH kênh."""
    rows = []
    for f in glob.glob(str(iq_dir() / "rivals" / "*.json")):
        ch = f.replace("\\", "/").rsplit("/", 1)[-1][:-5]
        vids = (read_json(f, default={}) or {}).get("videos") or {}
        cur = []
        for vid, v in vids.items():
            snaps = v.get("snaps") or []
            if not snaps or not v.get("published") or not v.get("title"):
                continue
            t_snap, views = snaps[-1]
            days = max(1.0, (parse_time(t_snap) - parse_time(v["published"])).total_seconds() / 86400)
            cur.append({"id": vid, "title": nfc(v["title"]), "channel": ch, "vpd": views / days})
        if len(cur) < 3:
            continue
        med = statistics.median(x["vpd"] for x in cur) or 1e-9
        for x in cur:
            x["lift"] = round(x["vpd"] / med, 3) if med > 0 else 0.0
        rows += cur
    return rows


def _feature_table(rows: list[dict], top_ids: set) -> dict:
    tab: dict = {}

    def add(name, val, r):
        d = tab.setdefault(name, {}).setdefault(str(val), {"lifts": [], "top": 0})
        d["lifts"].append(r["lift"])
        d["top"] += r["id"] in top_ids
    for r in rows:
        F = r["f"]
        for p in F["patterns"]:
            add("khuôn", p, r)
        add("độ_dài", f"{(F['len'] // 15) * 15}–{(F['len'] // 15) * 15 + 14}", r)
        add("vị_trí_từ_khóa", F["kw_pos"], r)
        add("hướng", F.get("direction"), r)
        add("có_số", F["number"], r)
        add("có_vai", F["role"], r)
        add("có_tên_riêng", F["name"], r)
        add("viết_hoa", F["caps"], r)
        for p in F["punct"] or ["không"]:
            add("dấu_câu", p, r)
    out = {}
    for name, vals in tab.items():
        out[name] = {v: {"n": len(d["lifts"]), "median_lift": round(statistics.median(d["lifts"]), 3),
                         "share_top": round(d["top"] / len(d["lifts"]), 3)} for v, d in sorted(vals.items())}
    return out


def _group(rows: list[dict], C: dict) -> dict:
    """Khuôn thắng + khoảng độ dài phần móc (nhóm 25 % lift cao nhất) + tiêu đề thắng thật cho một nhóm tiêu đề."""
    rows = sorted(rows, key=lambda r: -r["lift"])
    top = rows[: max(1, len(rows) // 4)]
    pats: dict = {}
    for r in rows:
        for p in r["f"]["patterns"]:
            pats.setdefault(p, []).append(r)
    win = []
    for p, rs in pats.items():
        if len(rs) < int(C.get("min_pattern", 5)):
            continue
        ml = statistics.median(x["lift"] for x in rs)
        win.append({"pattern": p, "n": len(rs), "median_lift": round(ml, 3),
                    "examples": [x["f"]["hook"] for x in sorted(rs, key=lambda x: -x["lift"])[: int(C.get("examples", 3))]]})
    win.sort(key=lambda x: -x["median_lift"])
    lens = [r["f"]["len"] for r in top]
    return {"n": len(rows), "patterns": win, "winning_patterns": [w for w in win if w["median_lift"] >= 1.0], "directions": _directions(rows),
            "hook_len": [round(percentile(lens, 0.25)), round(percentile(lens, 0.75))],
            "winners": [{"title": r["title"], "hook": r["f"]["hook"], "lift": r["lift"]} for r in rows[: int(C.get("winners", 10))]]}


def build(save: bool = True) -> dict:
    """Dựng data/title_kb.json từ data/iq/rivals/*.json (giữ phần `own` + `weights` học vòng lại)."""
    C = tcfg().get("kb") or {}
    P = packs()
    old = read_json(KB_PATH, default={}) or {}
    niche = [nfc(w).lower() for w in C.get("niche_words") or ["truyện"]]
    rows = []
    for r in load_titles():
        F = features(r["title"], P)
        low = F["hook"].lower()
        g = genre_of(F["roles"], P)
        if not g and not any(has_word(r["title"], w) for w in niche):
            continue
        rows.append({**r, "f": F, "genres": g})
    if not rows:
        raise TitiError("chưa có dữ liệu tiêu đề đối thủ (chạy `titi iq rivals`)")
    top_ids = {r["id"] for r in sorted(rows, key=lambda r: -r["lift"])[: max(1, len(rows) // 4)]}
    overall = _group(rows, C)
    roles_count = Counter(w for r in rows for w in r["f"]["roles"])
    genres = {}
    for g, p in P.items():
        rs = [r for r in rows if g in r["genres"]]
        kwc = {w: roles_count[w] for w in p["keywords"]}
        grp = _group(rs, C) if len(rs) >= int(C.get("min_titles", 30)) else {**overall, "fallback": "chung cả ngách"}
        genres[g] = {"name": p["name"], "n_titles": len(rs), "keywords": [w for w, n in sorted(kwc.items(), key=lambda x: -x[1]) if n > 0]
                     or p["keywords"], "keyword_counts": kwc, **grp}
    role_terms: dict = {}
    for r in rows:                     # cách gọi vai có chữ "nữ" mà tiêu đề ngách thật sự dùng (lọc kiểu dịch "nữ + chức danh")
        for t in role_calques(r["f"]["hook"]):
            role_terms[t] = role_terms.get(t, 0) + 1
    kb = {"built": datetime.now(timezone.utc).isoformat(timespec="seconds"), "source": "data/iq/rivals/*.json",
          "role_terms": dict(sorted(role_terms.items(), key=lambda x: -x[1])),
          "lift": "view/ngày ÷ trung vị view/ngày của chính kênh", "n_titles": len(rows),
          "features": _feature_table(rows, top_ids), "overall": overall, "genres": genres,
          "own": old.get("own") or {}, "weights": old.get("weights") or {}, "low_patterns": old.get("low_patterns") or [],
          "ab": old.get("ab") or {}, "ab_weights": old.get("ab_weights") or {}, "ab_dir_weights": old.get("ab_dir_weights") or {}}
    if save:
        write_json(KB_PATH, kb)
        log(f"✔ data/title_kb.json · {len(rows)} tiêu đề trong ngách · {len(genres)} gói thể loại")
    return kb


def load() -> dict:
    kb = read_json(KB_PATH, default={}) or {}
    return kb if kb.get("genres") else build()


def for_genre(kb: dict, genre: str | None) -> dict:
    """Số liệu của gói thể loại truyện (thiếu gói → số chung + từ khóa mọi gói)."""
    G = (kb.get("genres") or {}).get(genre or "")
    if not G:
        allkw = sorted({w for g in (kb.get("genres") or {}).values() for w in g.get("keywords") or []})
        G = {**kb.get("overall", {}), "name": "chung", "keywords": allkw}
    W, AB = kb.get("weights") or {}, kb.get("ab_weights") or {}      # học vòng lại (CTR + A/B) áp ngay khi đọc

    def w(p):
        return float(W.get(p, 1.0)) * float(AB.get(p, 1.0))
    pats = [{**p, "weight": round(w(p["pattern"]), 3), "score": round(p["median_lift"] * w(p["pattern"]), 3)} for p in G.get("patterns") or []]
    AD = kb.get("ab_dir_weights") or {}                              # hướng: lift đối thủ × trọng số A/B thật của kênh
    dirs = {d: {**v, "weight": float(AD.get(d, 1.0)),
                "score": round(float(v["median_lift"]) * float(AD.get(d, 1.0)), 3) if v.get("median_lift") is not None else None}
            for d, v in (G.get("directions") or {}).items()}
    return {**G, "patterns": sorted(pats, key=lambda p: -p["score"]), "directions": dirs}


def best_direction(G: dict) -> str | None:
    """Hướng đang thắng của một gói thể loại đã qua for_genre (điểm = lift trung vị × trọng số A/B)."""
    k = int((tcfg().get("kb") or {}).get("min_pattern", 5))          # hướng quá ít video → chưa đủ để kết luận
    t = {d: v["score"] for d, v in (G.get("directions") or {}).items() if v.get("score") is not None and v.get("n", 0) >= k}
    return max(t, key=t.get) if t else None


# ---------------- học vòng lại (titi iq track) ----------------
def record_own(vid: str, *, story: str, title: str, ctr: float | None, hold30: float | None) -> dict:
    """Ghi CTR + giữ chân của video kênh mình kèm khuôn tiêu đề; tính lại trọng số khuôn (docs/TITLE.md §8)."""
    L = tcfg().get("learn") or {}
    kb = read_json(KB_PATH, default={}) or {}
    own = kb.setdefault("own", {})
    own[vid] = {"story": story, "title": title, "patterns": features(title, packs())["patterns"], "ctr": ctr, "hold30": hold30,
                "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    kb["weights"], kb["low_patterns"] = learn_weights(own, int(L.get("min_videos", 3)), float(L.get("low_weight", 0.5)))
    write_json(KB_PATH, kb)
    return kb


def learn_weights(own: dict, min_videos: int, low_weight: float) -> tuple[dict, list[dict]]:
    """Khuôn đã dùng ≥ min_videos video mà CTR trung vị < trung vị CTR kênh → trọng số low_weight."""
    rows = [o for o in own.values() if o.get("ctr") is not None]
    if not rows:
        return {}, []
    med = statistics.median(o["ctr"] for o in rows)
    by: dict = {}
    for o in rows:
        for p in o.get("patterns") or []:
            by.setdefault(p, []).append(o["ctr"])
    weights, low = {}, []
    for p, cs in by.items():
        if len(cs) >= min_videos and statistics.median(cs) < med:
            weights[p] = low_weight
            low.append({"pattern": p, "videos": len(cs), "ctr_median": round(statistics.median(cs), 2), "channel_median": round(med, 2)})
    return weights, low


def record_ab(cfg, ref: str, winner: int) -> dict:
    """`titi iq ab <video|số truyện> <gói thắng>` (docs/TITLE.md §8): ghi kết quả thử A/B của YouTube vào kho; khuôn câu chỉ có ở
    gói THẮNG (không có ở gói thua) nhân trọng số `title.yaml → ab.win_boost` (trần ab.max_weight). Truyện bài tập: không ghi."""
    from .track import find_story, story_by_video
    st = story_by_video(cfg, ref) if re.fullmatch(r"[\w-]{11}", ref) and not ref.isdigit() else find_story(cfg, ref)
    if not st:
        raise TitiError(f"Không thấy truyện của «{ref}»")
    if st.practice:
        raise TitiError(f"{st.id} là truyện bài tập — không ghi kết quả A/B vào kho thật")
    packs = (read_json(st.p("upload", "hooks.json"), default={}) or {}).get("packages") or []
    win = next((p for p in packs if int(p["n"]) == int(winner)), None)
    if not win:
        raise TitiError(f"{st.id} không có gói {winner} (có: {', '.join(str(p['n']) for p in packs) or '—'})")
    L = tcfg().get("ab") or {}
    boost, cap = float(L.get("win_boost", 1.25)), float(L.get("max_weight", 2.0))
    lose = set().union(*[set(p.get("patterns") or []) for p in packs if p is not win]) if len(packs) > 1 else set()
    kb = read_json(KB_PATH, default={}) or {}
    AB = kb.setdefault("ab_weights", {})
    up = sorted(set(win.get("patterns") or []) - lose)
    for p in up:
        AB[p] = round(min(cap, float(AB.get(p, 1.0)) * boost), 3)
    wd = win.get("direction")                                        # hướng của gói thắng (khác hướng mọi gói thua) → tăng trọng số
    dir_up = wd if wd and all(p.get("direction") != wd for p in packs if p is not win) else None
    if dir_up:
        AD = kb.setdefault("ab_dir_weights", {})
        AD[wd] = round(min(cap, float(AD.get(wd, 1.0)) * boost), 3)
    kb.setdefault("ab", {})[f"{st.id}:{ref}"] = {"story": st.id, "winner": int(winner), "packages": packs, "boosted": up,
                                                 "direction": dir_up, "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    write_json(KB_PATH, kb)
    log(f"✔ A/B {st.id}: gói {winner} thắng — «{win['text']}» · tăng trọng số khuôn: {', '.join(up) or '(không có khuôn riêng)'}"
        + (f" · hướng {dir_up}" if dir_up else ""))
    return kb


def report_lines(kb: dict) -> list[str]:
    L = [f"- Kho tiêu đề: {kb.get('n_titles', 0)} tiêu đề trong ngách (dựng {kb.get('built', '?')})"]
    for g, G in (kb.get("genres") or {}).items():
        wp = ", ".join(f"{w['pattern']} ×{w['median_lift']}" for w in (G.get("winning_patterns") or [])[:3]) or "—"
        dl = ", ".join(f"{d} ×{v['median_lift']} ({v['n']})" for d, v in (G.get("directions") or {}).items() if v.get("n")) or "—"
        L.append(f"  - {G.get('name', g)}: {G.get('n_titles', 0)} tiêu đề · móc {G.get('hook_len')} ký tự · khuôn thắng: {wp} · hướng: {dl}")
    for p, w in (kb.get("ab_weights") or {}).items():
        L.append(f"  - A/B: khuôn «{p}» thắng thử nghiệm → trọng số ×{w}")
    for d, w in (kb.get("ab_dir_weights") or {}).items():
        L.append(f"  - A/B: hướng «{d}» thắng thử nghiệm → trọng số ×{w}")
    for x in kb.get("low_patterns") or []:
        L.append(f"  - ⚠ khuôn «{x['pattern']}» bị hạ trọng số: CTR {x['ctr_median']} % < trung vị kênh {x['channel_median']} % ({x['videos']} video)")
    return L

