"""Sau khi đăng — `titi iq track <video_id|truyện> [--video ID]`.

48 giờ đầu: view/giờ so với trung vị kênh mình (các video đã track ở mốc ~48 giờ; chưa đủ thì view/ngày trọn đời ÷ 24 từ
`titi iq audit` — ghi rõ là ước lượng). CTR / giữ chân: gọi tools/yt/yt-reach.mjs + yt-report.mjs khi đã đăng nhập OAuth
(chưa thì bỏ qua êm). Gợi ý: CTR thấp → 2 phương án tiêu đề + chữ thumbnail khác cho Test & Compare; rơi giữ chân lớn →
câu thoại/nhịp tại điểm rơi (timeline.json). Ghi một dòng vào data/SO-LIEU.md.
"""
from __future__ import annotations

import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from ..config import Config
from ..util import ROOT, TitiError, log, mmss, read_json, write_json, write_text
from .common import iq_dir, median, parse_time, settings
from .yt import YT

SO_LIEU = ROOT / "data" / "SO-LIEU.md"
MARK = "<!-- iq-track: dòng mới chèn phía trên dòng này -->"
SO_LIEU_TPL = f"""# Số liệu kênh Ti Ti Audio

## Theo dõi 48 giờ đầu (`titi iq track`)

| Lúc chạy | Video | Truyện | Tuổi (giờ) | View | View/giờ | × trung vị kênh | CTR | Giữ 0:30 | Gợi ý |
|---|---|---|---|---|---|---|---|---|---|
{MARK}

## Mốc 24h / 7d / 28d (`node tools/yt/yt-report.mjs video <ID> --moc … --project stories/<id> --append`)

| Video | Đăng | Mốc | Hiển thị | CTR | Lượt xem | AVD | Giữ 0:30 | Nguồn chính | Đăng ký | Điểm rơi |
|---|---|---|---|---|---|---|---|---|---|---|
"""


def ensure_so_lieu() -> None:
    if not SO_LIEU.exists():
        write_text(SO_LIEU, SO_LIEU_TPL)


def append_track_row(cells: list) -> None:
    ensure_so_lieu()
    txt = SO_LIEU.read_text(encoding="utf-8")
    row = "| " + " | ".join(str(c).replace("|", "/").replace("\n", " ") for c in cells) + " |"
    if MARK in txt:
        txt = txt.replace(MARK, row + "\n" + MARK, 1)
    else:
        txt = txt.rstrip("\n") + "\n" + row + "\n"
    write_text(SO_LIEU, txt)


# ---------------- OAuth (tools/yt) ----------------
def has_oauth() -> bool:
    d = Path(os.environ.get("YT_CONFIG_DIR") or (Path.home() / ".config" / "titi-youtube"))
    return (d / "token.json").exists()


def node(script: str, *args: str) -> tuple[int, str]:
    try:
        r = subprocess.run(["node", str(ROOT / "tools" / "yt" / script), *args], cwd=ROOT, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=180)
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, str(e)


def pct_num(s: str) -> float | None:
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*%", s or "")
    return float(m.group(1).replace(",", ".")) if m else None


def parse_report(out: str) -> dict:
    """Đọc kết quả yt-report.mjs video: CTR, giữ ở 0:30, bảng điểm rơi (giây, % rơi)."""
    res: dict = {"ctr": None, "hold30": None, "drops": []}
    m = re.search(r"CTR\s+([^\n·]+)", out)
    if m:
        res["ctr"] = pct_num(m.group(1))
    m = re.search(r"Giữ ở 0:30:\s*([^\n(]+)", out)
    if m:
        res["hold30"] = pct_num(m.group(1))
    if "## Điểm rơi lớn" in out:
        for line in out.split("## Điểm rơi lớn", 1)[1].splitlines():
            mm = re.match(r"\|\s*((?:\d+:)?\d+:\d{2})\s*\|\s*([\d.,]+)\s*%", line)
            if mm:
                p = [int(x) for x in mm.group(1).split(":")]
                sec = p[0] * 3600 + p[1] * 60 + p[2] if len(p) == 3 else p[0] * 60 + p[1]
                res["drops"].append({"sec": sec, "drop": float(mm.group(2).replace(",", "."))})
    return res


def parse_reach(out: str, vid: str) -> float | None:
    for line in out.splitlines():
        if vid in line:
            cells = [c.strip() for c in line.strip("|").split("|")]
            if len(cells) >= 3:
                return pct_num(cells[2])
    return None


# ---------------- gợi ý ----------------
def line_at(tl: dict, sec: float) -> dict | None:
    lines = tl.get("lines") or []
    best = None
    for l in lines:
        if l["start"] <= sec + 0.5:
            best = l
        else:
            break
    if not best:
        return None
    beat = None
    for b in tl.get("beats") or []:
        if b["at"] <= best["start"]:
            beat = b["n"]
    return {**best, "beat": beat}


