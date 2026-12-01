"""Benchmark phong cách (`titi style bench`) — docs/STYLE.md.

1. Chọn ~20 video thắng trong ngách: dữ liệu titi iq (data/iq/rivals/*.json, ảnh chụp lượt xem) + YouTube Data API
   (titi.iq.yt.YT, sổ hạn mức data/iq/quota.json → by.style). Vượt trội = lượt xem ≥ outlier_x × trung vị kênh; ≤ N video/kênh;
   trải các thể loại (config/style.yaml → genres); chỉ truyện full dài.
2. Phụ đề tiếng Việt TỰ ĐỘNG bằng yt-dlp (--skip-download: không tải video/âm thanh) → data/style/subs/<id>.vtt (git ignore).
   Phụ đề chỉ để ĐO; benchmark.json không chứa câu chữ nào của video.
3. Đo bằng code (tách câu, âm tiết, khoảng cách câu treo, mốc giây) + LLM rẻ gắn nhãn (titi.llm, đếm lượt, có trần).
4. Gộp thành phân phối (n, p25, trung vị, p75) và khóa `thresholds` cho lint/kiểm đọc về sau.
"""
from __future__ import annotations

import hashlib
import json
import re
import statistics
import subprocess
import sys
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from pathlib import Path

from ..config import Config
from ..seo import ascii_fold
from ..util import ROOT, TitiError, log, nfc, read_json, read_yaml, write_json

SCHEMA_VERSION = 1
STYLE_DIR = ROOT / "data" / "style"
SUBS_DIR = STYLE_DIR / "subs"
BENCH_PATH = STYLE_DIR / "benchmark.json"
GENRE_KEYS = ("trong_sinh", "me_chong_nang_dau", "hao_mon", "thien_kim_that_gia", "cong_so_bao_thu")
OPENS_WITH = ("thoại", "hành động", "kết quả/kết cục", "tuyên bố", "bối cảnh/mô tả", "câu hỏi", "văn án/tóm tắt",
              "hồi tưởng/trọng sinh")
HOOK_FLAGS = ("concrete_image", "conflict", "stakes", "open_question", "first_person")
ATTR_KINDS = ("truoc", "sau", "goi", "ngucanh")
BEAT_KINDS = ("xung đột chính", "leo thang", "đảo chiều", "cao trào", "giải quyết", "kết")


def style_cfg() -> dict:
    return read_yaml(ROOT / "config" / "style.yaml")


# ---------------------------------------------------------------- thống kê
def percentile(xs: list[float], q: float) -> float | None:
    """Phân vị nội suy tuyến tính (giống numpy 'linear'); q trong [0, 100]."""
    v = sorted(float(x) for x in xs if x is not None)
    if not v:
        return None
    if len(v) == 1:
        return v[0]
    pos = (len(v) - 1) * q / 100.0
    lo = int(pos)
    hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (pos - lo)


def dist(xs: list[float], nd: int = 3) -> dict:
    """{n, p25, median, p75, min, max} — n = số giá trị thật (bỏ None)."""
    v = [float(x) for x in xs if x is not None]
    if not v:
        return {"n": 0, "p25": None, "median": None, "p75": None, "min": None, "max": None}
    r = lambda x: round(x, nd)  # noqa: E731
    return {"n": len(v), "p25": r(percentile(v, 25)), "median": r(percentile(v, 50)), "p75": r(percentile(v, 75)),
            "min": r(min(v)), "max": r(max(v))}


# ---------------------------------------------------------------- phụ đề
_TS = r"(\d{1,2}:)?\d{2}:\d{2}\.\d{3}"
_CUE = re.compile(rf"^\s*({_TS})\s*-->\s*({_TS})")
_INLINE = re.compile(r"<((?:\d{1,2}:)?\d{2}:\d{2}\.\d{3})>")
_TAG = re.compile(r"</?[^>]+>")
_WORD = re.compile(r"\w", re.U)


def ts_sec(s: str) -> float:
    parts = s.split(":")
    sec = float(parts[-1])
    mins = int(parts[-2]) if len(parts) >= 2 else 0
    hrs = int(parts[-3]) if len(parts) >= 3 else 0
    return hrs * 3600 + mins * 60 + sec


def _clean(s: str) -> str:
    s = _TAG.sub("", s)
    s = s.replace("&amp;", "&").replace("&gt;", ">").replace("&lt;", "<").replace("&nbsp;", " ")
    return nfc(s)


def parse_vtt(text: str) -> list[tuple[float, str]]:
    """VTT phụ đề tự động YouTube → [(giây, từ)].

    Dạng cuộn của YouTube: mỗi cue lặp lại dòng cũ và thêm một dòng mới có mốc từng từ (<00:00:01.200><c> từ</c>);
    cue 10 ms chỉ lặp lại → bỏ. Chỉ lấy dòng có mốc từng từ. VTT không có mốc từng từ (phụ đề thường) thì lấy dòng
    chưa xuất hiện ở cue trước, chia đều thời gian cue cho các từ."""
    cues = []   # theo dòng: dòng chỉ có dấu cách ngay sau mốc cue (đầu phụ đề cuộn) không được làm đứt cue
    for ln in text.replace("﻿", "").splitlines():
        m = _CUE.match(ln)
        if m:
            cues.append((ts_sec(m.group(1)), ts_sec(m.group(3)), []))
        elif cues and ln.strip():
            cues[-1][2].append(ln)
    inline = any(_INLINE.search(ln) for _, _, ls in cues for ln in ls)
    words: list[tuple[float, str]] = []
    if inline:
        for t0, _t1, ls in cues:
            for ln in ls:
                if not _INLINE.search(ln):
                    continue
                parts = _INLINE.split(ln)
                # parts: [chữ đầu, ts1, chữ1, ts2, chữ2, …]
                seq = [(t0, parts[0])] + [(ts_sec(parts[i]), parts[i + 1]) for i in range(1, len(parts) - 1, 2)]
                for t, chunk in seq:
                    for w in _clean(chunk).split():
                        words.append((t, w))
        return words
    prev: list[str] = []
    for t0, t1, ls in cues:
        new = [_clean(ln).strip() for ln in ls]
        new = [ln for ln in new if ln and ln not in prev]
        prev = [_clean(ln).strip() for ln in ls]
        ws = [w for ln in new for w in ln.split()]
        for j, w in enumerate(ws):
            words.append((t0 + (t1 - t0) * j / max(1, len(ws)), w))
    return words


