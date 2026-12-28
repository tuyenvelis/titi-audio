"""AUTO-QA tổng trước DUYỆT 2 + sinh REVIEW.md (những chỗ người cần nghe/xem)."""
from __future__ import annotations

import random
import re

from . import audio as A
from .config import Config
from .project import Story
from .seo import check_title
from .util import ffprobe_duration, log, mmss, read_json, run, write_json, write_text


def freezes(video, min_s: float = 30.0) -> list[tuple[float, float]]:
    r = run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(video), "-vf", f"freezedetect=n=0.001:d={min_s}", "-map", "0:v:0", "-f", "null", "-"], capture=True)
    s = [float(x) for x in re.findall(r"freeze_start: ([\d.]+)", r.stderr)]
    e = [float(x) for x in re.findall(r"freeze_end: ([\d.]+)", r.stderr)]
    return list(zip(s, e + [None] * (len(s) - len(e))))


def main_thumb_failed(st: Story) -> str:
    """Ảnh chính upload/thumbnail.png trùng (từng byte) một gói A/B TRƯỢT kiểm (upload/thumbnails.json) → lỗi chặn, nêu gói đạt để thay
    (chủ kênh 03/12/2026 sau p004: ảnh chính = gói 1 trượt kiểm đọc chữ đỏ mà QA không chặn). Ảnh chính tự thay ngoài gói → không xét."""
    up = st.p("upload")
    main = up / "thumbnail.png"
    packs = read_json(up / "thumbnails.json", default=[]) or []
    if not main.exists() or not packs:
        return ""
    body = main.read_bytes()
    hit = next((p for p in packs if (up / p["file"]).exists() and (up / p["file"]).read_bytes() == body), None)
    chk = (hit or {}).get("check") or {}
    if not hit or chk.get("pass", True):
        return ""
    ok = [p for p in packs if (p.get("check") or {}).get("pass")]
    fix = (f"thay bằng gói đạt: chép upload/{ok[0]['file']} → upload/thumbnail.png" if ok
           else "không gói nào đạt — sửa chữ thumbnail rồi chạy lại `titi thumb`")
    return f"Thumbnail chính = gói {hit['pack']} TRƯỢT kiểm ({'; '.join(chk.get('errors') or [])[:200]}) — {fix}"


def line_level_warning(mixinfo: dict) -> str:
    """Câu giọng lệch quá ±tts.line_level_tol_db so với mức chuẩn (bước trộn đo, audio/mix.json → line_level) → cảnh báo kèm số câu.
    Bản trộn cũ chưa đo → "" (chủ kênh 03/12/2026 sau p004)."""
    L = mixinfo.get("line_level") or {}
    off = L.get("off") or []
    if not off:
        return ""
    ids = ", ".join(str(o.get("lineno")) for o in off[:12]) + ("…" if len(off) > 12 else "")
    return (f"{len(off)} câu giọng lệch quá ±{L.get('tol_db')} dB so với mức chuẩn {L.get('target_db')} dB (dòng {ids})")


def thumb_sha(st: Story) -> str:
    """Mã băm ảnh chính upload/thumbnail.png lúc chạy qa ("" nếu chưa có) — ghi vào bước qa để biết ảnh đã đổi sau đó."""
    import hashlib
    f = st.p("upload", "thumbnail.png")
    return hashlib.sha1(f.read_bytes()).hexdigest() if f.exists() else ""


PRODUCT_STEPS = ("voice", "audio", "seo_pack", "visual", "shorts", "thumb")   # bước tạo thành phẩm mà qa soát


def outdated(st: Story) -> str:
    """qa đã xong nhưng thành phẩm đổi sau đó → lý do; không thì "":
    - ảnh chính upload/thumbnail.png đổi (chép gói khác; qa cũ chưa ghi mã băm → không xét — chủ kênh 03/12/2026 sau p004);
    - một bước thành phẩm chạy lại SAU qa (vd. `titi shorts` dựng lại bìa — chủ kênh 05/12/2026)."""
    if not st.done("qa"):
        return ""
    steps = st.state["steps"]
    qa_at = str(steps["qa"].get("at") or "")
    later = [s for s in PRODUCT_STEPS if qa_at and str((steps.get(s) or {}).get("at") or "") > qa_at]
    if later:
        return f"bước {', '.join(later)} chạy lại sau lần qa trước"
    old = steps["qa"].get("thumb_sha")
    if old is None or old == thumb_sha(st):
        return ""
    return "ảnh chính upload/thumbnail.png đã đổi sau lần qa trước"


