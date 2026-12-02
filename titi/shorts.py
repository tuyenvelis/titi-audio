"""Cắt Shorts / TikTok từ các đoạn [SHORT_START:k] … [SHORT_END:k]: khung dọc 9:16, cùng bộ dựng tranh tô màu (titi/art) —
tua nhanh tô TRỌN trang của khung trang chứa đoạn clip trong đúng thời lượng Short; cùng nhãn sổ, chữ trôi chống reup;
không phụ đề, không thẻ, không kêu gọi, kết ngang đúng chỗ cao trào (chỉ chống tiếng 'bụp' bằng 30 ms).

Đoạn ngắn hơn `shorts.min_s` (mặc định 15 s) được nới tới hết câu đang đọc sau mốc tối thiểu (không đủ thì nới về phía trước);
cả video còn ngắn hơn thì bỏ. Các Short render song song (titi.art.render.run_jobs, mỗi Short chia đoạn như video dài)."""
from __future__ import annotations

from .config import Config
from .project import Story
from .util import log, read_json, sha1, write_json, write_text
from .visual import audio_bitrate, label_of, mux

MIN_S = 15.0


def fit_min(a: float, b: float, lines: list[dict], duration: float, min_s: float) -> tuple[float, float] | None:
    """Nới [a, b] cho đủ min_s giây, ranh giới rơi vào cuối/đầu câu (lines: [{start, end}]). Không đủ dài → None."""
    if b - a >= min_s:
        return a, b
    if duration < min_s:
        return None
    ends = sorted(float(l["end"]) for l in lines)
    nb = next((e + 0.05 for e in ends if e + 0.05 >= a + min_s), None)
    if nb is not None and nb <= duration:
        return a, round(nb, 3)
    starts = sorted((float(l["start"]) for l in lines), reverse=True)
    na = next((s - 0.05 for s in starts if s - 0.05 <= duration - min_s), 0.0)
    return round(max(0.0, na), 3), round(duration, 3)


def cut(cfg: Config, st: Story) -> list[dict]:
    st.require("shorts")
    tl = read_json(st.p("timeline.json"))
    seo = read_json(st.p("seo_draft.json"), default={})
    hooks = {str(x.get("k")): x.get("hook", "") for x in (seo.get("shorts") or [])}
    from .seo import frozen
    hooks |= {str(k): v for k, v in (frozen(st).get("shorts_hooks") or {}).items() if str(v).strip()}   # đã đối chiếu kịch bản
    fmt = cfg.channel.get("short_title_format", "{hook} | Ti Ti Audio {n}")
    min_s = float((cfg.pipeline.get("shorts") or {}).get("min_s", MIN_S))
    out = []
    d = st.p("shorts")
    d.mkdir(exist_ok=True)
    from .art import story as ART
    from .art.conf import settings
    from .art.render import run_jobs
    from .art.text import build_overlay
    A = settings()
    Vc = cfg.pipeline.get("visual") or {}
    if Vc.get("gpu_encode"):
        A["render"]["encoder"] = "h264_nvenc"
    art = read_json(st.p("visual", "art.json"))          # khung trang của video dài (titi visual)
    wins = art["windows"]
    label = label_of(st)
    h = int(sha1("desk", st.id), 16)
    jobs, metas = [], []
    for s in tl["shorts"]:
        a0, b0 = float(s["start"]), float(s["end"])
        ab = fit_min(a0, b0, tl.get("lines", []), float(tl["duration"]), min_s)
        if ab is None:
            log(f"  ⚠ bỏ Short {s['k']}: {b0 - a0:.1f}s < {min_s:.0f}s và video không đủ dài để nới")
            continue
        a, b = ab
        if (a, b) != (a0, b0):
            log(f"  Short {s['k']}: {b0 - a0:.1f}s < {min_s:.0f}s → nới thành {b - a:.1f}s ({a:.1f}–{b:.1f})")
        dur = round(b - a, 3)
        w = ART.window_for(wins, a, b)
        seed = f"{st.id}|short{s['k']}"
        ov = build_overlay("doc", dur, A, seed=seed, num_text="" if st.practice else st.num_text)
        write_json(d / f"short_{s['k']}.art.json", {"window": w, "duration": dur, "overlay": ov, "label": label})   # titi qa soát vùng an toàn
        vid = d / f"short_{s['k']}.video.mp4"
        jobs.append({"out": str(vid), "fmt": "doc", "size": tuple(A["render"]["short_size"]), "fps": int(art.get("fps", A["render"]["fps"])),
                     "a": 0.0, "b": dur, "page": w["page"], "plan_path": w.get("plan_path"), "prev": None, "overlay": ov, "overlay_rel": True,
                     "label": label, "desk": h % len(A["render"]["desks"]), "seed": h % 100000, "A": A})
        metas.append((s, a, b, a0, b0, vid))
    if jobs:
        par = int(Vc.get("parallel_renders") or A["render"].get("parallel", 4))
        run_jobs(jobs, d / "_parts", parallel=par, A=A)
        import shutil
        shutil.rmtree(d / "_parts", ignore_errors=True)
    for s, a, b, a0, b0, vid in metas:
        f = mux(vid, st.p("audio", "mix.wav"), d / f"short_{s['k']}.mp4", start=a, dur=round(b - a, 3), abr=audio_bitrate(cfg))
        vid.unlink(missing_ok=True)
        title = fmt.replace("Số {n}", "{num}").replace("{n}", "{num}").format(   # bài tập: "Bài tập", không "Số N"
            hook=hooks.get(str(s["k"]), "").strip() or st.state.get("title", ""), num=st.num_text)
        row = {"k": s["k"], "file": f.name, "start": a, "end": b, "duration": round(b - a, 1), "title": title}
        if (a, b) != (a0, b0):
            row["extended_from"] = [a0, b0]
        out.append(row)
        log(f"  ✔ {f.name} · {b - a:.0f}s · {title}")
    write_json(d / "shorts.json", out)
    _update_metadata_md(st, out)
    st.mark("shorts", count=len(out))
    return out


def _update_metadata_md(st: Story, shorts: list[dict]) -> None:
    """titi seo chạy TRƯỚC visual/shorts (nhãn sổ in đúng tiêu đề ngay lần dựng đầu) → mục Shorts của metadata.md cập nhật ở đây."""
    from .seo import shorts_md
    p = st.p("upload", "metadata.md")
    if not p.exists():
        return
    text = p.read_text(encoding="utf-8")
    head = text.split("\n## Shorts / TikTok\n")[0].rstrip("\n")
    write_text(p, head + "\n\n" + "\n".join(shorts_md(shorts)) + "\n" if shorts else head + "\n")
