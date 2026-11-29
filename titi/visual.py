"""Hình: lập cảnh từ timeline → dựng từng cảnh bằng HyperFrames (render/) → ghép → ghép tiếng.

Hình đi theo chuyện: ảnh nền = ảnh SHOT của chính truyện (titi shots), đổi đúng mốc SHOT trên timeline (crossfade ~1 s trong
cùng cảnh; đổi SCENE = dip-to-black giữa hai cảnh). Trong một SHOT camera luôn trôi chậm theo năng lượng; nhấn ở REHOOK / sau NGẮT.
Chưa có SHOT (ComfyUI lỗi) → dự phòng thư viện nền assets/visual.
Mỗi cảnh render riêng và được cache theo nội dung spec, nên sửa một cảnh chỉ render lại cảnh đó; nhiều cảnh render song song.
"""
from __future__ import annotations

import math
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from . import assets as AS
from .config import Config
from .project import Story
from .util import IS_WIN, ROOT, TitiError, ffmpeg, log, read_json, run, seeded, sha1, write_json

MOVES = ["push_in", "pan_right", "pull_out", "pan_left", "drift_up", "push_in"]
# Chuyển động camera trong một SHOT theo năng lượng cảnh: (các hướng được chọn, biên độ 0–1 của khung dư 6–12%)
MOVES_BY_ENERGY = {"CAO": (["push_in", "pan_left", "pan_right"], 1.0), "TĂNG": (["push_in", "pan_right", "pan_left"], 0.85),
                   "VỪA": (["pan_left", "pan_right", "drift_up", "push_in"], 0.7), "TRẦM": (["pull_out", "drift_up"], 0.5)}


def energy_at(tl: dict, t: float) -> str:
    lv = "VỪA"
    for e in tl.get("energy", []):
        if e["at"] <= t + 1e-6:
            lv = e["level"]
    return lv


def shot_images(st: Story) -> tuple[dict[int, dict], dict[str, str]]:
    """visual/shots/shots.json → ({n: {h, v}} đường dẫn ảnh 16:9 / 9:16, {key: chân dung gốc})."""
    d = st.p("visual", "shots")
    data = read_json(d / "shots.json", default={}) or {}
    imgs = {}
    for r in data.get("shots", []):
        h = d / r["file_h"] if r.get("file_h") else None
        v = d / r["file_v"] if r.get("file_v") else None
        if h and h.exists():
            imgs[int(r["n"])] = {"h": str(h), "v": str(v) if v and v.exists() else ""}
    cast = {k: str(d / "cast" / f) for k, f in ((data.get("summary") or {}).get("cast") or {}).items() if (d / "cast" / f).exists()}
    return imgs, cast


def shot_backgrounds(tl: dict, imgs: dict[int, dict], a_abs: float, b_abs: float, fmt: str, xfade: float) -> list[dict]:
    """Ảnh nền của một đoạn [a_abs, b_abs): ảnh SHOT đang hiện lúc a_abs, rồi mỗi SHOT trong đoạn một ảnh tại đúng mốc."""
    marks = [x for x in tl.get("shots", []) if int(x["n"]) in imgs]
    if not marks:
        return []
    cur = [x for x in marks if x["at"] <= a_abs + 1e-6]
    first = cur[-1] if cur else marks[0]
    seq = [first] + [x for x in marks if a_abs + 1e-6 < x["at"] < b_abs - 0.5]
    out = []
    for i, x in enumerate(seq):
        im = imgs[int(x["n"])]
        src = im["v"] if fmt == "doc" and im["v"] else im["h"]
        out.append({"src": src, "at": 0.0 if i == 0 else round(x["at"] - a_abs, 3), "focus": "50% 40%", "xfade": xfade, "shot": int(x["n"])})
    return out
RENDER_DIR = ROOT / "render"


def _frames(t: float, fps: int) -> float:
    return round(t * fps) / fps