def planned_silences(tl: dict) -> list[tuple[float, float]]:
    """Khoảng lặng CÓ CHỦ Ý: `silences` + mỗi [NGẮT:n] tính từ hết câu trước tới câu kế tiếp (NGẮT cuối cảnh cộng thêm nghỉ chuyển cảnh, > 3 s —
    Số 13, 28/12/2026 bị báo nhầm). Lặng nằm TRONG một câu đọc (nuốt chữ) không thuộc diện này."""
    out = [(s["start"], s["end"]) for s in tl.get("silences") or []]
    lines = tl.get("lines") or []
    starts, ends = sorted(x["start"] for x in lines), sorted(x["end"] for x in lines)
    for p in tl.get("pauses") or []:
        end = p["start"] + p["dur"]
        begin = max((t for t in ends if t <= p["start"] + 0.01), default=p["start"])
        out.append((begin, max(end, next((t for t in starts if t >= end - 0.01), end))))
    return out


def run_qa(cfg: Config, st: Story) -> dict:
    st.require("qa")
    tl = read_json(st.p("timeline.json"))
    M = cfg.pipeline["mix"]
    res: dict = {"errors": [], "warnings": [], "checks": {}}
    err, warn = res["errors"].append, res["warnings"].append

    mix = st.p("audio", "mix.wav")
    m = A.measure(mix)
    res["checks"]["loudness"] = m
    if m["lufs"] is None or abs(m["lufs"] - M["master_lufs"]) > 1.0:
        err(f"Độ lớn {m['lufs']} LUFS (mục tiêu {M['master_lufs']} ±1)")
    if m["true_peak"] is not None and m["true_peak"] > -1.0:
        err(f"Đỉnh {m['true_peak']} dBFS > -1")

    planned = planned_silences(tl)
    for a, b in A.silences(mix, -50, 3.0):
        if not any(a >= p0 - 0.5 and b <= p1 + 0.5 for p0, p1 in planned) and a < tl["duration"] - 3:
            err(f"Khoảng lặng ngoài ý muốn {mmss(a)}–{mmss(b)}")

    final = st.p("final.mp4")
    if final.exists():
        dv = ffprobe_duration(final)
        res["checks"]["final_duration"] = dv
        if abs(dv - tl["duration"]) > 1.0:
            err(f"final.mp4 dài {dv:.1f}s, timeline {tl['duration']:.1f}s")
        da = ffprobe_duration(mix)
        res["checks"]["mix_duration"] = da
        vid = st.p("visual", "video.mp4")
        vv = ffprobe_duration(vid) if vid.exists() else dv
        res["checks"]["video_duration"] = vv
        if abs(vv - da) > 0.5:
            err(f"Hình dài {vv:.1f}s, mix.wav {da:.1f}s (lệch > 0,5 s)")
        fz = freezes(final, 30.0)
        if fz:
            warn(f"Hình đứng yên ≥ 30s ở: {', '.join(mmss(a) for a, _ in fz[:5])}")
    else:
        err("Chưa có final.mp4")

    art = read_json(st.p("visual", "art.json"), default={}) or {}
    if art:
        from .shorts import short_label
        lab = art.get("label") or {}
        if lab.get("title") != short_label(cfg, st)["title"] or not lab.get("full"):
            err("Nhãn sổ in tiêu đề cũ / bị cắt \"…\" — chạy lại `titi visual` (và `titi shorts`)")
    if cfg.pipeline.get("qa", {}).get("safe_zone", True):
        sz = safe_zone(cfg, st)
        res["checks"]["safe_zone"] = sz
        for x in sz.get("errors", []):
            err(x)
        for x in sz.get("warnings", []):
            warn(x)

    from .project import shorts_on
    if shorts_on(cfg) and st.p("shorts", "plan.json").exists():          # Shorts = khúc truyện liền (docs/RULES.md §7): kiểm kiểu lint
        from .shorts_plan import lint_saved
        for x in lint_saved(cfg, st):
            err(f"Shorts: {x}")
        sj = read_json(st.p("shorts", "shorts.json"), default=[]) or []
        pages = [pg for x in sj for pg in x.get("pages") or []]
        if len(pages) != len(set(pages)):
            err("Shorts: hai Short dùng chung một trang tô")
    lines = read_json(st.p("voice", "lines.json"))["lines"]
    flagged = [l for l in lines if l.get("flag")]
    res["checks"]["tts_flagged"] = len(flagged)
    if flagged:
        warn(f"{len(flagged)} câu giọng nghi đọc sai (CER > {cfg.pipeline['tts']['max_cer']} hoặc thiếu ≥ {cfg.pipeline['tts'].get('max_missing_words', 2)} chữ liền)")

    mixinfo = read_json(st.p("audio", "mix.json"))
    x = line_level_warning(mixinfo)
    if x:
        warn(x)
    tp = (mixinfo.get("master") or {}).get("true_peak")
    tp_cap = float(M.get("master_tp", -1.5))
    if tp is not None and tp > tp_cap + 0.5:
        err(f"Đỉnh thật vượt trần: {tp} dBTP > {tp_cap} (+0,5)")

    meta = read_json(st.p("upload", "metadata.json"), default={})
    if meta and "Giọng đọc được tạo bằng AI" not in meta.get("description", ""):
        warn("Mô tả thiếu dòng \"Giọng đọc được tạo bằng AI.\" (config/channel.yaml → description_template)")
    if meta:
        from .seo import title_label
        te = check_title(cfg, meta["title"], st.index, label=title_label(cfg, st))
        if te:
            err("Tiêu đề: " + "; ".join(te))
        if not 3 <= len(meta["hashtags"]) <= cfg.channel["hashtags_max"]:
            err(f"Số hashtag {len(meta['hashtags'])} (cần 3–{cfg.channel['hashtags_max']})")
        if len(meta["chapters"]) < 3:
            warn("Ít hơn 3 chương")
        for t in meta.get("thumb_texts", []):
            for w in t["warnings"]:
                warn(w)
    else:
        err("Chưa có gói SEO (titi seo)")
    x = main_thumb_failed(st)
    if x:
        err(x)
    plan = read_json(st.p("upload", "plan.json"), default={}) or {}
    if plan and meta and plan.get("title") != meta.get("title"):
        err("metadata.json khác bản chữ đóng băng (upload/plan.json) — chạy lại `titi seo`")
    reg = read_json(cfg.path("registry"), default={"items": {}})["items"]
    titles = [v.get("title") for k, v in reg.items() if (st.practice or k != str(st.index)) and v.get("title")]
    if meta and meta["title"] in titles:
        err("Tiêu đề trùng một truyện đã đăng")

    res["pass"] = not res["errors"]          # KỸ THUẬT
    from .content_gate import review_line, status as content_status
    cs = content_status(st)
    res["content"] = {"pass": cs["ok"], "current": cs["current"], "stage": cs["stage"], "reason": cs["reason"], "line": review_line(st),
                      "practice_warn": (cs["verdict"] or {}).get("practice_warn") or []}
    write_json(st.p("qa_final.json"), res)
    write_text(st.p("REVIEW.md"), _review_md(cfg, st, tl, flagged, res, meta))
    st.mark("qa", pass_=res["pass"], thumb_sha=thumb_sha(st))
    if res["pass"] and not st.practice:     # gói bằng chứng quy trình (ngoài git) — không chặn luồng
        try:
            from .proof import build as build_proof
            build_proof(cfg, st)
        except Exception as e:  # noqa: BLE001
            log(f"  ⚠ gói bằng chứng (proof/) lỗi, bỏ qua: {e}")
    if not st.practice:                     # gói đăng goi_dang/ (mẫu Số 1) — chủ kênh mở ra là đăng được
        try:
            from .goi_dang import build as build_goi
            build_goi(cfg, st)
        except Exception as e:  # noqa: BLE001
            log(f"  ✘ CHƯA tạo được gói đăng goi_dang/: {e}")
            res["warnings"].append(f"chưa tạo được gói đăng goi_dang/: {e}")
    st.state["steps"]["gate2"] = {"status": "pending"}
    st.save()
    log(f"QA kỹ thuật: {'ĐẠT' if res['pass'] else 'CHƯA ĐẠT'} · {len(res['errors'])} lỗi · {len(res['warnings'])} cảnh báo · "
        f"{res['content']['line']} → REVIEW.md")
    return res