def syllables(s: str) -> int:
    """Âm tiết tiếng Việt ≈ số tiếng (cụm ký tự cách nhau bởi khoảng trắng, có chữ/số)."""
    return sum(1 for w in str(s).split() if _WORD.search(w))


_END = re.compile(r"[.!?…]+[\"'”»)\]]*$")


def split_sentences(words: list[tuple[float, str]], gap_s: float = 1.2, max_syl: int = 60) -> list[dict]:
    """Gộp từ thành câu: kết thúc ở dấu . ? ! … hoặc khi khoảng lặng tới từ kế ≥ gap_s giây.
    Câu quá max_syl âm tiết (ASR thiếu dấu) → cắt đệ quy ở khoảng lặng lớn nhất bên trong."""
    raw: list[list[tuple[float, str]]] = []
    cur: list[tuple[float, str]] = []
    for k, (t, w) in enumerate(words):
        cur.append((t, w))
        nxt = words[k + 1][0] if k + 1 < len(words) else None
        if _END.search(w) or (nxt is not None and nxt - t >= gap_s):
            raw.append(cur)
            cur = []
    if cur:
        raw.append(cur)

    def cut(seg):
        if syllables(" ".join(w for _, w in seg)) <= max_syl or len(seg) < 4:
            return [seg]
        gaps = [(seg[j + 1][0] - seg[j][0], j) for j in range(1, len(seg) - 2)]
        _, j = max(gaps)
        return cut(seg[: j + 1]) + cut(seg[j + 1:])

    out = []
    for seg in raw:
        for s in cut(seg):
            text = " ".join(w for _, w in s).strip()
            if not text:
                continue
            out.append({"i": len(out), "t0": round(s[0][0], 2), "t1": round(s[-1][0], 2), "text": text, "syl": syllables(text)})
    return out


# ---------------------------------------------------------------- chọn video
def _norm(s: str) -> str:
    return " " + re.sub(r"\s+", " ", nfc(str(s)).lower()) + " "


def classify_genre(title: str, genres: dict) -> str | None:
    """Thể loại theo từ trong tiêu đề (config/style.yaml → genres.*.title_words); nhiều thể loại khớp → theo genres.priority."""
    t = _norm(title)
    order = genres.get("priority") or list(GENRE_KEYS)
    for g in order:
        for w in (genres.get(g) or {}).get("title_words", []):
            if nfc(w).lower() in t:
                return g
    return None


def is_story(title: str, bcfg: dict) -> bool:
    t = _norm(title)
    if any(nfc(w).lower() in t for w in bcfg.get("exclude_words", [])):
        return False
    return any(nfc(w).lower() in t for w in bcfg.get("story_words", []))


def iq_candidates(bcfg: dict, own_channel: str = "", today: date | None = None) -> tuple[list[dict], dict]:
    """Ứng viên từ ảnh chụp lượt xem titi iq. Trả (ứng viên, {channelId: trung vị})."""
    today = today or date.today()
    auto = (read_json(ROOT / "data" / "iq" / "rivals_auto.json", default={}) or {}).get("channels", {})
    out, medians = [], {}
    for f in sorted((ROOT / "data" / "iq" / "rivals").glob("*.json")):
        cid = f.stem
        if cid == own_channel:
            continue
        vids = (read_json(f, default={}) or {}).get("videos", {})
        rows = [(k, v.get("title", ""), (v.get("published") or "")[:10], v["snaps"][-1][1]) for k, v in vids.items() if v.get("snaps")]
        if len(rows) < 5:
            continue
        med = statistics.median(r[3] for r in rows) or 1
        medians[cid] = med
        for vid, title, pub, views in rows:
            try:
                age = (today - date.fromisoformat(pub)).days
            except ValueError:
                continue
            out.append({"id": vid, "title": nfc(title), "channel_id": cid, "channel": (auto.get(cid) or {}).get("name", ""),
                        "published": pub, "age_days": age, "views": int(views), "channel_median": med,
                        "ratio": round(views / med, 2), "source": "titi iq (data/iq/rivals)"})
    return out, medians


def _fetch_details(yt, cands: list[dict]) -> None:
    """Thêm duration_s, channel (tên), views mới nhất từ videos.list (1 đơn vị / 50 video)."""
    from ..iq.yt import iso_dur
    by = {c["id"]: c for c in cands}
    for it in yt.videos(list(by), part="snippet,statistics,contentDetails"):
        c = by.get(it["id"])
        if not c:
            continue
        c["duration_s"] = iso_dur(it.get("contentDetails", {}).get("duration"))
        c["channel"] = c.get("channel") or it.get("snippet", {}).get("channelTitle", "")
        v = int(it.get("statistics", {}).get("viewCount", 0) or 0)
        if v:
            c["views"] = v
            c["ratio"] = round(v / (c["channel_median"] or 1), 2)


def _channel_median(yt, cid: str, n: int) -> float | None:
    ch = yt.channels([cid], part="contentDetails")
    if not ch:
        return None
    up = ch[0].get("contentDetails", {}).get("relatedPlaylists", {}).get("uploads")
    if not up:
        return None
    ids = yt.uploads(up, n)
    views = [int(v.get("statistics", {}).get("viewCount", 0) or 0) for v in yt.videos(ids, part="statistics")]
    return statistics.median(views) if len(views) >= 5 else None


