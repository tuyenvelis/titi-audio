"""Trộn âm: giọng + SFX + âm thanh môi trường → audio/mix.wav (−14 LUFS, đỉnh −1,5 dBTP).

Trộn bằng numpy theo từng khúc (mặc định 30 s) nên video 60 phút không tốn RAM, và không gọi ffmpeg với hàng trăm
đầu vào (bài học tron-am-truoc.mjs ở edit-bds: Windows lỗi ENAMETOOLONG).
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

from . import audio as A
from .config import Config
from .project import Story
from .sfxlib import Picker
from .util import log, read_json, write_json

SR = A.SR


@dataclass
class Clip:
    start: float          # giây trên timeline
    data: np.ndarray      # (n, 2) float32
    gain_db: float = 0.0


@lru_cache(maxsize=256)
def _load_stereo(path: str) -> np.ndarray:
    x = A.load(Path(path), SR, 2)
    return x


@lru_cache(maxsize=64)
def _loopable(path: str, xfade_s: float = 1.5) -> np.ndarray:
    """Nối đuôi vào đầu bằng crossfade để lặp không nghe thấy chỗ nối."""
    x = _load_stereo(path)
    n = int(xfade_s * SR)
    if len(x) < 3 * n:
        return x
    body = x[n:].copy()
    ramp = np.linspace(0, 1, n, dtype=np.float32)[:, None]
    body[-n:] = body[-n:] * (1 - ramp) + x[:n] * ramp
    return body


def _bed(path: str, length: int, offset: int) -> np.ndarray:
    loop = _loopable(path)
    idx = (np.arange(length) + offset) % len(loop)
    return loop[idx]


def _curve(points: list[tuple[float, float]], t: np.ndarray) -> np.ndarray:
    if not points:
        return np.ones_like(t, dtype=np.float32)
    xs, ys = zip(*sorted(points))
    return np.interp(t, xs, ys).astype(np.float32)


def render(cfg: Config, st: Story) -> dict:
    st.require("audio")
    from .timeline import build

    tl = build(cfg, st)
    M = cfg.pipeline["mix"]
    total = tl["duration"]
    n_total = int(total * SR) + 1
    pick = Picker(cfg, st.id)
    clips: list[Clip] = []

    # ---- giọng ----
    for l in tl["lines"]:
        clips.append(Clip(l["start"], _load_stereo(str(st.p("voice", l["file"])))))

    # ---- SFX ----
    sfx_used = []
    for s in tl["sfx"]:
        f = pick.pick(s["code"])
        klass = cfg.sfx["codes"][s["code"]].get("class", "accent")
        g = M["sfx_db_by_class"].get(klass, -10)
        clips.append(Clip(max(0.0, s["at"]), _load_stereo(str(f)), g))
        sfx_used.append({"at": s["at"], "code": s["code"], "file": f.name, "gain_db": g})

    # ---- ENV: mỗi đoạn một biến thể, crossfade ở ranh giới ----
    fade = M["env_fade_s"]
    beds = []
    envs = tl["env"]
    for k, e in enumerate(envs):
        end = envs[k + 1]["start"] if k + 1 < len(envs) else total
        if end - e["start"] < 0.5:
            continue
        f = pick.pick(e["code"])
        beds.append({"start": max(0.0, e["start"] - fade / 2), "end": min(total, end + fade / 2), "file": str(f), "code": e["code"], "name": f.name})

    # đường mức ENV theo năng lượng (dốc 1 s) và tắt hẳn trong [IM_LẶNG]
    lv = M["env_db_by_energy"]
    e_pts: list[tuple[float, float]] = [(0.0, lv["VỪA"])]
    for x in tl["energy"]:
        prev = e_pts[-1][1]
        e_pts += [(max(0.0, x["at"] - 0.5), prev), (x["at"] + 0.5, lv.get(x["level"], lv["VỪA"]))]
    e_pts.append((total + 1, e_pts[-1][1]))
    s_pts: list[tuple[float, float]] = [(0.0, 1.0), (total + 1, 1.0)]
    for s in tl["silences"]:
        s_pts += [(s["start"] - 0.3, 1.0), (s["start"], 0.0), (s["end"], 0.0), (s["end"] + 0.4, 1.0)]

    # ---- trộn theo khúc ----
    raw = st.p("audio", "mix.f32")
    raw.parent.mkdir(parents=True, exist_ok=True)
    chunk = int(M["chunk_s"] * SR)
    clips.sort(key=lambda c: c.start)
    peak = 0.0
    with open(raw, "wb") as fh:
        for c0 in range(0, n_total, chunk):
            c1 = min(n_total, c0 + chunk)
            buf = np.zeros((c1 - c0, 2), dtype=np.float32)
            t = (np.arange(c0, c1) / SR).astype(np.float64)
            # ENV
            env_gain = (10 ** (_curve(e_pts, t) / 20)) * _curve(s_pts, t)
            for b in beds:
                b0, b1 = int(b["start"] * SR), int(b["end"] * SR)
                lo, hi = max(b0, c0), min(b1, c1)
                if lo >= hi:
                    continue
                seg = _bed(b["file"], hi - lo, lo - b0)
                n_f = int(fade * SR)
                pos = np.arange(lo, hi)
                ramp = np.clip(np.minimum((pos - b0) / max(n_f, 1), (b1 - pos) / max(n_f, 1)), 0, 1).astype(np.float32)
                buf[lo - c0 : hi - c0] += seg * (ramp * env_gain[lo - c0 : hi - c0])[:, None]
            # giọng + SFX
            for c in clips:
                s0 = int(c.start * SR)
                if s0 >= c1:
                    break
                s1 = s0 + len(c.data)
                lo, hi = max(s0, c0), min(s1, c1)
                if lo < hi:
                    buf[lo - c0 : hi - c0] += c.data[lo - s0 : hi - s0] * A.gain(c.gain_db)
            peak = max(peak, float(np.abs(buf).max(initial=0)))
            fh.write(buf.tobytes())
    out = st.p("audio", "mix.wav")
    log("Chuẩn hóa độ lớn …")
    meas = A.loudnorm(raw, out, M["master_lufs"], M["master_tp"], raw_f32=(SR, 2))
    raw.unlink(missing_ok=True)
    pick.save()
    info = {"duration": total, "pre_peak_db": round(A.db(peak), 2), "input_lufs": meas["input_i"], "beds": beds, "sfx": sfx_used}
    write_json(st.p("audio", "mix.json"), info)
    log(f"✔ audio/mix.wav · {total / 60:.1f} phút · {len(beds)} đoạn nền · {len(sfx_used)} SFX")
    st.mark("audio", duration=total)
    return info
