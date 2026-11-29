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

    planned = [(s["start"], s["end"]) for s in tl["silences"]]
    for a, b in A.silences(mix, -50, 3.0):
        if not any(a >= p0 - 0.5 and b <= p1 + 0.5 for p0, p1 in planned) and a < tl["duration"] - 3:
            err(f"Khoảng lặng ngoài ý muốn {mmss(a)}–{mmss(b)}")

    final = st.p("final.mp4")
    if final.exists():
        dv = ffprobe_duration(final)
        res["checks"]["final_duration"] = dv
        if abs(dv - tl["duration"]) > 1.0:
            err(f"final.mp4 dài {dv:.1f}s, timeline {tl['duration']:.1f}s")
        fz = freezes(final, 30.0)
        if fz:
            warn(f"Hình đứng yên ≥ 30s ở: {', '.join(mmss(a) for a, _ in fz[:5])}")
    else:
        err("Chưa có final.mp4")

    if cfg.pipeline.get("qa", {}).get("safe_zone", True):
        sz = safe_zone(cfg, st)
        res["checks"]["safe_zone"] = sz
        for x in sz.get("errors", []):
            err(x)
        for x in sz.get("warnings", []):
            warn(x)

    lines = read_json(st.p("voice", "lines.json"))["lines"]
    flagged = [l for l in lines if l.get("flag")]
    res["checks"]["tts_flagged"] = len(flagged)
    if flagged:
        warn(f"{len(flagged)} câu giọng nghi đọc sai (CER > {cfg.pipeline['tts']['max_cer']})")

    mixinfo = read_json(st.p("audio", "mix.json"))
    usage = read_json(cfg.sfx_root / "usage_log.json", default={"stories": {}})["stories"]
    prev = [k for k in sorted(usage) if k < st.id]
    if prev and mixinfo["beds"]:
        first_prev = usage[prev[-1]].get("first", {})
        b0 = mixinfo["beds"][0]
        if first_prev.get(b0["code"]) == b0["name"]:
            err(f"ENV mở đầu trùng truyện trước ({b0['name']})")

    meta = read_json(st.p("upload", "metadata.json"), default={})
    if meta and cfg.channel.get("synthetic_disclosure", True):
        if not meta.get("synthetic_disclosure"):
            warn("metadata thiếu cờ khai báo nội dung tổng hợp (synthetic_disclosure) — chạy lại `titi seo`")
        if "được tạo bằng AI" not in meta.get("description", ""):
            warn("Mô tả thiếu dòng \"Lồng tiếng và hình ảnh được tạo bằng AI.\"")
    if meta:
        te = check_title(cfg, meta["title"], st.index)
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
    reg = read_json(cfg.path("registry"), default={"items": {}})["items"]
    titles = [v.get("title") for k, v in reg.items() if k != str(st.index) and v.get("title")]
    if meta and meta["title"] in titles:
        err("Tiêu đề trùng một truyện đã đăng")

    res["pass"] = not res["errors"]
    write_json(st.p("qa_final.json"), res)
    write_text(st.p("REVIEW.md"), _review_md(cfg, st, tl, flagged, res, meta))
    st.mark("qa", pass_=res["pass"])
    st.state["steps"]["gate2"] = {"status": "pending"}
    st.save()
    log(f"QA tổng: {'ĐẠT' if res['pass'] else 'CHƯA ĐẠT'} · {len(res['errors'])} lỗi · {len(res['warnings'])} cảnh báo → REVIEW.md")
    if res["pass"] and cfg.pipeline.get("proof", {}).get("auto", True):
        from .proof import build as build_proof
        build_proof(cfg, st, commit=bool(cfg.pipeline.get("proof", {}).get("commit", True)))
    return res


def shot_flags_md(st: Story) -> list[str]:
    """Ảnh SHOT bị tự duyệt gắn cờ (visual/shots/review.json → flagged): chủ kênh xem tận mắt ở DUYỆT 2."""
    rv = read_json(st.p("visual", "shots", "review.json"), default={}) or {}
    fl = rv.get("flagged") or []
    if not fl:
        return []
    sm = rv.get("summary") or {}
    L = ["", f"## Ảnh SHOT gắn cờ ({len(fl)}/{sm.get('reviewed', '?')} — visual/shots/review.json)"]
    for f in fl:
        who = ", ".join(f.get("chars") or []) or "không người"
        iss = "; ".join(str(x) for x in (f.get("issues") or []) if x)[:160]
        L.append(f"- [ ] SHOT {f.get('n')} (dòng {f.get('lineno')}, {who}) · `visual/shots/{f.get('file')}` · {iss}")
    return L