def search_candidates(yt, genre: str, query: str, medians: dict, bcfg: dict, genres: dict, today: date) -> list[dict]:
    """search.list (100 đơn vị) theo lượt xem, video dài; trung vị kênh mới đo từ 50 video gần nhất (~3 đơn vị/kênh)."""
    j = yt.get("search", {"part": "snippet", "q": query, "type": "video", "regionCode": "VN", "relevanceLanguage": "vi",
                          "videoDuration": "long", "order": "viewCount", "maxResults": 25})
    out = []
    for it in j.get("items", []):
        vid = it.get("id", {}).get("videoId")
        sn = it.get("snippet", {})
        title = nfc(sn.get("title", "")).replace("&quot;", '"').replace("&#39;", "'").replace("&amp;", "&")
        if not vid or not is_story(title, bcfg) or classify_genre(title, genres) != genre:
            continue
        cid = sn.get("channelId", "")
        if cid not in medians:
            medians[cid] = _channel_median(yt, cid, int(bcfg.get("channel_sample", 50)))
        med = medians.get(cid)
        if not med:
            continue
        pub = (sn.get("publishedAt") or "")[:10]
        out.append({"id": vid, "title": title, "channel_id": cid, "channel": sn.get("channelTitle", ""), "published": pub,
                    "age_days": (today - date.fromisoformat(pub)).days if pub else None, "views": 0, "channel_median": med,
                    "ratio": 0.0, "source": f"search.list «{query}» (viewCount)"})
    return out


def fetch_subs(vid: str, ytdlp: str | None = None) -> Path | None:
    """Phụ đề tiếng Việt tự động (ưu tiên vi-orig) → data/style/subs/<id>.vtt. Không tải video/âm thanh."""
    SUBS_DIR.mkdir(parents=True, exist_ok=True)
    dst = SUBS_DIR / f"{vid}.vtt"
    if dst.exists() and dst.stat().st_size > 1000:
        return dst
    exe = ytdlp or str(Path(sys.executable).parent / "yt-dlp.exe")
    if not Path(exe).exists():
        exe = str(Path(sys.executable).parent / "yt-dlp")
    if not Path(exe).exists():
        raise TitiError("Chưa có yt-dlp trong .venv (pip install yt-dlp) — hỏi người vận hành trước khi cài")
    cmd = [exe, "--skip-download", "--write-auto-subs", "--sub-langs", "vi-orig,vi", "--sub-format", "vtt",
           "--no-warnings", "--quiet", "-o", str(SUBS_DIR / "%(id)s.%(ext)s"), f"https://www.youtube.com/watch?v={vid}"]
    try:
        subprocess.run(cmd, capture_output=True, timeout=180)
    except subprocess.TimeoutExpired:
        return None
    got = [SUBS_DIR / f"{vid}.vi-orig.vtt", SUBS_DIR / f"{vid}.vi.vtt"]
    src = next((p for p in got if p.exists() and p.stat().st_size > 1000), None)
    if src:
        src.replace(dst)
    for p in got:
        if p.exists():
            p.unlink()
    return dst if dst.exists() else None


def select_videos(pool: list[dict], bcfg: dict, genres: dict, has_subs) -> list[dict]:
    """Tham lam: theo genres.priority, mỗi thể loại tối đa per_genre video có tỉ lệ vượt trội cao nhất (tiêu đề có core_words của
    thể loại đứng trước; ≤ max_per_channel/kênh; có phụ đề); thiếu thì lấp tới target_videos bằng video vượt trội nhất còn lại (ưu tiên 5 thể loại)."""
    target, per_g, per_ch = int(bcfg["target_videos"]), int(bcfg["per_genre"]), int(bcfg["max_per_channel"])
    pool = sorted(pool, key=lambda c: -c["ratio"])
    chosen, seen, chc = [], set(), Counter()

    def take(c) -> bool:
        if c["id"] in seen or chc[c["channel_id"]] >= per_ch or len(chosen) >= target:
            return False
        seen.add(c["id"])
        if not has_subs(c):
            return False
        chosen.append(c)
        chc[c["channel_id"]] += 1
        return True

    for g in genres.get("priority") or GENRE_KEYS:
        n = 0
        core = [nfc(w).lower() for w in (genres.get(g) or {}).get("core_words", [])]
        is_core = lambda c: any(w in _norm(c["title"]) for w in core)  # noqa: E731
        for c in sorted(pool, key=lambda c: (not is_core(c), -c["ratio"])):
            if n >= per_g:
                break
            if c.get("genre") == g and take(c):
                n += 1
    for c in pool:
        if c.get("genre") in GENRE_KEYS:
            take(c)
    for c in pool:
        take(c)
    return chosen


# ---------------------------------------------------------------- LLM (đếm lượt, có trần)
class LLMBudget:
    def __init__(self, cap: int):
        self.cap, self.used, self.by = int(cap), 0, Counter()
        self.lock = threading.Lock()

    def take(self, what: str) -> None:
        with self.lock:
            if self.used >= self.cap:
                raise TitiError(f"chạm trần LLM của titi style ({self.cap} lượt) — tăng bench.llm_budget nếu thật cần")
            self.used += 1
            self.by[what] += 1


def ask_json(cfg: Config, budget: LLMBudget, prompt: str, *, what: str, model: str = "", validate=None, retries: int = 1):
    from .. import llm
    last = ""
    for attempt in range(retries + 1):
        p = prompt if attempt == 0 else prompt + f"\n\nLẦN TRƯỚC LỖI: {last}. Chỉ xuất JSON hợp lệ."
        budget.take(what)
        if cfg.pipeline["llm"]["provider"] == "claude_code":
            txt = llm._claude_code(cfg, p, "", model=model)
        else:
            txt = llm.complete(cfg, p)
        try:
            data = llm.extract_json(txt)
            if validate:
                validate(data)
            return data
        except (ValueError, KeyError, TypeError, AssertionError) as e:
            last = str(e)[:200]
            log(f"  JSON chưa hợp lệ ({what}: {last}), gọi lại")
    raise TitiError(f"LLM không trả JSON hợp lệ ({what}): {last}")


