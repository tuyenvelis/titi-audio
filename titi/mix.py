"""Trộn âm: giọng + SFX tiếng động cụ thể → audio/mix.wav (−14 LUFS, đỉnh thật ≤ −1,5 dBTP).

Luật (chủ kênh 11/2026, docs/SFX.md):
- KHÔNG âm nền: [ENV] và ENV mặc định của cảnh bị bỏ; đổi cảnh/NL/AD_BREAK/LOOP/REHOOK không chèn âm gì.
- Chỉ [SFX] có trong config/sfx_whitelist.yaml (cửa, gõ cửa, mưa, sấm, xe, điện thoại…); boom/sting/whoosh/nhịp tim bỏ.
- SFX: lọc trầm 4 cực 100 Hz (không "ầm"), RMS 400 ms to nhất = giọng + mix.sfx_rel_db (−12 dB), đỉnh ≤
  mix.sfx_peak_db (−16 dBFS trước master, đỉnh giọng ≈ −6), dài ≤ max_s, fade-in 5 ms / fade-out 150 ms.
  Không ducking (SFX nằm ở khoảng nghỉ và nhỏ hơn giọng).
- Master: độ lợi tĩnh + bộ giới hạn đỉnh thật (audio.master), không nén động.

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
from .sfxlib import Picker, files, whitelist
from .util import TitiError, log, write_json

SR = A.SR

# Mặc định khi pipeline.yaml chưa có khóa (khối mix mới gửi main session)
MIX_DEFAULTS = {"master_lufs": -14, "master_tp": -1.5, "chunk_s": 30, "sfx_rel_db": -12.0, "sfx_peak_db": -16.0,
                "sfx_highpass_hz": 100, "sfx_max_s": 4.0, "sfx_fade_in_s": 0.005, "sfx_fade_out_s": 0.15}


@dataclass
class Clip:
    start: float          # giây trên timeline
    data: np.ndarray      # (n, 2) float32
    gain_db: float = 0.0


@lru_cache(maxsize=256)
def _load_stereo(path: str) -> np.ndarray:
    return A.load(Path(path), SR, 2)


def loudest_rms(x: np.ndarray, win_s: float = 0.4, hop_s: float = 0.1) -> float:
    """RMS của cửa sổ 400 ms to nhất (kiểu độ lớn "momentary"). Dùng cho SFX thay RMS trung bình: tiếng gõ/sập cửa
    có đuôi tắt dần dài, RMS trung bình thấp nên chuẩn theo nó thì phần đầu to vọt lên."""
    m = x if x.ndim == 1 else x.mean(axis=1)
    w, h = max(1, int(win_s * SR)), max(1, int(hop_s * SR))
    if len(m) <= w:
        return float(np.sqrt(np.mean(m ** 2) + 1e-12))
    c = np.concatenate([[0.0], np.cumsum(m.astype(np.float64) ** 2)])
    starts = np.arange(0, len(m) - w + 1, h)
    return float(np.sqrt(((c[starts + w] - c[starts]) / w).max() + 1e-12))


@lru_cache(maxsize=128)
def sfx_clip(path: str, target_rms_db: float, peak_db: float, hp_hz: float, max_s: float,
             fade_in: float, fade_out: float) -> np.ndarray:
    """Một tiếng SFX đã sẵn sàng trộn: lọc trầm → cắt dài → về mức RMS đích → chặn đỉnh (hạ cả tiếng) → fade."""
    af = f"highpass=f={hp_hz}:poles=2,highpass=f={hp_hz}:poles=2" if hp_hz > 0 else ""
    x = A.load(Path(path), SR, 2, af=af)
    if max_s > 0 and len(x) > int(max_s * SR):
        x = x[: int(max_s * SR)]
    x = x * (A.gain(target_rms_db) / max(loudest_rms(x), 1e-6))
    pk = float(np.abs(x).max(initial=0.0))
    if pk > A.gain(peak_db):
        x = x * (A.gain(peak_db) / pk)
    return A.fade(x.astype(np.float32), fade_in, max(fade_out, 0.0))


def render(cfg: Config, st: Story) -> dict:
    st.require("audio")
    from .timeline import build

    tl = build(cfg, st)
    M = {**MIX_DEFAULTS, **(cfg.pipeline.get("mix") or {})}
    voice_rms = float(cfg.pipeline["tts"].get("line_target_rms_db", -20))
    allowed = whitelist(cfg)
    total = tl["duration"]
    n_total = int(total * SR) + 1
    pick = Picker(cfg, st.id)
    clips: list[Clip] = []

    # ---- giọng ----
    for l in tl["lines"]:
        clips.append(Clip(l["start"], _load_stereo(str(st.p("voice", l["file"])))))

    # ---- SFX (chỉ danh sách cho phép) ----
    sfx_used, dropped = [], list(tl.get("sfx_dropped") or [])
    for s in tl["sfx"]:
        meta = allowed.get(s["code"])
        if meta is None:
            dropped.append({"code": s["code"], "lineno": s.get("lineno"), "why": "không có trong sfx_whitelist"})
            continue
        if s["code"] not in cfg.sfx["codes"] or not files(cfg, s["code"]):
            dropped.append({"code": s["code"], "lineno": s.get("lineno"), "why": "thư viện chưa có âm"})
            continue
        f = pick.pick(s["code"])
        tgt = voice_rms + float(M["sfx_rel_db"]) + float(meta.get("gain_db", 0.0))
        data = sfx_clip(str(f), tgt, float(M["sfx_peak_db"]), float(M["sfx_highpass_hz"]),
                        float(meta.get("max_s", M["sfx_max_s"])), float(M["sfx_fade_in_s"]), float(M["sfx_fade_out_s"]))
        clips.append(Clip(max(0.0, s["at"]), data))
        sfx_used.append({"at": s["at"], "code": s["code"], "file": f.name, "rms_db": round(tgt, 1),
                         "dur": round(len(data) / SR, 2)})
    for d in dropped:
        log(f"  bỏ SFX '{d['code']}' (dòng {d.get('lineno')}): {d.get('why', 'không có trong sfx_whitelist')}")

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
    if peak <= 0:
        raw.unlink(missing_ok=True)
        raise TitiError("Bản trộn im lặng hoàn toàn — kiểm tra voice/lines")
    out = st.p("audio", "mix.wav")
    log("Master (độ lợi tĩnh + giới hạn đỉnh thật) …")
    meas = A.master(raw, out, float(M["master_lufs"]), float(M["master_tp"]), raw_f32=(SR, 2))
    limited = _limited_pct(raw, meas["gain_db"], float(M["master_tp"]))
    raw.unlink(missing_ok=True)
    pick.save()
    info = {"duration": total, "pre_peak_db": round(A.db(peak), 2), "input_lufs": meas["input_i"],
            "master": {**meas, "limited_pct": limited}, "beds": [], "sfx": sfx_used, "sfx_dropped": dropped}
    write_json(st.p("audio", "mix.json"), info)
    log(f"✔ audio/mix.wav · {total / 60:.1f} phút · {len(sfx_used)} SFX · bỏ {len(dropped)} · "
        f"{meas['lufs']} LUFS, đỉnh thật {meas['true_peak']} dBTP, bộ giới hạn chạm {limited}% mẫu")
    st.mark("audio", duration=total)
    return info


def _limited_pct(raw: Path, gain_db: float, tp: float) -> float:
    """% mẫu mà bộ giới hạn phải hạ (đỉnh mẫu sau độ lợi tĩnh vượt trần) — để biết master có "ép" giọng không."""
    x = np.memmap(raw, dtype=np.float32, mode="r")
    thr = A.gain(tp - 0.2 - gain_db)
    n = over = 0
    step = SR * 2 * 30
    for k in range(0, len(x), step):
        seg = np.abs(x[k : k + step])
        over += int((seg > thr).sum())
        n += len(seg)
    del x
    return round(100 * over / max(n, 1), 4)
