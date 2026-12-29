"""ĐĂNG MỘT TRUYỆN lên YouTube — do KHO ĐĂNG gọi (`titi kho`, giao diện; chủ kênh 06/12/2026). Không tự chạy khi duyệt.

Chủ kênh mở kho, chọn ngày/giờ → kho gọi `titi publish N --at "YYYY-MM-DD HH:MM" --shorts-at "…,…"`:
  1. API (tools/yt/yt-publish.mjs): video dài (tiêu đề, mô tả, tag, khai báo nội dung tổng hợp, HẸN giờ công khai) + thumbnail
     + phụ đề + playlist; từng Short (mô tả có link video dài, hẹn giờ riêng) + playlist Short. Ghi trạng thái sau MỖI bước →
     lỗi giữa chừng chạy lại làm tiếp, không đăng trùng.
  2. Chờ YouTube xử lý xong → Studio (titi/studio.py): A/B tiêu đề + thumbnail (≥ 2 gói), Video liên quan từng Short.
  3. In việc còn làm tay (mốc quảng cáo giữa video).
Lịch Short: rải từ sau video dài (short_first_after_min) tới trước video dài ngày hôm sau (short_last_before_min), đều nhau.
Một lần trước truyện đầu tiên: `node tools/yt/yt-auth.mjs login --upload` và `titi studio login` (chủ kênh tự đăng nhập).
"""
from __future__ import annotations

import json
import shutil
import subprocess
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .util import ROOT, TitiError, log, read_json, write_json

VN = timezone(timedelta(hours=7))
NODE_SCRIPT = ROOT / "tools" / "yt" / "yt-publish.mjs"
TAGS_MAX = 480                      # YouTube giới hạn 500 ký tự cho cả ô Thẻ (tag có dấu cách tính thêm 2 ký tự nháy)

WAIT = 4                            # yt-publish.mjs: xong trừ bước YouTube đang chặn tạm (429)
DEFAULTS = {"long_time": "18:00", "short_first_after_min": 60, "short_last_before_min": 120, "playlist": "Ti Ti Audio",
            "playlist_shorts": "Ti Ti Audio Short", "wait_processing_min": 40, "studio": True, "studio_profile": "titi",
            "category_id": "24", "kho_port": 8765}


def pcfg(cfg) -> dict:
    return {**DEFAULTS, **(cfg.get("publish", {}) or {})}


# ----------------------------------------------------------------- phần thuần (có test)

def trim_tags(tags: list[str], limit: int = TAGS_MAX) -> list[str]:
    out, used = [], 0
    for t in tags or []:
        t = " ".join(str(t).replace("<", "").replace(">", "").split())
        if not t or t in out:
            continue
        cost = len(t) + (2 if " " in t else 0) + (1 if out else 0)
        if used + cost > limit:
            break
        out.append(t)
        used += cost
    return out


def spread_shorts(long_at: datetime, n: int, first_after_min: int = 60, last_before_min: int = 120,
                  next_long_at: datetime | None = None) -> list[datetime]:
    """Giờ công khai n Short: Short đầu = video dài + first_after_min; Short cuối = video dài ngày sau − last_before_min;
    giữa rải đều, làm tròn 5 phút. Video dài ngày sau mặc định = cùng giờ hôm sau (chủ kênh 06/12/2026: dài 18h →
    ngắn 19h … 16h hôm sau)."""
    if n <= 0:
        return []
    start = long_at + timedelta(minutes=first_after_min)
    end = (next_long_at or long_at + timedelta(days=1)) - timedelta(minutes=last_before_min)
    if end <= start or n == 1:
        times = [start]
    else:
        step = (end - start) / (n - 1)
        times = [start + step * i for i in range(n)]
    out = []
    for t in times[:n] if n > 1 else times:
        t = t.replace(second=0, microsecond=0)
        out.append(t - timedelta(minutes=t.minute % 5))
    while len(out) < n:                                   # end <= start (khoảng quá hẹp): cách nhau 1 giờ
        out.append(out[-1] + timedelta(hours=1))
    return out