def ask_text(cfg: Config, budget: LLMBudget, prompt: str, *, what: str, model: str = "", validate=None, retries: int = 1) -> str:
    from .. import llm
    last = ""
    for attempt in range(retries + 1):
        p = prompt if attempt == 0 else prompt + f"\n\nLẦN TRƯỚC LỖI: {last}. Viết lại đúng định dạng."
        budget.take(what)
        txt = llm._claude_code(cfg, p, "", model=model) if cfg.pipeline["llm"]["provider"] == "claude_code" else llm.complete(cfg, p)
        try:
            if validate:
                validate(txt)
            return txt
        except (ValueError, KeyError, TypeError, AssertionError) as e:
            last = str(e)[:200]
            log(f"  trả lời chưa đúng định dạng ({what}: {last}), gọi lại")
    raise TitiError(f"LLM không trả đúng định dạng ({what}): {last}")


def _prompt(name: str, **kw) -> str:
    t = (ROOT / "prompts" / f"{name}.md").read_text(encoding="utf-8")
    for k, v in kw.items():
        t = t.replace("{{" + k + "}}", str(v))
    return t


def _mmss(t: float) -> str:
    return f"{int(t // 60):02d}:{int(t % 60):02d}"


def _check_opening(d: dict, n: int) -> None:
    assert isinstance(d.get("story_start"), int) and 0 <= d["story_start"] < n, "story_start"
    h = d["hook"]
    assert h.get("opens_with") in OPENS_WITH, "hook.opens_with"
    for f in HOOK_FLAGS:
        assert isinstance(h.get(f), bool), f"hook.{f}"
    assert isinstance(h.get("pattern"), list) and h["pattern"], "hook.pattern"
    assert isinstance(d.get("entities"), list), "entities"
    assert d.get("conflict_idx") is None or isinstance(d["conflict_idx"], int), "conflict_idx"


def _check_body(d: dict) -> None:
    assert isinstance(d.get("cliff"), list), "cliff"
    assert isinstance(d.get("labels"), dict), "labels"
    assert isinstance(d.get("beats"), list), "beats"
    assert isinstance(d.get("ending"), dict), "ending"


def dialogue_windows(sents: list[dict], start: int, fracs: list[float], n: int) -> list[tuple[int, int]]:
    """Cửa sổ mẫu [a, b) quanh các vị trí tương đối trong phần truyện (sau story_start), không chồng nhau."""
    body = len(sents) - start
    out = []
    for f in fracs:
        a = start + int(body * f) - n // 2
        a = max(start, min(a, len(sents) - n))
        b = min(len(sents), a + n)
        if out and a < out[-1][1]:
            a = out[-1][1]
            b = min(len(sents), a + n)
        if b > a:
            out.append((a, b))
    return out


def analyze_video(cfg: Config, scfg: dict, budget: LLMBudget, v: dict, sents: list[dict], reanalyze: bool = False) -> dict:
    """2 lượt LLM / video, cache data/style/subs/<id>.analysis.json (kèm danh sách câu đã dùng)."""
    b = scfg["bench"]
    cache = SUBS_DIR / f"{v['id']}.analysis.json"
    key = hashlib.sha1(json.dumps([s["text"] for s in sents], ensure_ascii=False).encode()).hexdigest()[:12]
    old = read_json(cache, default={}) or {}
    if old.get("opening") and old.get("body") and old.get("sentences") and (old.get("key") == key or not reanalyze):
        return old   # số đo dùng đúng danh sách câu đã gửi LLM (lưu trong cache) → đổi cách tách câu không làm lệch chỉ số
    res = {"key": key, "id": v["id"]}
    if old.get("key") == key and old.get("opening"):
        res["opening"] = old["opening"]
    else:
        win = [s for s in sents if s["t0"] <= b["opening_window_s"]]
        lines = "\n".join(f"{s['i']} [{_mmss(s['t0'])}] {s['text']}" for s in win)
        res["opening"] = ask_json(cfg, budget, _prompt("style_opening", SENTENCES=lines, GENRES=", ".join(GENRE_KEYS),
                                                         OPENS=" | ".join(OPENS_WITH)),
                                  what="opening", model=b.get("model_main", ""), validate=lambda d: _check_opening(d, len(win)))
        write_json(cache, res)
    start = int(res["opening"]["story_start"])
    wins = dialogue_windows(sents, start, b["dialogue_windows"], int(b["dialogue_window_n"]))
    ranges = ", ".join(f"{a}–{z - 1}" for a, z in wins)
    lines = "\n".join(f"{s['i']} {s['text']}" for s in sents[start:])
    res["windows"] = wins
    res["body"] = ask_json(cfg, budget, _prompt("style_body", SENTENCES=lines, RANGES=ranges, BEATS=" | ".join(BEAT_KINDS)),
                           what="body", model=b.get("model_cheap", ""), validate=_check_body)
    res["sentences"] = sents
    write_json(cache, res)
    return res