def plan(cfg: Config, st: Story, tl: dict, *, fmt: str = "ngang", window: tuple[float, float] | None = None, tag: str = "main") -> list[dict]:
    Vc = cfg.pipeline["visual"]
    fps = int(Vc["fps"])
    bible = st.bible()
    chars = {c["key"]: c for c in bible.get("characters", [])}
    pick = AS.Picker(cfg, st.id)
    rng = seeded("cam", st.id, tag)
    w0, w1 = window or (0.0, tl["duration"])
    imgs, cast = shot_images(st)
    if not imgs:
        log("  ⚠ chưa có ảnh SHOT (titi shots) — dùng thư viện nền dự phòng")

    # ảnh chân dung cố định cho mỗi nhân vật suốt truyện
    first_line: dict[str, dict] = {}
    for l in tl["lines"]:
        if l["key"] and l["key"] not in first_line:
            first_line[l["key"]] = l
    portrait: dict[str, str] = dict(cast)   # chân dung gốc của truyện; thiếu thì lấy thư viện
    for k, l in first_line.items():
        c = chars.get(k)
        if c and k not in portrait:
            fs = AS.char_files(cfg, c.get("archetype", ""), l["emotion"])
            if fs:
                portrait[k] = str(pick.pick(f"char:{c['archetype']}", fs))

    specs = []
    scenes = [s for s in tl["scenes"] if s["end"] > w0 and s["start"] < w1]
    for idx, s in enumerate(scenes):
        a, b = max(s["start"], w0) - w0, min(s["end"], w1) - w0
        a, b = _frames(a, fps), _frames(b, fps)
        dur = round(b - a, 4)
        if dur <= 0:
            continue
        rel = lambda t: round(t - w0 - a, 3)  # noqa: E731  (giây trong cảnh)
        inside = lambda t: 0 <= rel(t) < dur  # noqa: E731
        sc = cfg.scenes["scenes"][s["code"]]

        # nền: ảnh SHOT đổi đúng mốc diễn biến; chưa có SHOT → thư viện nền (dự phòng)
        bgs = shot_backgrounds(tl, imgs, w0 + a, w0 + b, fmt, float(Vc.get("shot_xfade_s", 1.0)))
        if not bgs:
            fs = AS.bg_files(cfg, s["code"])
            n_bg = max(1, min(len(fs) or 1, math.ceil(dur / Vc["bg_change_s"]))) if fmt == "ngang" else 1
            for k in range(n_bg):
                f = pick.pick(f"bg:{s['code']}", fs)
                bgs.append({"src": str(f), "at": round(k * dur / n_bg, 3), "focus": "50% 40%"})

        # camera: mỗi ảnh (SHOT) một chuyển động chậm theo năng lượng; dọc (Shorts) đổi hướng mỗi ~3 s
        cam, last = [], None
        seg = float(Vc["short_camera_segment_s"]) if fmt == "doc" else None
        starts = [x["at"] for x in bgs] + [dur]
        for k in range(len(bgs)):
            t, t_end = starts[k], starts[k + 1]
            while t < t_end - 0.2:
                moves, amt = MOVES_BY_ENERGY.get(energy_at(tl, w0 + a + t), MOVES_BY_ENERGY["VỪA"])
                mv = rng.choice([m for m in moves if m != last] or moves)
                cam.append({"at": round(t, 3), "move": mv, "amt": amt})
                last = mv
                t = t + seg if seg else t_end

        punches = [rel(x) for x in tl["rehooks"] if inside(x)] + [rel(p["start"] + p["dur"]) for p in tl["pauses"] if inside(p["start"] + p["dur"])]
        cards = []
        for k, l in first_line.items():
            show = inside(l["start"]) if fmt == "ngang" else (inside(l["start"]) or (idx == 0 and l["start"] < w0 and any(x["key"] == k and w0 <= x["start"] < w1 for x in tl["lines"])))
            if show and k in chars:
                at = max(0.3, rel(l["start"])) if inside(l["start"]) else 0.4
                cards.append({"name": chars[k]["name"], "role": chars[k].get("role", ""), "img": portrait.get(k), "at": at, "hold": Vc["card_hold_s"]})
        # thẻ cùng vị trí không được chồng nhau: rút ngắn thẻ trước, hoặc lùi thẻ sau
        cards.sort(key=lambda c: c["at"])
        for c, nxt in zip(cards, cards[1:]):
            room = nxt["at"] - c["at"] - 0.45
            if room < c["hold"]:
                c["hold"] = max(1.6, room)
                nxt["at"] = max(nxt["at"], round(c["at"] + c["hold"] + 0.45, 3))
        cards = [c for c in cards if c["at"] < dur - 1.0]
        texts = [{"text": c["text"], "at": rel(c["at"])} for c in tl["time_cards"] if inside(c["at"])]

        fade = Vc["fade_s"] if fmt == "ngang" else 0
        vars_ = {
            "seed": int(sha1(st.id, tag, idx), 16) % 2_000_000_000,
            "backgrounds": bgs, "camera": cam, "punches": sorted(set(punches)), "particles": sc.get("particles", "none"),
            "cards": cards, "texts": texts, "grade": Vc["grade_by_energy"].get(s.get("energy", "VỪA"), "transparent"),
            "fadeIn": (0.8 if idx == 0 and fmt == "ngang" else fade), "fadeOut": fade,
        }
        specs.append({"format": fmt, "duration": dur, "accent": Vc["accent"], "vars": vars_, "scene": s["code"], "start": round(a + w0, 3)})
    pick.save()
    attach_watermark(cfg, st, specs, fmt, w0, w1, tag)
    return specs