def _review_md(cfg: Config, st: Story, tl: dict, flagged: list, res: dict, meta: dict) -> str:
    from .project import short_items
    D = tl["duration"]
    rng = random.Random(st.id)
    picks = sorted(rng.uniform(180, D - 180) for _ in range(3)) if D > 480 else []
    tech = f"Kỹ thuật: {'ĐẠT' if res['pass'] else 'CHƯA ĐẠT'} · {len(res['errors'])} lỗi · {len(res['warnings'])} cảnh báo"
    content = (res.get("content") or {}).get("line") or "Nội dung (verdict G2): chưa kiểm"
    L = [f"# DUYỆT 2 · {st.id}" + (" · BÀI TẬP" if st.practice else ""), "", f"Thời lượng {mmss(D)}", "", f"- {tech}", f"- {content}", ""]
    pw = ((res.get("content") or {}).get("practice_warn") or [])
    if pw:   # bài tập: còn lỗi chặn G2 sau các vòng sửa tại chỗ — vẫn ra video (docs/ADAPT.md §Cổng G2)
        L += ["## Lỗi chặn kịch bản còn lại (bài tập — đạt có cảnh báo)"] + [f"- [ ] {w}" for w in pw] + [""]
    if res["errors"]:
        L += ["## Lỗi máy tìm thấy (phải sửa)"] + [f"- [ ] {e}" for e in res["errors"]] + [""]
    if res["warnings"]:
        L += ["## Cảnh báo"] + [f"- [ ] {w}" for w in res["warnings"]] + [""]
    L += ["## Nghe/xem (10–15 phút)", "- [ ] 0:00–3:00 · hook, giọng, nền", *[f"- [ ] {mmss(t)}–{mmss(t + 60)} · điểm ngẫu nhiên" for t in picks],
          f"- [ ] {mmss(max(0, D - 120))}–hết · đoạn kết, câu nhãn"]
    if flagged:
        L += ["", "## Câu giọng nghi lỗi (nghe đúng mốc)"]
        tmap = {l["i"]: l for l in tl["lines"]}
        for f in flagged[:40]:
            t = tmap.get(f["i"], {}).get("start", 0)
            L.append(f"- [ ] {mmss(t)} · CER {f['cer']}{f' · thiếu {f["miss"]} chữ liền' if f.get('miss') else ''} · {f['text'][:70]}")
    L += ["", "## Gói đăng", f"- [ ] Chọn tiêu đề: {meta.get('title', '—')}", "- [ ] Thumbnail: upload/thumbnail.png (kết quả kiểm ở upload/thumbnails.json)",
          *(["- [ ] Xem lướt Shorts (shorts/)"] if short_items(cfg, st) else []),
          "- [ ] Câu hỏi **nội dung đã thay đổi/tổng hợp** khi đăng trên YouTube Studio: trả lời đúng thực tế — giọng đọc là giọng AI; "
          "hình là tranh minh họa do code vẽ (không phải cảnh/người thật, không chân thật). Xem docs/RULES.md §6", "",
          f"Xong thì gõ trong chat: «duyệt 2 số {st.ref}» (hoặc `titi approve {st.ref} 2` ở terminal; nội dung chưa đạt thì không "
          "duyệt được)"]
    return "\n".join(L) + "\n"