# ---------------------------------------------------------------- số đo từng video
def measure(v: dict, sents: list[dict], an: dict, scfg: dict) -> dict:
    """Số đo của một video (không chứa câu chữ)."""
    b = scfg["bench"]
    op, body = an["opening"], an["body"]
    start = int(op["story_start"])
    t_start = sents[start]["t0"] if start < len(sents) else 0.0
    story = sents[start:]
    dur = sents[-1]["t1"] if sents else 0.0
    m: dict = {"duration_s": round(dur), "sentences": len(sents), "story_start_s": round(t_start, 1),
               "syllables_total": sum(s["syl"] for s in story)}
    syl = [s["syl"] for s in story]
    m["sentence_syl"] = dist(syl, 1)
    m["syl_per_min"] = round(m["syllables_total"] / max(1e-9, (dur - t_start) / 60), 1) if dur > t_start else None

    # thoại / dẫn (mẫu 3 cửa sổ)
    labels = {int(k): str(x) for k, x in (body.get("labels") or {}).items() if str(k).lstrip("-").isdigit()}
    in_win = {i for a, z in an.get("windows", []) for i in range(a, z)}
    lab = {i: x for i, x in labels.items() if i in in_win and i < len(sents)}
    n_t = [i for i, x in lab.items() if x.startswith("T")]
    m["dialogue"] = {
        "labeled": len(lab),
        "share_sent": round(len(n_t) / len(lab), 3) if lab else None,
        "share_syl": round(sum(sents[i]["syl"] for i in n_t) / max(1, sum(sents[i]["syl"] for i in lab)), 3) if lab else None,
    }
    turns = [lab[i].split(":", 1)[1] if ":" in lab[i] else "ngucanh" for i in n_t]
    turns = [t for t in turns if t != "tiep"]
    m["attribution"] = {"turns": len(turns), **{k: (round(turns.count(k) / len(turns), 3) if turns else None) for k in ATTR_KINDS}}

    # mở đầu: tên riêng + thuật ngữ trong 2 phút đầu truyện / 300 âm tiết đầu truyện
    cum, lim_i = 0, start
    for s in story:
        cum += s["syl"]
        lim_i = s["i"]
        if cum >= b["opening_syl"]:
            break
    ents = [e for e in op.get("entities") or [] if isinstance(e, dict) and isinstance(e.get("idx"), int)]
    def cnt(pred):  # noqa: E306
        sel = [e for e in ents if start <= e["idx"] < len(sents) and pred(sents[e["idx"]])]
        return {"total": len(sel), "ten_rieng": sum(1 for e in sel if e.get("kind") == "tên riêng"),
                "thuat_ngu": sum(1 for e in sel if e.get("kind") == "thuật ngữ")}
    m["opening_entities_120s"] = cnt(lambda s: s["t0"] - t_start <= b["opening_s"])
    m["opening_entities_300syl"] = cnt(lambda s: s["i"] <= lim_i)

    # câu treo
    cl = sorted({int(i) for i in body.get("cliff") or [] if isinstance(i, int) or str(i).isdigit()})
    cl = [i for i in cl if start <= i < len(sents)]
    ts = [sents[i]["t0"] for i in cl]
    gaps = [round(b2 - a2, 1) for a2, b2 in zip(ts, ts[1:])]
    m["cliff"] = {"count": len(cl), "per_10min": round(len(cl) / max(1e-9, (dur - t_start) / 600), 2) if dur > t_start else None,
                  "first_s": round(ts[0] - t_start, 1) if ts else None, "gap_s": dist(gaps, 1)}

    # xung đột chính
    ci = op.get("conflict_idx")
    if isinstance(ci, int) and start <= ci < len(sents):
        m["conflict_onset_s"] = round(sents[ci]["t0"] - t_start, 1)
        m["conflict_onset_video_s"] = round(sents[ci]["t0"], 1)
        m["conflict_sentences"] = ci - start + 1
        m["conflict_censored"] = False
    else:
        m["conflict_onset_s"] = round(b["opening_window_s"] - t_start, 1)
        m["conflict_onset_video_s"] = float(b["opening_window_s"])
        m["conflict_sentences"] = None
        m["conflict_censored"] = True   # chưa lộ trong cửa sổ → ghi giá trị chặn dưới

    # hook
    h = op["hook"]
    he = op.get("hook_end_idx")
    he = he if isinstance(he, int) and start <= he < len(sents) else None
    m["hook"] = {"opens_with": h["opens_with"], **{f: bool(h[f]) for f in HOOK_FLAGS},
                 "sentences": (he - start + 1) if he is not None else None,
                 "seconds": round(sents[he]["t1"] - t_start, 1) if he is not None else None,
                 "pattern": [str(x)[:120] for x in h["pattern"]][:6],
                 "intro_kind": op.get("intro_kind", ""), "has_summary_blurb": bool(op.get("has_summary_blurb"))}

    # cấu trúc
    beats = [x for x in body.get("beats") or [] if isinstance(x, dict) and x.get("kind") in BEAT_KINDS and isinstance(x.get("idx"), int)]
    span = max(1e-9, dur - t_start)
    pos = lambda i: round((sents[min(i, len(sents) - 1)]["t0"] - t_start) / span, 3)  # noqa: E731
    m["structure"] = {"escalations": sum(1 for x in beats if x["kind"] == "leo thang"),
                      "reversals": sum(1 for x in beats if x["kind"] == "đảo chiều"),
                      "beats": [{"kind": x["kind"], "pos": pos(x["idx"])} for x in sorted(beats, key=lambda x: x["idx"])],
                      "ending": {k: body["ending"].get(k) for k in ("kind", "has_lesson", "has_next_teaser")}}
    m["llm_genre"] = op.get("genre")
    return m


# ---------------------------------------------------------------- gộp
def _vals(ms: list[dict], path: str) -> list:
    out = []
    for m in ms:
        cur = m
        for k in path.split("."):
            cur = cur.get(k) if isinstance(cur, dict) else None
        out.append(cur)
    return [x for x in out if isinstance(x, (int, float)) and not isinstance(x, bool)]