def parse_hhmm(s: str) -> tuple[int, int]:
    h, m = (int(x) for x in str(s).strip().split(":"))
    if not (0 <= h < 24 and 0 <= m < 60):
        raise TitiError(f"giờ không hợp lệ: {s!r}")
    return h, m


def parse_at(s: str) -> datetime:
    """"YYYY-MM-DD HH:MM" (giờ VN) → datetime VN."""
    try:
        return datetime.strptime(s.strip(), "%Y-%m-%d %H:%M").replace(tzinfo=VN)
    except ValueError:
        raise TitiError(f"thời điểm phải dạng YYYY-MM-DD HH:MM: {s!r}")


ISO = "%Y-%m-%dT%H:%M:%S.000Z"           # dạng publishAt của YouTube (UTC)


def iso(t: datetime | None) -> str | None:
    return t.astimezone(timezone.utc).strftime(ISO) if t else None


def from_iso(z: str | None) -> datetime | None:
    """Ngược của iso(): publishAt (UTC) → datetime giờ VN."""
    return datetime.strptime(z, ISO).replace(tzinfo=timezone.utc).astimezone(VN) if z else None


def short_description(name: str, long_title: str, hashtags: list[str]) -> str:
    """Mô tả Short — NGUỒN DUY NHẤT (goi_dang/GOI_DANG.txt cũng lấy từ đây). {LONG_URL} do yt-publish.mjs điền khi video dài có mã."""
    return (f"{name}. Nghe trọn truyện ở video dài: {long_title}\n{{LONG_URL}}\n\n"
            f"Truyện hư cấu. Giọng đọc được tạo bằng AI.\n{' '.join(hashtags or [])} #Shorts").strip()


def build_job(cfg, st, long_at: datetime | None, shorts_at: list[datetime] | None = None, tmp: Path | None = None,
              now: datetime | None = None) -> dict:
    """long_at None hoặc đã qua (≤ now + 5 phút) → công khai ngay; Short theo shorts_at (thiếu thì rải theo spread_shorts)."""
    P = pcfg(cfg)
    m = read_json(st.p("upload", "metadata.json"), default={}) or {}
    if not m.get("title") or not m.get("description"):
        raise TitiError(f"{st.id}: upload/metadata.json thiếu tiêu đề/mô tả — chạy titi seo/qa trước")
    long_file = st.p("final.mp4")
    if not long_file.is_file():
        raise TitiError(f"{st.id}: thiếu final.mp4")
    from .project import short_items
    shorts = short_items(cfg, st)
    now = now or datetime.now(VN)
    base = long_at or now
    if shorts_at is None:
        shorts_at = spread_shorts(base, len(shorts), int(P["short_first_after_min"]), int(P["short_last_before_min"]))
    if len(shorts_at) < len(shorts):
        raise TitiError(f"có {len(shorts)} Short nhưng chỉ {len(shorts_at)} giờ đăng")
    future = lambda t: t if t and t > now + timedelta(minutes=5) else None
    sch = {"long": future(long_at), "shorts": [future(t) for t in shorts_at]}
    thumb = st.p("upload", "thumbnail.png")
    if tmp and thumb.is_file():
        from .studio import fit_thumb
        thumb = fit_thumb(thumb, tmp)
    items = [{"key": "long", "label": "video dài", "file": str(long_file), "title": m["title"], "description": m["description"],
              "tags": trim_tags(m.get("tags") or []), "categoryId": str(P["category_id"]), "publishAt": iso(sch["long"]),
              "privacy": "public", "thumbnail": str(thumb) if thumb.is_file() else None,
              "captions": str(st.p("upload", "captions.srt")) if st.p("upload", "captions.srt").is_file() else None,
              "playlist": P["playlist"]}]
    for s, at in zip(shorts, sch["shorts"]):
        k = int(s["k"])
        cov = (s.get("cover") or {}).get("file")
        cov_p = st.p("shorts", cov) if cov else None
        if tmp and cov_p and cov_p.is_file():
            from .studio import fit_thumb
            cov_p = fit_thumb(cov_p, tmp)
        name = s["title"].split("|")[0].strip()
        items.append({"key": f"short_{k}", "k": k, "label": f"Short {k}", "file": str(st.p("shorts", s["file"])), "title": s["title"],
                      "description": short_description(name, m["title"], m.get("hashtags")),
                      "tags": trim_tags(m.get("tags") or []), "categoryId": str(P["category_id"]), "publishAt": iso(at),
                      "privacy": "public", "thumbnail": str(cov_p) if cov_p and cov_p.is_file() else None, "thumbnail_optional": True,
                      "playlist": P["playlist_shorts"]})
    for it in items:
        if len(it["title"]) > 100:
            raise TitiError(f"{it['label']}: tiêu đề > 100 ký tự")
        if len(it["description"]) > 5000:
            raise TitiError(f"{it['label']}: mô tả > 5000 ký tự")
    return {"story": st.id, "long_key": "long", "items": items}