def alternatives(st, current_title: str, S: dict) -> dict:
    """2 chữ thumbnail khác (seo_draft). Tiêu đề = câu móc dịch từ tiêu đề nguồn — không có phương án tiêu đề khác."""
    meta = read_json(st.p("upload", "metadata.json"), default={}) or {}
    titles: list[str] = []
    draft = read_json(st.p("seo_draft.json"), default={}) or {}
    used = {t.get("text") for t in meta.get("thumb_texts") or []}
    thumbs = [t for t in draft.get("thumbnail_text_options") or []][1:3] or [t for t in draft.get("thumbnail_text_options") or [] if t not in used][:2]
    return {"titles": titles, "thumb_texts": thumbs}


def suggestions(S: dict, *, ratio: float | None, age_h: float, ctr: float | None, hold30: float | None, drops: list[dict],
                tl: dict | None, alts: dict | None) -> list[str]:
    out = []
    low_ctr = ctr is not None and ctr < float(S["ctr_low"])
    if low_ctr or (ctr is None and ratio is not None and ratio < 0.5 and age_h >= 12):
        why = f"CTR {ctr} % < {S['ctr_low']} %" if low_ctr else f"view/giờ chỉ {ratio}× trung vị kênh (chưa có CTR — có thể do thumbnail/tiêu đề)"
        s = f"{why} → đổi thumbnail/tiêu đề, chạy Test & Compare trong YouTube Studio"
        if alts and alts.get("titles"):
            s += ". Tiêu đề thử: " + " ‖ ".join(f"«{t}»" for t in alts["titles"])
        if alts and alts.get("thumb_texts"):
            s += ". Chữ thumbnail thử: " + " ‖ ".join(f"«{t}»" for t in alts["thumb_texts"])
        out.append(s)
    if hold30 is not None and hold30 < float(S["hold30_low"]):
        first = ""
        if tl and tl.get("lines"):
            first = " Mở đầu hiện tại: «" + " ".join(l["text"] for l in tl["lines"][:3])[:160] + "»"
        out.append(f"giữ ở 0:30 = {hold30} % < {S['hold30_low']} % → sửa hook 40 giây đầu (truyện sau).{first}")
    for d in drops:
        if d["drop"] < float(S["drop_big"]):
            continue
        l = line_at(tl, d["sec"]) if tl else None
        where = f" — nhịp {l['beat']}, {l.get('key') or l.get('speaker')}: «{l['text'][:120]}»" if l else ""
        out.append(f"rơi {d['drop']} % ở {mmss(d['sec'])}{where} → xem lại nhịp/độ dài đoạn này")
    if ratio is not None and ratio >= 2:
        out.append(f"view/giờ {ratio}× trung vị kênh — video đang thắng: giữ nguyên, ghi lại motif/tiêu đề này")
    return out


# ---------------- chạy ----------------
def find_story(cfg: Config, ref: str):
    from ..project import Story
    try:
        return Story(cfg, ref)
    except (TitiError, ValueError):
        return None


def story_by_video(cfg: Config, vid: str):
    from ..project import Registry, Story
    for n, it in Registry(cfg).data.get("items", {}).items():
        if it.get("youtube_id") == vid:
            try:
                return Story(cfg, str(n))
            except TitiError:
                return None
    return None


def baseline_vph(vid: str, hours: float) -> tuple[float, str]:
    """Trung vị view/giờ của các video kênh mình ở mốc ~48 giờ (từ data/iq/track/*.json); thiếu thì ước lượng từ audit."""
    vals = []
    for f in (iq_dir() / "track").glob("*.json"):
        if f.stem == vid:
            continue
        d = read_json(f, default={}) or {}
        pub = d.get("published")
        if not pub:
            continue
        best = None
        for t, v in d.get("snaps") or []:
            age = (parse_time(t) - parse_time(pub)).total_seconds() / 3600
            if 0.6 * hours <= age <= 1.4 * hours and (best is None or abs(age - hours) < abs(best[0] - hours)):
                best = (age, v)
        if best:
            vals.append(best[1] / best[0])
    if len(vals) >= 3:
        return median(vals), f"trung vị {len(vals)} video kênh mình ở mốc ~{int(hours)} giờ"
    from .audit import own_median_vpd
    m = own_median_vpd()
    if m:
        return m / 24, "ước lượng: trung vị view/ngày trọn đời ÷ 24 (titi iq audit) — chưa đủ video đã track"
    return 0.0, "chưa có số liệu kênh mình (chạy `titi iq audit`, track ≥ 3 video)"