METRICS = {   # khóa tổng hợp → đường dẫn số đo từng video
    "dialogue_share_sent": "dialogue.share_sent",
    "dialogue_share_syl": "dialogue.share_syl",
    "sentence_syl_median": "sentence_syl.median",
    "sentence_syl_p75": "sentence_syl.p75",
    "syl_per_min": "syl_per_min",
    "attribution_truoc": "attribution.truoc",
    "attribution_sau": "attribution.sau",
    "attribution_goi": "attribution.goi",
    "attribution_ngucanh": "attribution.ngucanh",
    "opening_entities_120s": "opening_entities_120s.total",
    "opening_names_120s": "opening_entities_120s.ten_rieng",
    "opening_terms_120s": "opening_entities_120s.thuat_ngu",
    "opening_entities_300syl": "opening_entities_300syl.total",
    "opening_names_300syl": "opening_entities_300syl.ten_rieng",
    "opening_terms_300syl": "opening_entities_300syl.thuat_ngu",
    "cliff_gap_median_s": "cliff.gap_s.median",
    "cliff_per_10min": "cliff.per_10min",
    "cliff_first_s": "cliff.first_s",
    "conflict_onset_s": "conflict_onset_s",
    "conflict_onset_video_s": "conflict_onset_video_s",
    "conflict_sentences": "conflict_sentences",
    "story_start_s": "story_start_s",
    "hook_sentences": "hook.sentences",
    "hook_seconds": "hook.seconds",
    "escalations": "structure.escalations",
    "reversals": "structure.reversals",
    "duration_s": "duration_s",
}


def aggregate(ms: list[dict]) -> dict:
    agg = {k: dist(_vals(ms, p), 3) for k, p in METRICS.items()}
    n = len(ms)
    agg["hook_flags_share"] = {f: round(sum(1 for m in ms if m["hook"].get(f)) / n, 3) if n else None for f in HOOK_FLAGS}
    agg["hook_opens_with"] = dict(Counter(m["hook"]["opens_with"] for m in ms).most_common())
    agg["ending_kind"] = dict(Counter(str(m["structure"]["ending"].get("kind")) for m in ms).most_common())
    agg["ending_lesson_share"] = round(sum(1 for m in ms if m["structure"]["ending"].get("has_lesson")) / n, 3) if n else None
    agg["conflict_censored"] = sum(1 for m in ms if m.get("conflict_censored"))
    pos: dict[str, list] = {}
    for m in ms:
        first = {}
        for bt in m["structure"]["beats"]:
            first.setdefault(bt["kind"], bt["pos"])
        for k, p in first.items():
            pos.setdefault(k, []).append(p)
    agg["beat_first_pos"] = {k: dist(v, 3) for k, v in pos.items()}
    return agg


def _band(d: dict) -> dict:
    return {"min": d["p25"], "target": d["median"], "max": d["p75"], "n": d["n"]}


def thresholds(agg: dict, scfg: dict) -> dict:
    """Ngưỡng cho lint/kiểm: dải p25–p75 (target = trung vị) của phân phối theo video. Không viết cứng số."""
    req = float(scfg["bench"]["flag_required_share"])
    t = {
        "rule": "min = p25, target = trung vị, max = p75 của phân phối theo video (n video); 'max_only' = chỉ chặn trên",
        "dialogue_share_sent": _band(agg["dialogue_share_sent"]),
        "dialogue_share_syl": _band(agg["dialogue_share_syl"]),
        "sentence_syl_median": _band(agg["sentence_syl_median"]),
        "sentence_syl_p75": _band(agg["sentence_syl_p75"]),
        "syl_per_min": _band(agg["syl_per_min"]),
        "attribution": {k: _band(agg[f"attribution_{k}"]) for k in ATTR_KINDS},
        "opening_entities_120s": {**_band(agg["opening_entities_120s"]), "max_only": True},
        "opening_entities_300syl": {**_band(agg["opening_entities_300syl"]), "max_only": True},
        "cliff_gap_s": _band(agg["cliff_gap_median_s"]),
        "cliff_per_10min": _band(agg["cliff_per_10min"]),
        "cliff_first_s": {**_band(agg["cliff_first_s"]), "max_only": True},
        "conflict_onset_s": {**_band(agg["conflict_onset_s"]), "max_only": True},
        "hook_sentences": _band(agg["hook_sentences"]),
        "hook_seconds": _band(agg["hook_seconds"]),
        "escalations": _band(agg["escalations"]),
        "hook_required": [f for f, s in agg["hook_flags_share"].items() if s is not None and s >= req],
        "hook_required_share": req,
        "hook_opens_with_common": [k for k, _ in Counter(agg["hook_opens_with"]).most_common(3)],
    }
    return t


# ---------------------------------------------------------------- lệnh
def _own_channel(cfg: Config) -> str:
    return str((cfg.channel or {}).get("youtube_channel_id") or "")


def build_selection(cfg: Config, scfg: dict, yt, today: date) -> tuple[list[dict], dict]:
    b, g = scfg["bench"], scfg["genres"]
    stats = {"iq_candidates": 0, "searches": []}
    pool, medians = iq_candidates(b, _own_channel(cfg), today)
    stats["iq_candidates"] = len(pool)
    pool = [c for c in pool if c["age_days"] >= b["min_age_days"] and c["ratio"] >= b["outlier_x"] and is_story(c["title"], b)]
    for c in pool:
        c["genre"] = classify_genre(c["title"], g)
    if yt is not None and yt.ok:
        _fetch_details(yt, pool)
    ok = lambda c: b["min_duration_s"] <= (c.get("duration_s") or 0) <= b["max_duration_s"]  # noqa: E731
    pool = [c for c in pool if ok(c)]
    if yt is not None and yt.ok:
        need = [k for k in (g.get("priority") or GENRE_KEYS)
                if len({c["channel_id"] for c in pool if c["genre"] == k}) < 2 or sum(1 for c in pool if c["genre"] == k) < 2 * b["per_genre"]]
        for k in need[: int(b["search_max_calls"])]:
            q = (b.get("search_queries") or {}).get(k)
            if not q:
                continue
            got = search_candidates(yt, k, q, medians, b, g, today)
            have = {c["id"] for c in pool}
            got = [c for c in got if c["id"] not in have]
            _fetch_details(yt, got)
            for c in got:
                c["genre"] = k
            got = [c for c in got if ok(c) and c["ratio"] >= b["outlier_x"]]
            stats["searches"].append({"genre": k, "query": q, "added": len(got)})
            pool += got
    stats["pool"] = len(pool)
    stats["pool_by_genre"] = dict(Counter(str(c["genre"]) for c in pool))
    return pool, stats