def published_from_state(job: dict, state: dict) -> dict:
    S = state.get("items") or {}
    out = {"long": None, "shorts": []}
    for it in job["items"]:
        s = S.get(it["key"]) or {}
        if not s.get("id"):
            continue
        row = {"id": s["id"], "url": f"https://youtu.be/{s['id']}", "publishAt": it.get("publishAt"), "title": it["title"]}
        if it["key"] == "long":
            out["long"] = row
        else:
            out["shorts"].append({"k": it["k"], **row})
    return out


# ----------------------------------------------------------------- chạy

def _node(*args: str) -> subprocess.CompletedProcess:
    node = shutil.which("node")
    if not node:
        raise TitiError("không thấy node trên máy (cần Node.js ≥ 18 cho tools/yt)")
    return subprocess.run([node, str(NODE_SCRIPT), *args], cwd=ROOT, text=True, encoding="utf-8", capture_output=False)


def _status(ids: list[str]) -> list[dict]:
    node = shutil.which("node")
    r = subprocess.run([node, str(NODE_SCRIPT), "status", ",".join(ids)], cwd=ROOT, text=True, encoding="utf-8", capture_output=True)
    if r.returncode:
        raise TitiError(r.stderr.strip() or "yt-publish status lỗi")
    return json.loads(r.stdout or "[]")


def short_thumbs(st) -> bool:
    """Bìa Short: YouTube chỉ nhận khi video đã xử lý xong (đặt lúc vừa tải thì API trả OK mà Short không đổi bìa).
    True = mọi Short đã có bìa."""
    return _node("thumbs", str(st.p("upload", "publish_job.json")), str(st.p("upload", "publish_state.json"))).returncode == 0


def pending_short_thumbs(st) -> bool:
    job = read_json(st.p("upload", "publish_job.json"), default={}) or {}
    items = (read_json(st.p("upload", "publish_state.json"), default={}) or {}).get("items") or {}
    return any(it.get("k") is not None and it.get("thumbnail") and (items.get(it["key"]) or {}).get("id")
               and "thumbnail_processed" not in (items[it["key"]].get("done") or []) for it in job.get("items") or [])


def wait_processed(ids: list[str], minutes: int) -> bool:
    end = time.monotonic() + minutes * 60
    while True:
        try:
            rows = _status(ids)
        except TitiError as e:
            log(f"  ⚠ chưa đọc được trạng thái xử lý: {e}")
            rows = []
        pend = [r["id"] for r in rows if r.get("processing") not in ("succeeded", "terminated")] if rows else ids
        if not pend:
            return True
        if time.monotonic() > end:
            log(f"  ⚠ sau {minutes} phút YouTube vẫn đang xử lý: {', '.join(pend)}")
            return False
        log(f"  … chờ YouTube xử lý {len(pend)} video")
        time.sleep(60)


