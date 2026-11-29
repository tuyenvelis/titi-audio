"""Độ nóng Bilibili cho `titi discover` — hàm thuần (không gọi mạng), test được bằng dữ liệu giả.

Tuổi giờ = now − pubdate. Tốc độ = view / max(tuổi giờ, 6). So sánh TƯƠNG ĐỐI, có trần:
(a) tốc độ / trung vị tốc độ của đúng nhóm tuổi (12–24h, 24–48h, 48–72h, 72h+) trong cùng key; nhóm < 5 video gộp nhóm liền kề;
(b) view / trung vị view của chính kênh (kênh có ≥ 10 video);
(c) tỉ lệ lưu / thích / xu co về mức nền của key theo cỡ mẫu (Bayesian shrinkage).
Tổng view tuyệt đối KHÔNG cộng điểm.
"""
from __future__ import annotations

import math
import statistics

INF = float("inf")


def age_hours(pubdate: float, now: float) -> float:
    return max(0.0, (now - float(pubdate)) / 3600)


def velocity(views: float, age_h: float, floor_h: float = 6.0) -> float:
    return float(views) / max(age_h, floor_h)


def median(xs) -> float:
    xs = [x for x in xs if x is not None]
    return float(statistics.median(xs)) if xs else 0.0


def percentile(xs, q: float) -> float:
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return 0.0
    k = (len(xs) - 1) * q
    lo, hi = math.floor(k), math.ceil(k)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


# ---------------- nhóm tuổi ----------------
def bucket_index(age_h: float, edges: list[float]) -> int | None:
    """edges [12, 24, 48, 72] → 0: 12–24h, 1: 24–48h, 2: 48–72h, 3: 72h+; < 12h → None (danh sách theo dõi)."""
    if age_h < edges[0]:
        return None
    for i in range(len(edges) - 1):
        if age_h < edges[i + 1]:
            return i
    return len(edges) - 1


def bucket_label(group: list[int], edges: list[float]) -> str:
    lo = edges[group[0]]
    hi = edges[group[-1] + 1] if group[-1] + 1 < len(edges) else None
    return f"{lo:g}–{hi:g}h" if hi else f"{lo:g}h+"


def merge_groups(counts: list[int], min_n: int = 5) -> list[list[int]]:
    """Gộp nhóm tuổi có < min_n video vào nhóm liền kề (nhóm láng giềng ít video hơn) cho tới khi đủ hoặc chỉ còn một nhóm."""
    groups = [[i] for i in range(len(counts))]
    n = list(counts)
    while len(groups) > 1:
        small = [i for i in range(len(groups)) if n[i] < min_n]
        if not small:
            break
        i = min(small, key=lambda j: (n[j], j))
        nb = [j for j in (i - 1, i + 1) if 0 <= j < len(groups)]
        j = min(nb, key=lambda k: (n[k], k))
        a, b = sorted((i, j))
        groups[a] = groups[a] + groups[b]
        n[a] += n[b]
        del groups[b], n[b]
    return groups


def rel_by_age(items: list[dict], edges: list[float], min_n: int = 5) -> dict[int, dict]:
    """items: [{age_h, velocity}] của MỘT key. Gắn it["age_group"], it["group_median"], it["rel_age"] (tuổi ≥ 12h).
    Trả {nhóm: {label, n, median}}."""
    idx = [bucket_index(it["age_h"], edges) for it in items]
    present = [b for b in range(len(edges)) if b in idx]          # nhóm trống không tham gia gộp
    groups = [[present[i] for i in g] for g in merge_groups([idx.count(b) for b in present], min_n)] if present else []
    of = {b: gi for gi, g in enumerate(groups) for b in g}
    out = {}
    for gi, g in enumerate(groups):
        vs = [it["velocity"] for it, b in zip(items, idx) if b is not None and of[b] == gi]
        out[gi] = {"label": bucket_label(g, edges), "n": len(vs), "median": median(vs)}
    for it, b in zip(items, idx):
        if b is None:
            it["age_group"], it["group_median"], it["rel_age"] = "<12h", None, None
            continue
        g = out[of[b]]
        it["age_group"], it["group_median"] = g["label"], g["median"]
        it["rel_age"] = it["velocity"] / g["median"] if g["median"] > 0 else None
    return out


# ---------------- tỉ lệ tương tác co về nền ----------------
def wilson_lower(k: float, n: float, z: float = 1.96) -> float:
    if n <= 0:
        return 0.0
    p = min(1.0, k / n)
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    r = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, (c - r) / d)