def bench(cfg: Config, *, reselect: bool = False, select_only: bool = False, reanalyze: bool = False, workers: int = 3) -> dict:
    t0 = time.time()
    scfg = style_cfg()
    b = scfg["bench"]
    today = date.today()
    budget = LLMBudget(b["llm_budget"])
    from ..iq.common import QuotaLedger, quota_day
    from ..iq.yt import YT
    ledger = QuotaLedger()
    used_before = ledger.used(quota_day(), "style")
    yt = YT(budget=int(b["quota_budget"]) + used_before, who="style", ledger=ledger)
    old = read_json(BENCH_PATH, default={}) or {}
    sel_cache = SUBS_DIR / "_selection.json"
    cached = read_json(sel_cache, default={}) or {}
    if cached.get("videos") and not reselect:
        chosen, sel_stats = cached["videos"], cached.get("stats", {})
        log(f"  dùng lại danh sách {len(chosen)} video (titi style bench --reselect để chọn lại)")
    else:
        if not yt.ok:
            log("  ⚠ chưa có YOUTUBE_API_KEY → không đo được thời lượng, chỉ dùng dữ liệu titi iq")
        pool, sel_stats = build_selection(cfg, scfg, yt if yt.ok else None, today)
        log(f"  ứng viên vượt trội đủ điều kiện: {len(pool)} {sel_stats['pool_by_genre']}")

        def has_subs(c):
            p = fetch_subs(c["id"])
            if not p:
                log(f"    ✘ {c['id']} không có phụ đề tự động tiếng Việt")
                return False
            if len(parse_vtt(p.read_text(encoding="utf-8"))) < 2000:
                log(f"    ✘ {c['id']} phụ đề quá ngắn")
                return False
            log(f"    ✔ {c['id']} {c['genre'] or 'khác'} ×{c['ratio']} {c['channel']}")
            return True

        chosen = select_videos(pool, b, scfg["genres"], has_subs)
        write_json(sel_cache, {"date": today.isoformat(), "videos": chosen, "stats": sel_stats})
        if old.get("status") or not old.get("thresholds") or reselect:   # ghi sớm danh sách (thumbnail đọc khóa videos)
            write_json(BENCH_PATH, {"schema": SCHEMA_VERSION, "status": "partial — chỉ danh sách video, số đo chưa chạy",
                                    "videos": [{"id": v["id"], "channel": v.get("channel", ""), "channel_id": v["channel_id"],
                                                "title": v["title"], "genre": v.get("genre") or "khác", "outlier_ratio": v["ratio"]}
                                               for v in chosen]})
    if not chosen:
        raise TitiError("không chọn được video nào (thiếu dữ liệu titi iq / phụ đề)")
    if select_only:
        for v in chosen:
            log(f"  {v['id']}  {str(v.get('genre') or 'khác'):<20} ×{v['ratio']:<6} {round((v.get('duration_s') or 0) / 60):>4}′  "
                f"{v.get('channel', '')[:24]:<24} {v['title'][:70]}")
        log(f"  quota {yt.units} đơn vị, {round(time.time() - t0)} s")
        return {"videos": chosen, "quota_units": yt.units}

    # tách câu + LLM
    sents_by = {}
    for v in chosen:
        p = fetch_subs(v["id"])
        if not p:
            raise TitiError(f"mất phụ đề {v['id']} — chạy lại với --reselect")
        sents_by[v["id"]] = split_sentences(parse_vtt(p.read_text(encoding="utf-8")), b["sentence_gap_s"], b["sentence_max_syl"])

    def one(v):
        an = analyze_video(cfg, scfg, budget, v, sents_by[v["id"]], reanalyze=reanalyze)
        return v["id"], an

    results, errors = {}, {}
    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        futs = {ex.submit(one, v): v for v in chosen}
        for f in futs:
            v = futs[f]
            try:
                vid, an = f.result()
                results[vid] = an
                log(f"  ✔ phân tích {vid}")
            except TitiError as e:
                errors[v["id"]] = str(e)
                log(f"  ✘ {v['id']}: {e}")
    videos, ms = [], []
    for v in chosen:
        an = results.get(v["id"])
        if not an:
            continue
        m = measure(v, an.get("sentences") or sents_by[v["id"]], an, scfg)
        ms.append(m)
        videos.append({"id": v["id"], "url": f"https://www.youtube.com/watch?v={v['id']}", "channel": v.get("channel", ""),
                       "channel_id": v["channel_id"], "genre": v.get("genre") or "khác", "title": v["title"],
                       "published": v.get("published"), "duration_s": v.get("duration_s"), "views": v["views"],
                       "channel_median_views": v["channel_median"], "outlier_ratio": v["ratio"], "source": v.get("source"),
                       "reason": (f"lượt xem ×{v['ratio']} trung vị kênh ({v['views']:,} / {int(v['channel_median']):,}); "
                                  f"thể loại {v.get('genre') or 'khác'} theo tiêu đề; {round((v.get('duration_s') or 0) / 60)} phút"),
                       "measures": m})
    agg = aggregate(ms)
    by_genre = {}
    for k in GENRE_KEYS:
        sub = [x["measures"] for x in videos if x["genre"] == k]
        by_genre[k] = {"n": len(sub), "videos": [x["id"] for x in videos if x["genre"] == k], **(aggregate(sub) if sub else {})}
    out = {
        "schema": SCHEMA_VERSION,
        "generated": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "method": method_doc(scfg),
        "selection": {"criteria": {k: b[k] for k in ("target_videos", "max_per_channel", "per_genre", "outlier_x", "min_age_days",
                                                      "min_duration_s", "max_duration_s")}, **sel_stats},
        "videos": videos,
        "aggregate": {"n": len(ms), **agg},
        "by_genre": by_genre,
        "thresholds": thresholds(agg, scfg),
        "runs": {**(old.get("runs") or {}),
                 "bench": {"date": today.isoformat(), "llm_calls": budget.used, "llm_by": dict(budget.by),
                           "quota_units": yt.units, "seconds": round(time.time() - t0), "errors": errors}},
    }
    validate_benchmark(out)
    write_json(BENCH_PATH, out)
    log(f"✔ {BENCH_PATH.relative_to(ROOT)} — {len(videos)} video, LLM {budget.used} lượt, quota {yt.units} đơn vị, "
        f"{round(time.time() - t0)} s")
    return out