def run(cfg: Config, ref: str, video: str | None = None) -> dict:
    from ..project import Registry
    S = settings(cfg)
    st = None
    vid = None
    if re.fullmatch(r"[\w-]{11}", ref) and not ref.isdigit():
        vid = ref
        st = story_by_video(cfg, vid)
    else:
        st = find_story(cfg, ref)
        if not st:
            raise TitiError(f"Không thấy truyện «{ref}» (truyền video id 11 ký tự hoặc số truyện)")
        if st.practice:
            raise TitiError(f"{st.id} là truyện bài tập — titi iq không theo dõi/ghi log cho bài tập")
        item = Registry(cfg).data.get("items", {}).get(str(st.index), {})
        vid = video or item.get("youtube_id") or st.state.get("youtube_id")
        if not vid:
            raise TitiError(f"Truyện {st.index} chưa gắn video — chạy `titi iq track {st.index} --video <ID>` một lần")
        if video:
            Registry(cfg).set(st.index, youtube_id=video)
    yt = YT(budget=int(S["daily_quota_budget"]))
    res: dict = {"video": vid, "story": st.id if st else None, "notes": [], "suggestions": []}
    if not yt.ok:
        res["notes"].append("chưa có YOUTUBE_API_KEY trong .env → không đọc được lượt xem")
        return res
    items = yt.videos([vid], part="snippet,statistics,contentDetails")
    if not items:
        raise TitiError(f"Không thấy video {vid}")
    v = items[0]
    now = datetime.now(timezone.utc)
    pub = parse_time(v["snippet"]["publishedAt"])
    age_h = max(0.1, (now - pub).total_seconds() / 3600)
    views = int(v["statistics"].get("viewCount", 0) or 0)
    tp = iq_dir() / "track" / f"{vid}.json"
    hist = read_json(tp, default={}) or {}
    hist.update(title=v["snippet"]["title"], published=v["snippet"]["publishedAt"])
    hist["snaps"] = (hist.get("snaps") or []) + [[now.isoformat(timespec="seconds"), views]]
    write_json(tp, hist)
    vph = views / age_h
    base, base_note = baseline_vph(vid, min(age_h, float(S["track_hours"])))
    ratio = round(vph / base, 2) if base else None
    res.update(title=v["snippet"]["title"], age_h=round(age_h, 1), views=views, vph=round(vph, 1), baseline=round(base, 1), baseline_note=base_note, ratio=ratio)
    if age_h > float(S["track_hours"]):
        res["notes"].append(f"video đã {age_h:.0f} giờ (> {S['track_hours']} giờ) — view/giờ tính trung bình từ lúc đăng")

    ctr = hold30 = None
    drops: list[dict] = []
    if has_oauth():
        rc, out = node("yt-reach.mjs", "show", vid, "--days", "28")
        if rc == 0:
            ctr = parse_reach(out, vid)
        moc = "24h" if age_h < 24 * 7 else "7d"
        args = ["video", vid, "--moc", moc] + (["--project", str(st.dir.relative_to(ROOT))] if st else [])
        rc, out = node("yt-report.mjs", *args)
        if rc == 0:
            rep = parse_report(out)
            ctr = rep["ctr"] if rep["ctr"] is not None else ctr
            hold30, drops = rep["hold30"], rep["drops"]
        else:
            res["notes"].append("yt-report chưa có số (Analytics trễ 1–3 ngày): " + out.strip().splitlines()[-1][:120] if out.strip() else "yt-report lỗi")
    else:
        res["notes"].append("chưa đăng nhập OAuth (node tools/yt/yt-auth.mjs login) → bỏ qua CTR/giữ chân")
    tl = read_json(st.p("timeline.json"), default={}) if st else None
    alts = alternatives(st, v["snippet"]["title"], S) if st else None
    res.update(ctr=ctr, hold30=hold30, drops=drops)
    if st and (ctr is not None or hold30 is not None):     # học vòng lại (docs/TITLE.md §8)
        from .title_kb import record_own
        kb = record_own(vid, story=st.id, title=v["snippet"]["title"], ctr=ctr, hold30=hold30)
        for x in kb.get("low_patterns") or []:
            res["notes"].append(f"khuôn tiêu đề «{x['pattern']}» bị hạ trọng số (CTR {x['ctr_median']} % < trung vị kênh {x['channel_median']} %)")
    res["suggestions"] = suggestions(S, ratio=ratio, age_h=age_h, ctr=ctr, hold30=hold30, drops=drops, tl=tl or None, alts=alts)
    res["yt_units"] = yt.units
    append_track_row([datetime.now().strftime("%Y-%m-%d %H:%M"), f"[{v['snippet']['title']}](https://youtu.be/{vid})", st.index if st else "–",
                      f"{age_h:.0f}", f"{views:,}", f"{vph:,.1f}", ratio if ratio is not None else "–",
                      f"{ctr} %" if ctr is not None else "–", f"{hold30} %" if hold30 is not None else "–",
                      "; ".join(res["suggestions"])[:400] or "–"])
    log(f"  ✔ ghi data/SO-LIEU.md")
    return res


def render_md(res: dict) -> list[str]:
    L = [f"## Theo dõi sau khi đăng — {res.get('title', res['video'])}", ""]
    L += [f"> ⚠ {n}" for n in res.get("notes") or []]
    if "views" in res:
        L += ["", f"- https://youtu.be/{res['video']} · {res['age_h']} giờ · {res['views']:,} view · {res['vph']:,} view/giờ",
              f"- So với kênh: {res['ratio'] if res['ratio'] is not None else '–'}× ({res['baseline_note']})",
              f"- CTR: {res.get('ctr') if res.get('ctr') is not None else '–'} · giữ ở 0:30: {res.get('hold30') if res.get('hold30') is not None else '–'}"]
    L += ["", "### Gợi ý", ""] + ([f"- {s}" for s in res.get("suggestions") or []] or ["- (chưa có gợi ý)"])
    return L + [""]
