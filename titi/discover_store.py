"""Sổ của `titi discover` + dấu vân tay truyện (chống trùng).

data/discover/used.json      truyện ĐÃ DÙNG (ghi ngay khi titi go / titi new --source / titi ingest chạy — titi/ingest.py),
                             mọi bvid cùng truyện + dấu vân tay; nạp sẵn từ stories/*/state.json + source.txt.
data/discover/shown.json     video đã vào báo cáo mà chưa được chọn → ẩn tới khi rớt khỏi cửa sổ (trừ khi tốc độ tăng > 2×).
data/discover/rejected.json  video bị loại ở cổng (lý do + ngày) → không chấm lại trong discover.reject_memory_days ngày.
data/discover/watch.json     video < 12 giờ tuổi → chấm lại ở lần chạy sau.

Dấu vân tay truyện: (1) tiêu đề chuẩn hóa; (2) simhash phụ đề ~40 dòng đầu; (3) chữ ký LLM (tên nhân vật chính + 1 câu
tiền đề). Cùng truyện khi (2) gần nhau (Hamming ≤ discover.simhash_max_bits) hoặc (3) khớp kèm (1) giống.
Module này không gọi mạng — titi/ingest.py import được mà không kéo theo gì nặng.
"""
from __future__ import annotations

import hashlib
import re
import time
from datetime import date
from pathlib import Path

from .util import ROOT, log, read_json, write_json

HEAD_LINES = 40


def store_dir() -> Path:
    return ROOT / "data" / "discover"


# ---------------- dấu vân tay ----------------
NOISE = ("完结", "合集", "全集", "全文", "抢先", "精选", "更新", "连载", "回放", "一口气", "热门", "高清", "无删减", "新番", "大结局",
         "已完", "全本", "有声", "小说", "推文", "漫剧", "动漫", "合辑", "版")
_BRACKET = re.compile(r"[【\[［〖]([^】\]］〗]{0,40})[】\]］〗]")
_EPISODE = re.compile(r"(第\s*[0-9一二三四五六七八九十百千零两]+\s*[集章期季部话回卷篇季]|[0-9]+\s*[-~～至到]\s*[0-9]+\s*集|"
                      r"全\s*[0-9一二三四五六七八九十百]+\s*集|\bP\s*\d+\b|\bEP\s*\d+\b|[（(]\s*[上中下完]\s*[）)]|[上中下]\s*$)", re.I)
_WORDS = re.compile("|".join(map(re.escape, ("一口气看完", "一口气听完", "已完结", "完结版", "抢先版", "精选版", "完整版", "全文完",
                                             "大结局", "完结", "合集", "全集", "全文", "抢先", "合辑"))))


def norm_title(title: str, author: str = "") -> str:
    """Tiêu đề lõi: bỏ 【完结】/【抢先版】…, 合集, số tập, tên kênh, dấu câu. Ngoặc không chứa từ nhiễu thì giữ nội dung."""
    t = re.sub(r"<[^>]+>", "", title or "")
    t = _BRACKET.sub(lambda m: "" if any(w in m.group(1) for w in NOISE) or not m.group(1).strip() else m.group(1), t)
    if author:
        t = t.replace(author, "")
    t = _EPISODE.sub("", t)
    t = _WORDS.sub("", t)
    return re.sub(r"[^0-9a-z一-鿿]+", "", t.lower())


def bigrams(s: str) -> set[str]:
    return {s[i : i + 2] for i in range(len(s) - 1)} if len(s) > 1 else ({s} if s else set())


def title_sim(a: str, b: str) -> float:
    """Jaccard bigram ký tự của hai tiêu đề đã chuẩn hóa; tiêu đề này nằm trọn trong tiêu đề kia (≥ 6 chữ) → 1."""
    if not a or not b:
        return 0.0
    if min(len(a), len(b)) >= 6 and (a in b or b in a):
        return 1.0
    x, y = bigrams(a), bigrams(b)
    return len(x & y) / len(x | y) if x | y else 0.0


def head_text(text: str, n: int = HEAD_LINES) -> str:
    """~n dòng nội dung đầu (bỏ dòng đánh dấu 【第1P …】)."""
    lines = [s.strip() for s in (text or "").splitlines() if s.strip() and not re.match(r"^【第\d+P", s.strip())]
    return "\n".join(lines[:n])