def missing_steps(cfg, st) -> list[str]:
    """Truyện đã lên YouTube nhưng còn bước chưa xong (YouTube chặn tạm / bị ngắt giữa chừng), theo thứ tự phải làm."""
    s = ((read_json(st.p("upload", "publish_state.json"), default={}) or {}).get("items") or {}).get("long") or {}
    job = read_json(st.p("upload", "publish_job.json"), default={}) or {}
    it = next((x for x in job.get("items") or [] if x.get("key") == "long"), None)
    if not s.get("id") or not it:
        return []
    done = s.get("done") or []
    out = [name for key, name in (("thumbnail", "ảnh bìa"), ("captions", "phụ đề"), ("playlist", "playlist"))
           if it.get(key) and key not in done]
    packs = (read_json(st.p("upload", "metadata.json"), default={}) or {}).get("ab") or []
    ab = (((read_json(st.p("upload", "studio.json"), default={}) or {}).get("abtest") or {}).get(s["id"]) or {}).get("state")
    old = ((read_json(st.p("upload", "published.json"), default={}) or {}).get("studio") or {}).get("abtest")
    if pcfg(cfg)["studio"] and len(packs) >= 2 and not {ab, old} & {"set", "running"}:
        out.append("thử A/B")
    return out


def run_publish(cfg, st, long_at: datetime | None = None, shorts_at: list[datetime] | None = None, dry: bool = False,
                skip_studio: bool = False) -> dict:
    if st.practice:
        raise TitiError(f"{st.id} là bài tập — không đăng")
    if not st.done("gate2"):
        raise TitiError(f"{st.id} chưa DUYỆT 2 — chưa đăng")
    P = pcfg(cfg)
    tmp = ROOT / ".cache" / "publish" / st.id
    tmp.mkdir(parents=True, exist_ok=True)
    job_f, state_f = st.p("upload", "publish_job.json"), st.p("upload", "publish_state.json")
    old = read_json(job_f, default={}) or None
    if old and read_json(state_f, default={}).get("items"):
        job = old                                       # đang làm dở: giữ nguyên lịch + nội dung đã gửi, làm tiếp
        log("  (làm tiếp lần đăng dở: giữ nguyên lịch và nội dung đã gửi)")
    else:
        job = build_job(cfg, st, long_at, shorts_at, tmp=tmp)
    vn = lambda z: from_iso(z).strftime("%d/%m %H:%M") if z else "công khai ngay"
    log(f"ĐĂNG {st.id}: " + " · ".join(f"{it['label']} → {vn(it['publishAt'])}" for it in job["items"]))
    if dry:
        for it in job["items"]:
            log(f"\n— {it['label']}: {it['file']}\n  Tiêu đề: {it['title']}\n  Lịch (UTC): {it['publishAt'] or 'ngay'}\n"
                f"  Tag ({len(it['tags'])}): {', '.join(it['tags'])}\n  Thumbnail: {it.get('thumbnail')}\n  Mô tả:\n{it['description']}")
        return {"dry": True, "job": job}
    write_json(job_f, job)
    r = _node("run", str(job_f), str(state_f))
    pub = published_from_state(job, read_json(state_f, default={}) or {})
    write_json(st.p("upload", "published.json"), pub)
    if r.returncode not in (0, WAIT):
        raise TitiError(f"đăng chưa xong (đã ghi phần đã làm vào upload/published.json) — sửa lỗi ở trên rồi chạy lại `titi publish {st.ref}`")
    from .project import Registry
    Registry(cfg).set(st.index, youtube_id=pub["long"]["id"], status="scheduled" if job["items"][0].get("publishAt") else "published")
    st.mark("publish", count=1 + len(pub["shorts"]))
    log(f"✔ đã đăng {st.id}: video dài {pub['long']['url']} + {len(pub['shorts'])} Short")
    if r.returncode == WAIT:        # A/B lấy ảnh bìa đang chạy làm ô 1 → phải có ảnh bìa trước
        log("  ⚠ còn thiếu: " + ", ".join(missing_steps(cfg, st)) + " — kho đang mở thì máy tự làm bù, hoặc chạy lại "
            f"`titi publish {st.ref}`")
        skip_studio = True

    manual, studio_res = [], {}
    if pub["shorts"] or (P["studio"] and not skip_studio):
        wait_processed([pub["long"]["id"], *[s["id"] for s in pub["shorts"]]], int(P["wait_processing_min"]))
    if pub["shorts"] and not short_thumbs(st):
        manual.append(f"Bìa Short chưa đặt xong (YouTube chưa xử lý) — mở kho lần sau tự đặt, hoặc `titi publish {st.ref} --short-thumbs`")
    if P["studio"] and not skip_studio:
        from . import studio
        packs = (read_json(st.p("upload", "metadata.json"), default={}) or {}).get("ab") or []
        if len(packs) >= 2:
            try:
                studio_res["abtest"] = studio.run_abtest(cfg, st, pub["long"]["id"], go=True, profile=P["studio_profile"])
            except TitiError as e:
                log(f"  ✘ A/B: {e}")
                manual.append("Đặt thử A/B tiêu đề + thumbnail (titi studio abtest " + st.ref + " --go, hoặc tay trong Studio)")
            if studio_res.get("abtest") == "limit":        # hết lượt trong ngày: missing_steps còn "thử A/B" → làm bù sau
                studio_res.pop("abtest")
        else:
            log("  · chỉ 1 gói tiêu đề đạt — không thử A/B")
        long_later = job["items"][0].get("publishAt")
        if pub["shorts"] and long_later:
            log(f"  · Video liên quan: YouTube chỉ cho trỏ tới video đã công khai — video dài lên sóng {vn(long_later)}, "
                "lần mở kho sau giờ đó kho tự gắn cho các Short")
        elif pub["shorts"]:
            try:
                res = studio.run_related(cfg, st, pub["long"]["id"], go=True, profile=P["studio_profile"])
                studio_res["related"] = res
                bad = [k for k, v in res.items() if v not in ("saved", "already")]
                if bad:
                    manual.append(f"Video liên quan cho Short {', '.join(map(str, bad))} (titi studio related {st.ref} --go)")
            except TitiError as e:
                log(f"  ✘ Video liên quan: {e}")
                manual.append(f"Video liên quan cho các Short (titi studio related {st.ref} --go)")
    elif r.returncode != WAIT:
        manual += ["Đặt thử A/B (nếu có ≥ 2 gói)", "Video liên quan cho từng Short"]
    ads = (read_json(st.p("upload", "metadata.json"), default={}) or {}).get("ad_breaks") or []
    if ads:
        from .util import mmss
        manual.append("Mốc quảng cáo giữa video (Studio → Kiếm tiền): " + ", ".join(mmss(float(x)) for x in ads))
    pub["studio"], pub["manual"] = studio_res, manual
    write_json(st.p("upload", "published.json"), pub)
    if manual:
        log("VIỆC CÒN LÀM TAY:\n" + "\n".join(f"  - {x}" for x in manual)
            + f"\n  Studio: https://studio.youtube.com/video/{pub['long']['id']}/edit")
    return pub