def _review_md(cfg: Config, st: Story, tl: dict, flagged: list, res: dict, meta: dict) -> str:
    D = tl["duration"]
    rng = random.Random(st.id)
    picks = sorted(rng.uniform(180, D - 180) for _ in range(3)) if D > 480 else []
    L = [f"# DUYỆT 2 · {st.id}", "", f"Thời lượng {mmss(D)} · QA tự động: {'ĐẠT' if res['pass'] else 'CHƯA ĐẠT'}", ""]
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
            L.append(f"- [ ] {mmss(t)} · CER {f['cer']} · {f['text'][:70]}")
    L += shot_flags_md(st)
    L += ["", "## SFX","- [ ] Không lấn giọng, không đặt sai chỗ (nghe các mốc trong audio/mix.json)", "",
          "## Gói đăng", f"- [ ] Chọn tiêu đề: {meta.get('title', '—')}", "- [ ] Chọn 1 trong 3 thumbnail (upload/thumbnail_*.png)",
          "- [ ] Xem lướt Shorts (shorts/)",
          "- [ ] Đã bật nhãn **nội dung đã thay đổi/tổng hợp** trong YouTube Studio (giọng AI + hình ảnh chân thật do AI tạo)", "",
          f"Xong thì chạy: `titi approve {st.index} 2`"]
    return "\n".join(L) + "\n"


def safe_zone(cfg: Config, st: Story) -> dict:
    """Dựng lại từng cảnh (video dài + Shorts) và chạy render/qa/safe-zone.cjs: chữ trôi không chồng thẻ, không ra vùng cấm;
    thẻ không vào vùng app. Trả {scenes, errors, warnings}."""
    import json
    import shutil
    import subprocess
    import tempfile
    from pathlib import Path
    from .util import ROOT
    step = float(cfg.pipeline.get("qa", {}).get("safe_zone_step_s", 0.5))
    sets = [("video", st.p("visual", "scenes.json"))] + [(f.stem.split(".")[0], f) for f in sorted(st.p("shorts").glob("short_*.scenes.json"))]
    out = {"scenes": 0, "errors": [], "warnings": []}
    env = {**__import__("os").environ}
    if cfg.pipeline["visual"].get("hyperframes_browser"):
        env["HYPERFRAMES_BROWSER_PATH"] = cfg.pipeline["visual"]["hyperframes_browser"]
    tmp = Path(tempfile.mkdtemp(prefix="titi-sz-"))
    try:
        for name, f in sets:
            if not f.exists():
                continue
            for i, spec in enumerate(read_json(f)):
                d = tmp / f"{name}_{i}"
                sp = tmp / f"{name}_{i}.json"
                sp.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
                subprocess.run(["node", str(ROOT / "render" / "build-scene.mjs"), str(sp), str(d)], capture_output=True, check=True)
                r = subprocess.run(["node", str(ROOT / "render" / "qa" / "safe-zone.cjs"), str(d / "index.html"), "--step", str(step), "--json"],
                                   capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
                out["scenes"] += 1
                try:
                    res = json.loads(r.stdout.strip().splitlines()[-1])
                except (ValueError, IndexError):
                    out["errors"].append(f"vùng an toàn {name} cảnh {i}: không chạy được ({(r.stderr or r.stdout)[-200:]})")
                    continue
                t0 = spec.get("start", 0)
                if (spec.get("vars") or {}).get("watermark") and not res.get("wm_visible"):
                    out["errors"].append(f"vùng an toàn {name} cảnh {i}: chữ trôi chống reup không hiện (template thiếu #wm?)")
                for it in res["issues"]:
                    msg = f"vùng an toàn {name} ~{mmss(t0 + it['at'])}: {it['msg']}"
                    (out["errors"] if it["level"] == "error" else out["warnings"]).append(msg)
                for e in res.get("page_errors", []):
                    out["errors"].append(f"vùng an toàn {name} cảnh {i}: lỗi trang {e[:120]}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log(f"  vùng an toàn: {out['scenes']} cảnh · {len(out['errors'])} lỗi · {len(out['warnings'])} cảnh báo")
    return out
