"""Hình: TRANH TÔ MÀU (titi/art) — một trang tranh nét được tô chậm bằng bút dạ trên cuốn sổ lò xo, nhìn từ trên xuống.

titi visual <id>: chọn trang (sổ chống trùng data/visual/used_art.json) → kế hoạch tô (visual/art/<k>/plan.json) → render từng
khung trang song song (Python + OpenCV → ffmpeg, không trình duyệt) → nối → ghép mix.wav → final.mp4.
Trang lật ở mốc AD_BREAK (không có thì ranh giới SCENE) gần điểm chia đều. Thẻ tên (khi nhân vật nói lần đầu), thẻ mốc thời gian,
chữ trôi chống reup ("Ti Ti Audio" + "Số N") và nhãn in trên sổ ("Ti Ti Audio" · "Số N" · tên truyện) do renderer vẽ.
visual/art.json lưu toàn bộ thông số (khung, trang, overlay, nhãn) — qa đọc vùng thẻ/chữ trôi từ đây; giống hệt thì không render lại.
HyperFrames (render/) giờ chỉ còn dùng cho thumbnail (_render_one).
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from .config import Config
from .project import Story
from .util import IS_WIN, ROOT, TitiError, ffmpeg, log, read_json, run, sha1, write_json

RENDER_DIR = ROOT / "render"
ART_SRC = ROOT / "titi" / "art"


def story_title(st: Story) -> str:
    """Tiêu đề cho nhãn sổ: upload/metadata.json (sau titi seo), chưa có thì tiêu đề trong state."""
    meta = read_json(st.p("upload", "metadata.json"), default={}) or {}
    return (meta.get("title") or st.state.get("title") or "").strip()


def label_of(st: Story) -> dict:
    return {"num": f"Số {st.index}", "title": story_title(st)}


def _art_code_hash() -> str:
    """Băm mã nguồn + cấu hình art: sửa renderer/config thì render lại."""
    parts = [sha1(p.read_text(encoding="utf-8")) for p in sorted(ART_SRC.rglob("*.py"))]
    parts.append(sha1((ROOT / "config" / "art.yaml").read_text(encoding="utf-8")))
    return sha1(parts)


def art_spec(cfg: Config, st: Story, tl: dict) -> dict:
    """Thông số đầy đủ để dựng video tranh tô màu (xác định theo truyện): khung trang, overlay (thẻ + chữ trôi), nhãn."""
    from .art import story as ART
    from .art.conf import settings
    A = settings()
    Vc = cfg.pipeline["visual"]
    wins = ART.prepare(st.id, tl["duration"], ad_breaks=tl.get("ad_breaks", []), scene_bounds=[s["start"] for s in tl["scenes"][1:]],
                       out_dir=st.p("visual", "art"), A=A)
    cards = ART.cards_from_timeline(tl, st.bible())
    for c in cards:
        c["hold"] = float(Vc.get("card_hold_s", A["text"]["card_hold_s"]))
    ov = ART.overlay_for(tl["duration"], cards, tl.get("time_cards", []), st.id, f"Số {st.index}", wins, A=A)
    fps = int(Vc.get("fps", A["render"]["fps"]))
    size = list(Vc.get("size") or A["render"]["size"])
    return {"fps": fps, "size": size, "duration": tl["duration"], "windows": wins, "overlay": ov, "label": label_of(st)}


def render(cfg: Config, st: Story, *, force: bool = False) -> Path:
    from .art import story as ART
    from .art.conf import settings
    st.require("visual")
    tl = read_json(st.p("timeline.json"))
    spec = json.loads(json.dumps(art_spec(cfg, st, tl), ensure_ascii=False))   # dạng đúng như ghi ra art.json
    key = sha1(spec, _art_code_hash())
    video = st.p("visual", "video.mp4")
    old = read_json(st.p("visual", "art.json"), default={}) or {}
    if force or old.get("key") != key or not video.exists():
        A = settings()
        Vc = cfg.pipeline["visual"]
        if Vc.get("parallel_renders"):
            A["render"]["parallel"] = int(Vc["parallel_renders"])
        if Vc.get("gpu_encode"):
            A["render"]["encoder"] = "h264_nvenc"
        log(f"Dựng tranh tô màu: {len(spec['windows'])} trang · {tl['duration'] / 60:.1f} phút · "
            + ", ".join(f"{w['page']['family']}/{w['page']['palette']}" for w in spec["windows"]))
        stt = ART.render(spec["windows"], spec["overlay"], video, st.id, A=A, fps=spec["fps"], size=tuple(spec["size"]), label=spec["label"])
        log(f"  {stt['frames']} khung hình trong {stt['wall_s']:.0f}s ({stt['fps']} fps)")
    else:
        log("  hình không đổi (visual/art.json) — dùng lại visual/video.mp4")
    write_json(st.p("visual", "art.json"), {**spec, "key": key})
    final = mux(video, st.p("audio", "mix.wav"), st.p("final.mp4"))
    log("✔ final.mp4")
    st.mark("visual", pages=len(spec["windows"]), families=[w["page"]["family"] for w in spec["windows"]])
    return final


def refresh_label(cfg: Config, st: Story) -> bool:
    """Sau titi seo: tiêu đề đổi → nhãn sổ đổi → dựng lại video + Shorts (nếu đã dựng). Trả True nếu đã dựng lại."""
    art = read_json(st.p("visual", "art.json"), default={}) or {}
    if not art or (art.get("label") or {}).get("title") == story_title(st):
        return False
    log(f"Tiêu đề mới → in lại nhãn sổ: {story_title(st)}")
    render(cfg, st)
    if st.p("shorts", "shorts.json").exists():
        from .shorts import cut
        cut(cfg, st)
    return True


def _render_one(cfg: Config, spec: dict, cache: Path) -> Path:
    Vc = cfg.pipeline["visual"]
    tpl = RENDER_DIR / "templates" / spec.get("template", "scene.html")
    h = sha1(spec, Vc["fps"], tpl.read_text(encoding="utf-8"), (RENDER_DIR / "build-scene.mjs").read_text(encoding="utf-8"))
    out = cache / f"{h}.mp4"
    if out.exists():
        return out
    work = cache / f"build-{h}"
    spec_path = cache / f"{h}.json"
    write_json(spec_path, spec)
    run(["node", str(RENDER_DIR / "build-scene.mjs"), str(spec_path), str(work)], capture=True)
    env = {"HYPERFRAMES_NO_TELEMETRY": "1",
           # drawElement (chụp nhanh) lỗi với Chrome mới khi render 1 worker (thumbnail): tắt mặc định, dùng chụp màn hình.
           "PRODUCER_EXPERIMENTAL_FAST_CAPTURE": "true" if Vc.get("hf_fast_capture") else "false"}
    if Vc.get("hyperframes_browser"):
        env["HYPERFRAMES_BROWSER_PATH"] = Vc["hyperframes_browser"]
    hf = RENDER_DIR / "node_modules" / ".bin" / ("hyperframes.cmd" if IS_WIN else "hyperframes")
    if not hf.exists():
        raise TitiError("Chưa cài lớp dựng hình: chạy `npm install` trong thư mục render/")
    cmd = [str(hf), "render", "-o", str(out.with_suffix(".tmp.mp4")), "-f", str(Vc["fps"]), "-q", "standard", "--quiet"]
    if str(Vc.get("workers_per_render", "auto")) != "auto":
        cmd += ["-w", str(Vc["workers_per_render"])]
    if Vc.get("gpu_encode"):
        cmd.append("--gpu")
    run(cmd, cwd=work, capture=True, env=env)
    os.replace(out.with_suffix(".tmp.mp4"), out)
    import shutil

    shutil.rmtree(work, ignore_errors=True)
    return out


def mux(video: Path, audio: Path, out: Path, *, start: float = 0.0, dur: float | None = None, fade_out: float = 0.0) -> Path:
    a = ["-ss", f"{start:.3f}"] + (["-t", f"{dur:.3f}"] if dur else []) + ["-i", str(audio)]
    af = ["-af", f"afade=t=in:d=0.02,afade=t=out:st={max(0, (dur or 0) - max(fade_out, 0.03)):.3f}:d={max(fade_out, 0.03)}"] if dur else []
    ffmpeg("-i", str(video), *a, "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", *af, "-shortest", "-movflags", "+faststart", str(out))
    return out