def shrink(k: float, n: float, p0: float, m: float) -> float:
    """Bayesian shrinkage: (k + m·p0) / (n + m). Video ít view → kéo về tỉ lệ nền p0 của key."""
    return (float(k) + m * p0) / (float(n) + m) if n + m > 0 else p0


def engagement(it: dict, base: dict, m: float) -> float | None:
    """Trung bình các tỉ lệ (lưu, thích, xu nếu có) sau khi co về nền, chia cho nền → 1 = như mặt bằng key."""
    rs = []
    for k in ("favorite", "like", "coin"):
        if it.get(k) is None or not base.get(k):
            continue
        rs.append(shrink(it[k], it["views"], base[k], m) / base[k])
    return sum(rs) / len(rs) if rs else None


def base_rates(items: list[dict]) -> dict:
    """Tỉ lệ nền của key = trung vị tỉ lệ các video có ≥ 200 view."""
    out = {}
    for k in ("favorite", "like", "coin"):
        rs = [it[k] / it["views"] for it in items if it.get(k) is not None and it.get("views", 0) >= 200]
        out[k] = median(rs) if rs else 0.0
    return out


# ---------------- độ tin cậy + điểm ----------------
def confidence(age_h: float, views: float, S: dict) -> str:
    if age_h < float(S["watch_hours"]) or views < float(S["low_conf_views"]):
        return "thấp"
    if age_h < float(S["mid_conf_hours"]) or views < float(S["mid_conf_views"]):
        return "vừa"
    return "cao"


def _f(x: float | None, cap: float) -> float | None:
    """0.5 = bằng mặt bằng; trần ở cap× (1.0) và 1/cap× (0)."""
    if x is None:
        return None
    if x <= 0:
        return 0.0
    return max(0.0, min(1.0, 0.5 + 0.5 * math.log(x) / math.log(cap)))


def heat_score(rel_age: float | None, rel_channel: float | None, eng: float | None, conf: str, S: dict) -> float:
    """0–100: trọng số w_age / w_channel / w_engagement trên các so sánh tương đối có trần; thiếu phần nào thì chia lại
    trọng số; nhân hệ số độ tin cậy (conf_factor)."""
    parts = [(_f(rel_age, float(S["cap_age"])), float(S["w_age"])),
             (_f(rel_channel, float(S["cap_channel"])), float(S["w_channel"])),
             (_f(eng, float(S["cap_engagement"])), float(S["w_engagement"]))]
    parts = [(v, w) for v, w in parts if v is not None]
    if not parts:
        return 0.0
    raw = sum(v * w for v, w in parts) / sum(w for _, w in parts)
    return round(100 * raw * float(S["conf_factor"][conf]), 1)


# ---------------- KEY ----------------
def key_stats(items: list[dict], S: dict) -> dict:
    """items: video (tuổi ≥ 12h) của một key, đã có rel_age, velocity, mid, followers (có thể None).
    Trạng thái: thiếu dữ liệu (< key_min_videos) / không đạt (một cú nổ, hoặc < key_min_hot video vượt ngưỡng) / đạt."""
    hot_x = float(S["hot_x"])
    n = len(items)
    vs = [it["velocity"] for it in items]
    med = median(vs)
    hot = [it for it in items if (it.get("rel_age") or 0) >= hot_x]
    small_cap = float(S["small_channel_followers"])
    hot_known = [it for it in hot if it.get("followers") is not None]
    small_hot = [it for it in hot_known if it["followers"] < small_cap]
    top = max(vs) if vs else 0.0
    one_shot = bool(n) and med > 0 and top > float(S["one_shot_x"]) * med and len(hot) < int(S["one_shot_min_hot"])
    if n < int(S["key_min_videos"]):
        status, why = "thiếu dữ liệu", f"chỉ {n} video (cần ≥ {S['key_min_videos']})"
    elif one_shot:
        status, why = "không đạt", f"một cú nổ: video đầu {top / med:.0f}× trung vị, chỉ {len(hot)} video vượt ngưỡng"
    elif len(hot) < int(S["key_min_hot"]):
        status, why = "không đạt", f"chỉ {len(hot)} video vượt ngưỡng {hot_x:g}× (cần ≥ {S['key_min_hot']})"
    else:
        status, why = "đạt", ""
    return {"videos": n, "median_velocity": round(med, 1), "p75_velocity": round(percentile(vs, 0.75), 1),
            "hot": len(hot), "hot_share": round(len(hot) / n, 3) if n else 0.0,
            "channels": len({it.get("mid") for it in items}),
            "small_hot_share": round(len(small_hot) / len(hot_known), 3) if hot_known else None,
            "top_velocity": round(top, 1), "one_shot": one_shot, "status": status, "why": why}