def method_doc(scfg: dict) -> dict:
    b = scfg["bench"]
    return {
        "subtitles": "phụ đề tiếng Việt TỰ ĐỘNG của YouTube (yt-dlp --write-auto-subs, ưu tiên vi-orig), chỉ để đo; không lưu câu chữ vào file này",
        "sentences": f"gộp từ có mốc thời gian (dạng cuộn của YouTube, bỏ cue lặp) thành câu theo dấu . ? ! … hoặc khoảng lặng ≥ {b['sentence_gap_s']} s; "
                     f"câu > {b['sentence_max_syl']} âm tiết cắt ở khoảng lặng lớn nhất",
        "syllables": "số tiếng (cụm ký tự có chữ/số cách nhau bởi khoảng trắng); tính từ đầu truyện (sau lời chào kênh)",
        "story_start": "LLM (model_main) đánh dấu câu đầu tiên của nội dung truyện trong 10 phút đầu",
        "dialogue": (f"LLM (model_cheap) gắn nhãn N (dẫn) / T:<cách báo người nói> cho {len(b['dialogue_windows'])} cửa sổ × "
                     f"{b['dialogue_window_n']} câu ở {b['dialogue_windows']} độ dài truyện; phụ đề tự động không có ngoặc kép nên code "
                     "không tách được thoại. share_sent = câu thoại / câu đã gắn; share_syl theo âm tiết"),
        "attribution": "lượt thoại (bỏ câu nối tiếp cùng người nói): truoc = câu dẫn báo người nói đứng trước thoại; sau = báo sau thoại; "
                       "goi = gọi tên/xưng hô trong chính câu thoại; ngucanh = không báo, suy từ luân phiên/ngữ cảnh",
        "opening_entities": f"LLM liệt kê vị trí lần đầu của mỗi tên riêng/thuật ngữ (không ghi tên); code đếm trong {b['opening_s']} s đầu "
                            f"truyện và {b['opening_syl']} âm tiết đầu truyện",
        "cliff": "LLM (model_cheap) đọc toàn bộ phần truyện, đánh dấu câu treo (câu hỏi bỏ lửng, hứa hẹn/báo trước, đe dọa chưa thực hiện, "
                 "tiết lộ dở dang); code tính khoảng cách giây giữa hai câu treo liên tiếp, lấy trung vị mỗi video",
        "conflict_onset": f"LLM (model_main) chỉ câu mà xung đột chính lộ rõ trong {b['opening_window_s']} s đầu; giây tính từ đầu truyện "
                          "(conflict_onset_video_s: từ đầu video); không thấy trong cửa sổ → ghi giá trị chặn = cửa sổ (conflict_censored)",
        "hook": f"LLM (model_main) phân tích {b['hook_s']} s đầu truyện: cờ hình ảnh cụ thể/xung đột/cái giá/câu hỏi treo/ngôi thứ nhất, "
                "mở bằng gì, số câu, mẫu TRỪU TƯỢNG theo vai (không tên, không trích)",
        "structure": "LLM (model_cheap) đánh dấu mốc cấu trúc (xung đột chính, leo thang, đảo chiều, cao trào, giải quyết, kết) và kiểu kết; "
                     "lưu vị trí tương đối 0–1",
        "distribution": "mỗi số đo là một giá trị/video; tổng hợp = phân phối theo video (n, p25, trung vị, p75; phân vị nội suy tuyến tính)",
        "thresholds": "min = p25, target = trung vị, max = p75; cờ hook 'bắt buộc' khi có ở ≥ flag_required_share video",
    }


REQUIRED_TOP = ("schema", "generated", "method", "selection", "videos", "aggregate", "by_genre", "thresholds", "runs")


def validate_benchmark(d: dict) -> None:
    """Kiểm schema benchmark.json (lint/kiểm đọc khóa thresholds)."""
    for k in REQUIRED_TOP:
        if k not in d:
            raise TitiError(f"benchmark.json thiếu khóa {k}")
    if d["schema"] != SCHEMA_VERSION:
        raise TitiError(f"benchmark.json schema {d['schema']} ≠ {SCHEMA_VERSION}")
    for v in d["videos"]:
        for k in ("id", "channel", "channel_id", "genre", "outlier_ratio", "reason", "measures"):
            if k not in v:
                raise TitiError(f"video {v.get('id')} thiếu {k}")
    t = d["thresholds"]
    for k in ("dialogue_share_sent", "sentence_syl_median", "cliff_gap_s", "conflict_onset_s", "opening_entities_120s",
              "opening_entities_300syl", "attribution", "hook_required"):
        if k not in t:
            raise TitiError(f"thresholds thiếu {k}")
    for k, x in t.items():
        if isinstance(x, dict) and "min" in x and x["min"] is not None and x["max"] is not None and x["min"] > x["max"]:
            raise TitiError(f"thresholds.{k}: min > max")


def load_benchmark() -> dict:
    """Cho lint/kiểm: đọc benchmark.json (đã kiểm schema)."""
    d = read_json(BENCH_PATH)
    validate_benchmark(d)
    return d