KIND = {"card": "thẻ tên", "tcard": "thẻ mốc thời gian", "label": "nhãn in trên sổ (Ti Ti Audio · Số N · tên truyện)",
        "sub": "phụ đề (cũ)", "hook": "câu móc (cũ)"}


def safe_zone(cfg: Config, st: Story) -> dict:
    """Vùng an toàn, không cần trình duyệt: đọc overlay từ visual/art.json (video dài) và shorts/short_*.art.json, lấy khung chữ
    trôi + thẻ + nhãn in trên sổ theo thời gian (titi.art.text.overlay_boxes) mỗi `qa.safe_zone_step_s` giây: chữ trôi không
    chồng thẻ / nhãn sổ, nằm trong
    vùng an toàn (tránh thanh tua YouTube / vùng app Shorts); thẻ nằm trong khung hình. Trả {samples, errors, warnings}."""
    from . import watermark as WM
    from .art.text import label_box, overlay_boxes
    step = float(cfg.pipeline.get("qa", {}).get("safe_zone_step_s", 0.5))
    W = WM.settings(cfg)
    sets = []

    def with_label(d: dict) -> dict:
        """Nhãn in trên sổ luôn hiện → là một vùng chữ trôi phải né (art.json cũ chưa ghi label_box thì tính từ layout)."""
        ov = d["overlay"]
        if d.get("label") is not None and not ov.get("label_box"):
            ov = {**ov, "label_box": list(label_box(ov["fmt"]))}
        return ov

    art = read_json(st.p("visual", "art.json"), default={}) or {}
    if art.get("overlay"):
        sets.append(("video", with_label(art)))
    from .project import shorts_on
    for f in (sorted(st.p("shorts").glob("short_*.art.json")) if shorts_on(cfg) else []):
        sets.append((f.stem.split(".")[0], with_label(read_json(f))))
    out = {"samples": 0, "errors": [], "warnings": []}
    if not sets:
        out["errors"].append("Chưa có visual/art.json (chạy `titi visual`)")
        return out
    for name, ov in sets:
        fmt = ov["fmt"]
        bw, bh = (1920, 1080) if fmt == "ngang" else (1080, 1920)
        sx0, sx1, sy0, sy1 = W["safe"][fmt]
        if not ov.get("wm"):
            out["errors"].append(f"vùng an toàn {name}: thiếu chữ trôi chống reup")
        bad: dict[str, float] = {}
        t = 0.0
        while t < ov["duration"]:
            bx = overlay_boxes(ov, t)
            out["samples"] += 1
            wm = [b["box"] for b in bx if b["kind"] == "wm"]
            for b in bx:
                x0, x1, y0, y1 = b["box"]
                if b["kind"] != "wm":
                    if x0 < 0 or y0 < 0 or x1 > bw or y1 > bh:
                        bad.setdefault(f"thẻ ra ngoài khung hình", t)
                    for w in wm:
                        if w[0] < x1 and w[1] > x0 and w[2] < y1 and w[3] > y0:
                            bad.setdefault(f"chữ trôi chồng {KIND.get(b['kind'], b['kind'])}", t)
            for w in wm:
                cx, cy = (w[0] + w[1]) / 2, (w[2] + w[3]) / 2
                if not (sx0 - 12 <= cx - (w[1] - w[0]) / 2 and cx + (w[1] - w[0]) / 2 <= sx1 + 12 and sy0 - 12 <= cy - (w[3] - w[2]) / 2
                        and cy + (w[3] - w[2]) / 2 <= sy1 + 12):   # ±12 px: co giãn "thở" 0,95–1,05
                    bad.setdefault("chữ trôi ra ngoài vùng an toàn", t)
            t += step
        for msg, at in bad.items():
            out["errors"].append(f"vùng an toàn {name} ~{mmss(at)}: {msg}")
    log(f"  vùng an toàn: {out['samples']} mốc · {len(out['errors'])} lỗi · {len(out['warnings'])} cảnh báo")
    return out