def cmd_publish(cfg, a):
    from .project import Story
    st = Story(cfg, a.id)
    long_at = parse_at(a.at) if a.at else None
    shorts_at = [parse_at(x) for x in a.shorts_at.split(",")] if a.shorts_at else None
    if a.short_thumbs:
        if not short_thumbs(st):
            raise TitiError("còn Short chưa đặt được bìa — xem dòng trên")
        return
    run_publish(cfg, st, long_at, shorts_at, dry=a.dry_run, skip_studio=a.no_studio)


def add_parser(sp) -> None:
    s = sp.add_parser("publish", help="đăng MỘT truyện lên YouTube (kho đăng `titi kho` gọi lệnh này; chạy tay khi cần)")
    s.add_argument("id")
    s.add_argument("--at", help='giờ công khai video dài, giờ VN "YYYY-MM-DD HH:MM" (bỏ trống/đã qua = công khai ngay)')
    s.add_argument("--shorts-at", help='giờ công khai từng Short, "YYYY-MM-DD HH:MM,YYYY-MM-DD HH:MM,…" (bỏ trống = rải tự động)')
    s.add_argument("--dry-run", action="store_true", help="chỉ in những gì sẽ gửi, không gọi API ghi")
    s.add_argument("--no-studio", action="store_true", help="bỏ bước Studio (A/B, Video liên quan)")
    s.add_argument("--short-thumbs", action="store_true", help="chỉ đặt bìa các Short đã đăng (cần YouTube xử lý xong)")
    s.set_defaults(fn=cmd_publish)