def tail_text(text: str, n: int = HEAD_LINES) -> str:
    lines = [s.strip() for s in (text or "").splitlines() if s.strip() and not re.match(r"^【第\d+P", s.strip())]
    return "\n".join(lines[-n:])


def simhash(text: str, k: int = 3) -> str:
    """Simhash 64 bit trên shingle k chữ (chỉ chữ Hán/chữ số/chữ cái). Rỗng khi văn bản quá ngắn."""
    s = re.sub(r"[^0-9a-z一-鿿]+", "", (text or "").lower())
    if len(s) < 30:
        return ""
    v = [0] * 64
    for sh in {s[i : i + k] for i in range(len(s) - k + 1)}:
        h = int.from_bytes(hashlib.md5(sh.encode("utf-8")).digest()[:8], "big")
        for b in range(64):
            v[b] += 1 if h >> b & 1 else -1
    return f"{sum(1 << b for b in range(64) if v[b] > 0):016x}"


def hamming(a: str, b: str) -> int:
    return bin(int(a, 16) ^ int(b, 16)).count("1")


def names_match(a: list[str] | None, b: list[str] | None) -> bool:
    """Chữ ký khớp: trùng ≥ min(2, số tên ít hơn) tên nhân vật chính."""
    x = {str(n).strip() for n in a or [] if str(n).strip()}
    y = {str(n).strip() for n in b or [] if str(n).strip()}
    if not x or not y:
        return False
    return len(x & y) >= min(2, len(x), len(y))


def same_story(a: dict, b: dict, S: dict) -> str:
    """'' nếu khác truyện; không thì lý do ngắn ("phụ đề giống" / "chữ ký + tiêu đề").
    a, b: {title_norm, simhash, sig: {names, premise}}."""
    ha, hb = a.get("simhash") or "", b.get("simhash") or ""
    if ha and hb and hamming(ha, hb) <= int(S.get("simhash_max_bits", 10)):
        return f"phụ đề giống (simhash lệch {hamming(ha, hb)} bit)"
    sa, sb = a.get("sig") or {}, b.get("sig") or {}
    if names_match(sa.get("names"), sb.get("names")) and title_sim(a.get("title_norm", ""), b.get("title_norm", "")) >= float(S.get("sig_title_sim", 0.3)):
        return "chữ ký (nhân vật) + tiêu đề giống"
    return ""


# ---------------- sổ đã dùng ----------------
USED_NOTE = ("Truyện đã dùng — titi discover loại vĩnh viễn mọi video cùng truyện (đăng lại, hợp tập, từng tập). "
             "Ghi tự động khi titi go / titi new --source / titi ingest chạy. Gỡ nhầm: titi discover unuse <BV>.")


def used_path() -> Path:
    return store_dir() / "used.json"


def load_used() -> dict:
    d = read_json(used_path(), default={}) or {}
    d.setdefault("note", USED_NOTE)
    d.setdefault("stories", {})
    d.setdefault("ignored", [])
    return d


def save_used(d: dict) -> None:
    write_json(used_path(), d)


def record_used(*, story: str = "", bvid: str = "", title: str = "", author: str = "", text: str = "", source: str = "ingest",
                extra_bvids: list[str] | None = None) -> str:
    """Thêm/cập nhật một truyện trong sổ đã dùng. Khóa = id truyện (hoặc bvid). Trả khóa."""
    d = load_used()
    key = story or bvid
    if not key:
        return ""
    if not story and bvid:   # bvid đã thuộc truyện nào → cập nhật truyện đó
        key = next((k for k, e in d["stories"].items() if bvid in e.get("bvids", [])), key)
    e = d["stories"].setdefault(key, {"story": story, "date": date.today().isoformat(), "bvids": [], "source": source})
    for bv in [bvid, *(extra_bvids or [])]:
        if bv and bv not in e["bvids"]:
            e["bvids"].append(bv)
            d["ignored"] = [x for x in d["ignored"] if x != bv]
    if title:
        e["title"] = title
        e["title_norm"] = norm_title(title, author)
    if text:
        h = head_text(text)
        e["head"] = h
        e["simhash"] = simhash(h)
    e["updated"] = date.today().isoformat()
    save_used(d)
    return key


def record_used_safe(**kw) -> None:
    """Như record_used nhưng không bao giờ làm hỏng bước đang chạy (ingest)."""
    try:
        record_used(**kw)
    except Exception as e:  # noqa: BLE001
        log(f"  ⚠ không ghi được sổ đã dùng (data/discover/used.json): {str(e)[:120]}")