def attach_watermark(cfg: Config, st: Story, specs: list[dict], fmt: str, w0: float, w1: float, tag: str) -> None:
    """Chữ "Ti Ti Audio" trôi (chống reup): một quỹ đạo liền cho cả đoạn [w0, w1), né thẻ của mọi cảnh, cắt cho từng cảnh."""
    from . import watermark as WM
    W = WM.settings(cfg)
    if not W.get("enabled", True) or not specs:
        return
    busy = []
    for sp in specs:
        off = sp["start"] - w0
        busy += WM.busy_from_cards(sp["vars"].get("cards", []), sp["vars"].get("texts", []), W, fmt, off)
    traj = WM.trajectory(W, fmt, w1 - w0, busy, seed=f"{st.id}|{tag}|{fmt}")
    traj["nums"] = WM.fit_nums(traj["nums"], [(sp["start"] - w0, sp["start"] - w0 + sp["duration"]) for sp in specs])
    num_text = f"Số {st.index}"
    for sp in specs:
        a = sp["start"] - w0
        sp["vars"]["watermark"] = {**WM.for_window(traj, a, a + sp["duration"]), "text": W["text"], "num": num_text,
                                   "blend": W["blend"], "font": W["font_px"]}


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


def render_specs(cfg: Config, specs: list[dict], out_video: Path) -> Path:
    cache = cfg.path("cache") / "scenes"
    cache.mkdir(parents=True, exist_ok=True)
    results: dict[int, Path] = {}
    par = int(cfg.pipeline["visual"].get("parallel_renders", 2))
    total_s = sum(s["duration"] for s in specs)
    log(f"Dựng {len(specs)} cảnh ({total_s / 60:.1f} phút), {par} cảnh song song …")
    with ThreadPoolExecutor(max_workers=par) as ex:
        futs = {ex.submit(_render_one, cfg, s, cache): i for i, s in enumerate(specs)}
        for n, f in enumerate(as_completed(futs), 1):
            results[futs[f]] = f.result()
            log(f"  cảnh {n}/{len(specs)} xong")
    lst = out_video.with_suffix(".concat.txt")
    lst.write_text("".join(f"file '{results[i].resolve().as_posix()}'\n" for i in range(len(specs))), encoding="utf-8")
    ffmpeg("-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(out_video))
    lst.unlink(missing_ok=True)
    return out_video


def mux(video: Path, audio: Path, out: Path, *, start: float = 0.0, dur: float | None = None, fade_out: float = 0.0) -> Path:
    a = ["-ss", f"{start:.3f}"] + (["-t", f"{dur:.3f}"] if dur else []) + ["-i", str(audio)]
    af = ["-af", f"afade=t=in:d=0.02,afade=t=out:st={max(0, (dur or 0) - max(fade_out, 0.03)):.3f}:d={max(fade_out, 0.03)}"] if dur else []
    ffmpeg("-i", str(video), *a, "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", *af, "-shortest", "-movflags", "+faststart", str(out))
    return out


def render(cfg: Config, st: Story) -> Path:
    st.require("visual")
    tl = read_json(st.p("timeline.json"))
    specs = plan(cfg, st, tl)
    write_json(st.p("visual", "scenes.json"), specs)
    video = render_specs(cfg, specs, st.p("visual", "video.mp4"))
    final = mux(video, st.p("audio", "mix.wav"), st.p("final.mp4"))
    log(f"✔ final.mp4")
    st.mark("visual", scenes=len(specs))
    return final