def preload_stories(stories_dir: Path) -> int:
    """Nạp mọi truyện trong stories/ (state.json → bvid, tiêu đề gốc; source.txt → simhash) vào sổ đã dùng."""
    if not stories_dir.exists():
        return 0
    d = load_used()
    n = 0
    for f in sorted(stories_dir.glob("*/state.json")):
        sid = f.parent.name
        src = ((read_json(f, default={}) or {}).get("source") or {})
        m = re.search(r"BV[0-9A-Za-z]{10}", str(src.get("ref", "")))
        bv = m.group(0) if m else ""
        if bv and bv in d["ignored"]:
            continue
        e = d["stories"].get(sid)
        if e and e.get("simhash") is not None and (not bv or bv in e.get("bvids", [])):
            continue
        e = d["stories"].setdefault(sid, {"story": sid, "date": date.today().isoformat(), "bvids": [], "source": "stories"})
        if bv and bv not in e["bvids"]:
            e["bvids"].append(bv)
        if src.get("title_zh") and not e.get("title"):
            e["title"], e["title_norm"] = src["title_zh"], norm_title(src["title_zh"])
        txt = f.parent / "source.txt"
        if txt.exists() and not e.get("simhash"):
            h = head_text(txt.read_text(encoding="utf-8"))
            e["head"], e["simhash"] = h, simhash(h)
        e.setdefault("simhash", "")
        n += 1
    if n:
        save_used(d)
    return n


def used_bvids(d: dict) -> dict[str, str]:
    return {bv: k for k, e in d["stories"].items() for bv in e.get("bvids", [])}


def find_used(item: dict, d: dict, S: dict) -> tuple[str, str]:
    """(khóa truyện, lý do) nếu video thuộc một truyện đã dùng; ('', '') nếu không."""
    k = used_bvids(d).get(item.get("bvid", ""))
    if k:
        return k, "cùng bvid"
    for k, e in d["stories"].items():
        why = same_story(item, e, S)
        if why:
            return k, why
    return "", ""


def attach(d: dict, key: str, bvid: str) -> None:
    """Video mới nhận ra là cùng truyện đã dùng → thêm vào cụm (loại vĩnh viễn, lần sau khớp ngay theo bvid)."""
    e = d["stories"].get(key)
    if e is not None and bvid not in e.setdefault("bvids", []):
        e["bvids"].append(bvid)
        save_used(d)


def unuse(bv: str) -> dict | None:
    """Gỡ truyện chứa bv khỏi sổ đã dùng (cả cụm). bvid vào danh sách ignored để lần nạp stories/ sau không thêm lại."""
    d = load_used()
    k = used_bvids(d).get(bv)
    if not k:
        return None
    e = d["stories"].pop(k)
    d["ignored"] = list(dict.fromkeys(d["ignored"] + e.get("bvids", [])))
    save_used(d)
    return {"key": k, **e}


# ---------------- sổ đã hiện / đã loại / theo dõi ----------------
def _load(name: str) -> dict:
    return read_json(store_dir() / name, default={}) or {}


def _save(name: str, d: dict) -> None:
    write_json(store_dir() / name, d)


def load_shown() -> dict:
    return _load("shown.json")


def save_shown(d: dict, now: float, window_s: float) -> None:
    _save("shown.json", {k: v for k, v in d.items() if now - float(v.get("pubdate", now)) <= window_s})


def hidden(shown: dict, bvid: str, velocity: float, factor: float = 2.0) -> str:
    """Lý do ẩn ('' nếu được hiện): đã vào báo cáo trước đó và tốc độ chưa tăng quá factor lần."""
    s = shown.get(bvid)
    if not s:
        return ""
    if velocity > factor * float(s.get("velocity") or 0):
        return ""
    return f"đã hiện trong báo cáo {s.get('date', '')}"


def load_rejected(now: float, days: float) -> dict:
    d = _load("rejected.json")
    return {k: v for k, v in d.items() if now - float(v.get("ts", 0)) <= days * 86400}


def save_rejected(d: dict) -> None:
    _save("rejected.json", d)


def remember_reject(d: dict, bvid: str, reason: str, now: float | None = None) -> None:
    now = now or time.time()
    d[bvid] = {"reason": reason, "date": date.fromtimestamp(now).isoformat(), "ts": int(now)}


def load_watch() -> dict:
    return _load("watch.json")


def save_watch(d: dict) -> None:
    _save("watch.json", d)
